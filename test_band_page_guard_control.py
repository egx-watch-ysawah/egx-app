#!/usr/bin/env python3
"""test_band_page_guard_control.py: the negative controls for band_page_guard.py.

WHY THIS EXISTS (main, 29 December 2026). The guard's vocabulary was widened that day - a sentence saying
«النطاق اللي كان معروض» is telling the reader the band is history, so it should not be a hit. The risk in a
widened vocabulary is that it becomes a guard that has stopped knowing anything: every page that trips it teaches
it a new excuse. So the change lands with the pages the guard must STILL refuse, and this file is where they live.

Three cases, run against a temporary root built from the real tree:
  A. a withheld band's bounds, present tense, no state word           -> must be a HIT (before and after)
  B. the retrospective carrying the withheld band's own bounds        -> must be a HIT (the phrase is not a licence)
  C. the retrospective on a code with no band recorded anywhere       -> must NOT be a hit (nothing to leak)

A and B are the controls: if either stops being a hit, the widening did not fix a blind guard, it taught the guard
to accept what it exists to catch, and this suite fails. C is the case the four market-multiple sentences are in,
and it is what the widening is for.

Usage: python3 test_band_page_guard_control.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(ROOT, 'scripts', 'band_page_guard.py')
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def build_root():
    """A root the guard can run against: the real fairvalue/scripts/pb, and a copy of the pages with one synthetic
    page added. Nothing in the real tree is touched."""
    tmp = tempfile.mkdtemp(prefix='bandctl-')
    os.makedirs(os.path.join(tmp, 'studies_rest', 'studies_rest'))
    for d in ('fairvalue', 'scripts'):
        os.symlink(os.path.join(ROOT, d), os.path.join(tmp, d))
    os.symlink(os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pb'),
               os.path.join(tmp, 'studies_rest', 'studies_rest', 'pb'))
    shutil.copytree(os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pages'),
                    os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages'))
    return tmp


def band_of(code):
    rows = json.load(open(os.path.join(ROOT, 'fairvalue', 'ranges_slim.json'), encoding='utf8'))['rows']
    r = (rows.get(code) or {}).get('range') or {}
    return [v for v in (r.get('low'), r.get('base'), r.get('high')) if isinstance(v, (int, float))]


def fmt(v):
    return ('%g' % v)


def main():
    tmp = build_root()
    try:
        moin = band_of('MOIN')
        if len(moin) < 2:
            check('MOIN carries a band to build the control from', False, 'ranges_slim has no band for MOIN')
            return 1
        lo, hi = fmt(moin[0]), fmt(moin[-1])
        page = {
            "version": 1,
            "stocks": {
                "MOIN": {
                    "code": "MOIN",
                    # A. present tense, no state word: the band a reader must not see
                    "ctl_present_ar": "النطاق من %s لـ %s جنيه، والسعر فوقه دلوقتي." % (lo, hi),
                    # B. the retrospective in front of the band's own bounds: the phrase must not buy this
                    "ctl_retro_bounds_ar": "النطاق اللي كان معروض كان من %s لـ %s جنيه." % (lo, hi),
                    # D. a band mention carrying no number at all: a label, not an assertion
                    "ctl_label_ar": "حساسية النطاق",
                },
                "AIFI": {
                    "code": "AIFI",
                    # C. the retrospective on a code with no band at all: nothing to leak, so not a hit
                    "ctl_retro_noband_ar": "النطاق اللي كان معروض اتحسب على قوائم قديمة، والسعر بعيد عنه.",
                },
            },
        }
        json.dump(page, open(os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages', 'ZZBANDCTL.json'),
                             'w', encoding='utf8'), ensure_ascii=False, indent=2)
        out = subprocess.run([sys.executable, GUARD, tmp], capture_output=True, text=True)
        first = [ln for ln in (out.stdout or '').splitlines() if ln.startswith('{')]
        if not first:
            check('the guard ran', False, (out.stderr or out.stdout or '')[:200])
            return 1
        keys = json.loads(first[0])['keys']
        check('A. a present-tense band on a withholding card is still a hit',
              'MOIN|ZZBANDCTL.json|/ctl_present_ar' in keys)
        check('B. the retrospective carrying the band\'s own bounds is still a hit',
              'MOIN|ZZBANDCTL.json|/ctl_retro_bounds_ar' in keys)
        check('C. the retrospective with no band number is not a hit',
              'AIFI|ZZBANDCTL.json|/ctl_retro_noband_ar' not in keys)
        check('D. a band mention carrying no digit at all is not a hit',
              'MOIN|ZZBANDCTL.json|/ctl_label_ar' not in keys)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('')
    if FAILS:
        print('FAILED: %d control(s) did not hold: %s' % (len(FAILS), ', '.join(FAILS)))
        return 1
    print('band page guard controls: 4 held')
    return 0


if __name__ == '__main__':
    sys.exit(main())
