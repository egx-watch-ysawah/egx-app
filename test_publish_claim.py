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


def run_case(script, gate_run, gate_session, committed_for, run_id='run-1', break_push=False):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=d, check=True)
        subprocess.run(['git', 'config', 'user.email', 't@t'], cwd=d, check=True)
        subprocess.run(['git', 'config', 'user.name', 't'], cwd=d, check=True)
        os.makedirs(os.path.join(d, 'fairvalue'))
        with open(os.path.join(d, 'fairvalue', 'card_status.json'), 'w', encoding='utf-8') as f:
            json.dump({'computed_for': committed_for, 'release': []}, f)
        subprocess.run(['git', 'add', '-A'], cwd=d, check=True)
        subprocess.run(['git', 'commit', '-qm', 'close build %s' % committed_for], cwd=d, check=True)
        bare = os.path.join(d, 'remote.git')
        subprocess.run(['git', 'init', '-q', '--bare', bare], check=True)
        subprocess.run(['git', 'remote', 'add', 'origin', bare], cwd=d, check=True)
        subprocess.run(['git', 'push', '-q', '-u', 'origin', 'main'], cwd=d, check=True)
        if break_push:
            subprocess.run(['git', 'remote', 'set-url', 'origin', os.path.join(d, 'no-such-remote.git')], cwd=d, check=True)
        env = dict(os.environ, GATE_RUN=gate_run, GATE_SESSION=gate_session, GITHUB_RUN_ID=run_id,
                   GITHUB_EVENT_NAME='schedule', GATE_REASON='store already has %s' % committed_for,
                   GITHUB_STEP_SUMMARY=os.path.join(d, 'summary.md'))
        p = subprocess.run([sys.executable, '-c', script], cwd=d, capture_output=True, text=True, env=env)
        summary = ''
        sp = os.path.join(d, 'summary.md')
        if os.path.exists(sp):
            summary = open(sp, encoding='utf-8').read()
        rows = []
        lp = os.path.join(d, 'fairvalue', 'close_runs.jsonl')
        if os.path.exists(lp):
            rows = [json.loads(l) for l in open(lp, encoding='utf-8') if l.strip()]
        pushed = subprocess.run(['git', 'show', 'origin/main:fairvalue/close_runs.jsonl'], cwd=d,
                                capture_output=True, text=True)
        return p.returncode, summary, (p.stdout + p.stderr), rows, pushed.returncode == 0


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

    rc, summ, log, rows, pushed = run_case(script, 'true', '2026-12-30', '2026-12-30')
    check('case 1: a run whose session is at HEAD passes', rc == 0, 'exit %d: %s' % (rc, log.strip().splitlines()[-1] if log.strip() else ''))
    check('case 1: and the summary says PUBLISHED', 'PUBLISHED' in summ, summ.replace('\n', ' ')[:120])

    rc2, summ2, log2, rows2, pushed2 = run_case(script, 'true', '2026-12-30', '2026-12-28')
    check('case 2: a run that decided one session and holds another FAILS', rc2 != 0, 'exit %d' % rc2)
    check('case 2: and the summary says FAILED', 'FAILED' in summ2, summ2.replace('\n', ' ')[:120])

    rc3, summ3, log3, rows3, pushed3 = run_case(script, 'false', '', '2026-12-28')
    check('case 3: a declined run asserts nothing and passes', rc3 == 0, 'exit %d' % rc3)
    check('case 3: and says so on the summary', 'Nothing was published by this run' in summ3, summ3.replace('\n', ' ')[:120])
    check('case 3: and does not claim the other session failed', 'FAILED' not in summ3, summ3.replace('\n', ' ')[:120])

    # G2: the ledger row
    check('G2: a published run appends one row', len(rows) == 1, str(rows)[:160])
    check('G2: the row says published and names the session',
          bool(rows) and rows[0].get('verdict') == 'published' and rows[0].get('computed_for') == '2026-12-30', str(rows)[:160])
    check('G2: the row carries the gate decision and the head it was taken at',
          bool(rows) and rows[0].get('gate_run') == 'true' and rows[0].get('head'), str(rows)[:160])
    check('G2: the row is committed and pushed on a published run', pushed, 'origin/main has no ledger file')
    check('G2: a failed run records verdict failed', bool(rows2) and rows2[0].get('verdict') == 'failed', str(rows2)[:160])
    check('G2: a failed run pushes nothing', not pushed2, 'a failed run must not commit the ledger')
    check('G2: a declined run records verdict declined', bool(rows3) and rows3[0].get('verdict') == 'declined', str(rows3)[:160])
    check('G2: a declined run pushes nothing', not pushed3, 'a declined run must not commit the ledger')
    rc4, summ4, log4, rows4, pushed4 = run_case(script, 'true', '2026-12-30', '2026-12-30', run_id='run-1')
    check('G2: a re-run of the same run id does not double the row', len(rows4) == 1, '%d row(s)' % len(rows4))

    rc5, summ5, log5, rows5, pushed5 = run_case(script, 'true', '2026-12-30', '2026-12-30', run_id='run-9', break_push=True)
    check('G2: a ledger commit that cannot push does NOT fail the run', rc5 == 0, 'exit %d' % rc5)
    check('G2: and says LEDGER NOT COMMITTED on the summary', 'LEDGER NOT COMMITTED' in summ5, summ5.replace('\n', ' ')[:160])
    check('G2: and the row itself survives in the summary', 'run-9' in summ5, summ5.replace('\n', ' ')[:160])
    check('G2: and nothing reached the remote', not pushed5, 'a failed push must not report success')

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
