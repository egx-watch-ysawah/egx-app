#!/usr/bin/env python3
"""one-off: builds fairvalue/short_sellable.json from the FRA list of 13 December 2026; run by hand once, on 15
December 2026, and not wired to any workflow. Kept as a script so the mapping is reproducible.

The list is 80 securities the FRA approved for lending under the short-selling mechanism from 17 December 2026. The FRA
release prints issuer NAMES, not tickers, so every code here is a name match and is recorded as one, with the name it
matched on. A name that cannot be tied to a code with confidence keeps its printed name and a null code rather than a
guess, because a wrong code would put a flag on the wrong stock.
"""

import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINES = '/tmp/mub_lines.txt'

FRA_URL = ('https://fra.gov.eg/fra_news/%d8%aa%d8%ad%d8%af%d9%8a%d8%af-80-%d9%88%d8%b1%d9%82%d8%a9-%d9%85%d8%a7'
           '%d9%84%d9%8a%d8%a9-%d9%85%d9%86-%d9%85%d8%a4%d8%b4%d8%b1-egx100-%d9%85%d8%b3%d9%85%d9%88%d8%ad-%d8%a8'
           '%d8%a5%d9%82%d8%b1%d8%a7/')
MUB_URL = 'https://www.mubasher.info/news/21592639/'

# Names the repo holds under a different wording from the FRA print, resolved by hand and recorded with the reason.
# Each one is a judgment, so each carries its note into the file rather than living only in a commit message.
MANUAL = {
    'أوراسكوم للاستثمار القابضة': ('OIH', 'اوراسكوم للاتصالات والاعلام والتكنولوجيا',
                                  'same issuer under its older corporate name; the only Orascom investment vehicle in the tree'),
    'أوراسكوم كونستراكشون بي ال سي': ('ORAS', 'اوراسكوم كونستراكشون ليميتد',
                                     'same issuer; "بي ال سي" and "ليميتد" are both plc'),
    'النيل للأدوية والصناعات الكيماوية - النيل': ('NIPH', 'النيل للأدوية', 'short name on the FRA line matches the repo name'),
    'القلعة للاستثمارات المالية': ('CCAP', 'القلعة القابضة',
                                  'Qalaa Holdings; the repo carries the current short name, the FRA the full legal one'),
    'جى بى كوربوريشن': ('GBCO', 'جي بي اوتو', 'GB Corp, formerly GB Auto; same ticker'),
    'إم.إم جروب للصناعة والتجارة العالمية': ('MTIE', 'إم تي أي',
        'the issuer\'s own consolidated interim statements for the period ended 30 September 2026 print "MM Group for '
        'Industry and International Trade (S.A.E)" and are filed under MTIE.CA '
        '(foudalens.com/disclosures/MTIE.CA/financial_statement/2026-11-16_298015_1.pdf); the FRA line is that legal '
        'name and our tree holds the short name'),
}


