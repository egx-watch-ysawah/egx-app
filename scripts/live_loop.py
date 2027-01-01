#!/usr/bin/env python3
"""live_loop.py: one long job that refreshes the two live files every LOOP_SLEEP seconds (default 600) for the whole Cairo session.

Why: GitHub's scheduled runs are best effort. On this repo a "*/15" cron has run about once an hour (prices.yml, indices.yml), so a
15 minute cadence cannot come from the cron itself. The cron only starts this job; the job keeps the cadence.
Rules:
 - not a trading day (Fri/Sat or a holiday): exit at once.
 - more than 90 minutes before the open: exit (nothing holds a runner all morning).
 - inside 90 minutes of the open: WAIT for it, printing the open time, and then run the session. Being early is not a
   reason to give up: on 17 December the 08:15, 08:45 and 09:15 starts all exited, the 09:45 slot did not fire on
   time, and the app showed yesterday for the first half hour of the session. The session must not depend on one slot.
 - during the session: each round runs live_prices.py, egx30_level.py (egx30_level.json), prelim_sparks.py (signals_prelim.json: preliminary intraday sparks, breakout60 and rsi30, from 10:30) and intraday_votes.py (a failure of one does not stop the others),
   then commits and pushes the two files only if they changed.
 - after the session: one more round, then exit.
 - hard stop at LOOP_MAX_SECONDS (default 5.5 hours) so the job ends before GitHub's 6 hour limit.
Env for tests: FAKE_NOW, LOOP_SLEEP, LOOP_MAX_ROUNDS, NO_GIT=1, LOOP_STEPS (comma-separated, so the failure path can
 be exercised with a step that fails on purpose rather than by breaking a real one).
 A FAILED STEP MAKES THE JOB RED (main, 1 January 2027). This loop printed each child's return code and carried on,
 and because the workflow runs it as its only step, a failed live_prices.py left the GitHub job GREEN while the
 site served the price file that was already there - the one file every card depends on. The loop still runs the
 rest of the round and the later rounds, because those are the recovery and the diagnostics; what changes is that
 the first non-zero child status is now remembered, printed as an error annotation the moment it happens, and
 returned from every exit path, so the step - and therefore the job - ends red.
 A step that runs longer than LOOP_STEP_TIMEOUT (240 s) is killed and the round goes on; a git call longer than LOOP_GIT_TIMEOUT (120 s) counts as failed.
"""
import os, subprocess, sys, time
from live_common import *

FILES = ['live_prices.json', 'egx30_level.json', 'signals_prelim.json', 'signals_votes_intraday.json', 'indices.json', 'gold/last_price.json']
STEPS = ['scripts/live_prices.py', 'scripts/egx30_level.py', 'scripts/prelim_sparks.py', 'scripts/intraday_votes.py', 'scripts/indices_live.py', 'scripts/gold_price.py']
if os.environ.get('LOOP_STEPS'):
    STEPS = [x for x in os.environ['LOOP_STEPS'].split(',') if x]

WAIT_FLOOR_MIN = int(os.environ.get('LOOP_WAIT_FLOOR_MIN', '90'))   # inside this many minutes of the open, wait rather than exit

def pre_open_action(mins, open_min=None, floor=None):
    """What a start at `mins` past midnight should do while the session is off: exit, wait, or run.

    Pure on purpose: the guard that decides whether a whole trading day gets a live loop is worth testing at the
    times it actually sees, without waiting for the clock to reach them.
    """
    open_min = SESSION_OPEN if open_min is None else open_min
    floor = WAIT_FLOOR_MIN if floor is None else floor
    if mins < open_min - floor:
        return 'exit'
    if mins < open_min:
        return 'wait'
    return 'run'

STEP_TIMEOUT = int(os.environ.get('LOOP_STEP_TIMEOUT', '240'))   # one hung step (a stuck fetch or git call) must never stall the whole loop
GIT_TIMEOUT = int(os.environ.get('LOOP_GIT_TIMEOUT', '120'))

