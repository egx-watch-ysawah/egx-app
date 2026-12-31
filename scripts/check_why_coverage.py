#!/usr/bin/env python3
"""check_why_coverage.py - a page does not publish unless every number it prints carries its three answers.

Youssef asked for a small arrow beside every number that opens three one-line answers. The arrow renders nothing when
the record has no entry, which is silent, and silence is the fault this site keeps producing. So the coverage is
checked here, at publish time, instead of being left to the renderer to hide.

TWO COUNTS, NEVER MERGED (main, 28 December 2026):
  NOT_OPTED  the record carries no `why` object at all. The page has not started. Expected while the pages the
             ready list carries are swept.
  MISSING    the record carries `why` and a printed number has no entry, or an entry that is not three short lines
             plus three full ones. This one means something broke, because the page opted in and still lost a number.
A page with no `why` object does not publish, but it is counted apart so that a page slipping through cannot hide
inside a page that never started.

Usage: python3 scripts/check_why_coverage.py ADCI BONY ...
       --allow-unopted   count NOT_OPTED without failing the run (for a sweep that is in progress)
Exit 1 when MISSING is non-zero, or when NOT_OPTED is non-zero without --allow-unopted.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(ROOT, 'fairvalue/capital_returns.json')

# The numbers a card mounts the arrow for, in one list that the page-side half (check_why_page.mjs) reads too. When a
# new mount is added in ui2026, it is added to scripts/why_mounts.json in the same commit: a gate whose list lags the
# component reports a page complete while the page prints an unexplained number.
BUDGET = 42  # characters a face line may hold at 360px; the component clamps here and ui2026/Why.tsx says why
MOUNTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'why_mounts.json'), encoding='utf-8'))['mounts']


def ar(s):
    return isinstance(s, str) and any('\u0600' <= ch <= '\u06ff' for ch in s)


def lines_ok(v):
    return isinstance(v, list) and len(v) == 3 and all(ar(x) for x in v)


def full_ok(v):
    # THE FACE IS THREE LINES; THE DRAWER UNDER IT MAY CARRY MORE (main, 28 December 2026). التفصيل is where the
    # history of a correction belongs, and a correction history is a fourth line, not a fourth question.
    return isinstance(v, list) and len(v) >= 3 and all(ar(x) for x in v)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    allow_unopted = '--allow-unopted' in sys.argv
    if not args:
        print('usage: check_why_coverage.py CODE [CODE ...] [--allow-unopted]')
        return 2
    recs = json.load(open(REC, encoding='utf-8'))
    ok = not_opted = missing = 0
    for code in args:
        r = recs.get(code)
        # A TOP-LEVEL KEY THAT IS NOT A RECORD IS NOT A CODE (30 December 2026). capital_returns.json carries the rule for
        # its statement_source field in a header key, _source_rule, whose value is a sentence; this loop assumed every
        # top-level value was a record and died with AttributeError on it. Skipped by name and NOT counted: counting it
        # would print 90 codes where the file has 89, and a wrong count is worse than the crash it replaces.
        if code in recs and not isinstance(r, dict):
            print('  SKIP %s the top-level value is a note, not a record' % code)
            continue
        if not r:
            print('  NOCARD %s no record' % code)
            not_opted += 1
            continue
        why = r.get('why')
        if not isinstance(why, dict) or not why:
            print('  NOT_OPTED %s carries no why object' % code)
            not_opted += 1
            continue
        bad = []
        for limb in MOUNTS:
            e = why.get(limb)
            if not isinstance(e, dict):
                bad.append(limb + ' (no entry)')
                continue
            if not lines_ok(e.get('short')):
                bad.append(limb + ' (short is not three lines)')
            if not full_ok(e.get('full')):
                bad.append(limb + ' (full is not at least three lines)')
        for limb in why:
            if limb not in MOUNTS:
                e = why.get(limb)
                if not isinstance(e, dict) or not lines_ok(e.get('short')):
                    bad.append(limb + ' (unmounted entry is not three lines)')
        # THE FACE IS ONE LINE PER ROW (main, 28 December 2026): a line past the budget is cut on a phone, so it is
        # refused here rather than truncated on the card. التفصيل is not measured.
        for limb in MOUNTS:
            e = why.get(limb) or {}
            for line in (e.get('short') or []):
                body = line.strip()
                for w in ('معناها', 'بتأثر', 'مقارنة'):
                    if body.startswith(w):
                        body = body[len(w):].lstrip(); break
                for pre in ('بـ', 'ب', 'على', 'عن'):
                    if body.startswith(pre): body = body[len(pre):].lstrip(); break
                if body.startswith('('):
                    body = body.split(')', 1)[-1].lstrip(' :：')
                if len(body) > BUDGET:
                    bad.append('%s face line %d chars > %d: %s' % (limb, len(body), BUDGET, body[:40]))
        if bad:
            missing += 1
            print('  MISSING %s %s' % (code, '; '.join(bad)))
        else:
            ok += 1
            print('  OK %s %d number(s) covered' % (code, len(MOUNTS)))
    total = ok + not_opted + missing
    print('SUMMARY codes=%d OK=%d NOT_OPTED=%d MISSING=%d' % (total, ok, not_opted, missing))
    print('SCOPE reads fairvalue/capital_returns.json and checks the numbers this component mounts (%s). '
          'It does not read the rendered page.' % ', '.join(MOUNTS))
    if missing or (not_opted and not allow_unopted):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
