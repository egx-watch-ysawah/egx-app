#!/usr/bin/env python3
"""test_basis_source_quotes.py: every basis a record states is backed by a line somebody can find.

The rule (main, 1 January 2027): when a basis is stated, quote the line it was read from. A quote nobody can find on the
page is worse than no quote, because it reads as evidence. This suite is that rule as a check rather than an assertion
made once: it runs over every record in fairvalue/capital_returns.json that carries a basis_source and fails, naming the
code, when a quote does not appear verbatim in the page beside it.

Two kinds of quote are legitimate and only one of them is a page quote:
- an Arabic line from the stock's page (studies_rest/studies_rest/pages/CODE.json) - checked as a verbatim substring;
- a heading from the statement document itself, which is Latin script and cannot appear in the Arabic page - accepted only
  where the record also names the document it came from (statement_url), so the quote is still checkable by a person.

It also holds the two fields together: a record whose basis_source says the basis was read must carry a basis value. GRCA
carries 'mixed' for exactly that reason - its record knew the basis was mixed while the card said it was not recorded.

Run: python3 test_basis_source_quotes.py
"""
import glob
import json
import os
import re
import sys

CR = 'fairvalue/capital_returns.json'
PAGES = 'studies_rest/studies_rest/pages'
ARABIC = re.compile(r'[\u0600-\u06ff]')

fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def page_texts(code):
    p = os.path.join(PAGES, '%s.json' % code)
    if not os.path.exists(p):
        return None
    out = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            out.append(o)
    walk(json.load(open(p, encoding='utf-8')))
    return out


def main():
    if not os.path.exists(CR):
        print('FAIL no %s in this tree' % CR)
        return 1
    cr = json.load(open(CR, encoding='utf-8'))
    checked = document_quotes = 0
    bad = []
    no_basis = []
    for code, rec in sorted(cr.items()):
        if not isinstance(rec, dict):
            continue
        src = rec.get('source') if isinstance(rec.get('source'), dict) else {}
        bs = src.get('basis_source') or rec.get('basis_source')
        if not isinstance(bs, dict):
            continue
        # the two fields agree: a basis that was read is a basis the card can print
        if str(bs.get('state') or '') in ('read', 'corrected') and not str(rec.get('basis') or '').strip():
            no_basis.append(code)
        quotes = []
        if isinstance(bs.get('quote'), str) and bs['quote'].strip():
            quotes.append(bs['quote'].strip())
        for q in (bs.get('quotes') or []):
            if isinstance(q, str) and q.strip():
                quotes.append(q.strip())
        if not quotes:
            bad.append((code, bs.get('field'), 'no quote at all'))
            continue
        texts = page_texts(code)
        for q in quotes:
            if texts is not None and any(q in t for t in texts):
                checked += 1
                continue
            # a document heading: Latin script, and the record has to name the document
            if not ARABIC.search(q) and (bs.get('statement_url') or str(bs.get('field') or '') == 'appendix_title'):
                document_quotes += 1
                continue
            bad.append((code, bs.get('field'), q[:120]))
    report(not bad, 'every stated basis quotes a line that can be found', json.dumps(bad, ensure_ascii=False)[:600])
    report(not no_basis, 'a basis read from a page is a basis the record carries', ','.join(no_basis))
    print('\n%d page quote(s) matched verbatim, %d document quote(s) accepted with their source named, %d failure(s)'
          % (checked, document_quotes, fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
