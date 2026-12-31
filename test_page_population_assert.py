#!/usr/bin/env python3
"""test_page_population_assert.py: a check of a population must fail when the population is absent.

THE FAULT THIS EXISTS FOR (31 December 2026). With the whole pages directory deleted, scripts/pages_price_check.py
printed a clean pass - it graded whatever it found and nothing told it what it should have found - and
scripts/page_ratio_rule.py printed pages_changed 0 over nothing. Both now take their denominator from
pages/index.json's ready list, which is the app's own statement of which pages exist, and both name what is missing.

Also pinned: index.json is the ready list and not a page, so it no longer sits in the graded population or in the
"no price sentence" bucket.

Usage: python3 test_page_population_assert.py [--repo .]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def build(tmp, with_page=True):
    pages = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages')
    pb = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pb')
    os.makedirs(pages)
    os.makedirs(pb)
    json.dump({'session': 'test', 'ready': ['AAA']}, open(os.path.join(pages, 'index.json'), 'w'))
    if with_page:
        json.dump({'stocks': {'AAA': {'code': 'AAA', 'price_to_book_ar': 'السعر حوالي 2.0 مرة القيمة الدفترية 5.0.'}}},
                  open(os.path.join(pages, 'AAA.json'), 'w'), ensure_ascii=False)
    json.dump({'code': 'AAA', 'price': 10.0}, open(os.path.join(pb, 'AAA.json'), 'w'))
    return pages


def run(repo, script, tmp):
    r = subprocess.run([sys.executable, os.path.join(repo, script), tmp] + (['--check'] if script.endswith('page_ratio_rule.py') else []),
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default=os.path.dirname(os.path.abspath(__file__)))
    a = ap.parse_args()
    for script in ('scripts/pages_price_check.py', 'scripts/page_ratio_rule.py'):
        tmp = tempfile.mkdtemp()
        try:
            build(tmp, with_page=True)
            rc, out = run(a.repo, script, tmp)
            check('%s passes on a complete population' % script, rc == 0, 'exit %d' % rc)
            os.remove(os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages', 'AAA.json'))
            rc, out = run(a.repo, script, tmp)
            check('%s fails when one page is deleted' % script, rc != 0, 'exit %d' % rc)
            shutil.rmtree(os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages'))
            rc, out = run(a.repo, script, tmp)
            check('%s fails when the whole pages directory is gone' % script, rc != 0, 'exit %d' % rc)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
