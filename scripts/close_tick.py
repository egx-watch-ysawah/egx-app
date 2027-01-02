#!/usr/bin/env python3
"""close_tick.py: the button a person would have pressed, pressed by a push instead of by a wake.

WHY THIS EXISTS (main, 2 January 2027). Every close fallback on this repository ends in a wake on GitHub's own scheduler,
and the scheduler is the thing that fails: crons arrive hours late or not at all. A wake that does not fire leaves the
close unbuilt and the pages serving yesterday as current, and nothing inside the repository can see that it did not run.
A push is the one trigger that does not come from GitHub's timer: the commit is made and pushed from outside, so the
workflow runs because something outside pressed it.

WHAT IT DOES NOT DO. It never decides whether today is a trading day and never decides what "too early" means.
scripts/prelim_bar.py owns both, and prelim_selfheal.py reads the builder's own refusal rather than its exit code. This
script reads the self-check's verdict and turns it into exactly one of four states, printed in its own output:

    dispatched                 the bar is missing after a heal, so close-build was asked for
    nothing to do              the bar is the session's own, or the heal built it, or it is before the floor
    not a trading day          the builder refused the session itself
    close-build already running a close-build run is queued or in flight, so this tick asked for nothing

A fifth outcome is a failure and not a state: a heal that ends in words this script does not recognise is refused with
exit 1 rather than mapped to the nearest of the four. An unknown value refuses; it does not default.

IDEMPOTENCE. A duplicate tick cannot produce a duplicate close or a second store commit. When a close-build run is
already queued or in flight the tick reports that and dispatches nothing, and when the bar is already the session's the
tick does not run the builder at all. The close-build gate is the second lock: it declines a session the store already
holds.

Usage:
  python3 scripts/close_tick.py             # decide and act; exit 0 for the four states, 1 for a failure
  python3 scripts/close_tick.py --dry-run   # decide and print, dispatch nothing
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from prelim_bar import BUILD_AFTER  # THE FLOOR IS THE BUILDER'S, READ FROM THE BUILDER. A second definition of it here
# would be the two-writer fault this script exists to avoid: on 29 December 2026 a dispatch at 15:20:30 built a scan ten
# minutes before the settlement and close-build refused the whole session for it.

CAIRO = ZoneInfo('Africa/Cairo')
STATES = ('dispatched', 'nothing to do', 'not a trading day', 'close-build already running')
FLOOR = '%02d:%02d' % (BUILD_AFTER // 60, BUILD_AFTER % 60)


def bar_date(root='.'):
    try:
        b = json.load(open(os.path.join(root, 'prelim_bars.json'), encoding='utf8')) or {}
    except Exception:
        return ''
    return str(b.get('date') or '')[:10]


def decide(now_minutes, today, bar, heal_text, heal_rc, inflight):
    """The whole decision, as a pure function of what was read. Returns (state, reason) or ('unknown', why)."""
    if now_minutes < BUILD_AFTER:
        return ('nothing to do', 'it is before the builder\'s %s Cairo floor, so the session has not finished and no bar '
                                 'should exist yet' % FLOOR)
    if heal_text is None:
        return ('unknown', 'the self-check produced no output at all, so nothing here says whether a bar should exist')
    if 'the bar is today\'s, nothing to heal' in heal_text:
        return ('nothing to do', 'the bar is already the session\'s own (%s)' % bar)
    if 'the builder refused the session itself' in heal_text:
        return ('not a trading day', 'the builder refused the session itself, which is how it says today is not a trading '
                                     'day or the session has not settled')
    if 'the session has not finished' in heal_text:
        return ('nothing to do', 'the self-check says the session has not finished')
    if heal_rc == 0 and bar == today:
        return ('nothing to do', 'the bar was missing and the heal built it (%s), so the close has what it needs and '
                                 'nothing is dispatched' % bar)
    if 'STILL not today\'s bar after the heal' in heal_text or heal_rc != 0:
        if inflight:
            return ('close-build already running', 'a close-build run is already %s (run %s), so this tick asked for '
                                                   'nothing' % (inflight.get('status'), inflight.get('id')))
        return ('dispatched', 'the bar is still not the session\'s after a heal, so close-build was asked for')
    return ('unknown', 'the self-check exited %s and said none of the things this script knows how to read' % heal_rc)


def run_selfheal(root):
    p = subprocess.run([sys.executable, os.path.join(HERE, 'prelim_selfheal.py'), '--heal'],
                       capture_output=True, text=True, cwd=root)
    return ((p.stdout or '') + (p.stderr or '')).strip(), p.returncode


def close_build_inflight():
    """The newest close-build run, when it is queued or in flight. Empty when nothing is running."""
    p = subprocess.run(['gh', 'run', 'list', '--workflow=close-build.yml', '--limit', '5',
                        '--json', 'databaseId,status,createdAt'], capture_output=True, text=True)
    if p.returncode != 0:
        print('close tick: could not read the close-build run list: %s' % ((p.stderr or '').strip()[:400]))
        return {}
    try:
        runs = json.loads(p.stdout or '[]')
    except Exception:
        print('close tick: the close-build run list did not parse')
        return {}
    for r in runs:
        if str(r.get('status')) in ('queued', 'in_progress', 'requested', 'waiting', 'pending'):
            return {'id': r.get('databaseId'), 'status': r.get('status')}
    return {}


def dispatch_close_build():
    p = subprocess.run(['gh', 'workflow', 'run', 'close-build.yml', '--ref', 'main'], capture_output=True, text=True)
    return p.returncode, ((p.stdout or '') + (p.stderr or '')).strip()


def main():
    root = os.getcwd()
    dry = '--dry-run' in sys.argv
    now = datetime.now(timezone.utc).astimezone(CAIRO)
    today = now.strftime('%Y-%m-%d')
    now_minutes = now.hour * 60 + now.minute
    print('close tick: cairo=%s today=%s bar=%s floor=%s' % (now.strftime('%Y-%m-%d %H:%M'), today,
                                                            bar_date(root) or 'none', FLOOR))
    if now_minutes < BUILD_AFTER:
        state, reason = decide(now_minutes, today, bar_date(root), '', 0, {})
        return say(state, reason)
    heal_text, heal_rc = run_selfheal(root)
    print(heal_text)
    state, reason = decide(now_minutes, today, bar_date(root), heal_text, heal_rc, None)
    if state == 'dispatched':
        inflight = close_build_inflight()
        state, reason = decide(now_minutes, today, bar_date(root), heal_text, heal_rc, inflight)
    if state == 'unknown':
        return say(state, reason, rc=1)
    if state == 'dispatched' and not dry:
        rc, out = dispatch_close_build()
        if rc != 0:
            return say('unknown', 'the dispatch itself failed (exit %s): %s' % (rc, out[:600]), rc=1)
        print('close tick: dispatch accepted by gh: %s' % (out or 'no output'))
    return say(state, reason)


def say(state, reason, rc=0):
    if state not in STATES:
        print('close tick: REFUSED - %s' % reason)
        summary('close tick: REFUSED - %s' % reason)
        return rc or 1
    line = 'close tick: %s - %s' % (state, reason)
    print(line)
    summary(line)
    return rc


def summary(line):
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if not path:
        return
    try:
        with open(path, 'a', encoding='utf8') as fh:
            fh.write(line + '\n')
    except Exception:
        pass


if __name__ == '__main__':
    sys.exit(main())
