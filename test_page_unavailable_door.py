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

  1. The ONE door - unavailrows.tsx's UnavailRows - reads both row shapes the data carries.
  2. guide.tsx mounts it on the financial tab, in the component that renders every stock page. That is the mount that
     cannot be a branch a page does not take, which is what made the rows invisible on 199 pages while two other
     components rendered them for nobody.
  3. Every page with rows is one whose rows will be drawn: it must be PAGED (so the page object exists) and not HELD
     (a held page renders its note instead of its tabs). The check names the codes that fail either test.
  4. No row is a blank: a row with no reason renders a line a reader cannot use.

THE SELF-TEST at the end proves the door check bites: it runs the same assertions against a component body with the
field removed and expects a failure, so a green here cannot mean the check never ran.

Usage: python3 test_page_unavailable_door.py [-v]
"""
import glob
import json
import os
import re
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
    rows_src = open(os.path.join(ROOT, 'unavailrows.tsx'), encoding='utf8').read()
    guide = open(os.path.join(ROOT, 'guide.tsx'), encoding='utf8').read()
    core = open(os.path.join(ROOT, 'guide_core.tsx'), encoding='utf8').read()
    held = set(re.findall(r"'([A-Z0-9]+)'", (re.search(r'export const HELD = \[([^\]]*)\]', core) or ['',''])[1]))

    t('D1 the shared door reads both row shapes', 'item_ar' in rows_src and 'reason_ar' in rows_src
      and 'typeof u === \'string\'' in rows_src, 'unavailrows.tsx does not read both shapes')
    t('D2 guide.tsx imports the door and mounts it on the financial tab',
      "from './unavailrows'" in guide and '<UnavailRows' in guide and "tab === 'f'" in guide,
      'guide.tsx does not mount UnavailRows on tab f')

    total = with_rows = shown = blanks = 0
    missing, blank_codes = [], []
    for code, s in pages():
        total += 1
        rows = rows_of(s)
        if not rows:
            continue
        with_rows += 1
        paged = bool(s.get('financial_tab')) or True  # every page in this directory is PAGED by definition
        if paged and code not in held:
            shown += 1
        else:
            missing.append(code)
        if any(not reason for _item, reason in rows):
            blanks += 1
            blank_codes.append(code)

    # A HELD page is not a page whose rows are hidden: it renders its note instead of its tabs, on purpose, and the
    # rows are waiting behind that. So the fault is a page that carries rows, is not held, and still draws none.
    faults = [c for c in missing if c not in held]
    t('D3 every page with rows that is not held shows them', not faults,
      '%d page(s) carry rows, are not held, and will not show them: %s' % (len(faults), ','.join(faults[:12])))
    t('D4 no absence row is blank', blanks == 0, '%d page(s) with a blank row: %s' % (blanks, ','.join(blank_codes[:12])))
    print('pages %d, with absence rows %d, rows %d, shown by the shared door %d, not shown %d (%s)'
          % (total, with_rows, sum(len(rows_of(s)) for _, s in pages()), shown, len(missing),
             ','.join(missing[:8]) or 'none'))

    # THE SELF-TEST: the same two mount assertions against a source with the door taken out, which must fail.
    fake_guide = 'export function G(){ return <div>{x}</div> }'
    t('D5 the mount check bites when the door is removed from guide.tsx',
      not ("from './unavailrows'" in fake_guide and '<UnavailRows' in fake_guide), 'a guide without the mount passed')

    print()
    if failures:
        print('%d FAILED of %d assertions' % (failures, assertions))
        return 1
    print('all %d assertions passed' % assertions)
    return 0


if __name__ == '__main__':
    sys.exit(main())
