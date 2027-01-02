#!/usr/bin/env python3
"""test_close_tick.py: the close tick's decision, in all four of its words and in the two ways it must refuse.

The tick exists so that a close is dispatched by something outside GitHub's scheduler. Its failure modes are all quiet
ones - a tick that dispatches on a non-trading day, a tick that dispatches twice, a tick that reads a heal it does not
understand and picks the nearest word - so each of those is a case here rather than a sentence in a docstring.

WHAT IS ASSERTED
  N1  before the builder's floor, nothing is dispatched and the state is "nothing to do"
  N2  a bar that is already the session's is "nothing to do"
  N3  the builder's own refusal is "not a trading day"
  N4  a heal that built the bar is "nothing to do", and says the heal built it
  N5  a bar still missing after a heal is "dispatched"
  N6  a close-build run already in flight is "close-build already running", and nothing is dispatched
  N7  a duplicate tick after a dispatch dispatches nothing the second time
  N8  a heal in words the tick does not know is refused, not mapped to a state
  N9  every answer decide() gives is one of the four words or "unknown"
  N10 the four words are the four the workflow's comments name
  N11 the floor the tick uses is the builder's own, not a number written here

Usage: python3 test_close_tick.py [-v]
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import close_tick as ct  # noqa: E402
import prelim_bar  # noqa: E402

VERBOSE = '-v' in sys.argv
failures = 0
assertions = 0

TODAY = '2027-01-04'
BAR_STALE = '2026-12-31'
BAR_TODAY = TODAY
HEAL_TODAYS = "prelim self-check: the bar is today's, nothing to heal"
HEAL_REFUSED = ("prelim self-check: STALE - running the builder, which refuses a non-trading day and an early run itself\n"
                "too early or not a trading day, no build\n"
                "prelim self-check: the builder refused the session itself - not a trading day (or before the floor), so "
                "there is no bar to heal and nothing is wrong. Not a failure.")
HEAL_BUILT = ("prelim self-check: STALE - running the builder, which refuses a non-trading day and an early run itself\n"
              "prelim self-check: after the heal bar=%s built_at=2027-01-04 15:36\n" % TODAY)
HEAL_STILL = ("prelim self-check: STALE - running the builder, which refuses a non-trading day and an early run itself\n"
              "prelim self-check: after the heal bar=%s built_at=None\n"
              "prelim self-check: STILL not today's bar after the heal - the builder refused or the scan has no bar yet"
              % BAR_STALE)
HEAL_NONSENSE = "prelim self-check: something this script has never printed before"


def report(ok, name, detail=''):
    global failures, assertions
    assertions += 1
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        failures += 1
    elif VERBOSE and detail:
        print('     ' + detail)


def after_floor():
    return prelim_bar.BUILD_AFTER + 5


def before_floor():
    return prelim_bar.BUILD_AFTER - 30


def ask(now_minutes, bar, heal_text, heal_rc=0, inflight=None):
    return ct.decide(now_minutes, TODAY, bar, heal_text, heal_rc, inflight)


def main():
    # N1 - before the floor nothing is dispatched, even with a stale bar and a heal in hand.
    state, reason = ask(before_floor(), BAR_STALE, HEAL_STILL, 1)
    report(state == 'nothing to do' and 'floor' in reason, 'N1 before the floor is nothing to do', state + ' | ' + reason)

    # N2 - the bar is the session's own.
    state, reason = ask(after_floor(), BAR_TODAY, HEAL_TODAYS, 0)
    report(state == 'nothing to do' and BAR_TODAY in reason, 'N2 a bar that is already today\'s is nothing to do',
           state + ' | ' + reason)

    # N3 - the builder's own refusal, read from its words and not from its exit code.
    state, reason = ask(after_floor(), BAR_STALE, HEAL_REFUSED, 0)
    report(state == 'not a trading day', 'N3 the builder\'s refusal is not a trading day', state + ' | ' + reason)

    # N4 - the heal built the bar: no dispatch, and the reason says the bar was built rather than found.
    state, reason = ask(after_floor(), BAR_TODAY, HEAL_BUILT, 0)
    report(state == 'nothing to do' and 'heal built it' in reason, 'N4 a heal that built the bar is nothing to do',
           state + ' | ' + reason)

    # N5 - the bar is still missing after a heal: this is the case the whole workflow exists for.
    state, reason = ask(after_floor(), BAR_STALE, HEAL_STILL, 1)
    report(state == 'dispatched', 'N5 a bar still missing after a heal is dispatched', state + ' | ' + reason)

    # N6 - a close-build run already queued or in flight: report it, dispatch nothing.
    state, reason = ask(after_floor(), BAR_STALE, HEAL_STILL, 1, {'id': 4242, 'status': 'in_progress'})
    report(state == 'close-build already running' and '4242' in reason, 'N6 an in-flight close is reported, not duplicated',
           state + ' | ' + reason)

    # N7 - the duplicate tick, driven the way the workflow drives it: the dispatch is counted, and the second tick must
    # not add to the count because the run it started is now in flight.
    dispatches = []

    def tick(inflight):
        st, why = ask(after_floor(), BAR_STALE, HEAL_STILL, 1, inflight)
        if st == 'dispatched':
            dispatches.append(why)
        return st

    first = tick({})
    second = tick({'id': 4242, 'status': 'queued'})
    report(first == 'dispatched' and second == 'close-build already running' and len(dispatches) == 1,
           'N7 a duplicate tick cannot duplicate a close', '%s then %s, dispatches=%d' % (first, second, len(dispatches)))

    # N8 - a heal in words the tick does not know refuses instead of picking a word.
    state, reason = ask(after_floor(), BAR_STALE, HEAL_NONSENSE, 0)
    report(state == 'unknown', 'N8 an unreadable heal is refused, not mapped', state + ' | ' + reason)
    state, reason = ask(after_floor(), BAR_STALE, None, 0)
    report(state == 'unknown', 'N8b no self-check output at all is refused', state + ' | ' + reason)

    # N9 - every answer is one of the four words or "unknown": no fifth state can reach the run's output.
    seen = set()
    for now in (before_floor(), after_floor()):
        for bar in (BAR_STALE, BAR_TODAY, ''):
            for text, rc in ((HEAL_TODAYS, 0), (HEAL_REFUSED, 0), (HEAL_BUILT, 0), (HEAL_STILL, 1),
                             (HEAL_NONSENSE, 0), (None, 0), ('', 0)):
                for inflight in ({}, {'id': 1, 'status': 'in_progress'}):
                    seen.add(ask(now, bar, text, rc, inflight)[0])
    report(seen <= set(ct.STATES) | {'unknown'}, 'N9 only the four words and unknown can come out',
           ','.join(sorted(seen)))

    # N10 - the words are the four the workflow's own comments promise a reader.
    want = ['dispatched', 'nothing to do', 'not a trading day', 'close-build already running']
    report(list(ct.STATES) == want, 'N10 the four words are the four the workflow names', ','.join(ct.STATES))

    # N11 - the floor is read from the builder, so there is no second definition of it to drift.
    report(ct.BUILD_AFTER == prelim_bar.BUILD_AFTER and ct.FLOOR == '15:30',
           'N11 the tick\'s floor is the builder\'s own', '%s vs %s' % (ct.BUILD_AFTER, prelim_bar.BUILD_AFTER))

    print()
    if failures:
        print('%d FAILED of %d assertions' % (failures, assertions))
        return 1
    print('all %d assertions passed' % assertions)
    return 0


if __name__ == '__main__':
    sys.exit(main())
