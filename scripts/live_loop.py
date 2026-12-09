#!/usr/bin/env python3
"""live_loop.py: one long job that refreshes the two live files every LOOP_SLEEP seconds (default 600) for the whole Cairo session.

Why: GitHub's scheduled runs are best effort. On this repo a "*/15" cron has run about once an hour (prices.yml, indices.yml), so a
15 minute cadence cannot come from the cron itself. The cron only starts this job; the job keeps the cadence.
Rules:
 - not a trading day (Fri/Sat or a holiday): exit at once.
 - more than 30 minutes before the open: exit (a later cron start will take over).
 - during the session: each round runs live_prices.py, egx30_level.py (egx30_level.json), prelim_sparks.py (signals_prelim.json: preliminary intraday sparks, breakout60 and rsi30, from 10:30) and intraday_votes.py (a failure of one does not stop the others),
   then commits and pushes the two files only if they changed.
 - after the session: one more round, then exit.
 - hard stop at LOOP_MAX_SECONDS (default 5.5 hours) so the job ends before GitHub's 6 hour limit.
Env for tests: FAKE_NOW, LOOP_SLEEP, LOOP_MAX_ROUNDS, NO_GIT=1.
 A step that runs longer than LOOP_STEP_TIMEOUT (240 s) is killed and the round goes on; a git call longer than LOOP_GIT_TIMEOUT (120 s) counts as failed.
"""
import os, subprocess, sys, time
from live_common import *

FILES = ['live_prices.json', 'egx30_level.json', 'signals_prelim.json', 'signals_votes_intraday.json', 'indices.json', 'gold/last_price.json']
STEPS = ['scripts/live_prices.py', 'scripts/egx30_level.py', 'scripts/prelim_sparks.py', 'scripts/intraday_votes.py', 'scripts/indices_live.py', 'scripts/gold_price.py']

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
    hol = holidays(); t0 = time.time(); rounds = 0
    while True:
        n = now_cairo(); ph = phase(n, hol)
        mins = n.hour * 60 + n.minute
        trading_day = n.weekday() not in (4, 5) and n.strftime('%Y-%m-%d') not in hol
        if not trading_day:
            print('not a trading day'); return
        if ph == 'off':
            if mins < SESSION_OPEN - 30:
                print('more than 30 minutes before the open, exiting'); return
            if mins < SESSION_OPEN:
                print('waiting for the open'); time.sleep(min(sleep_s, 60)); 
                if time.time() - t0 > max_s: return
                continue
            print('session is over'); return
        for s in STEPS:
            r = sh([sys.executable, s], timeout=STEP_TIMEOUT); print('%s exit %d' % (s, r.returncode)); sys.stdout.flush()
        commit(); rounds += 1
        if ph == 'after':
            print('settled after the close, done'); return
        if rounds >= max_rounds or time.time() - t0 + sleep_s > max_s:
            print('stop: round or time limit'); return
        time.sleep(sleep_s)

if __name__ == '__main__':
    main()
