#!/usr/bin/env python3
"""period_filing_check.py: a period string is checked against two things - its own record, and the latest filing.

WHY THIS EXISTS (main, 1 January 2027). period_fix corrected three records' period_months by hand on one night and left
AMII's string disagreeing with its own months, and it could never have seen SDTI, whose card said six months to 30 June
2026 while the latest filing was nine months to 30 September 2026. A patch that ran once and a check that runs every
time are different objects, and the difference is a code nobody remembered. So this runs every time.

HALF A: does each record's period string agree with its own period_months? Cheap, needs no document, and it is the half
that catches AMII today.

HALF B: does that span match the latest filing recorded in fairvalue/statement_addresses.json? This is the half that
makes the sweep a population check: the address file says, per code and read from the document, how many months the
latest filing covers and which date it ends. A record that disagrees with it is either a stale string or a wrong month
count, and which one it is, is the document's answer, not this script's.

WHAT IT DOES NOT DO: it never decides which field is wrong. It reports both sides and stops. A script that picked would
be writing a period from a comparison instead of from a document.

Run: python3 scripts/period_filing_check.py            report, exit 1 when there are findings
     python3 scripts/period_filing_check.py --quiet     one line per finding, no headings
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = os.path.join(ROOT, 'fairvalue', 'capital_returns.json')
ADDRESSES = os.path.join(ROOT, 'fairvalue', 'statement_addresses.json')

WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
         'ten': 10, 'eleven': 11, 'twelve': 12}
MONTHS = {m: i for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'], 1)}


def months_in(text):
    """How many months the period sentence says, or None when it does not say."""
    t = (text or '').strip().lower()
    if not t:
        return None
    # THE EXPLICIT COUNT COMES FIRST. "3M to 30 Sep 2026 (FY ends 30 June)" names three months and also names a fiscal
    # year end; reading the FY marker first made the sentence say twelve and accused a correct record. The parenthetical
    # describes the year end, not the span.
    m = re.search(r'\b(\d{1,2})\s*-?\s*(?:m\b|months?\b|شهر|شهور)', t)
    if m:
        return int(m.group(1))
    for w, n in WORDS.items():
        if re.search(r'\b' + w + r'\s+months?\b', t):
            return n
    if re.search(r'\bfy\b|\byear\b|\bannual\b|١٢ شهر|سنة مالية', t):
        return 12
    return None


def end_date(text):
    """(year, month) the period ends, or None."""
    t = (text or '')
    m = re.search(r'(\d{1,2})\s+([A-Za-z]{3,9})\.?\s+(\d{4})', t)
    if m:
        mon = MONTHS.get(m.group(2)[:3].lower())
        if mon:
            return (int(m.group(3)), mon)
    m = re.search(r'([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})', t)
    if m:
        mon = MONTHS.get(m.group(1)[:3].lower())
        if mon:
            return (int(m.group(3)), mon)
    return None


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def main():
    quiet = '--quiet' in sys.argv
    records = {k: v for k, v in load(RECORDS).items() if isinstance(v, dict) and k != '_source_rule'}
    addr = load(ADDRESSES).get('codes', {})
    findings = []
    checked_a = 0
    unreadable_a = []

    for code, rec in sorted(records.items()):
        pstr = rec.get('period')
        pmonths = rec.get('period_months')
        if not pstr or not isinstance(pmonths, int):
            continue
        got = months_in(pstr)
        if got is None:
            unreadable_a.append((code, pstr))
            continue
        checked_a += 1
        if got != pmonths:
            findings.append(('A', code, 'period string says %d months, period_months is %d | %r' % (got, pmonths, pstr)))

    checked_b = 0
    for code, row in sorted(addr.items()):
        if row.get('period_status') != 'verified':
            continue
        filing_months = months_in(row.get('period'))
        filing_end = end_date(row.get('period'))
        rec = records.get(code)
        if rec is None:
            continue
        checked_b += 1
        rec_months = rec.get('period_months')
        rec_end = end_date(rec.get('period'))
        if filing_months is not None and isinstance(rec_months, int) and filing_months != rec_months:
            findings.append(('B', code, 'latest filing is %d months (%r), record says %d months (%r)'
                             % (filing_months, row.get('period'), rec_months, rec.get('period'))))
        elif filing_end and rec_end and filing_end != rec_end:
            findings.append(('B', code, 'latest filing ends %04d-%02d, record ends %04d-%02d'
                             % (filing_end[0], filing_end[1], rec_end[0], rec_end[1])))

    no_record = sorted(c for c, r in addr.items()
                       if r.get('period_status') == 'verified' and c not in records)

    # A CHECK WHOSE POPULATION IS EMPTY HAS NOT PASSED (main, 1 January 2027). Half B compares records against filings,
    # and on the day it was written the two sets were disjoint: the address file covers the codes that had no address,
    # and none of those is one of the 89 records. "0 disagree" over 0 comparisons is the same sentence a working check
    # prints, which is the fault this file exists to catch, so the empty population is a finding in its own right.
    empty_b = checked_b == 0
    if empty_b:
        findings.append(('B', 'population',
                         'no code has both a capital-returns record and a verified filing in the address file, so half B '
                         'compared nothing: the two sets do not overlap (%d record(s), %d verified filing(s))'
                         % (len(records), sum(1 for r in addr.values() if r.get('period_status') == 'verified'))))
    if not quiet:
        print('HALF A - a record against itself: %d record(s) carry a period string and a month count, %d disagree'
              % (checked_a, sum(1 for f in findings if f[0] == 'A')))
        if unreadable_a:
            print('  %d record(s) whose period string names no month count (not checked): %s'
                  % (len(unreadable_a), ' '.join(c for c, _ in unreadable_a[:12])))
        print('HALF B - a record against its latest filing: %d code(s) have both a verified filing and a record, %d disagree%s'
              % (checked_b, sum(1 for f in findings if f[0] == 'B' and f[1] != 'population'),
                 ' (POPULATION EMPTY: this half has not run)' if empty_b else ''))
        if no_record:
            print('  %d code(s) with a verified filing and no capital-returns record (nothing to compare): %s'
                  % (len(no_record), ' '.join(no_record)))
        print()
    for kind, code, why in findings:
        print('%s %s: %s' % (kind, code, why))
    if not quiet:
        print('\n%d finding(s). This script does not decide which field is wrong: the document does.' % len(findings))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main())
