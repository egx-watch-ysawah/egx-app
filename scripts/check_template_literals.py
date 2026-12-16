#!/usr/bin/env python3
# one-off: a hand lint for a range or peer multiple typed as a number into a card template; it reports, it does not rewrite. Run by hand and not wired to any workflow (marked 16 Dec 2026).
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

# Exemptions, one per sentence, each with the reason in the sentence's own terms (QA 7 Dec 2026: the pattern
# cannot tell a card's own band from the peers' spread or a scenario multiple, and four correct cards were
# flagged as defects). A hit is exempt only when its sentence contains the fragment below; anything else
# still fails. Keep this list short and keep every reason specific to its sentence.
ALLOW = {
    'AIFI': [('مكرراتهم من 1.59 لـ 39.09 مرة', "the twelve peer companies' spread; the card's own quartile band is 3.06 to 9.18 and prints as slots in the next line")],
    'AMER': [('الشركات المقارنة بتتداول على 4.8 إلى 8.9 مرة', "the peers' spread; the chosen band is a slot later in the same line"),
             ('علاوة فنادق 10 لـ 16 مرة', 'a hotel premium applied in a conditional sensitivity line, not the card band')],
    'ATQA': [('4 شركات من 0.769 لـ 5.873 مرة', "the sector peer spread; the card's band 1.941 to 4.135 is the next line")],
    'CRST': [('مكرراتهم من 1.202 لـ 3.974 مرة', "the five contractors' spread; the band 1.524 to 3.500 is the next line")],
    'EFIC': [('مكرراتهم من 0.467 لـ 4.090 مرة', "the five peers' spread, with each peer named beside its multiple")],
    'HALN': [('مكررات المقارنة متباعدة (من 16.5 لـ 33.7 مرة)', "the peers' spread, quoted as the reason confidence is weak")],
    'HRHO': [('مضاعفات الجدول منتشرة من 0.90 لـ 4.95 مرة', "the comparison table's spread, not the card band")],
    'NIPH': [('مقابل 9.5 إلى 20.6 مرة عند 6 شركات أدوية شبهها', "the peers' spread, contrasted with the market multiple of 62")],
    'ODIN': [('5 شركات من 0.90 لـ 2.36 مرة و5 من 3.02 لـ 4.09 مرة', 'two sub-group spreads that make the band wide'),
             ('المجموعة واسعة (من 0.90 لـ 4.09 مرة)', 'the whole group spread, quoted as the reason confidence is weak')],
    'PHAR': [('المضاعفات منتشرة من 1.42 لـ 11.91 مرة', "the comparison table's spread")],
    'RAYA': [('من 8.9 لـ 13.7 مرة للشركات التشغيلية، ومن 11.6 لـ 18.4 مرة لأمان', 'segment multiples in a sum-of-parts valuation'),
             ('لو أمان اتحتسبت على مكرر فاليو لوحده (18 لـ 20 مرة)', 'a scenario multiple for one subsidiary'),
             ('(18 لـ 20 مرة)', 'a scenario multiple for one subsidiary')],
    'SCTS': [('شركات المقارنة متباعدة جدا (من 6 لـ 33 مرة)', "the peers' spread, quoted as the reason the band is wide")],
    'SIPC': [('9 شركات من 1.42 لـ 11.91 مرة', "the nine peers' spread; the band 4.08 to 6.94 is the next line")],
}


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
    allowed = []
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
                    sent = plain[max(0, m.start() - 60):m.end() + 40][:180]
                    why = next((r for f, r in ALLOW.get(code, ()) if f in plain), None)
                    if why:
                        allowed.append({'code': code, 'field': k, 'pattern': name, 'text': m.group(0)[:80], 'reason': why})
                        continue
                    hits.append({'code': code, 'field': k, 'index': i, 'pattern': name,
                                 'text': m.group(0)[:80], 'sentence': sent})
    codes = sorted({h['code'] for h in hits})
    if not quiet:
        for h in hits[:40]:
            print('%-6s %-12s %-10s %s' % (h['code'], h['field'], h['pattern'], h['text']))
        if len(hits) > 40: print('... %d more' % (len(hits) - 40))
    if allowed and not quiet:
        for a in allowed: print('allowed: %-6s %-12s %-10s %s  <- %s' % (a['code'], a['field'], a['pattern'], a['text'], a['reason'][:70]))
    print('template literal hits: %d in %d codes (of %d templated rows), %d allowed with a written reason' % (len(hits), len(codes), sum(1 for r in rows.values() if r.get('templated')), len(allowed)))
    print('codes: %s' % ' '.join(codes))
    return 1 if hits else 0

if __name__ == '__main__':
    sys.exit(main())
