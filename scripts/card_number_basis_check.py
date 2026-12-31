#!/usr/bin/env python3
"""Card number basis check.

Every numeric literal printed inside a rendered card sentence must be either a
slot (``{price:3}``, ``{pe:1}``) or a value the card also carries somewhere it
can be traced: a structured field (range, multiples, eps.base, price, ...) or a
basis string (eps.basis, basis). A hardcoded number with no basis anywhere is a
figure the card cannot account for, which is how MPRC printed a book value per
share of 21.75 that implied 195.47 million shares, a count that exists in no
filing.

The unit is the rendered sentence, because that is what a reader sees. Slots are
skipped, but a slot that carries a hardcoded parameter (``{x_vs:2:21.75}``) is
not: that parameter is itself a literal that has to be supported.

Usage:
  python3 scripts/card_number_basis_check.py .                 # report
  python3 scripts/card_number_basis_check.py . --check         # exit 1 on findings
  python3 scripts/card_number_basis_check.py . --json          # machine readable
  python3 scripts/card_number_basis_check.py . --baseline FILE # findings not in baseline
"""

import json
import math
import os
import re
import sys

SENTENCE_FIELDS = ("headline_ar", "method_ar", "confidence_ar")
LIST_FIELDS = ("lines_ar",)
# A DATE IN THE FILE'S PROVENANCE IS NOT A FIGURE THE CARD CARRIES (main, 30 December 2026). Every row of
# card_templates.json now carries written_for, and reading "2026-12-30" as three numbers would let a card print 12,
# 30 or 2026 with no basis at all and pass this check - a ceiling quietly widened by a date.
PROVENANCE_FIELDS = ("written_for", "writer")

SLOT = re.compile(r"\{[^{}]*\}")
URL = re.compile(r"https?://\S+")
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")

MONTHS = (
    "يناير", "فبراير", "مارس", "أبريل", "ابريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "اغسطس", "سبتمبر", "أكتوبر", "اكتوبر",
    "نوفمبر", "ديسمبر",
)


def as_number(tok):
    try:
        return round(float(tok.replace(",", "")), 6)
    except ValueError:
        return None


def literal_numbers(text):
    """Numbers a reader sees: dates and years excluded, slots removed."""
    text = URL.sub(" ", text)
    text = SLOT.sub(" ", text)
    found = {}
    for m in NUM.finditer(text):
        tok = m.group(0)
        value = as_number(tok)
        if value is None:
            continue
        after = text[m.end():m.end() + 14].lstrip()
        if any(after.startswith(month) for month in MONTHS):
            continue  # a day of a month, not a figure
        if 1900 <= value <= 2100 and "." not in tok and "," not in tok:
            continue  # a year
        found.setdefault(value, tok)
    return found


def slot_parameters(text):
    """Values carried inside slots, which are literals too.

    A slot is ``{name:arg:arg}``. Only the last argument is a value the reader
    sees; the arguments before it are formatting (``{price_date:0}`` asks for no
    decimals and prints no number of its own, ``{x_vs:2:21.75}`` prints 21.75).
    Control slots (``{if:...}``) print nothing and are skipped.
    """
    found = {}
    for slot in SLOT.findall(text):
        body = slot.strip("{}")
        if body.startswith("if:") or body.startswith("/if"):
            continue
        parts = body.split(":")
        if len(parts) < 3:
            # name plus one argument is a field with a format spec ({price:3}),
            # which prints the field's own value and carries no literal of its own
            continue
        last = parts[-1].strip()
        if not re.fullmatch(r"\d[\d,]*(?:\.\d+)?", last):
            continue
        value = as_number(last)
        if value is not None:
            found.setdefault(value, last)
    return found


def basis_numbers(obj, acc=None):
    """Every number the card carries outside its rendered sentences."""
    if acc is None:
        acc = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in SENTENCE_FIELDS or key in LIST_FIELDS or key in PROVENANCE_FIELDS:
                continue
            basis_numbers(value, acc)
    elif isinstance(obj, list):
        for value in obj:
            basis_numbers(value, acc)
    elif isinstance(obj, str):
        for tok in NUM.findall(obj):
            value = as_number(tok)
            if value is not None:
                acc.append(value)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        acc.append(round(float(obj), 6))
    return acc


def decimals(tok):
    tok = tok.replace(",", "")
    return len(tok.split(".", 1)[1]) if "." in tok else 0


def supported(value, tok, basis):
    """A printed literal is supported when a carried number rounds or truncates to it.

    A carried 15.481901 supports a printed 15.482 (rounded) and a printed 15.481
    (truncated): both show the same figure shorter. Anything else is a number the
    card does not carry.
    """
    ndp = decimals(tok)
    factor = 10 ** ndp
    for carried in basis:
        if round(carried, ndp) == value:
            return True
        # truncation only across decimal places, integer part identical: a carried
        # 12,970,000,000 printed as 12,970 is a mismatch by three orders of magnitude,
        # not a shorter rendering of the same number
        if ndp > 0 and math.trunc(carried) == math.trunc(value) \
                and math.trunc(carried * factor + 1e-9) / factor == value:
            return True
    return False


