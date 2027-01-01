#!/usr/bin/env python3
"""test_range_card_signal_label.py: the شرارة clause is labelled the same way in both places it prints.

THE DEFECT THIS EXISTS FOR (1 January 2027). The range card prints one clause about the شرارة signals in two places:
the expanded panel, where it reads «إشارات شرارة: اتقيّمنا 37 إشارة، 10 منهم طلعت صح (27%)», and the collapsed
one-line header, where it read «· اتقيّمنا 37 إشارة، 10 منهم طلعت صح (27%)» - no label, straight after the range
counts. On a collapsed card that reads as the range card's own rate, and it sits beside a paragraph that says the
card does not print a direction percentage because it has no like-for-like reference. Both numbers were true and
about different populations (37 matured شرارة signals over 5 sessions against 124 range rows over 20), but one line
did not say so, and a reader saw a number contradicting the sentence beside it.

THE RULE, mechanically: every time the شرارة clause prints, the label «إشارات شرارة:» stands in front of it, and the
label is never attached to anything else. The two sentences describe the same measurement, so a label on one and not
the other is the drift this checks for. It is a text check on the source rather than a render check, because the
fault is in the source text and a render check would need the card mounted with a ledger holding matured signals -
which is exactly the state that is rare in a fixture and common in production.

Usage: python3 test_range_card_signal_label.py
"""

import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'ui2026', 'RangeCard.tsx')
LABEL = 'إشارات شرارة:'
CLAUSE = 'اتقيّمنا <bdi dir="ltr">{T(sigCounted)}</bdi> إشارة'
# every sentence the label may introduce: the two states before a verdict and the counts line
SENTENCE_STARTS = ('لسه مف', 'الأرق', CLAUSE)

FAILS = []


def check(name, ok, detail=''):
    if ok:
        print('PASS %s' % name)
    else:
        print('FAIL %s %s' % (name, detail))
        FAILS.append(name)


def main():
    s = io.open(SRC, encoding='utf-8').read()
    n_clause = s.count(CLAUSE)
    n_labelled = s.count(LABEL + ' ' + CLAUSE)
    check('the شرارة counts clause prints in both places', n_clause == 2, n_clause)
    check('both carry the label «إشارات شرارة:»', n_labelled == 2 and n_labelled == n_clause,
          'labelled %d of %d' % (n_labelled, n_clause))
    # the label is never stray: every occurrence introduces one of the شرارة sentences and nothing else
    starts = [s[m.end():m.end() + 120].lstrip() for m in re.finditer(re.escape(LABEL), s)]
    stray = [x for x in starts if not any(x.startswith(t) for t in SENTENCE_STARTS)]
    check('every label introduces a شرارة sentence and no other', not stray, stray[:2])
    check('the rate text is still gated by sigRateTxt',
          'sigRateTxt ? <> (<bdi dir="ltr">{sigRateTxt}</bdi>)</> : null' in s)
    print(('%d checks, %d failed' % (4, len(FAILS))) if FAILS else 'ALL PASS')
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
