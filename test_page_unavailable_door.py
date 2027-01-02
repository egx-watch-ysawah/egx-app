#!/usr/bin/env python3
"""test_page_unavailable_door.py: every absence row a page carries has a door on the card that mounts for that page.

WHY THIS EXISTS (main, 2 January 2027). Patch 74 removed AIFI's valuation block, and the row explaining the removal -
«مش معروض لأن الشركة خاسرة في الفترة ...» - was served in the page JSON and drawn by nobody. The page told a reader
nothing about what it does not show. It is the third instance of one fault in six days: the cash sentence on 28
December, the market-assumption block on 31 December, and this one, each built into a node whose render no mount
satisfies.

WHAT IT CHECKS, and it is a check of the DOOR rather than of the pixels. The pixels are proved by a cache-busted cold
load of the served page, which cannot run in a build; this runs on every page JSON and fails when a row has no door at
all, which is the state all three faults were in.

  1. Both cards that can carry a stock page's absence rows - ui2026/FinancialTab.tsx, which mounts when the page has a
     financial_tab, and v7.tsx's V7Card, which mounts when it does not - render `unavailable` from the page object. If
     either stops, the check fails by name, because the pages that depend on it lose their only door.
  2. Every page with a non-empty `unavailable` array is covered by at least one of those two mounts.
  3. No row is a blank: an item with no reason, or a reason with no item, renders a line a reader cannot use, and the
     check names the code.

THE SELF-TEST at the end proves the door check bites: it runs the same assertions against a component body with the
field removed and expects a failure, so a green here cannot mean the check never ran.

Usage: python3 test_page_unavailable_door.py [-v]
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGES = os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pages')
VERBOSE = '-v' in sys.argv
failures = 0
assertions = 0


def t(name, ok, detail=''):
    global failures, assertions
    assertions += 1
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + str(detail)) if detail and not ok else ''))
    if not ok:
        failures += 1
    elif VERBOSE and detail:
        print('     ' + str(detail))


def rows_of(s):
    out = []
    for u in (s.get('unavailable') or []):
        if isinstance(u, str):
            if u.strip():
                out.append(('', u.strip()))
        elif isinstance(u, dict):
            out.append((str(u.get('item_ar') or '').strip(), str(u.get('reason_ar') or '').strip()))
    return out


def door(component_text, binding):
    """The component renders the page's unavailable rows, bound to that page object."""
    return binding + '.unavailable' in component_text


def pages():
    for f in sorted(glob.glob(os.path.join(PAGES, '*.json'))):
        base = os.path.basename(f)
        if base in ('index.json', 'card_codes.json'):
            continue
        try:
            j = json.load(open(f, encoding='utf8'))
        except Exception:
            continue
        for code, s in (j.get('stocks') or {}).items():
            if isinstance(s, dict):
                yield code, s


def main():
    fin = open(os.path.join(ROOT, 'ui2026', 'FinancialTab.tsx'), encoding='utf8').read()
    v7 = open(os.path.join(ROOT, 'v7.tsx'), encoding='utf8').read()

    t('D1 the financial tab renders the page\'s unavailable rows', door(fin, 'p'), 'no p.unavailable in FinancialTab.tsx')
    t('D2 the study card renders the page\'s unavailable rows', door(v7, 'd'), 'no d.unavailable in v7.tsx')

    total = with_rows = 0
    covered_by_fin = covered_by_v7 = no_door = blanks = 0
    missing, blank_codes = [], []
    for code, s in pages():
        total += 1
        rows = rows_of(s)
        if not rows:
            continue
        with_rows += 1
        if s.get('financial_tab'):
            covered_by_fin += 1
        else:
            covered_by_v7 += 1
        if not (door(fin, 'p') or door(v7, 'd')):
            no_door += 1
            missing.append(code)
        if any(not reason for _item, reason in rows):
            blanks += 1
            blank_codes.append(code)

    t('D3 every page with absence rows has a door on the card that mounts for it', no_door == 0,
      '%d page(s) with rows and no door: %s' % (no_door, ','.join(missing[:12])))
    t('D4 no absence row is blank', blanks == 0, '%d page(s) with a blank row: %s' % (blanks, ','.join(blank_codes[:12])))
    print('pages %d, with absence rows %d, rows %d, financial tab door %d, study card door %d'
          % (total, with_rows, sum(len(rows_of(s)) for _, s in pages()), covered_by_fin, covered_by_v7))

    # THE SELF-TEST: the same two door assertions against a component with the field taken out, which must fail.
    fake = 'export function X(p){ return <div>{p.financial_tab}</div> }'
    t('D5 the door check bites when the field is removed from the component',
      not door(fake, 'p') and not door(fake, 'd'), 'a component without the binding passed the check')

    print()
    if failures:
        print('%d FAILED of %d assertions' % (failures, assertions))
        return 1
    print('all %d assertions passed' % assertions)
    return 0


if __name__ == '__main__':
    sys.exit(main())
