#!/usr/bin/env python3
"""Tests for scripts/close_superseded_reports.sh: the per-run report close-on-green rule, run against a stub gh.

The rule exists because a per-run report that outlives its run turns the issue list into a list of things that were once
true. It must close exactly those reports, and never anything else: a red-run issue (one of them recorded a run that
declined CORRECTLY and needs its own closeout), a labelled defect (build-failure, store-staleness), a report that names
no run, or a report naming this run or a later one.
"""
import json, os, subprocess, sys, tempfile

bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

RUN = 'https://github.com/o/r/actions/runs/%d'
issues = [
    {'number': 138, 'title': 'close-build: 7. Card and page checks, after the data is already committed and pushed failed', 'body': 'Run: ' + RUN % 51637994426, 'labels': []},
    {'number': 136, 'title': 'close-build: 6. Data checks before the data commit (the store, the session, the flags, the rule tests) failed', 'body': 'Run: ' + RUN % 51635510685, 'labels': []},
    {'number': 33, 'title': 'close-build: a step failed, check which one in the run', 'body': 'Run: ' + RUN % 100, 'labels': []},
    {'number': 134, 'title': 'red run: close-build', 'body': 'Run: ' + RUN % 51611590080, 'labels': [{'name': 'red-run'}]},
    {'number': 45, 'title': 'A build went red: the site is on the previous build', 'body': 'Run: ' + RUN % 51637994426, 'labels': [{'name': 'build-failure'}]},
    {'number': 41, 'title': 'Store rows more than one session behind', 'body': 'Run: ' + RUN % 5, 'labels': [{'name': 'store-staleness'}]},
    {'number': 900, 'title': 'close-build: 8. Price freshness gate failed', 'body': 'no run link here', 'labels': []},
    {'number': 901, 'title': 'close-build: 8. Price freshness gate failed', 'body': 'Run: ' + RUN % 99999999999, 'labels': []},
]
d = tempfile.mkdtemp(); log = os.path.join(d, 'calls.log')
stub = os.path.join(d, 'gh')
open(stub, 'w').write('#!/usr/bin/env bash\n'
                      'echo "$@" >> ' + log + '\n'
                      'if [ "$1 $2" = "issue list" ]; then cat ' + os.path.join(d, 'issues.json') + '; fi\n'
                      'exit 0\n')
os.chmod(stub, 0o755)
json.dump(issues, open(os.path.join(d, 'issues.json'), 'w'))
env = dict(os.environ, PATH=d + ':' + os.environ['PATH'])
p = subprocess.run(['bash', 'scripts/close_superseded_reports.sh', 'close-build', '51707437041',
                    'https://github.com/o/r/actions/runs/51707437041', '2026-12-25T02:13:06Z'],
                   capture_output=True, text=True, env=env)
calls = open(log).read().splitlines() if os.path.exists(log) else []
closed = sorted(int(c.split()[2]) for c in calls if c.startswith('issue close'))
t('A1 the script runs and lists the workflow\'s issues', p.returncode == 0 and any(c.startswith('issue list') for c in calls), (p.returncode, p.stdout[-300:]))
t('A2 it closes exactly the per-run reports a later green run superseded', closed == [33, 136, 138], closed)
t('A3 it leaves the red-run issue alone, even though its run is older', 134 not in closed, closed)
t('A4 it leaves labelled defects alone (build-failure, store-staleness)', 45 not in closed and 41 not in closed, closed)
t('A5 a report that names no run is not closed', 900 not in closed, closed)
t('A6 a report naming this run or a later one is not closed', 901 not in closed, closed)
t('A7 every close is preceded by a comment naming the superseding run',
  all(any(c.startswith('issue comment %d' % n) for c in calls) for n in closed)
  and all('51707437041' in open('/tmp/superseded.md').read() for _ in [0]))
t('A8 the comment says which run was superseded and why the report is about the past',
  'Superseded by run 51707437041' in open('/tmp/superseded.md').read() and 'about that run, not about today' in open('/tmp/superseded.md').read())

# a green run that names an OLDER workflow run only: nothing to close when every report is newer than it
json.dump([{'number': 1, 'title': 'close-build: 6. Data checks failed', 'body': 'Run: ' + RUN % 99999999999, 'labels': []}], open(os.path.join(d, 'issues.json'), 'w'))
open(log, 'w').close()
subprocess.run(['bash', 'scripts/close_superseded_reports.sh', 'close-build', '100', 'u', 'w'], capture_output=True, text=True, env=env)
t('A9 nothing is closed when every report names a run newer than this green one',
  not [c for c in open(log).read().splitlines() if c.startswith('issue close')])
print('ALL PASS' if bad == 0 else 'FAILED %d' % bad)
sys.exit(1 if bad else 0)
