#!/usr/bin/env python3
"""test_v7_field_fallback.py: V7Card takes the bundle for the fields it carries and the page JSON for the rest.

THE FAULT THIS EXISTS FOR (31 December 2026). The card read the bundle first and used it for the whole card, falling
back to the page JSON only when the bundle had no entry for the code at all. 33 codes are in the bundle, and the
bundle carries risks_ar for all of them and assumptions_ar for 10 - and nothing else: no price_to_book_ar, no why_ar,
no fin_summary_ar, no dec_ar, no rate_explain_ar, no scope_note_ar, no scenarios_note_ar. So 85 sentences written on
those codes were rendered nowhere.

What is pinned here is the shape, because a TSX component cannot be mounted without a build: the effect asks both
sources, merges per field, and the bundle wins only where it carries something. A regression that goes back to one
source for the whole card fails this file.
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
    src = open(os.path.join(ROOT, 'v7.tsx'), encoding='utf-8').read()
    check('the card asks both sources', 'Promise.all([load().then(pick), loadPage(k)])' in src)
    check('a per-field merge exists', 'const merge = (b: any, pg: any)' in src)
    check('the bundle wins only where it carries a value',
          "if (!empty) out[key] = v;" in src and "const empty = v == null" in src)
    check('the page JSON is the base of the merge', 'const out: any = { ...pg };' in src)
    check('the old one-source-for-the-whole-card branch is gone',
          '.then(x => x || loadPage(k))' not in src)
    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
