#!/usr/bin/env python3
"""test_legacy_signal_off_card.py: the old-engine signal line is off the card and its data is still in the store.

six_signal is a legacy field carried on six of the codes the store index carries - his six holdings - copied unchanged
from data.json by
scripts/store_index.mjs on data.json's bars rather than the store's, and the card had to warn the reader of that in
prose. A field on six codes that needs a disclaimer is not worth a line on a card that already carries شرارة and
الإشارات on a stated basis (main, 31 December 2026).

What is pinned: the card line and its disclaimer are gone from ui2026/Signals.tsx, and the data side is untouched -
store_index.mjs still writes six_signal, labelled as the old signal, and storehydrate.ts still records the legacy
count. The instruction was to remove a line, not a column.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def main():
    sig = open(os.path.join(ROOT, 'ui2026', 'Signals.tsx'), encoding='utf-8').read()
    check('the legacy-signal line is off the card', 'data-legacy-signal' not in sig)
    check('its disclaimer sentence is gone with it', 'الإشارة القديمة' not in sig)
    check('the card still renders the sample size and the close footer',
          'عينة صغيرة' in sig and 'x.s.date' in sig)

    idx = open(os.path.join(ROOT, 'scripts', 'store_index.mjs'), encoding='utf-8').read()
    check('the field is still written into the store index', 'six_signal' in idx)
    check('and it is still labelled as the old signal', 'إشارة قديمة' in idx)

    hyd = open(os.path.join(ROOT, 'storehydrate.ts'), encoding='utf-8').read()
    check('the data side still records the legacy count', 'm.legacy' in hyd)

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
