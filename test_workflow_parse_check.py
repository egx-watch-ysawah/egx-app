#!/usr/bin/env python3
"""test_workflow_parse_check.py: the workflow parse check passes on this tree and goes red on the three ways it must.

A check that has only ever passed is the thing the whole night was about, so each assertion here is a case where the
check must fail: the colon that killed card-tests and analysis-only for two hours, a file that parses but declares no
job, and a directory with no workflow file at all (an empty directory is not a clean one). The passing case runs on
this repository's own .github/workflows.

Usage: python3 test_workflow_parse_check.py [-v]
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(ROOT, 'scripts', 'workflow_parse_check.py')
VERBOSE = '-v' in sys.argv
failures = 0
assertions = 0


def report(ok, name, detail=''):
    global failures, assertions
    assertions += 1
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        failures += 1
    elif VERBOSE and detail:
        print('     ' + detail)


def run(directory):
    proc = subprocess.run([sys.executable, CHECK, directory], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=120)
    return proc.returncode, proc.stdout


def with_dir(files):
    """A temp directory holding the given {name: text} files; caller removes it."""
    d = tempfile.mkdtemp(prefix='wfparse-')
    for name, text in files.items():
        with open(os.path.join(d, name), 'w', encoding='utf-8') as fh:
            fh.write(text)
    return d


GOOD = """name: ok
on:
  push:
    branches: [main]
jobs:
  one:
    runs-on: ubuntu-latest
    steps:
      - name: "a quoted name: with a colon in it"
        run: echo hi
"""

# The exact shape that killed both workflows on 31 December 2026: an unquoted step name with a colon in it.
COLON = """name: broken
on:
  push:
jobs:
  one:
    runs-on: ubuntu-latest
    steps:
      - name: Build the tree the gate's suites read (offline: no fetch, no commit, no deploy)
        run: node build.mjs
"""

NOJOB = """name: nojob
on:
  push:
"""

# 1. the real tree parses and every file declares a job
rc, out = run(os.path.join(ROOT, '.github', 'workflows'))
report(rc == 0 and 'FAIL' not in out, 'this repository\'s workflows parse and declare a job', out.strip()[-300:])

# 2. the colon case goes red, naming the file and the line
d = with_dir({'colon.yml': COLON})
try:
    rc, out = run(d)
    named = 'colon.yml:8' in out
    report(rc == 1 and named and 'FAIL' in out,
           'an unquoted colon in a step name is red, and the file and line are named',
           'rc=%s named=%s out=%r' % (rc, named, out.strip()[-300:]))
finally:
    subprocess.run(['rm', '-rf', d])

# 3. a file that parses but declares no job is red
d = with_dir({'nojob.yml': NOJOB})
try:
    rc, out = run(d)
    report(rc == 1 and 'nojob.yml' in out and 'declares no job' in out,
           'a workflow with no job is red, because GitHub would start nothing',
           'rc=%s out=%r' % (rc, out.strip()[-300:]))
finally:
    subprocess.run(['rm', '-rf', d])

# 4. an empty directory is not a clean one
d = tempfile.mkdtemp(prefix='wfparse-empty-')
try:
    rc, out = run(d)
    report(rc == 2 and 'holds no workflow file' in out,
           'a directory with no workflow file is a refusal, not a pass',
           'rc=%s out=%r' % (rc, out.strip()[-300:]))
finally:
    subprocess.run(['rm', '-rf', d])

# 4b. a step that declares both run: and with: parses as YAML and still never runs
RUNWITH = """name: runwith
on:
  push:
jobs:
  one:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: a step that is two things at once
        run: python3 scripts/x.py
        with:
          ref: main
"""

d = with_dir({'runwith.yml': RUNWITH})
try:
    rc, out = run(d)
    report(rc == 1 and 'runwith.yml' in out and 'both run: and with:' in out,
           'a step with run: and with: is red, because GitHub refuses the whole file',
           'rc=%s out=%r' % (rc, out.strip()[-300:]))
finally:
    subprocess.run(['rm', '-rf', d])

# 5. a good file still passes, so the reds above are not a check that fails on everything
d = with_dir({'good.yml': GOOD})
try:
    rc, out = run(d)
    report(rc == 0 and 'ok good.yml' in out,
           'a quoted colon and a declared job pass, so the check is not red on everything',
           'rc=%s out=%r' % (rc, out.strip()[-300:]))
finally:
    subprocess.run(['rm', '-rf', d])

print('\n%d assertion(s), %d failure(s)' % (assertions, failures))
sys.exit(1 if failures else 0)
