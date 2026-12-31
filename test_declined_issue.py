#!/usr/bin/env python3
"""test_declined_issue.py: an unaccountable decline reaches an issue that says it was a decline.

THE FAULT THIS EXISTS FOR (31 December 2026). The step that judges a declined gate goes red on a decline it cannot
account for, and the failure-issue step already fires on that failure - but the issue named the failing step and nothing
else. A reader had to know that "A declined gate must not read as a pass" means a decline rather than a build, and had to
open the log to find the gate's own reason. The issue now leads with the gate's decision, session and reason and carries
the label close-build-declined.

WHY A STATIC TEST: there is no way to run close-build here, and the property is a property of the workflow - that the
failure-issue step reads the gate's outputs and labels a declined night. A step edited tomorrow to drop that line fails
this suite, which is the only version of the check that survives the next edit.

Usage: python3 test_declined_issue.py [--workflow PATH]
       --workflow runs the same checks against another copy, which is how the control is taken: pointed at the tree
       before this change, it fails.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WF = os.path.join(HERE, '.github', 'workflows', 'close-build.yml')
STEP = 'Open an issue when a later step failed'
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workflow', default=DEFAULT_WF)
    a = ap.parse_args()
    body = step_body(open(a.workflow, encoding='utf-8').read().splitlines())
    check('the failure-issue step is present', body is not None, a.workflow)
    if body is None:
        print('\n%d failure(s)' % len(FAILS))
        return 1

    for var, expr in (('GATE_RUN', 'steps.gate.outputs.run'),
                      ('GATE_SESSION', 'steps.gate.outputs.session'),
                      ('GATE_REASON', 'steps.gate.outputs.reason')):
        check('the step reads %s from the gate' % var, re.search(r'^\s+%s:\s*\$\{\{\s*%s\s*\}\}' % (var, re.escape(expr)), body, re.M) is not None)

    check('a declined night leads the issue body with the gate decision',
          re.search(r'Gate declined: run=', body) is not None)
    check('the body quotes the gate\'s own reason', re.search(r'reason=\$\{GATE_REASON', body) is not None)
    check('the issue carries a label of its own', 'close-build-declined' in body)
    check('the label is created before it is used', body.find('gh label create close-build-declined') < body.find('--label close-build-declined'))
    check('the label is only applied when the gate declined', re.search(r'if \[ "\$\{GATE_RUN:-\}" != "true" \]', body) is not None)

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
