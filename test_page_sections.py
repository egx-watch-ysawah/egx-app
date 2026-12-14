#!/usr/bin/env python3
"""test_page_sections.py: a ready page must not silently lose a section that its peers carry.

On 14 Dec 2026 two ready pages (MTIE, QNBE) had no financial_tab key at all. The renderer returns null when the key is
missing, so the مالي tab drew nothing where every other page draws «أرقام القوائم», and nothing on the page said why.
Nobody noticed because no check looked at the shape of a page, only at whether it existed.

What this test does
 - reads pages/index.json "ready" and each ready page file
 - derives the section keys from the pages themselves: a key carried by >= 99% of ready pages is a section its peers
   have, so a page without it is an exception that has to be visible
 - FAILS, naming the code and the key, when a page is missing a section key that has a note escape
   (NOTE_SECTIONS) and does not carry that note
 - WARNS, naming the code and the key, for every other derived section absence. Those are not failures yet: some are by
   design (a bank has no current-ratio line) and each needs its own sentence before it can gate a publish. They are
   printed on every run so they cannot be forgotten.

Files are read as utf-8-sig, like a browser does, so a BOM does not fail the build.
Stdlib only. Usage: python3 test_page_sections.py [root]   (exit 0 pass, 1 fail)"""
import json, os, sys, collections

ROOT = ([a for a in sys.argv[1:] if not a.startswith('--')] or [os.path.dirname(os.path.abspath(__file__))])[0]
P = os.path.join(ROOT, 'studies_rest/studies_rest/pages')
SHARE = 0.99
# Sections whose renderer reads <key>_note_ar when the section itself is absent, so a missing one can be explained on
# the page. finblock.tsx FinTabBlock is the renderer for financial_tab.
NOTE_SECTIONS = {'financial_tab'}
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
        if k in NOTE_SECTIONS and note not in pages[c]:
            errs.append('%s has no %s and no %s: the section draws nothing and the page does not say why' % (c, k, note))
        elif k not in NOTE_SECTIONS:
            warns.append('%s has no %s (%d of %d ready pages carry it)' % (c, k, carried[k], n))

for w in warns:
    print('WARN ' + w)
if errs:
    print('FAIL ' + '\nFAIL '.join(errs))
    print('FAIL page sections: %d missing section key(s) that peers carry with no note on the page' % len(errs))
    sys.exit(1)
print('PASS page sections: %d ready pages, %d derived section keys (%s), no unexplained gap in a noted section'
      % (n, len(sections), ', '.join(sections)))
