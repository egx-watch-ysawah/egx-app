#!/usr/bin/env python3
# ONE-OFF IMPORT, NOT YET WIRED. This is the page builder as it stood in the publisher's workspace on
# 11 December 2026, imported into the repo verbatim on 19 December so that the pages stop depending on a
# script with no version control. It has no caller because the specs it eats are not in the repo yet: the
# change that lands the spec directory also wires this script and deletes this marker. Until then
# --selftest is the only thing CI can run against it.
"""study_page_build.py: build a stock study page from a spec, and check it before it leaves the tree.

A page is written from a spec (JSON) plus the code's own pb card, and nothing else. The spec carries
the numbers, and every number must quote the exact substring of the pb card it was read from; the
builder refuses to write a page whose figure cannot be found there. The pb card is the same object the
app prints in the تجميع ومقارنة tab, so a page that agrees with its card is the invariant
docs/PAGE_REBUILD.md asks for.

Sign-dependent wording is computed, never authored: a pair of figures becomes "زاد/نزل/بقى ربح/بقى خسارة"
from the signs of the two numbers, so no sentence can call a smaller loss a rise.

Usage:
  python3 scripts/study_page_build.py --specs DIR [--root .] [--codes A B C] [--check-only] [--write]
  python3 scripts/study_page_build.py --selftest          # the checker's own cases, no specs needed

  There is no "validate pages already in the tree" mode: every check in check_page runs against a spec
  and the code's pb card, so a page is validated by rebuilding it from its spec. This docstring claimed
  a --check ROOT mode that neither copy of the file ever had; corrected 19 December 2026.

Exit 0 pass, 1 fail. Stdlib only.
"""
import json, os, re, sys, argparse

FOOTER = "دي قراءة تحليلية مش توصية بشراء أو بيع، والقرار النهائي قرارك ومسؤوليتك. الأرقام افتراضات \"لو\" مش توقعات."
FOOTER_NOTE = "الأرقام افتراضات \"لو\" مش توقعات."
NO_COVERAGE = "لسه مش موجود: ما بننقلش أرقام جهات تانية في الصفحة."

# Which valuation method a card's basis names, in the card's own words. The page carries the answer as
# valuation_method so the app and an audit can tell what a page is without reading its prose. The three
# bank phrases are matched anywhere in the basis string: the book-table basis opens with the price-on-book
# wording, so a prefix test missed it. A basis that names none of them derives nothing, and the page must
# then declare the method in its spec; the builder refuses rather than inventing one.
METHOD_RULES = (
    ("bank_required_return", "نموذج العائد المطلوب للبنوك"),
    ("bank_pb", "P/B (bank)"),
    ("bank_book_table", "جدول البنوك المستخدم من المراجعة"),
)

# THE THREE FAMILIES THE CARD'S OWN WORDING NAMES (main, 1 January 2027). The refusal list carried 216 entries and one
# reason for all of them, and the classification had to be rebuilt by hand from the basis field: 93 name a book-value
# multiple, 73 an earnings multiple, 16 the coverage set, and 25 are not valuations at all. Two families cover 77
# percent of the population, so the method was never a judgement about a company - it is what the basis already says.
# The phrasing varies ("مكرر القيمة الدفترية من 1.2 لـ 2.4", "P/B (peers)", "مضاعف القيمة الدفترية"), so each family is
# a pattern rather than a phrase. A basis that names TWO families derives nothing: this file does not choose between
# them, and a page whose basis says both waits in the queue with that reason on it.
FAMILIES = (
    ("pb_range", re.compile(r"P/B|مكرر القيمة الدفترية|مضاعف القيمة الدفترية|القيمة الدفترية|دفترية")),
    ("pe_range", re.compile(r"P/E|مكرر الربحية|مكرر الربح|ربحية|ربح السهم")),
    ("coverage_multiple", re.compile(r"التغطية")),
)

