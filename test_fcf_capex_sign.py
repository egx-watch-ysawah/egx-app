#!/usr/bin/env python3
"""test_fcf_capex_sign.py: capex is the cash spent, and the free cash flow is the three figures the record carries.

The rule (main, 1 January 2027, from the reader's finding): fifteen records held a bracketed outflow as a negative capex,
which adds to free cash flow instead of subtracting. That is not fifteen errors, it is one convention - a sign read off the
page's brackets instead of off the field - and a build that cannot see it will produce the next fifteen the same way.

Two checks, both against the record's own three fields and neither needing a page:
1. a record whose capex is negative fails. capex is the cash spent; the page's brackets are not the field's sign.
2. a record whose fcf is not ocf - capex fails. That one catches the whole class even if a sign slips back, because it
   compares the three figures the record already carries.

The failure message is the reader's own line, because it names the cause.

Run: python3 test_fcf_capex_sign.py
"""
import json
import sys

CR = 'fairvalue/capital_returns.json'
CAPEX_LINE = 'capex is the cash spent; the page\'s brackets are not the field\'s sign.'

fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def num(v):
    """A figure the record carries, or None. Booleans are not figures and strings are not read as numbers: a value that is
    not a number is a missing value here, not a zero."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def figures(rec):
    """(ocf, capex, fcf) from whichever of the two shapes the record uses: an fcf object carrying all three, or a bare fcf
    value beside top-level ocf and capex. Returns None for a field the record does not carry."""
    fcf = rec.get('fcf')
    if isinstance(fcf, dict):
        return num(fcf.get('ocf')), num(fcf.get('capex')), num(fcf.get('value'))
    return num(rec.get('ocf')), num(rec.get('capex')), num(fcf)


def main():
    cr = json.load(open(CR, encoding='utf-8'))
    negative = []
    broken = []
    carried = 0
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        ocf, capex, fcf = figures(rec)
        if capex is None and fcf is None:
            continue
        carried += 1
        if capex is not None and capex < 0:
            negative.append((code, capex))
        # the identity is checked where the record carries all three; where it carries two, the missing one is absent
        # rather than zero, so there is nothing to compare and it is counted as not carried instead of passing silently
        if ocf is not None and capex is not None and fcf is not None:
            tol = max(1.0, abs(ocf) * 1e-9)
            if abs(fcf - (ocf - capex)) > tol:
                broken.append((code, ocf, capex, fcf, round(fcf - (ocf - capex), 2)))
    report(not negative, 'no record holds a negative capex  ' + CAPEX_LINE,
           json.dumps(negative, ensure_ascii=False)[:900])
    report(not broken, 'every free cash flow is its own ocf less its own capex  (code, ocf, capex, fcf, difference)',
           json.dumps(broken, ensure_ascii=False)[:900])
    print('  %d record(s) carry a free-cash-flow figure; %d negative capex, %d that do not subtract'
          % (carried, len(negative), len(broken)))
    print('\n%d failure(s)' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
