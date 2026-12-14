#!/usr/bin/env python3
"""test_page_sections.py: a ready page must not silently lose a section that its peers carry.

On 14 Dec 2026 two ready pages (MTIE, QNBE) had no financial_tab key at all. The renderer returns null when the key is
missing, so the مالي tab drew nothing where every other page draws «أرقام القوائم», and nothing on the page said why.
Nobody noticed because no check looked at the shape of a page, only at whether it existed.

What this test does
 - reads pages/index.json "ready" and each ready page file
 - derives the section keys from the pages themselves: a key carried by >= 99% of ready pages is a section its peers
   have, so a page without it is an exception that has to be visible
 - FAILS, naming the code and the key, when a ready page is missing a derived section key. A missing section either
   carries its own sentence on the page (NOTE_SECTIONS, e.g. financial_tab_note_ar) or is listed in EXEMPT with the
   reason written down, so nothing is tolerated silently.
 - On 14 Dec 2026 the six absences the first version printed as warnings were settled case by case: CIEB and QNBE got
   liquidity_ar and external_coverage_line_ar sentences (no shareholder-structure disclosure read, so no free-float
   figure; no published opinion collected for them), MTIE got statements_period_ar. AJWA's fin_items_ar is the one
   exemption below, and its reason is written rather than inferred.

Files are read as utf-8-sig, like a browser does, so a BOM does not fail the build.
Stdlib only. Usage: python3 test_page_sections.py [root]   (exit 0 pass, 1 fail)"""
import json, os, sys, collections

ROOT = ([a for a in sys.argv[1:] if not a.startswith('--')] or [os.path.dirname(os.path.abspath(__file__))])[0]
P = os.path.join(ROOT, 'studies_rest/studies_rest/pages')
SHARE = 0.99
# Sections whose renderer reads <key>_note_ar when the section itself is absent, so a missing one can be explained on
# the page. finblock.tsx FinTabBlock is the renderer for financial_tab.
NOTE_SECTIONS = {'financial_tab'}
# (code, key): an absence that is settled and written down, not tolerated. Anything not listed here fails.
EXEMPT = {
    ('AJWA', 'fin_items_ar'): 'AJWA carries no fin_items_ar: its 2025 consolidated statements were never published (its '
                              'own tag and statements_line_date_ar say so, and the page reads the 9M2025 statements), and '
                              'the line-by-line items for that year have not been authored from the printed statements '
                              'yet. Its numbers are in financial_tab; the items wait for a read of the 9M2025 '
                              'statements rather than a paraphrase. Recorded 14 Dec 2026.',
}
load = lambda f: json.load(open(f, encoding='utf-8-sig'))

try:
    ready = load(os.path.join(P, 'index.json'))['ready']
    assert isinstance(ready, list) and ready
except Exception as e:
    print('FAIL index.json unreadable or has no "ready" list: %s' % type(e).__name__)
    sys.exit(1)

pages, bad = {}, []
for c in ready:
    try:
        d = load(os.path.join(P, c + '.json'))
        pages[c] = d['stocks'][c]
    except Exception as e:
        bad.append('%s: page file unreadable (%s)' % (c, type(e).__name__))
if bad:
    print('FAIL ' + '\nFAIL '.join(bad))
    sys.exit(1)

n = len(ready)
carried = collections.Counter()
for c, st in pages.items():
    for k in st:
        carried[k] += 1
sections = sorted(k for k, v in carried.items() if v >= SHARE * n and k != 'code')

errs, warns = [], []
for k in sections:
    for c in sorted(ready):
        if k in pages[c]:
            continue
        note = k + '_note_ar'
        if (c, k) in EXEMPT:
            warns.append('%s has no %s (%d of %d ready pages carry it): EXEMPT, %s'
                         % (c, k, carried[k], n, EXEMPT[(c, k)]))
        elif k in NOTE_SECTIONS and note not in pages[c]:
            errs.append('%s has no %s and no %s: the section draws nothing and the page does not say why' % (c, k, note))
        elif k in NOTE_SECTIONS:
            warns.append('%s has no %s (%d of %d ready pages carry it), explained by its %s' % (c, k, carried[k], n, note))
        else:
            errs.append('%s has no %s (%d of %d ready pages carry it) and no sentence on the page says why'
                        % (c, k, carried[k], n))

for w in warns:
    print('WARN ' + w)
if errs:
    print('FAIL ' + '\nFAIL '.join(errs))
    print('FAIL page sections: %d missing section key(s) that peers carry with no note on the page' % len(errs))
    sys.exit(1)
print('PASS page sections: %d ready pages, %d derived section keys (%s), no unexplained gap'
      % (n, len(sections), ', '.join(sections)))