def rendered_sentences(fields):
    out = []
    for key in SENTENCE_FIELDS:
        value = fields.get(key)
        if isinstance(value, str) and value.strip():
            out.append((key, value))
    for key in LIST_FIELDS:
        for i, value in enumerate(fields.get(key) or []):
            if isinstance(value, str) and value.strip():
                out.append((f"{key}[{i}]", value))
    return out


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def card_files(root):
    """code -> merged dict of the card's structured data."""
    cards = {}
    for rel in ("studies_rest/studies_rest/pb",):
        base = os.path.join(root, rel)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not name.endswith(".json"):
                continue
            code = name[:-5]
            try:
                cards[code] = load_json(os.path.join(base, name))
            except Exception:
                continue
    for rel, key in (("fairvalue/ranges.json", "rows"), ("fairvalue/inputs.json", "rows")):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        try:
            data = load_json(path)
        except Exception:
            continue
        rows = data.get(key) or {}
        if isinstance(rows, dict):
            for code, row in rows.items():
                if isinstance(row, dict):
                    cards.setdefault(code, {})
                    cards[code].setdefault("_plan", row)
    return cards


def run(root):
    templates_path = os.path.join(root, "fairvalue/card_templates.json")
    templates = load_json(templates_path)
    rows = templates.get("rows") or {}
    cards = card_files(root)

    findings = []
    checked_sentences = 0
    checked_literals = 0
    for code in sorted(rows):
        row = rows[code] or {}
        fields = row.get("fields") or {}
        # the card's structured data, plus the template row's own non-sentence
        # fields: a figure declared in bases.bvps_base is a figure the card carries
        row_basis = {k: v for k, v in row.items() if k != "fields"}
        basis = basis_numbers(cards.get(code) or {}) + basis_numbers(row_basis)
        for where, sentence in rendered_sentences(fields):
            checked_sentences += 1
            needed = dict(literal_numbers(sentence))
            needed.update(slot_parameters(sentence))
            for value, tok in sorted(needed.items()):
                checked_literals += 1
                if supported(value, tok, basis):
                    continue
                findings.append({
                    "code": code,
                    "where": where,
                    "literal": tok,
                    "sentence": sentence[:220],
                })
    return {
        "templates": templates_path,
        "cards_with_sentences": len(rows),
        "sentences_checked": checked_sentences,
        "literals_checked": checked_literals,
        "findings": findings,
        "codes_with_findings": len({f["code"] for f in findings}),
    }


def main(argv):
    root = "."
    mode_check = "--check" in argv
    mode_json = "--json" in argv
    baseline_path = None
    if "--baseline" in argv:
        baseline_path = argv[argv.index("--baseline") + 1]
    for arg in argv[1:]:
        if not arg.startswith("--") and arg not in (baseline_path,):
            root = arg
            break

    result = run(root)
    findings = result["findings"]

    if baseline_path:
        known = set()
        if os.path.isfile(baseline_path):
            for entry in load_json(baseline_path).get("entries") or []:
                known.add(str(entry))
        findings = [f for f in findings if "%s|%s|%s" % (f["code"], f["where"], f["literal"]) not in known]
        result["findings"] = findings
        result["codes_with_findings"] = len({f["code"] for f in findings})
        result["baseline"] = {"path": baseline_path, "entries": len(known),
                              "empty_by": (load_json(baseline_path).get("empty_by") if os.path.isfile(baseline_path) else None)}
        # THE DATE IS A PROMISE, NOT A NOTE (main, 25 December 2026). empty_by was copied into this result and printed in
        # the build summary and compared to nothing. It is compared now, and the state prints on every run so the deadline
        # is visible every day rather than only on the day it breaks.
        import datetime as _dt
        _eb = result["baseline"].get("empty_by")
        _days = None
        if _eb:
            try:
                _days = (_dt.date.fromisoformat(str(_eb)) - _dt.date.today()).days
            except Exception:
                _days = None
        result["baseline"]["days_remaining"] = _days
        result["baseline"]["overdue"] = bool(_days is not None and _days < 0 and known)
        if not mode_json:
            print("card number baseline: %d entries, empty by %s%s"
                  % (len(known), _eb or "no date",
                     (" (%d day(s) remaining)" % _days) if _days is not None else " (the date is unreadable, so it is not a deadline)"))
        if result["baseline"]["overdue"]:
            print("CARD NUMBER BASELINE OVERDUE: it was due empty on %s and %d entr(ies) remain" % (_eb, len(known)))
            result["baseline"]["overdue_failure"] = True

    if mode_json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"card number basis check: {result['sentences_checked']} sentences, "
              f"{result['literals_checked']} literals, {len(findings)} without a basis "
              f"across {result['codes_with_findings']} cards")
        by_code = {}
        for f in findings:
            by_code.setdefault(f["code"], []).append(f)
        for code in sorted(by_code):
            items = by_code[code]
            shown = ", ".join(sorted({f["literal"] for f in items}))[:160]
            print(f"  {code}: {len(items)} literals without a basis -> {shown}")

    if mode_check and findings:
        return 1
    if (result.get("baseline") or {}).get("overdue"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
