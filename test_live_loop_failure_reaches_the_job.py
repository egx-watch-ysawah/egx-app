#!/usr/bin/env python3
"""test_live_loop_failure_reaches_the_job.py: a failed step in the live loop must end the job red.

THE DEFECT THIS EXISTS FOR (1 January 2027). scripts/live_loop.py printed each child's return code and carried on, and
the live-prices workflow runs that script as its ONLY step. A failed scripts/live_prices.py therefore left the GitHub
job GREEN while the site kept serving the price file that was already there - and the price file is the one thing
every card depends on. A red job gets looked at; a green one gets trusted, which makes the green the worse outcome.

WHAT IS ASSERTED, and it is the link the defect was missing: the loop's own process exits non-zero when a step fails,
and exits zero when every step succeeds. A GitHub step's exit status is the job's status, so that link is the whole
fix; anything that only printed the status would pass a log review and change no colour.

The loop is driven through its own test env (FAKE_NOW inside a session, LOOP_STEPS, NO_GIT=1, LOOP_MAX_ROUNDS=1) so the
real loop code runs end to end without a network fetch, a git push, or waiting for a trading session.

Usage: python3 test_live_loop_failure_reaches_the_job.py
"""

import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'scripts', 'live_loop.py')

FAILS = []


def check(name, ok, detail=''):
    if ok:
        print('PASS %s' % name)
    else:
        print('FAIL %s %s' % (name, detail))
        FAILS.append(name)


def step(dirname, name, code):
    p = os.path.join(dirname, name)
    with open(p, 'w', encoding='utf-8') as f:
        f.write('import sys\n%s\n' % code)
    return p


def run(steps):
    env = dict(os.environ)
    # a Sunday inside the session: the loop must reach its round rather than exit on the calendar
    env['FAKE_NOW'] = '2027-01-03T11:00:00+02:00'
    env['NO_GIT'] = '1'
    env['LOOP_STEPS'] = ','.join(steps)
    env['LOOP_MAX_ROUNDS'] = '1'
    env['LOOP_SLEEP'] = '0'
    p = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True, env=env, cwd=HERE, timeout=120)
    return p.returncode, p.stdout + p.stderr


def main():
    d = tempfile.mkdtemp(prefix='liveloop-')
    ok = step(d, 'ok_step.py', 'sys.exit(0)')
    bad = step(d, 'bad_step.py', 'sys.exit(3)')

    rc, out = run([ok])
    check('every step passing exits 0', rc == 0, (rc, out[-300:]))

    rc, out = run([bad])
    check('a failing step exits non-zero, so the job goes red', rc == 3, (rc, out[-300:]))
    check('the failure is announced in the log as an error annotation', '::error::' in out, out[-300:])

    rc, out = run([ok, bad, ok])
    check('one failure among successes still fails the run', rc == 3, (rc, out[-300:]))
    check('the steps after a failure still ran', out.count('exit 0') >= 2, out[-300:])

    # structural: every exit path of main() carries the status, and the module exits with main()'s value
    src = open(SCRIPT, encoding='utf-8').read()
    main_body = src[src.index('def main():'):src.index("if __name__ == '__main__':")]
    bare = [ln.strip() for ln in main_body.splitlines()
            if re.search(r'\breturn\b', ln) and 'return worst' not in ln]
    check('every return in main() carries the remembered status', not bare, bare[:3])
    check('the module exits with main()\'s status', 'sys.exit(main())' in src)

    print(("%d checks, %d failed" % (7, len(FAILS))) if FAILS else "ALL PASS")
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
