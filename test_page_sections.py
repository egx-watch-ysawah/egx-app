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
import json, os, sys, collections, importlib.util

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

# --- valuation_method: every ready page names the method that built it, or sits on the refusal list ---
# Added 19 December 2026, after a day spent trying to work out from the served pages which stocks carry the
# bank method. The page cannot answer that from its prose, and book_value and the treasury sentence both
# misfire (EAST carries T-bill income; 34 pages carry a bills block, most of them not banks). The method is
# recorded where it is decided - the pb card's basis - and the page now says it in one key. A page whose
# card names no known method is not guessed at: it is listed in VALUATION_METHOD_UNMAPPED.json with its
# basis quoted, and that list is the inventory waiting on a ruling.
_spec = importlib.util.spec_from_file_location('study_page_build', os.path.join(ROOT, 'scripts/study_page_build.py'))
_spb = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_spb)
# THE QUEUE HAS THREE SECTIONS, AND A PAGE WAITING ON A WRITE IS NOT AN ERROR (main, 1 January 2027). The file used to
# carry one list and one reason for all 216 entries. It now separates the pages whose basis names a family the method is
# known from (pending_write: the page does not state it yet, and the specs that would rebuild these pages are not in this
# repository), the pages whose basis is not a valuation at all (not_a_method), and the rest (refused). A page that states
# a method other than the one its basis derives is still an error: that is a contradiction, not a wait.
_unmapped_path = os.path.join(ROOT, 'VALUATION_METHOD_UNMAPPED.json')
_unmapped = set()
_pending = set()
if os.path.exists(_unmapped_path):
    _q = load(_unmapped_path)
    _unmapped = ({r['code'] for r in _q.get('refused', [])} | {r['code'] for r in _q.get('refusals', [])}
                 | {r['code'] for r in _q.get('not_a_method', [])})
    _pending = {r['code'] for r in _q.get('pending_write', [])}
method_errs = []
# THE QUEUE ON DISK IS CHECKED AGAINST THE CARDS, NOT TRUSTED (1 January 2027). The file was 13 days old and 66 of its
# 216 basis strings no longer matched the card they quote, so a page could sit in the queue for a reason that had stopped
# being true. scripts/valuation_method_queue.py is the generator, and this loads it the same way the builder is loaded:
# a generator nothing runs is a file that drifts, and the drift is invisible until somebody reads all 216 by hand.
try:
    _vmq_spec = importlib.util.spec_from_file_location('valuation_method_queue',
                                                       os.path.join(ROOT, 'scripts', 'valuation_method_queue.py'))
    _vmq = importlib.util.module_from_spec(_vmq_spec); _vmq_spec.loader.exec_module(_vmq)
    _fresh = _vmq.build(ROOT)
    if os.path.exists(_unmapped_path):
        for _k in ('pending_write', 'not_a_method', 'refused'):
            if (load(_unmapped_path).get(_k) or []) != _fresh[_k]:
                method_errs.append('VALUATION_METHOD_UNMAPPED.json section %r is not what scripts/valuation_method_queue.py '
                                   'would write: run it without --check' % _k)
                break
except Exception as _e:
    method_errs.append('the queue generator did not run: %s' % _e)
for c in sorted(ready):
    card = os.path.join(ROOT, 'studies_rest/studies_rest/pb', c + '.json')
    basis = str(load(card).get('basis') or '') if os.path.exists(card) else ''
    want = _spb.derive_valuation_method(basis)
    got = pages[c].get('valuation_method')
    if want is None:
        if c not in _unmapped:
            method_errs.append('%s: its card names no known method and the page is not on the refusal list' % c)
    elif got != want and not (c in _pending and not got):
        # THE PENDING EXEMPTION IS ONLY FOR A PAGE THAT STATES NOTHING. A page on the queue that states a DIFFERENT
        # method than its basis derives is a contradiction, not a wait, and the first version of this line let it pass.
        method_errs.append('%s: the card says %s, the page says %r' % (c, want, got))
if method_errs:
    errs += method_errs

for w in warns:
    print('WARN ' + w)
if errs:
    print('FAIL ' + '\nFAIL '.join(errs))
    print('FAIL page sections: %d missing section key(s) that peers carry with no note on the page' % len(errs))
    sys.exit(1)
print('PASS page sections: %d ready pages, %d derived section keys (%s), no unexplained gap; '
      'valuation_method: %d pages name a method, %d pending a page write, %d refused or not a method'
      % (n, len(sections), ', '.join(sections),
         sum(1 for c in ready if pages[c].get('valuation_method')), len(_pending), len(_unmapped)))