def sh(cmd, timeout=None, **kw):
    try:
        return subprocess.run(cmd, shell=isinstance(cmd, str), timeout=timeout or GIT_TIMEOUT, **kw)
    except subprocess.TimeoutExpired:
        print('TIMEOUT after %ss: %s' % (timeout or GIT_TIMEOUT, cmd if isinstance(cmd, str) else ' '.join(cmd))); sys.stdout.flush()
        return subprocess.CompletedProcess(cmd, 124)   # 124 = timed out, the caller treats it as a failure and goes on

def commit():
    if os.environ.get('NO_GIT') == '1':
        return
    sh('git config user.name egx-bot && git config user.email egx-bot@users.noreply.github.com')
    sh(['git', 'add'] + [f for f in FILES if os.path.exists(f)])
    if sh('git diff --cached --quiet').returncode == 0:
        return
    # Exactly what this round wrote, kept byte for byte: a rebase onto origin can conflict on a file a second writer also commits
    # (indices.json did on 7 December), and a conflict there used to cost the round its own file and the loop 20 minutes.
    mine = {f: open(f, 'rb').read() for f in subprocess.run(['git', 'diff', '--cached', '--name-only'], capture_output=True, text=True).stdout.split()}
    sh('git commit -q -m "live update"')
    for _ in range(3):
        if sh('git push -q').returncode == 0:
            return
        # Rejected: take origin's history, then put this round's own bytes back on top of it. A plain push from there is a
        # fast-forward, so this path can never rewrite main, and there is no rebase to conflict and no reset that drops the round.
        sh('git fetch -q origin')
        sh('git reset --hard -q origin/main')
        for f, b in mine.items():
            open(f, 'wb').write(b)
        sh(['git', 'add'] + list(mine))
        if sh('git diff --cached --quiet').returncode != 0:
            sh('git commit -q -m "live update"')
        time.sleep(float(os.environ.get('LOOP_GIT_SLEEP', '5')))
    print('push failed 3 times: the files keep this round\'s bytes and the next round retries')

def main():
    sleep_s = int(os.environ.get('LOOP_SLEEP', '600'))
    max_s = int(os.environ.get('LOOP_MAX_SECONDS', '19800'))
    max_rounds = int(os.environ.get('LOOP_MAX_ROUNDS', '1000000'))
    hol = holidays(); t0 = time.time(); rounds = 0; started = False
    worst = 0   # the first non-zero child status of the whole run; every exit below returns it
    while True:
        n = now_cairo(); ph = phase(n, hol)
        mins = n.hour * 60 + n.minute
        trading_day = n.weekday() not in (4, 5) and n.strftime('%Y-%m-%d') not in hol
        if not trading_day:
            print('not a trading day'); return worst
        if ph == 'off':
            act = pre_open_action(mins)
            if act == 'exit':
                print('more than %d minutes before the open (%02d:%02d Cairo), exiting' % (WAIT_FLOOR_MIN, SESSION_OPEN // 60, SESSION_OPEN % 60)); return worst
            if act == 'wait':
                print('waiting for the open at %02d:%02d Cairo, now %02d:%02d' % (SESSION_OPEN // 60, SESSION_OPEN % 60, n.hour, n.minute))
                sys.stdout.flush()
                time.sleep(min(sleep_s, 60))
                if time.time() - t0 > max_s: return worst
                continue
            print('session is over'); return worst
        if not started:
            started = True; t0 = time.time()   # the 5.5 hour budget counts from the open, not from a start that waited for it
        for s in STEPS:
            r = sh([sys.executable, s], timeout=STEP_TIMEOUT); print('%s exit %d' % (s, r.returncode)); sys.stdout.flush()
            if r.returncode != 0:
                if not worst:
                    worst = r.returncode
                print('::error::%s exited %d: the round continues so the rest of the steps and the later rounds can '
                      'recover, and this job ends red' % (s, r.returncode)); sys.stdout.flush()
        commit(); rounds += 1
        if ph == 'after':
            print('settled after the close, done'); return worst
        if rounds >= max_rounds or time.time() - t0 + sleep_s > max_s:
            print('stop: round or time limit'); return worst
        time.sleep(sleep_s)

if __name__ == '__main__':
    sys.exit(main())
