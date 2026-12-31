#!/usr/bin/env python3
"""test_release_gate_scope.py: the gate's verdict travels with the scope that produced it.

THE FAULT THIS EXISTS FOR (31 December 2026). Step 4z3b writes fairvalue/release_gate.json carrying the session it
judged, how many codes entered and the verdict tally. That file is in no git add list in this repository, so it has
never been committed on any night, and 4z3c copied only the held map into fairvalue/card_status.json. The committed
key therefore said who was held and nothing about what was examined: an empty `release_gate: {}` was two different
facts at once - a gate that examined nothing, and a gate that examined 57 codes and held none - and the record of the
four green crons of 30 December could not tell them apart.

WHAT IS TESTED, by RUNNING the step rather than reading it. The python heredoc inside 4z3c is extracted from the
workflow, dedented and executed in a temporary tree with a synthetic release_gate.json and card_status.json, so the
test measures what the step does rather than what its comment says:
  1. a full gate file -> the held code leaves release, enters withhold, carries its verdict, and release_gate_scope
     carries session, entered and counts;
  2. a gate file with no session -> the step fails and writes nothing (the negative control: a scope that is missing
     is a fault, not an old file, because 4z3b always writes it);
  3. a gate file holding nobody -> the scope is still written, so an empty hold list is distinguishable from a gate
     that never ran.

Usage: python3 test_release_gate_scope.py [--workflow PATH]
       --workflow runs the same three cases against another copy of the workflow, which is how the control is taken:
       pointed at the tree before this change, case 1 fails because the scope is not written.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WF = os.path.join(HERE, '.github', 'workflows', 'close-build.yml')
STEP = '4z3c.'
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def step_body(lines):
    i = 0
    while i < len(lines):
        m = re.match(r'^      - name:\s*(.*)$', lines[i])
        if m and STEP in m.group(1):
            j = i + 1
            body = []
            while j < len(lines) and not re.match(r'^      - name:', lines[j]):
                body.append(lines[j])
                j += 1
            return '\n'.join(body)
        i += 1
    return None


def heredoc_python(body):
    m = re.search(r"python3 - <<'PYEOF'\n(.*?)\n\s*PYEOF", body, re.S)
    if not m:
        return None
    block = m.group(1)
    # The YAML block scalar has already removed the run: | indent; what is left is a uniform indent on every line.
    indents = [len(l) - len(l.lstrip()) for l in block.splitlines() if l.strip()]
    cut = min(indents) if indents else 0
    return '\n'.join(l[cut:] if l.strip() else '' for l in block.splitlines())


def run_case(script, gate, status):
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'fairvalue'))
        with open(os.path.join(d, 'fairvalue', 'release_gate.json'), 'w', encoding='utf-8') as f:
            json.dump(gate, f)
        with open(os.path.join(d, 'fairvalue', 'card_status.json'), 'w', encoding='utf-8') as f:
            json.dump(status, f)
        p = subprocess.run([sys.executable, '-c', script], cwd=d, capture_output=True, text=True)
        out = {}
        path = os.path.join(d, 'fairvalue', 'card_status.json')
        if os.path.exists(path):
            out = json.load(open(path, encoding='utf-8'))
        return p.returncode, out, (p.stdout + p.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workflow', default=DEFAULT_WF)
    a = ap.parse_args()
    lines = open(a.workflow, encoding='utf-8').read().splitlines()
    body = step_body(lines)
    check('step 4z3c is present', body is not None, a.workflow)
    if body is None:
        return 1
    script = heredoc_python(body)
    check('4z3c runs a python heredoc that can be executed', script is not None)
    if script is None:
        return 1

    gate = {'session': '2026-12-30', 'entered': 2, 'counts': {'PASS': 1, 'STALE': 1, 'UNREAD': 0, 'NOPRICE': 0, 'NOCARD': 0},
            'released': ['COMI'], 'held': [{'code': 'ARAB', 'verdict': 'STALE', 'reasons': ['STALE prints 9.9 where the close gives 9.1']}]}
    status = {'computed_for': '2026-12-30', 'release': ['ARAB', 'COMI'], 'withhold': []}
    rc, out, log = run_case(script, gate, status)
    check('case 1: a full gate file does not fail the step', rc == 0, log.strip().splitlines()[-1] if log.strip() else 'no output')
    check('case 1: the held code leaves the release set', out.get('release') == ['COMI'], str(out.get('release')))
    check('case 1: the held code enters withhold', out.get('withhold') == ['ARAB'], str(out.get('withhold')))
    check('case 1: the verdict reaches the file it decides', (out.get('release_gate') or {}).get('ARAB', {}).get('verdict') == 'STALE',
          str(out.get('release_gate')))
    scope = out.get('release_gate_scope') or {}
    check('case 1: the scope travels with the verdict',
          scope.get('session') == '2026-12-30' and scope.get('entered') == 2 and isinstance(scope.get('counts'), dict),
          json.dumps(scope)[:120])

    rc2, out2, log2 = run_case(script, {'entered': 2, 'counts': {}, 'released': [], 'held': []}, status)
    check('case 2: a gate file with no session fails the step', rc2 != 0, 'exit %d' % rc2)
    check('case 2: and writes nothing', out2.get('release') == status['release'], str(out2.get('release')))

    rc3, out3, log3 = run_case(script, {'session': '2026-12-30', 'entered': 11, 'counts': {'PASS': 11}, 'released': ['COMI'], 'held': []},
                               {'computed_for': '2026-12-30', 'release': ['COMI'], 'withhold': []})
    check('case 3: a gate that held nobody still writes its scope', rc3 == 0 and (out3.get('release_gate_scope') or {}).get('entered') == 11,
          json.dumps(out3.get('release_gate_scope') or {})[:120])

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
