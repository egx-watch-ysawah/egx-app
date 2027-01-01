#!/usr/bin/env python3
"""test_statement_manifest.py: the coverage sums on this tree, and the four ways it must not.

The manifest's own --selftest covers the failure modes in a temp tree. This suite adds the two facts that only the real
repository can show: the four states sum to the page population here, and the file the workflow reads is the file this
check reads. A coverage check that only ever ran on fixtures would pass while the real manifest accounted for 220 of 226.

Run: python3 test_statement_manifest.py
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'statement_manifest.py')
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


def run(*args):
    p = subprocess.run([sys.executable, SCRIPT, '--root', ROOT] + list(args), capture_output=True, text=True,
                       timeout=180)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


rc, out = run('--selftest')
report(rc == 0 and '5 of 5' in out, 'the selftest runs its five cases and passes', out.strip()[-300:])

rc, out = run('--check', '--json', os.path.join('/tmp', 'statement_coverage.json'))
report(rc == 0, 'the real manifest accounts for every page', out.strip()[-400:])

cov = {}
try:
    with open(os.path.join('/tmp', 'statement_coverage.json'), encoding='utf-8') as fh:
        cov = json.load(fh)
except Exception as exc:
    report(False, 'the coverage was written as JSON', str(exc))

states = cov.get('states') or {}
report(bool(states) and sum(states.values()) == cov.get('pages'),
       'the four states sum to the page population, as numbers',
       'states=%r pages=%r' % (states, cov.get('pages')))

man = os.path.join(ROOT, 'fairvalue', 'statement_texts.json')
exists = os.path.isfile(man)
report(exists, 'the file the workflow reads exists', man)
if exists:
    with open(man, encoding='utf-8') as fh:
        doc = json.load(fh)
    report(isinstance(doc.get('codes'), dict) and len(doc['codes']) == cov.get('pages'),
           'the manifest names every page, not a subset',
           'codes=%d pages=%r' % (len(doc.get('codes') or {}), cov.get('pages')))

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
