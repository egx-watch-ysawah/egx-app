#!/usr/bin/env python3
"""range_line_census.py: which codes the published-range line would print, and what changed since the last build.

The gate is the condition in ui2026/RangeCard.tsx: the card's own record says there is no range and does not say its
band is being held back, so the published range is not printed and the page says why. That condition holds on every
page without anyone watching, which is what a gate is for.

A census is a different thing and this is it: the same condition, evaluated over the whole tree, printed once per
build so that a change in the world arrives as a line in the build output rather than as a surprise in a screenshot.
It names every code that CHANGED CLASS since the last build (main, 30 December 2026): a count that moves says
something happened, a name says what. When nothing changed it prints one line, not the table.

Classes, from the card's own record (studies_rest/studies_rest/pb/<CODE>.json):
  contradiction   status no_range and no range_state  -> the published range is withheld, the face says why
  withheld_band   a range_state is present            -> the band exists and is held back; the record is printed
  on_range        the record itself is on range       -> printed
A code is DARK when the guard or the release gate keeps the line from mounting at all; the page never reaches it, so
its class cannot be read by a reader today. Dark codes are counted apart, not left out: a code that leaves the hold
enters the population, and that is exactly the change this file exists to name.

Exit 0 always. This reports; it does not gate. The gate is the condition.
"""
import json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
BASE = os.path.join(ROOT, 'fairvalue', 'range_line_census.json')

def load(p):
    try:
        with open(os.path.join(ROOT, p), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None

def rows_of(j):
    if isinstance(j, dict) and isinstance(j.get('rows'), dict):
        return j['rows']
    return j if isinstance(j, dict) else {}

slim = rows_of(load('fairvalue/ranges_slim.json') or {})
led = load('range_score_ledger.json') or {}
status_rows = rows_of(load('fairvalue/card_status.json') or {})

newest = {}
for e in led.get('entries') or []:
    c = e.get('code')
    if not c:
        continue
    if c not in newest or str(e.get('published_at') or '') > str(newest[c].get('published_at') or ''):
        newest[c] = e

guarded = set()
try:
    src = open(os.path.join(ROOT, 'valuationGuard.ts'), encoding='utf-8').read()
    m = re.search(r"GUARDED_CODES\s*=\s*new Set\('([^']*)'", src)
    if m:
        guarded = {c.upper() for c in m.group(1).split()}
except Exception:
    pass

removed = set()
try:
    src = open(os.path.join(ROOT, 'removedCodes.ts'), encoding='utf-8').read()
    for m in re.finditer(r"'([A-Z0-9]{3,9})'", src):
        removed.add(m.group(1))
except Exception:
    pass

held = {k.upper() for k, v in status_rows.items() if isinstance(v, dict) and v.get('status') == 'withhold'}

classes, dark, why = {}, {}, {}
for code, e in sorted(newest.items()):
    if not (isinstance(e.get('range'), dict) and e['range']):
        continue
    if not isinstance(e.get('price_at_publish'), (int, float)):
        continue
    if not os.path.exists(os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pages', code + '.json')):
        continue
    pb = load('studies_rest/studies_rest/pb/%s.json' % code)
    if not isinstance(pb, dict):
        classes[code] = 'unreadable_record'
    elif str(pb.get('status') or '') == 'no_range' and not str(pb.get('range_state') or '').strip():
        classes[code] = 'contradiction'
    elif str(pb.get('range_state') or '').strip():
        classes[code] = 'withheld_band'
    else:
        classes[code] = 'on_range'
    is_dark = code in guarded or code in held or code in removed
    dark[code] = is_dark
    if is_dark:
        why[code] = 'guard' if code in guarded else ('release gate' if code in held else 'removed')

prev = load('fairvalue/range_line_census.json')
prev_classes = (prev or {}).get('classes') or {}
prev_date = (prev or {}).get('date') or 'no earlier census'

counts = {}
reach = {}
for code, cls in classes.items():
    counts[cls] = counts.get(cls, 0) + 1
    if not dark.get(code):
        reach[cls] = reach.get(cls, 0) + 1

changed = []
for code in sorted(set(classes) | set(prev_classes)):
    a, b = prev_classes.get(code), classes.get(code)
    if a != b:
        changed.append((code, a or 'not counted', b or 'left the population',
                        (' [dark: %s]' % why[code]) if dark.get(code) else ''))

def cnt(cls):
    return '%d (%d reach a page)' % (counts.get(cls, 0), reach.get(cls, 0))

if not changed:
    print('range line census: no code changed class since %s | contradiction %s | withheld band %s | on range %s'
          % (prev_date, cnt('contradiction'), cnt('withheld_band'), cnt('on_range')))
else:
    print('range line census: %d code(s) changed class since %s' % (len(changed), prev_date))
    for code, a, b, note in changed:
        print('  CLASS CHANGED %s %s -> %s%s' % (code, a, b, note))
    print('  totals | contradiction %s | withheld band %s | on range %s'
          % (cnt('contradiction'), cnt('withheld_band'), cnt('on_range')))
print('SCOPE reads the card record for every code that has a page and a published range (%d codes). DARK means the '
      'guard or the release gate keeps the line from mounting, so its class is not on any page today.' % len(classes))

date = (led.get('updated_at') or led.get('as_of') or '')[:10]
if not date:
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        date = datetime.now(ZoneInfo('Africa/Cairo')).strftime('%Y-%m-%d')
    except Exception:
        date = ''
state = {'date': date, 'classes': classes}
try:
    cur = load('fairvalue/range_line_census.json')
    if cur != state:
        with open(BASE, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
except Exception as ex:
    print('WARNING: the census state was not written: %s' % ex)
sys.exit(0)
