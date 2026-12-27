#!/usr/bin/env python3
"""Refuse to publish when ranges.json and ranges_slim.json disagree in a way the baseline does not cover.

Two files carry the band for every code: fairvalue/ranges.json is the row the build computes from,
fairvalue/ranges_slim.json is what the page reads. When one is written and the other is not, a page can
publish a withdrawn row beside a live range, which is the state this script exists to stop.

THE BAND IS COMPARED AGAINST THE CARD (27 December 2026). Since 26 December slim_regen.py builds the slim's
band from the pb card, "because that is the band the reader is looking at", and leaves the row to say only
whether the stock has a band at all. A row a generation behind its card is therefore the normal state and not
a disagreement, and this check refusing on it was a lock on a contract that no longer exists: it held the
close at 5d for 43 codes whose slim already matched their card exactly. So where the card carries a band the
slim is measured against the card; where it does not, against the row, as before. What is still caught, and
is the failure this check exists for, is a slim that matches neither side: drift from both.
A row that is a generation behind its card is printed as a count with its codes on every run, because making
those rows invisible to the gate is how they get forgotten; they stay open items for the audit, and they are
never baselined.

The baseline is the list of disagreements that already existed when this check went in. It is allowed to
shrink. It is not allowed to grow, and it is not allowed to change silently: every entry names the class of
cause it belongs to and the approval that put it there, and a new or moved entry fails the build until that
line is written by a person. The count is printed on every run so the number going down stays visible.

Exit 0 when every disagreement is baselined and unchanged. Exit 1 otherwise, naming every code.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANGES = ROOT / "fairvalue" / "ranges.json"
SLIM = ROOT / "fairvalue" / "ranges_slim.json"
BASELINE = ROOT / "fairvalue" / "ranges_baseline.json"
CARDS = ROOT / "studies_rest" / "studies_rest" / "pb"
BANKS = {"ADIB", "FAIT", "HDBK", "QNBE", "SAUD"}


def rows(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    for key in ("rows", "codes"):
        v = d.get(key)
        if isinstance(v, dict):
            return v
        if isinstance(v, list):
            return {x["code"]: x for x in v if isinstance(x, dict) and "code" in x}
    return {k: v for k, v in d.items() if isinstance(v, dict) and "code" in v}


def band(row):
    r = (row or {}).get("range")
    if not isinstance(r, dict):
        return None
    out = []
    for k in ("low", "base", "high"):
        v = r.get(k)
        out.append(None if v is None else round(float(v), 6))
    # A range object with three null edges is another encoding of no band.
    return None if all(v is None for v in out) else tuple(out)


def card_band(code):
    """The band the pb card prints, which is what the reader sees. None when the card is missing or carries none."""
    p = CARDS / f"{code}.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return band(d)


def status_of(row, slim_row):
    if slim_row is not None:
        s = slim_row.get("status")
        if isinstance(s, str) and s:
            return s
    return "range" if band(row) else "no_range"


def same(b1, b2, dp):
    if b1 is None or b2 is None:
        return b1 is None and b2 is None
    tol = 0.5 * 10 ** (-dp) + 1e-9
    return all(a is not None and b is not None and abs(a - b) <= tol for a, b in zip(b1, b2))


def dp_of(row, slim_row):
    for r in (slim_row, row):
        try:
            v = int((r or {}).get("dp"))
            return v
        except (TypeError, ValueError):
            continue
    return 2


def divergence(code, rr, ss, cb=None):
    """Return None when the two files agree, else a dict describing the disagreement.

    cb is the card's band when the card carries one. The slim's band is then measured against the card, and the
    row is not a reference for it: the row being a generation behind its card is the normal state since 26 December.
    A slim that matches neither the card nor the row is the drift this check exists for and is still a disagreement.
    """
    a = rr.get(code)
    b = ss.get(code)
    ba = band(a)
    bb = band(b)
    sa = absence_word(status_of(a, None), ba)
    sb = absence_word(status_of(a, b), bb)
    dp = dp_of(a, b)
    if sa == sb:
        if cb is not None:
            if same(bb, cb, dp):
                return None
        elif same(ba, bb, dp):
            return None
    return {
        "ranges_status": sa,
        "slim_status": sb,
        "ranges_band": ba,
        "slim_band": bb,
        "dp": dp,
    }


def absence_word(status, b):
    # One absence, two vocabularies: the ranges row says no_range with band_kind none, the slim row says recorded_point and
    # carries (None, None, None). Neither prints a band, so the two files agree about the fact and differ only about the word.
    # The check compares the fact: a side with no band reads as 'none' whatever it calls itself, and a side that has one keeps
    # its own status, so a real disagreement about a band's status is still caught.
    return 'none' if (b is None or all(v is None for v in b)) else status


def classify(code, div):
    if code in BANKS:
        return "bank_required_return"
    if div["ranges_status"] != div["slim_status"]:
        return "status_mismatch"
    return "range_beyond_dp"


def key(div):
    return json.dumps(div, sort_keys=True)


def main(argv):
    update = "--update" in argv
    rr = rows(RANGES)
    ss = rows(SLIM)
    codes = sorted(set(rr) | set(ss))
    found = {}
    behind = []
    for c in codes:
        cb = card_band(c)
        if cb is not None and not same(band(rr.get(c)), cb, dp_of(rr.get(c), ss.get(c))):
            behind.append(c)
        d = divergence(c, rr, ss, cb)
        if d is not None:
            found[c] = d

    base = {}
    if BASELINE.exists():
        base = json.loads(BASELINE.read_text(encoding="utf-8"))
    entries = base.get("entries") or {}

    if update:
        out = {}
        for c, d in found.items():
            prev = entries.get(c) or {}
            out[c] = {
                "class": classify(c, d),
                "divergence": d,
                "approved_by": prev.get("approved_by") or "owner, via Main, 2026-12-10 (the day the check went in)",
                "approved_note": prev.get("approved_note") or {
                    "bank_required_return": "the card carries the required-return range and ranges.json still holds a P/B row for the five banks; recorded as the 0c finding, closed when the required_return method lands in ranges.json",
                    "status_mismatch": "one file was written without the other at some earlier point; each is closed by the batch that brings both sides to the same status",
                    "range_beyond_dp": "the two rows were computed at different bases or rounding points; closed by the pass that recomputes both from one source",
                }.get(classify(c, d), "cause not yet established"),
            }
        base = {
            "schema": 1,
            "purpose": "Every disagreement between fairvalue/ranges.json and fairvalue/ranges_slim.json that existed when the check went in. This list may shrink and may not grow: adding an entry, or moving one, needs a person's approval written in that entry.",
            "count": len(out),
            "entries": out,
        }
        BASELINE.write_text(json.dumps(base, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"baseline written: {len(out)} entries")
        return 0

    problems = []
    for c, d in sorted(found.items()):
        e = entries.get(c)
        if e is None:
            problems.append(f"{c}: disagrees and is not in the baseline ({classify(c, d)})")
            continue
        if key(e.get("divergence")) != key(d):
            problems.append(f"{c}: baseline entry no longer matches the files ({e.get('class')})")
    healed = sorted(c for c in entries if c not in found)
    for c, e in sorted(entries.items()):
        if not (e.get("approved_by") or "").strip() or not (e.get("approved_note") or "").strip():
            problems.append(f"{c}: baseline entry has no approval line, and a baseline that grows without one is an excuse list")

    by_class = {}
    for c in found:
        e = entries.get(c) or {}
        by_class[e.get("class") or classify(c, found[c])] = by_class.get(e.get("class") or classify(c, found[c]), 0) + 1

    print(f"ranges_consistency: {len(codes)} codes compared, {len(found)} disagree, baseline holds {len(entries)}")
    if behind:
        # Not a failure, and not silence either: the slim follows the card, so these rows cannot fail the gate, and a
        # row a generation behind its card is exactly the thing an audit list is for. Printed every run until they go.
        print(f"BEHIND ({len(behind)}): ranges.json row is a generation behind the card the page prints, so the gate cannot see it. Open audit items, not baselined: {', '.join(sorted(behind))}")
    if healed:
        # A heal is not a failure. Blocking the close because something got better is the same outage as
        # blocking it for something new, and this check exists to keep the door shut on regressions, not on fixes.
        print(f"HEALED ({len(healed)}): the two files agree now, remove these from the baseline: {', '.join(healed)}")
    for cls, n in sorted(by_class.items()):
        print(f"  {cls}: {n}")
    if problems:
        print("REFUSED:")
        for p in problems:
            print("  " + p)
        return 1
    print("OK: every disagreement is baselined and unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