def valuation_families(basis):
    """Which of the three families the basis names, in FAMILIES order."""
    b = (basis or "").strip()
    return [name for name, rx in FAMILIES if rx.search(b)]

def derive_valuation_method(basis):
    b = (basis or "").strip()
    # "none (...)" IS A CARD SAYING IT CARRIES NO VALUATION, so it derives nothing even when the words after it name a
    # multiple ("none: مفيش نطاق سعر على القيمة الدفترية"). Without this AJWA derived pb_range from the sentence that says
    # there is no range, and the queue and the checker disagreed about the same page.
    if b.lower().startswith("none"):
        return None
    for name, phrase in METHOD_RULES:
        if phrase in b:
            return name
    hits = valuation_families(b)
    return hits[0] if len(hits) == 1 else None

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
SCALE = {"مليار": 1000.0, "مليون": 1.0, "ألف": 0.001, "الف": 0.001}

def norm(t):
    return str(t).translate(AR_DIGITS)

NUMRE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(مليار|مليون|ألف|الف)?")

def numbers_in(text, scale_to_million=True):
    """Every number in a piece of text, scaled to millions when it carries a unit."""
    out = []
    for m in NUMRE.finditer(norm(text)):
        v = float(m.group(1).replace(",", ""))
        u = m.group(2)
        if u and scale_to_million:
            v = v * SCALE[u]
        out.append(v)
    return out

def fmt(v, dec=None):
    if v is None:
        return "لسه مش موجود"
    if dec is None:
        a = abs(v)
        dec = 2 if a < 1000 else 1
    return ("{:,.%df}" % dec).format(v)

def pct_change(now, prior):
    if prior in (None, 0) or now is None:
        return None
    return (now / prior - 1.0) * 100.0

def pair_sentence(p):
    """One sentence for two figures of the same metric, with the verb decided by their signs."""
    metric, now, prior = p["metric"], p["now"], p["prior"]
    unit = p.get("unit", "مليون جنيه")
    plabel = p.get("prior_label", "الفترة المقابلة")
    g = pct_change(now, prior)
    if now is None or prior is None or g is None:
        raise ValueError("pair %r needs both figures and a non-zero prior" % p.get("key"))
    if prior > 0 and now > 0:
        verb = "زاد" if now > prior else ("نزل" if now < prior else "ثبت عند")
        return "%s %s %s%% لـ%s %s من %s (%s)" % (metric, verb, fmt(abs(g), 1), fmt(now), unit, fmt(prior), plabel)
    if prior < 0 and now > 0:
        return "%s بقى ربح %s %s بعد خسارة %s (%s)" % (metric, fmt(now), unit, fmt(abs(prior)), plabel)
    if prior > 0 and now < 0:
        return "%s بقى خسارة %s %s بعد ربح %s (%s)" % (metric, fmt(abs(now)), unit, fmt(prior), plabel)
    # both losses
    if abs(now) < abs(prior):
        return "%s الخسارة نزلت %s%% لـ%s %s من %s (%s)" % (metric, fmt(abs(g), 1), fmt(abs(now)), unit, fmt(abs(prior)), plabel)
    if abs(now) > abs(prior):
        return "%s الخسارة زادت %s%% لـ%s %s من %s (%s)" % (metric, fmt(abs(g), 1), fmt(abs(now)), unit, fmt(abs(prior)), plabel)
    return "%s الخسارة زي ما هي %s %s (%s)" % (metric, fmt(abs(now)), unit, plabel)

