#!/usr/bin/env python3
"""test_period_filing_check.py: the period check reads a period sentence the way the sentence is written.

Three cases, each one a mistake this check made or nearly made on the day it was written:
  ADCI's "3M to 30 Sep 2026 (FY ends 30 June)" names three months and a fiscal year end; reading the FY marker first
  made it say twelve and accused a correct record.
  AMII's "six months to 30 Jun 2026" against period_months 9 is a real finding and must still be one.
  An empty half-B population must be a finding, not a pass.

Run: python3 test_period_filing_check.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from period_filing_check import months_in, end_date  # noqa: E402

fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


report(months_in('3M to 30 Sep 2026 (FY ends 30 June)') == 3, 'a parenthetical year end does not change the span')
report(months_in('six months to 30 Jun 2026') == 6, 'six months is six')
report(months_in('nine months ended 30 September 2026') == 9, 'nine months is nine')
report(months_in('FY to 31 Aug 2026 (FY ends 31 August)') == 12, 'a bare FY is twelve')
report(months_in('9M to 30 Sep 2026') == 9, '9M is nine')
report(end_date('nine months ended 30 September 2026') == (2026, 9), 'the end date is read')
report(end_date('3M to 30 Sep 2026 (FY ends 30 June)') == (2026, 9), 'the end date is the period end, not the year end')

p = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'period_filing_check.py'), '--quiet'],
                   capture_output=True, text=True, timeout=120)
report(p.returncode == 1, 'the check exits 1 while a finding stands', p.stdout[:200])
report('population' in p.stdout, 'an empty half-B population is reported as a finding, not as a pass', p.stdout[:300])

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
