#!/usr/bin/env python3
"""A rewrite that records nothing is a repair that reports success and does nothing.

scripts/pages_price_sync.py rewrites «السعر 5.32 عليها 1.59 مرة» (ATLC's shape: the multiple's base is in another
sentence, so the pair implies it) and, before 26 December 2026, appended nothing to its change list. sync_page returns
the page untouched when the list is empty, so the rewritten text was thrown away: a page in that shape stayed stale
while the step reported no changes. ATLC is the only page carrying the shape and it is in sync today, which is why it
went unnoticed - the no-op has nothing to do until the page drifts.

Usage: python3 test_pages_price_mult.py [root]
"""
import os, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(SRC)), 'scripts') if False else os.path.join(SRC, 'scripts'))
from pages_price_sync import rewrite_text  # noqa: E402

fails = []


def t(name, ok, x=None):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  %r' % (x,)))
    if not ok:
        fails.append(name)


# THE SHAPE THAT WAS SILENT: «مكرر ربحية N مرة على سعر P» - the multiple and the price it was computed on, in one
# clause. The block that rewrites it changed the text and appended nothing, and sync_page returns the page untouched
# when the change list is empty, so the rewrite was thrown away. (The other ATLC shape, «السعر N عليها M مرة», is a
# different block and already records itself as price_and_multiple.)
TEXT = 'مكرر ربحية 8.50 مرة على سعر 12.30.'
new, changes, unresolved = rewrite_text(TEXT, 13.20, (2026, 12, 24), code='XXXX')
t('M1 the sentence is rewritten', new != TEXT, new)
t('M2 the rewrite is recorded, not just performed', len(changes) > 0, changes)
t('M3 both halves are named in the change list', any(c[0] == 'price_at_multiple' for c in changes) and any(c[0] == 'multiple_at_price' for c in changes), changes)
t('M4 the price in the text is the card price', '13.20' in new, new)
t('M5 the multiple moved with it', '8.50' not in new, new)

# The other direction, so the guard is not "always report something": a sentence already in sync records nothing and
# changes nothing, and sync_page's empty list is then the truth rather than a lie.
same_new, same_changes, _ = rewrite_text(TEXT, 12.30, (2026, 12, 24), code='XXXX')
t('M6 a sentence already in sync is untouched and records nothing', same_new == TEXT and same_changes == [], [same_new, same_changes])

print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