def pair_value(p):
    """The value string a financial card row carries for the same pair."""
    now, prior = p["now"], p["prior"]
    unit = p.get("unit", "مليون جنيه")
    plabel = p.get("prior_label", "الفترة المقابلة")
    if now is None:
        return "لسه مش موجود"
    if prior is None:
        return "%s %s" % (fmt(now), unit)
    if now < 0:
        head = "خسارة %s %s" % (fmt(abs(now)), unit)
    else:
        head = "%s %s" % (fmt(now), unit)
    tail = "%s: %s" % (plabel, ("خسارة %s" % fmt(abs(prior))) if prior < 0 else fmt(prior))
    g = pct_change(now, prior)
    if g is None:
        return "%s · %s" % (head, tail)
    if prior < 0 and now < 0:
        rel = ("الخسارة نزلت %s%%" % fmt(abs(g), 1)) if abs(now) < abs(prior) else ("الخسارة زادت %s%%" % fmt(abs(g), 1))
    elif prior < 0 < now:
        rel = "كانت خسارة"
    elif now < 0 < prior:
        rel = "كان ربح"
    else:
        rel = "%s%s%%" % ("+" if g >= 0 else "−", fmt(abs(g), 1))
    return "%s · %s (%s)" % (head, tail, rel)

def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)

