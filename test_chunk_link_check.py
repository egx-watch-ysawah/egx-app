#!/usr/bin/env python3
"""test_chunk_link_check.py: the chunk link check runs on the build and bites when a chunk imports a name nothing exports.

The outage this exists for: a deleted function left a caller behind, the build was green, and every stock page rendered
blank. The check covers the import link. These assertions are: it passes on the tree's own dist, and it FAILS when a chunk
imports a name its target does not export - the mutation is injected into a copy, never into dist.

Run: python3 test_chunk_link_check.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(ROOT, 'scripts', 'chunk_link_check.py')
DIST = os.path.join(ROOT, 'dist')
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


if not os.path.isdir(DIST):
    print('FAIL dist/ is missing: the check has nothing to link, and a skip is not a pass')
    sys.exit(1)

p = subprocess.run([sys.executable, CHECK, DIST], capture_output=True, text=True, timeout=300)
report(p.returncode == 0, 'every imported name resolves on the built bundle', (p.stdout or '')[-400:])
report('imported name(s) resolved' in p.stdout, 'the run says how many imports it resolved', p.stdout[:200])

tmp = tempfile.mkdtemp(prefix='chunklink-')
try:
    copy = os.path.join(tmp, 'dist')
    shutil.copytree(DIST, copy)
    chunk = None
    for name in sorted(os.listdir(os.path.join(copy, 'c'))):
        path = os.path.join(copy, 'c', name)
        src = open(path, encoding='utf-8').read()
        m = re.search(r'import\{([^}]*)\}from"(\./[^"]+)"', src)
        if m:
            first = m.group(1).split(',')[0].strip().split(' as ')[0]
            mutated = src.replace(m.group(0), 'import{%s,loadAll as q}from"%s"' % (first, m.group(2)), 1)
            open(path, 'w', encoding='utf-8').write(mutated)
            chunk = name
            break
    q = subprocess.run([sys.executable, CHECK, copy], capture_output=True, text=True, timeout=300)
    report(q.returncode == 1 and 'loadAll' in q.stdout,
           'a chunk importing a name its target does not export fails the check', (q.stdout or '')[-300:])
    report(chunk is not None, 'the mutation found a chunk to inject into', 'no chunk with an import statement')
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
