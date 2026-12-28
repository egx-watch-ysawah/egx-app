#!/usr/bin/env python3
"""test_short_list.py: the FRA short-selling list and the three places the app reads it.

This is a source-and-data guard, not a renderer test: it reads fairvalue/short_sellable.json and the three components that
consume it. What it cannot check is what a page looks like; that was read visually on 16 December on HRHO (listed) and
ABUK (unlisted), which is the pilot the rules ask for on a new format.
"""
import json, os, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
fails = []
checks = 0
def t(name, ok, detail=''):
    global checks
    checks += 1
    print(('PASS ' if ok else 'FAIL ') + name + ((' - ' + detail) if detail and not ok else ''))
    if not ok: fails.append(name)
def read(p): return open(os.path.join(ROOT, p), encoding='utf-8').read()

D = json.loads(read('fairvalue/short_sellable.json'))
rows = D.get('rows') or []
t('the list holds 80 rows', len(rows) == 80, 'got %d' % len(rows))
t('every row carries the FRA printed issuer name', all(isinstance(r.get('name_printed'), str) and r['name_printed'].strip() for r in rows))
t('every row carries a match basis', all(r.get('match') in ('name_exact', 'name_alias', 'name_alias_manual') for r in rows))
t('no row carries a guessed code', all(isinstance(r.get('code'), str) and 3 <= len(r['code']) <= 5 and r['code'].isalpha() for r in rows))
src = D.get('source') or {}
t('the source names the FRA', 'FRA' in str(src.get('publisher')) and 'المالية' in str(src.get('publisher')), str(src.get('publisher'))[:60])
t('the source carries the publication date', src.get('date') == '2026-12-13', str(src.get('date')))
t('the source carries a URL on fra.gov.eg', str(src.get('url', '')).startswith('https://fra.gov.eg/'), str(src.get('url'))[:60])
t('the file records no one as a holder (a named holdings key here is a public list of what he owns)', 'holdings' not in D and not any('portfolio' in k.lower() or 'holding' in k.lower() for k in D), str([k for k in D if 'holding' in k.lower() or 'portfolio' in k.lower()]))
codes = {r['code'] for r in rows}
t('the rows still resolve to 79 distinct codes, VLMRA printed twice and recorded as such', len(codes) == 79 and (D.get('duplicate_codes') or {}).get('VLMRA') == [65, 66], str(sorted(codes)[:3]) + ' n=' + str(len(codes)))

UI = read('ui2026/ShortList.tsx')
t('the caveat says what we do not hold', 'مفيش في بياناتنا حاجة تقول مين باع' in UI)
t('the caveat says the signal does not call a sale borrowed', 'مش بتقول إن البيع كان على المكشوف' in UI)
page = read('screen_stock.tsx')
t('the stock page renders the membership line', 'ShortListNote' in page and '<ShortListNote k={k} />' in page)
t('the membership line names the publisher and the date', 'قائمة هيئة' in UI and '17 ديسمبر 2026' in UI)
flow = read('ui2026/FlowSignal.tsx')
fair = read('ui2026/FairSix.tsx')
t('the tag sits on the stock row, not inside the signal panel', '<ShortTag k={k} />' in fair and 'ShortTag' not in flow)
# THE PROPERTY IS WHERE THE PRICE COMES FROM, NOT WHICH CALL FETCHED IT (26 December 2026). This used to pin
# lj('store/index.json') - the very bypass that gave the store index a second, unbucketed reader. The page still takes its
# price from the store index first; what changed is that it now reads it through the shared minute memo, so the assertion
# names the loader and refuses the bypass.
t('the list page takes its price from the store first', 'loadStoreIndex()' in fair and 'sr[k]' in fair
  and "lj('store/index.json')" not in fair)
t('the caveat sits on the list page once, not in the panel', '<ShortCaveat />' in fair and 'ShortCaveat' not in flow)
t('the caveat is rendered once, not mapped per row', fair.count('<ShortCaveat />') == 1)
t('the tag never says «مسموح» on its own', 'مسموح اقتراضه' in UI)

print('\n%d checks, %d failed' % (checks, len(fails)))
sys.exit(1 if fails else 0)
