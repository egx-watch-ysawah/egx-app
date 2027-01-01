#!/usr/bin/env python3
"""test_body_line_arithmetic.py: the frozen-line checker runs, compares something, and fails when a line stops reconciling.

A checker wired nowhere passes while doing nothing, and a checker that matches no line prints the same "0 findings" a clean
tree does. So this asserts three things: the check passes on the tree, it compared a real number of lines, and it goes RED
when handed a line that prints a multiple computed at a different price - the defect it exists for, reproduced on purpose.

Run: python3 test_body_line_arithmetic.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'body_line_arithmetic.py')
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


p = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, timeout=300, cwd=ROOT)
report(p.returncode == 0, 'the frozen lines reconcile on this tree', p.stdout[-400:])
report('frozen body line(s)' in p.stdout, 'the run says how many lines it walked', p.stdout[:200])
report('no base found' in p.stdout, 'the run states how many multiples it could not compare', p.stdout[:300])

# the mutation: a card whose line prints a multiple computed at another price must go red
tmp = tempfile.mkdtemp(prefix='bodyline-')
try:
    shutil.copytree(os.path.join(ROOT, 'studies_rest'), os.path.join(tmp, 'studies_rest'))
    shutil.copytree(os.path.join(ROOT, 'scripts'), os.path.join(tmp, 'scripts'))
    card = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pb', 'BIGP.json')
    doc = json.load(open(card, encoding='utf-8'))
    good = doc['lines_ar'][0]
    doc['lines_ar'][0] = good.replace('حوالي 2.54 مرة', 'حوالي 2.61 مرة')
    json.dump(doc, open(card, 'w', encoding='utf-8'), ensure_ascii=False)
    q = subprocess.run([sys.executable, os.path.join(tmp, 'scripts', 'body_line_arithmetic.py')],
                       capture_output=True, text=True, timeout=300, cwd=tmp)
    report(q.returncode == 1 and 'BIGP' in q.stdout,
           'a multiple computed at a previous close turns the check red', (q.stdout or '')[-300:])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
