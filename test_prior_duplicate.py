#!/usr/bin/env python3
"""test_prior_duplicate.py: one number cannot be both a percentage and an amount in pounds.

THE FAULT (main, 2 January 2027, from QA): five records carried the same number as roce.prior and fcf.prior - MBSC 38.2,
CIRA 26.76, KABO -0.59, MILS 3.78, OFH -0.8. Commit 7e39fe7 entered CIRA with both fields set to 26.76 in the same hunk:
one number copied into a percentage field and an amount-in-pounds field. CIRA's free cash flow is 1,220,145,474 pounds, so
26.76 cannot be both, and on the free cash flow face the chip would read «قبل 26.76 جنيه».

A prior is a figure somebody read from a prior period's statement. Where nobody read one, the field stays empty and the
card says no prior is recorded, which is true. This check does not care which of the two is wrong, or what the number is:
one number in both fields is never right, whatever the number is.

Run: python3 test_prior_duplicate.py
"""
import json
import os
import sys

CR = os.environ.get('CR_PATH') or 'fairvalue/capital_returns.json'
fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def main():
    if not os.path.exists(CR):
        print('FAIL no %s in this tree' % CR)
        return 1
    cr = json.load(open(CR, encoding='utf-8'))
    same, checked = [], 0
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        ro = rec.get('roce') if isinstance(rec.get('roce'), dict) else {}
        fc = rec.get('fcf') if isinstance(rec.get('fcf'), dict) else {}
        a, b = ro.get('prior'), fc.get('prior')
        if a is None or b is None:
            continue
        checked += 1
        try:
            if abs(float(a) - float(b)) < 1e-9:
                same.append((code, a, b))
        except (TypeError, ValueError):
            same.append((code, a, b))
    report(not same, 'no record carries one number as both its ROCE prior and its free-cash-flow prior',
           json.dumps(same, ensure_ascii=False)[:400])
    print('  PRIORS: %d record(s) carry both a ROCE prior and a free-cash-flow prior, %d carry the same number in both'
          % (checked, len(same)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
