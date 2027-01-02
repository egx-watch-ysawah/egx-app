#!/usr/bin/env python3
"""test_close_build_gate_card_lag.py: the gate may not decline a session whose CARD was never rebuilt.

On 31 December 2026 the store and the analysis both reached 2026-12-31, result_card.json stayed on 2026-12-30, and the
gate declined all four evening runs on "store already has 2026-12-31 and the analysis is at 2026-12-31". Four green runs
published nothing. The third question - the card's own session - is what this test pins, in both directions, because a
check that only knows how to say "run" would turn every close build into a rebuild loop.
"""
import datetime
import sys

sys.path.insert(0, 'scripts')
import close_build_gate as g

FAILS = []


def t(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: %s' % (detail,)))
    if not ok:
        FAILS.append(name)


NOW = datetime.datetime(2026, 12, 31, 22, 41)   # the hour run 33 fired and declined
orig = g.card_date

g.card_date = lambda root: '2026-12-30'
run, session, reason = g.decide('.', NOW)
t('a card behind the store reopens the door', run is True and session == '2026-12-31', (run, reason))
t('and the reason names all three sessions, so a person can act on it',
  all(x in reason for x in ('2026-12-31', '2026-12-30')), reason)

g.card_date = lambda root: '2026-12-31'
run2, _, reason2 = g.decide('.', NOW)
t('a card that has caught up declines again, so the door is self-limiting', run2 is False, (run2, reason2))

g.card_date = lambda root: ''
run3, _, reason3 = g.decide('.', NOW)
t('a missing card is a reason to build, not a reason to decline', run3 is True, (run3, reason3))

g.card_date = orig
print('\n%d assertion(s), %d failure(s)' % (4, len(FAILS)))
sys.exit(1 if FAILS else 0)
