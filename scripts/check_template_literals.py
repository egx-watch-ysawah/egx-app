#!/usr/bin/env python3
"""check_template_literals.py: fail when a card template prints a range or a peer multiple as a typed number.

A template that carries a literal keeps the old figure when the range moves (QA 7 Dec 2026: AMER printed 1.15 to 1.62
against a 1.2 to 1.44 range; MOED, VERT and RKAZ the same). The fix is a slot resolved from the card's own data at
render ({low:2}/{high:2} for the range, {mlow:1}/{mhigh:1} for the multiples). This lint is what stops the next
template being written with a number typed into the sentence. It reports, it does not rewrite.

Exit 1 when any hit is found. Usage: python3 scripts/check_template_literals.py [--root DIR] [--quiet]
"""
import json, re, sys, glob, os

PATTERNS = [
    ('range_paren', re.compile(r'\(([\d.,]+)\s*(?:إلى|لـ)\s*([\d.,]+)\)')),
    ('range_pick', re.compile(r'(?:النطاق المختار|النطاق التقريبي)\s*(?:من\s*)?([\d.,]+)\s*(?:إلى|لـ)\s*([\d.,]+)(?!\s*\))')),
    ('mult_band', re.compile(r'مكرر[^.]{0,40}?(?:من\s+)([\d.,]+)(\s*(?:إلى|لـ)\s*)([\d.,]+)(\s*مرة)')),
    ('mult_band2', re.compile(r'([\d.,]+)\s*(?:إلى|لـ)\s*([\d.,]+)\s*مرة')),
]
FIELDS = ('headline_ar', 'method_ar', 'confidence_ar', 'band_edge_ar', 'no_range_reason_ar')

def strip_slots(t):
    return re.sub(r'\{[a-z_]+:\d+c?(?::[\w.]+)?(?::[\w.]+)?\}', ' ', t)

def main():
    root = '.'
    args = sys.argv[1:]
    if '--root' in args: root = args[args.index('--root') + 1]
    quiet = '--quiet' in args
    T = json.load(open(f'{root}/fairvalue/card_templates.json', encoding='utf-8'))
    rows = T.get('rows') or {}
    hits = []
    for code, r in sorted(rows.items()):
        if not r.get('templated') or not r.get('fields'): continue
        d = {}
        p = f'{root}/studies_rest/studies_rest/pb/{code}.json'
        if os.path.exists(p):
            try: d = json.load(open(p, encoding='utf-8'))
            except Exception: d = {}
        if not (d.get('range') or {}).get('high'): continue      # the lint only judges a code that has a range
        texts = []
        for k in FIELDS:
            v = r['fields'].get(k)
            if isinstance(v, str): texts.append((k, None, v))
        if isinstance(r['fields'].get('lines_ar'), list):
            for i, v in enumerate(r['fields']['lines_ar']):
                if isinstance(v, str): texts.append(('lines_ar', i, v))
        for k, i, t in texts:
            plain = strip_slots(t)
            for name, rx in PATTERNS:
                for m in rx.finditer(plain):
                    hits.append({'code': code, 'field': k, 'index': i, 'pattern': name,
                                 'text': m.group(0)[:80], 'sentence': plain[max(0, m.start() - 60):m.end() + 40][:180]})
    codes = sorted({h['code'] for h in hits})
    if not quiet:
        for h in hits[:40]:
            print('%-6s %-12s %-10s %s' % (h['code'], h['field'], h['pattern'], h['text']))
        if len(hits) > 40: print('... %d more' % (len(hits) - 40))
    print('template literal hits: %d in %d codes (of %d templated rows)' % (len(hits), len(codes), sum(1 for r in rows.values() if r.get('templated'))))
    print('codes: %s' % ' '.join(codes))
    return 1 if hits else 0

if __name__ == '__main__':
    sys.exit(main())