def norm(s):
    s = unicodedata.normalize('NFKD', s)
    s = re.sub('[\u064B-\u0652\u0640\u200b-\u200f\u2060\u00a0\u2000-\u200a\ufeff]', '', s)
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ى', 'ي'), ('ة', 'ه')):
        s = s.replace(a, b)
    s = re.sub(r'[^\w\u0621-\u064A ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip().lower()


def squash(s):
    return s.replace(' ', '')


def name_index():
    """squashed-normalized name -> (code, name as the repo writes it); dropped when two codes share a name."""
    names = {}

    def add(nm, code):
        if not nm or not code:
            return
        names.setdefault(squash(norm(nm)), set()).add((code, nm))

    for code, nm in (json.load(open(os.path.join(ROOT, 'fairvalue/company_names.json'), encoding='utf-8')) or {}).items():
        add(nm, code)
    for code, row in (json.load(open(os.path.join(ROOT, 'store/index.json'), encoding='utf-8'))['rows'] or {}).items():
        add((row or {}).get('name'), code)
    for p in os.listdir(os.path.join(ROOT, 'studies_rest/studies_rest/pb')):
        if not p.endswith('.json'):
            continue
        d = json.load(open(os.path.join(ROOT, 'studies_rest/studies_rest/pb', p), encoding='utf-8'))
        add(d.get('name_ar'), d.get('code') or p[:-5])
    out = {}
    for k, pairs in names.items():
        codes = {c for c, _ in pairs}
        if len(codes) == 1:
            out[k] = (next(iter(codes)), min((n for _, n in pairs), key=len))
    return out


def main():
    lines = [l.strip().lstrip('-– ').strip() for l in open(LINES, encoding='utf-8') if l.strip()]
    exact = name_index()
    rows = []
    for i, printed in enumerate(lines, 1):
        segments = [printed]
        if ' - ' in printed:
            segments.append(printed.split(' - ')[-1])
        exact_hits, alias_hits = [], []
        for seg in segments:
            ns = squash(norm(seg))
            if ns in exact:
                exact_hits.append((len(ns), exact[ns]))
                continue
            for rk, (code, rn) in exact.items():
                if len(rk) < 4:
                    continue
                if rk in ns or ns in rk:
                    alias_hits.append((len(rk), (code, rn)))
        hit = None
        kind = None
        if exact_hits:
            exact_hits.sort(reverse=True)
            if len(exact_hits) == 1 or exact_hits[0][0] > exact_hits[1][0]:
                hit, kind = exact_hits[0][1], 'name_exact'
        if hit is None and alias_hits:
            alias_hits.sort(reverse=True)
            if len(alias_hits) == 1 or alias_hits[0][0] > alias_hits[1][0]:
                hit, kind = alias_hits[0][1], 'name_alias'
        row = {'n': i, 'name_printed': printed, 'code': None, 'match': 'unresolved', 'matched_on': None}
        if hit:
            row.update({'code': hit[0], 'match': kind, 'matched_on': hit[1]})
        elif printed in MANUAL:
            code, matched_on, note = MANUAL[printed]
            row.update({'code': code, 'match': 'name_alias_manual', 'matched_on': matched_on, 'note': note})
        rows.append(row)

    codes = [r['code'] for r in rows if r['code']]
    unresolved = [r for r in rows if not r['code']]
    doc = {
        'schema': 1,
        'what': 'The 80 securities the FRA approved for lending under the short-selling mechanism from Thursday 17 December 2026.',
        'source': {
            'publisher': 'FRA (الهيئة العامة للرقابة المالية)',
            'title': 'تحديد 80 ورقة مالية من مؤشر EGX100 مسموح بإقراضها.. استعدادًا لإطلاق "الشورت سيلينج" رسميًا في 17 ديسمبر',
            'date': '2026-12-13',
            'url': FRA_URL,
            'kind': 'FRA announcement of the EGX Board decision, not the Board decision itself',
            'caveat': ('This is the FRA publication announcing that it approved the EGX Board\'s list. The Board decision '
                       'itself is not the document read here, so the file cites the FRA release and says so.'),
        },
        'segmentation_source': {
            'url': MUB_URL,
            'why': ('The FRA release prints the 80 names in one dash-separated paragraph, so the boundaries between '
                    'entries are ambiguous where a company prints both a full name and a short one. This second source '
                    'prints the same 80 as separate lines, which fixes the boundaries.'),
        },
        'matching': {
            'how': ('Issuer name to ticker, against fairvalue/company_names.json, store/index.json names and the pb cards\' '
                    'name_ar, normalized (hamza, ya, ta-marbuta folded; diacritics and bidi marks stripped).'),
            'caveat': ('The list prints issuer names, not tickers. Every code is a name match and records the name it '
                       'matched on. An entry whose name cannot be tied to a code with confidence keeps a null code '
                       'rather than a guess, because a wrong code would flag the wrong stock.'),
            'matched': len(codes),
            'unresolved': len(unresolved),
            'manual': sorted(MANUAL),
        },
        'duplicate_codes': {c: [r['n'] for r in rows if r['code'] == c] for c in
                            {r['code'] for r in rows if r['code'] and [x['code'] for x in rows].count(r['code']) > 1}},
        'holdings': {r['code']: r['n'] for r in rows if r['code'] in
                     ('HRHO', 'UNIP', 'BONY', 'PHAR', 'ORHD', 'MASR')},
        'rows': rows,
    }
    out = os.path.join(ROOT, 'fairvalue/short_sellable.json')
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print('wrote %s: %d rows, %d matched, %d unresolved' % (out, len(rows), len(codes), len(unresolved)))
    print('holdings:', doc['holdings'])
    for r in unresolved:
        print('  unresolved:', r['n'], r['name_printed'])


if __name__ == '__main__':
    main()
