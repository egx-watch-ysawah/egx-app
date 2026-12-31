#!/usr/bin/env python3
"""test_publish_claim.py: a green run must prove it published the session it decided.

THE FAULT THIS EXISTS FOR (31 December 2026). A run that published the close and a run that did nothing were the same
colour: the tick meant "no step failed", not "this session landed". On 28 December the build published with a red
release gate and nothing in the run asserted the session had reached the repo; on 30 December four crons concluded
SUCCESS with every working step skipped. Step 9 in close-build.yml now reads the COMMITTED card_status at HEAD and
asserts its computed_for is the session the gate decided.

WHAT IS TESTED, by RUNNING the step: its python heredoc is extracted from the workflow, dedented and executed inside a
temporary git repository whose HEAD carries a chosen card_status.json.
  1. run=true and HEAD's computed_for is the session -> exit 0, and the summary says PUBLISHED;
  2. run=true and HEAD's computed_for is a different session -> exit 1 (the 28 December shape, the negative control);
  3. run=false -> exit 0, the summary says nothing was published, and no assertion is made about a session nobody
     decided - the failure mode of an assertion about the wrong object.

Usage: python3 test_publish_claim.py [--workflow PATH]
       --workflow runs the same cases against another copy of the workflow, which is how the control is taken: pointed
       at the tree before step 9 existed, case 1 fails because there is no step to run.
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
STEP = '9. The session this run decided'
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
    indents = [len(l) - len(l.lstrip()) for l in block.splitlines() if l.strip()]
    cut = min(indents) if indents else 0
    return '\n'.join(l[cut:] if l.strip() else '' for l in block.splitlines())


def run_case(script, gate_run, gate_session, committed_for):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['git', 'init', '-q'], cwd=d, check=True)
        subprocess.run(['git', 'config', 'user.email', 't@t'], cwd=d, check=True)
        subprocess.run(['git', 'config', 'user.name', 't'], cwd=d, check=True)
        os.makedirs(os.path.join(d, 'fairvalue'))
        with open(os.path.join(d, 'fairvalue', 'card_status.json'), 'w', encoding='utf-8') as f:
            json.dump({'computed_for': committed_for, 'release': []}, f)
        subprocess.run(['git', 'add', '-A'], cwd=d, check=True)
        subprocess.run(['git', 'commit', '-qm', 'close build %s' % committed_for], cwd=d, check=True)
        env = dict(os.environ, GATE_RUN=gate_run, GATE_SESSION=gate_session,
                   GITHUB_STEP_SUMMARY=os.path.join(d, 'summary.md'))
        p = subprocess.run([sys.executable, '-c', script], cwd=d, capture_output=True, text=True, env=env)
        summary = ''
        sp = os.path.join(d, 'summary.md')
        if os.path.exists(sp):
            summary = open(sp, encoding='utf-8').read()
        return p.returncode, summary, (p.stdout + p.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workflow', default=DEFAULT_WF)
    a = ap.parse_args()
    lines = open(a.workflow, encoding='utf-8').read().splitlines()
    body = step_body(lines)
    check('step 9 is present', body is not None, a.workflow)
    if body is None:
        print('\n%d failure(s)' % len(FAILS))
        return 1
    script = heredoc_python(body)
    check('step 9 runs a python heredoc that can be executed', script is not None)
    if script is None:
        print('\n%d failure(s)' % len(FAILS))
        return 1

    rc, summ, log = run_case(script, 'true', '2026-12-30', '2026-12-30')
    check('case 1: a run whose session is at HEAD passes', rc == 0, 'exit %d: %s' % (rc, log.strip().splitlines()[-1] if log.strip() else ''))
    check('case 1: and the summary says PUBLISHED', 'PUBLISHED' in summ, summ.replace('\n', ' ')[:120])

    rc2, summ2, log2 = run_case(script, 'true', '2026-12-30', '2026-12-28')
    check('case 2: a run that decided one session and holds another FAILS', rc2 != 0, 'exit %d' % rc2)
    check('case 2: and the summary says FAILED', 'FAILED' in summ2, summ2.replace('\n', ' ')[:120])

    rc3, summ3, log3 = run_case(script, 'false', '', '2026-12-28')
    check('case 3: a declined run asserts nothing and passes', rc3 == 0, 'exit %d' % rc3)
    check('case 3: and says so on the summary', 'Nothing was published by this run' in summ3, summ3.replace('\n', ' ')[:120])
    check('case 3: and does not claim the other session failed', 'FAILED' not in summ3, summ3.replace('\n', ' ')[:120])

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