def pb_text(d):
    """Every string in the pb card, flattened: the evidence a spec figure may quote."""
    out = []
    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, bool):
            pass
        elif isinstance(x, (int, float)):
            # a card states some figures as numbers, not prose: they are evidence too
            out.append(("%.10f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    return "\n".join(out)

# The cards write a loss in more than one word: خسارة, but also خسرت, خسرانة, بالسالب. A figure the card
# calls a loss must be writable as negative, so the vocabulary is a list and not one noun.
LOSS_WORDS = re.compile(r"خسارة|خسائر|خسرت|خسر|خسرانة|خسران|بالسالب|سالب|ناقص|تحت الصفر")

def spec_fig(src):
    """A quoted figure: the string itself, or {src, scale} where the printed value = parsed(src) / scale.

    A card that prints 10,008,844 جنيه can be written on a page as 10.01 million only when the spec says
    so: scale 1000000 is the declaration, and it is checked like every other figure instead of being
    retyped by hand. Without a scale the value must equal the quote exactly.
    """
    if isinstance(src, dict):
        return src.get("src"), float(src.get("scale") or 1.0)
    return src, 1.0

def decimals(v):
    t = ("%.10f" % abs(float(v))).rstrip("0")
    return max(0, len(t.split(".")[1]) if "." in t else 0)

def check_src(text, src, value, code, where):
    """The quoted source string must be in the card, and its number must be the figure used."""
    raw, scale = spec_fig(src)
    if not raw:
        raise ValueError("%s: %s has no src quoted from the card" % (code, where))
    if norm(raw) not in norm(text):
        raise ValueError("%s: %s quotes %r, which is not in the pb card" % (code, where, raw))
    if value is None:
        return
    v = float(value)
    got = [g / scale for g in numbers_in(raw)]
    # a declared scale means the value is a rounded rendering of the raw figure: allow half of the
    # last printed decimal, no more.
    tol = max(0.0005, abs(v) * 1e-9)
    if scale != 1.0:
        tol = max(tol, 0.5 * 10 ** -max(2, decimals(v)))
    ok = any(abs(g - v) <= tol for g in got)
    if not ok and v < 0:
        # a loss is written in words around the figure: the card says "صافي خسارة بعد الضريبة 24.9
        # مليون مقابل 28.6". The word may sit in the sentence, not inside the quoted span, so the
        # negative figure may quote its size only when the card's own sentence says it is a loss.
        i = norm(text).find(norm(raw))
        around = norm(text)[max(0, i - 70):i + len(raw)] if i >= 0 else ""
        if LOSS_WORDS.search(raw + " " + around):
            ok = any(abs(g - abs(v)) <= tol for g in got)
    if not ok:
        raise ValueError("%s: %s uses %s but quotes %r, which reads %s" % (code, where, value, raw, got))

def build_page(spec, root):
    code = spec["code"]
    pb = load(os.path.join(root, "studies_rest/studies_rest/pb/%s.json" % code))
    text = pb_text(pb)
    pairs = {p["key"]: p for p in spec.get("pairs", [])}
    for p in spec.get("pairs", []):
        check_src(text, p.get("src_now"), p.get("now"), code, "pair %s now" % p["key"])
        if p.get("prior") is not None:
            check_src(text, p.get("src_prior"), p.get("prior"), code, "pair %s prior" % p["key"])
    for f in spec.get("facts", []):
        for s in f.get("srcs", []):
            check_src(text, s.get("src"), s.get("value"), code, "fact %s" % f.get("label"))

    ft = dict(spec.get("financial_tab") or {})
    # a pair fills its own card row when the spec names one
    for p in spec.get("pairs", []):
        row = p.get("card")
        if not row:
            continue
        keys = p.get("card_keys") or []
        if len(keys) == 2 and p.get("now") is not None and p.get("prior") is not None:
            ft[row] = {keys[0]: p["now"], keys[1]: p["prior"]}
    ft.setdefault("unit_ar", spec.get("unit_ar", "مليون جنيه"))

    def bullets(items):
        out = []
        for it in items or []:
            if isinstance(it, str):
                out.append(it)
            elif it.get("pair"):
                out.append(pair_sentence(pairs[it["pair"]]))
            elif it.get("text"):
                out.append(it["text"])
            else:
                raise ValueError("%s: a decision bullet has neither pair nor text" % code)
        return out

    fin_items = []
    for f in spec.get("facts", []):
        v = f.get("value_ar")
        if f.get("pair"):
            v = pair_value(pairs[f["pair"]])
        fin_items.append({"label": f["label"], "value": v, "tone": f.get("tone", "mid"),
                          "mean": f["mean"], "effect": f["effect"]})

    summary = spec.get("fin_summary_ar")
    if not (isinstance(summary, str) and summary.strip()):
        summary = ""
        parts = [pair_sentence(pairs[k]) for k in spec.get("summary_pairs", [])]
        summary = "؛ ".join(parts) + ("." if parts else "")

    method = derive_valuation_method(pb.get("basis")) or spec.get("valuation_method")
    if not method:
        raise ValueError("%s: the card's basis names no known valuation method and the spec declares none" % code)
    body = {
        "code": code,
        "valuation_method": method,
        "name_ar": spec.get("name_ar") or pb.get("name_ar"),
        "tag_ar": spec.get("tag_ar", "مراجعة أولية"),
        "title_ar_short": spec["title_ar_short"],
        "statements_period_ar": spec["statements_period_ar"],
        "unavailable": spec.get("unavailable", []),
        "financial_tab": ft,
        "eps_table_ar": spec.get("eps_table_ar", []),
        "fin_summary_ar": summary,
        "dec_ar": {"up": bullets(spec.get("dec_up")), "down": bullets(spec.get("dec_down")),
                   "flip": spec.get("flip", "")},
        "fin_items_ar": fin_items,
        "liquidity_ar": spec.get("liquidity_ar", "لسه مش موجود: ما قريناش إفصاح هيكل المساهمين للسهم ده، فمش هنقول نسبة الأسهم حرة التداول."),
        "missing_ar": spec["missing_ar"],
        "external_coverage_line_ar": NO_COVERAGE,
        "statements_line_date_ar": spec["statements_line_date_ar"],
        "sources_ar": spec["sources_ar"],
        "data_basis_ar": spec["data_basis_ar"],
        "footer_ar": FOOTER,
        "footer_note_ar": FOOTER_NOTE,
    }
    # every number the app prints as a figure in المالي must be one the spec quoted from the card:
    # a number typed straight into financial_tab is a figure with no provenance, and it must not pass.
    quoted = set()
    for p in spec.get("pairs", []):
        for k in ("now", "prior"):
            if p.get(k) is not None:
                quoted.add(round(float(p[k]), 6))
    for f in spec.get("facts", []):
        for so in f.get("srcs", []):
            if so.get("value") is not None:
                quoted.add(round(float(so["value"]), 6))
    # a figure converted to the unit the card prints in millions: the conversion is declared in the spec,
    # so a hand conversion is visible in the spec instead of living only inside the page.
    for c in spec.get("unit_conversions", []):
        if round(float(c["from"]), 6) in quoted:
            quoted.add(round(float(c["to"]), 6))
    for k, v in ft.items():
        vals = []
        if isinstance(v, (int, float)):
            vals = [v]
        elif isinstance(v, dict):
            vals = [x for x in v.values() if isinstance(x, (int, float))]
        for x in vals:
            if round(float(x), 6) not in quoted and round(-float(x), 6) not in quoted:
                raise ValueError("%s: financial_tab.%s carries %s, which no pair or fact quoted from the card"
                                 % (code, k, x))
    if spec.get("fin_net_basis_note_ar"):
        body["fin_net_basis_note_ar"] = spec["fin_net_basis_note_ar"]
    if spec.get("top_warning_ar"):
        body["top_warning_ar"] = spec["top_warning_ar"]
    return {"version": 1, "footer_ar": FOOTER, "stocks": {code: body}, "footer_note_ar": FOOTER_NOTE}

BAD_MISS = re.compile(r"^لسه مش موجود\s*:")
def check_page(page, spec, root):
    """Shape and honesty checks that do not need the pb card again."""
    code = spec["code"]
    s = page["stocks"]
    if list(s) != [code]:
        return ["%s: stocks holds %s" % (code, list(s))]
    b = s[code]
    errs = []
    if b.get("code") != code:
        errs.append("%s: inner code %r" % (code, b.get("code")))
    if not (isinstance(b.get("name_ar"), str) and b["name_ar"].strip()):
        errs.append("%s: no name_ar" % code)
    if len(b) < 15:
        errs.append("%s: page body thin (%d keys)" % (code, len(b)))
    # every "missing" sentence carries a reason after the colon
    for t in re.split(r"(?<=[.؟])\s+", b.get("missing_ar", "")):
        t = t.strip()
        if t.startswith("لسه مش موجود") and not re.match(r"^لسه مش موجود\s*:", t):
            errs.append("%s: missing sentence has no reason: %r" % (code, t[:80]))
    for u in b.get("unavailable", []):
        if not (u.get("item_ar") and u.get("reason_ar")):
            errs.append("%s: unavailable entry without item and reason" % code)
    # the decision card has something in it
    d = b.get("dec_ar") or {}
    if not (d.get("up") or d.get("down")):
        errs.append("%s: decision card empty" % code)
    if not (d.get("flip") or "").strip():
        errs.append("%s: decision card has no flip line" % code)
    # financial tab: every row is a number pair, a number, or a reason-bearing string
    for k, v in (b.get("financial_tab") or {}).items():
        if k == "unit_ar":
            continue
        if isinstance(v, str):
            if not re.match(r"^لسه مش موجود\s*:", v):
                errs.append("%s: financial_tab.%s is a bare string without a reason: %r" % (code, k, v[:60]))
        elif isinstance(v, dict):
            if not v:
                errs.append("%s: financial_tab.%s is empty" % (code, k))
        elif not isinstance(v, (int, float)):
            errs.append("%s: financial_tab.%s is %s" % (code, k, type(v).__name__))
    for it in b.get("fin_items_ar", []):
        for f in ("label", "value", "mean", "effect"):
            if not str(it.get(f, "")).strip():
                errs.append("%s: fin_items entry %r lacks %s" % (code, it.get("label"), f))
        if it.get("tone") not in ("good", "ok", "mid", "no"):
            errs.append("%s: fin_items tone %r" % (code, it.get("tone")))
    for e in b.get("eps_table_ar", []):
        if not (e.get("label") and e.get("as_of")):
            errs.append("%s: eps row without label/as_of" % code)
        if not isinstance(e.get("value"), (int, float)):
            errs.append("%s: eps row value %r is not a number" % (code, e.get("value")))
    if not b.get("sources_ar"):
        errs.append("%s: no sources" % code)
    for so in b.get("sources_ar", []):
        if not (so.get("label") and so.get("date")):
            errs.append("%s: source without label and date: %r" % (code, so))
    if not b.get("statements_line_date_ar"):
        errs.append("%s: no statements_line_date_ar" % code)
    # the المالي tab leads with this sentence: an empty one is a blank line a reader scrolls past
    if not str(b.get("fin_summary_ar", "")).strip():
        errs.append("%s: fin_summary_ar is empty" % code)
    if not str(b.get("data_basis_ar", "")).strip():
        errs.append("%s: data_basis_ar is empty" % code)
    return errs

SELFTEST_TEXT = ("خسرت 10,008,844 جنيه في 9 شهور 2026. خسرت 11.31 مليون جنيه في 2025. "
                 "حقوق مساهمي الأم 47,821,269 دولار في 30 يونيو 2026. ربح 4,026,859 دولار.")

def selftest():
    """The checks are the product: a path nobody exercises is a path that can be broken and pass.

    Each case is (text, src, value, expect_pass). These are the two failures the second engineer hit:
    a loss written as خسرت, and a raw figure that has to be written in millions.
    """
    cases = [
        # a loss in the card's own words, quoted raw and declared in millions
        ("خسرت 10,008,844", {"src": "10,008,844", "scale": 1000000}, -10.01, True),
        # the same figure without the declared scale: 10.01 is not 10,008,844
        ("خسرت 10,008,844", "10,008,844", -10.01, False),
        # a loss already printed in millions
        ("خسرت 11.31 مليون", "11.31 مليون", -11.31, True),
        # a loss written with a word the old vocabulary did not carry
        ("الشركة خسرانة 5.4 مليون", "5.4 مليون", -5.4, True),
        # a positive figure with a declared scale
        ("47,821,269 دولار", {"src": "47,821,269", "scale": 1000000}, 47.82, True),
        # a scale is not a rubber stamp: 10 is not 10.008844
        ("10,008,844", {"src": "10,008,844", "scale": 1000000}, 10.0, False),
        # a figure the card does not carry
        ("4,026,859 دولار", "9,999,999", 9.999999, False),
        # exact figure, no scale
        ("4,026,859 دولار", "4,026,859", 4026859.0, True),
    ]
    bad = 0
    for text, src, value, want in cases:
        try:
            check_src(text, src, value, "TEST", "case")
            got = True
        except ValueError:
            got = False
        if got != want:
            bad += 1
            print("FAIL selftest: %r vs %r as %s -> %s, expected %s"
                  % (src, text[:30], value, got, want))
    if bad:
        print("FAIL selftest: %d of %d cases wrong" % (bad, len(cases)))
        return 1
    print("ok selftest: %d cases (loss vocabulary, declared scale, exact match, missing figure)" % len(cases))
    return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs")
    ap.add_argument("--root", default=".")
    ap.add_argument("--codes", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.specs:
        print("need --specs DIR"); return 1
    codes = a.codes or sorted(f[:-5] for f in os.listdir(a.specs) if f.endswith(".json"))
    errs = []
    for c in codes:
        spec = load(os.path.join(a.specs, c + ".json"))
        try:
            page = build_page(spec, a.root)
        except ValueError as e:
            errs.append(str(e)); continue
        errs += check_page(page, spec, a.root)
        if not errs and a.write and not a.check_only:
            out = os.path.join(a.root, "studies_rest/studies_rest/pages/%s.json" % c)
            with open(out, "w", encoding="utf-8") as f:
                json.dump(page, f, ensure_ascii=False, indent=1)
                f.write("\n")
            print("wrote %s (%d keys)" % (out, len(page["stocks"][c])))
        elif not a.write:
            print("%s: builds, %d keys, %d figures" % (c, len(page["stocks"][c]),
                  sum(len(p.get("pairs", [])) for p in [spec])))
    if errs:
        print("FAIL (%d):" % len(errs))
        for e in errs:
            print(" -", e)
        return 1
    print("ok: %d pages" % len(codes))
    return 0

if __name__ == "__main__":
    sys.exit(main())
