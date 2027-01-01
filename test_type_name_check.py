#!/usr/bin/env python3
"""test_type_name_check.py: the type checker runs, and it fails on a free call to a name the file never defines.

The outage: ui2026/CapitalReturns.tsx called loadAll() after its definition was deleted, esbuild bundled it, and every
stock page rendered blank. tsconfig.check.json existed and was never run. These assertions are: the check passes on the
tree, and it FAILS when a free call is injected - proven by editing a copy, never the tree.

Run: python3 test_type_name_check.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(ROOT, 'scripts', 'type_name_check.py')
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


p = subprocess.run([sys.executable, CHECK], capture_output=True, text=True, timeout=900, cwd=ROOT)
report(p.returncode == 0, 'no new undefined names on the tree', (p.stdout or '')[-400:])
report('undefined-name error(s)' in p.stdout, 'the run says how many it found', p.stdout[:200])

tmp = tempfile.mkdtemp(prefix='typename-')
try:
    copy = os.path.join(tmp, 'tree')
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('dist', 'node_modules', '.git', 'store', 'studies_rest'))
    os.symlink(os.path.join(ROOT, 'node_modules'), os.path.join(copy, 'node_modules'))
    target = os.path.join(copy, 'ui2026', 'CapitalReturns.tsx')
    src = open(target, encoding='utf-8').read()
    mutated = src.replace('loadAll().then(', 'loadAllProbeMissing().then(', 1)
    open(target, 'w', encoding='utf-8').write(mutated)
    q = subprocess.run([sys.executable, os.path.join(copy, 'scripts', 'type_name_check.py')],
                       capture_output=True, text=True, timeout=900, cwd=copy)
    report(q.returncode == 1 and 'loadAllProbeMissing' in q.stdout,
           'a free call to a name the file never defines fails the check', (q.stdout or '')[-400:])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
