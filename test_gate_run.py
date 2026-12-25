#!/usr/bin/env python3
"""Tests for scripts/gate_run.py and for the promise docs/GATE_SORT.md makes about it.

Two things are checked. The wrapper's own contract: three outcomes, three codes, and a crash is never read as a verdict
(20 December 2026: close_build_check.py crashed with KeyError 'after' and the build died with exit 1 and no list). And the
table: a gate the workflows run THROUGH the wrapper must have a row in GATE_SORT.md carrying the same class, and the row
must name the script that actually ran. A table that describes an enforcement nothing runs is the defect the wrapper was
written for; this file is what stops the description drifting from the wiring again.
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

def run(klass, name, cmd, ledger):
    env = dict(os.environ, GATE_LEDGER=ledger)
    p = subprocess.run([sys.executable, 'scripts/gate_run.py', '--class', klass, '--name', name, '--'] + cmd,
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr

d = tempfile.mkdtemp(); L = os.path.join(d, 'ledger.jsonl')
py = [sys.executable, '-c']

# 1. a gate that passes
rc, out = run('numbers', 'passing gate', py + ['print("all good")'], L)
t('G1 a passing gate returns 0', rc == 0 and 'GATE passing gate: pass' in out, (rc, out[-200:]))

# 2. a numbers gate that proves a figure wrong: 2, not 1, and it says verdict
rc, out = run('numbers', 'numbers gate', py + ['import sys; print("the store ends at 2026-12-23"); sys.exit(1)'], L)
t('G2 a numbers gate that fails returns 2 and is called a verdict', rc == 2 and 'verdict' in out and '::error' in out, (rc, out[-200:]))

# 3. a reports gate that fails: 3, a warning, the data may publish
rc, out = run('reports', 'reports gate', py + ['import sys; print("a page lost a section"); sys.exit(1)'], L)
t('G3 a reports gate that fails returns 3 and is a warning, not a verdict', rc == 3 and '::warning' in out and 'report' in out, (rc, out[-200:]))

# 4. a crash belongs to neither class: 3, named, and the child's exit code is not read as a verdict
rc, out = run('numbers', 'crashing gate', py + ['raise SystemExit(9)'], L)
t('G4 a crash returns 3 whatever its class, so a crash cannot stop a publish as if it had proved a number', rc == 3 and 'crash' in out, (rc, out[-200:]))
rc2, out2 = run('numbers', 'tracing gate', py + ['import sys; print("Traceback (most recent call last):"); sys.exit(1)'], L)
t('G5 a Python traceback on the output is a crash even when the exit code is 1', rc2 == 3 and 'crash' in out2, (rc2, out2[-200:]))

# 5. the ledger is the record the verdict steps read, with the gate's own name, class and last line
recs = [json.loads(l) for l in open(L, encoding='utf8') if l.strip()]
t('G6 every run appends one ledger line with gate, class, exit and verdict',
  len(recs) == 5 and recs[0]['gate'] == 'passing gate' and recs[0]['class'] == 'numbers' and recs[0]['verdict'] == 'pass'
  and recs[1]['verdict'] == 'verdict' and recs[2]['verdict'] == 'report' and recs[3]['verdict'] == 'crash' and recs[4]['verdict'] == 'crash', recs)

# 6. the verdict steps
rc, out = run('numbers', 'x', py + ['pass'], L)
def verdict(kind, ledger):
    env = dict(os.environ, GATE_LEDGER=ledger)
    p = subprocess.run([sys.executable, 'scripts/gate_run.py', '--verdict', kind], capture_output=True, text=True, env=env)
    return p.returncode, p.stdout
v1, o1 = verdict('numbers', L); v2, o2 = verdict('any', L)
t('G7 --verdict numbers fails on a numbers verdict and names the gate', v1 == 1 and 'numbers gate' in o1, (v1, o1))
t('G8 --verdict any fails on anything that did not pass, and counts what ran', v2 == 1 and ('%d gate(s) ran' % (len(recs) + 1)) in o2, (v2, o2))
L2 = os.path.join(d, 'clean.jsonl'); run('numbers', 'only pass', py + ['pass'], L2)
t('G9 a ledger of passes returns 0 from both verdicts', verdict('numbers', L2)[0] == 0 and verdict('any', L2)[0] == 0)
t('G10 no ledger at all is not a failure: it says no gates ran and returns 0',
  verdict('any', os.path.join(d, 'absent.jsonl'))[0] == 0 and 'no gates ran' in verdict('any', os.path.join(d, 'absent.jsonl'))[1])

# 7. THE TABLE. Every gate a workflow runs through the wrapper must be a row in GATE_SORT.md with the same class, and the
#    row must name the script that ran. The count of rows not yet wired is printed, not failed: wiring is a migration.
rows = []
for line in open('docs/GATE_SORT.md', encoding='utf8'):
    m = re.match(r'^\| `(\.github/workflows/[a-z-]+\.yml)` \| (\d+) \| (.+?) \| (numbers|reports|precondition) \| ', line)
    if m: rows.append({'file': m.group(1), 'line': int(m.group(2)), 'gate': m.group(3), 'class': m.group(4)})
t('G11 the table parses and holds the gates it claims', len(rows) >= 20, len(rows))
wired = []
for f in ('.github/workflows/daily.yml', '.github/workflows/close-build.yml'):
    for i, line in enumerate(open(f, encoding='utf8'), 1):
        m = re.search(r'gate_run\.py --class (numbers|reports) --name "([^"]+)" -- (python3 \S+\.py)', line)
        if m: wired.append({'file': f, 'line': i, 'class': m.group(1), 'name': m.group(2), 'script': m.group(3).split()[-1]})
t('G12 at least one gate runs through the wrapper (otherwise this file is testing nothing)', len(wired) >= 1, wired)
mismatch = []
for w in wired:
    hit = [r for r in rows if r['file'] == w['file'] and (os.path.basename(w['script']) in r['gate'] or w['name'].lower() in r['gate'].lower())]
    if not hit: mismatch.append((w['name'], 'no table row names ' + os.path.basename(w['script'])))
    elif hit[0]['class'] != w['class']: mismatch.append((w['name'], 'table says ' + hit[0]['class'] + ', wrapper runs ' + w['class']))
t('G13 every wired gate has a table row with the same class and the script it ran', not mismatch, mismatch)
# A ROW THAT GROWS WITHOUT A STEP IS A MISMATCH, NOT A BIGGER DENOMINATOR (main, 25 December 2026). The count used to be
# taken over every row in the table, so a row naming a gate no workflow runs would have made the unwired fraction look
# better rather than worse. Each row is now resolved to a line in its own workflow through the same locator that writes
# the line column, a row that does not resolve fails, and the count is taken over the rows that do.
import importlib.util
_spec = importlib.util.spec_from_file_location('gate_sort_gen', os.path.join(HERE, 'scripts', 'gate_sort_gen.py'))
GS = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(GS)
_cache = {}
_unresolved = []
for r in rows:
    if r['file'] not in _cache: _cache[r['file']] = GS.workflow_lines(r['file'])
    if GS.locate(r['gate'], _cache[r['file']]) is None: _unresolved.append((r['file'], r['gate']))
t('G14 every table row resolves to a step in its workflow', not _unresolved, _unresolved)
live = [r for r in rows if r['class'] in ('numbers', 'reports') and GS.locate(r['gate'], _cache[r['file']]) is not None]
unwired = [r for r in live if not any(w['file'] == r['file'] and (os.path.basename(w['script']) in r['gate'] or w['name'].lower() in r['gate'].lower()) for w in wired)]
print('unwired: %d of %d numbers/reports rows do not run through the wrapper yet' % (len(unwired), len(live)))

print('%d PASS / %d FAIL' % (13 - bad, bad) if False else ('ALL PASS' if bad == 0 else 'FAILED %d' % bad))
sys.exit(1 if bad else 0)
