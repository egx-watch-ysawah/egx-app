#!/usr/bin/env python3
# one-off: turned the printed price-session dates in card_templates.json into {price_date:0} slots so they follow the price date. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""template_date_slot.py: the session date printed next to a price slot in card_templates.json becomes a {price_date:0} slot, so it follows the card's price date (Arabic "1 ديسمبر 2026").
Only price-session dates change; dates of filings, peer data, dividends and year-ends stay. Usage: python3 scripts/template_date_slot.py <root>"""
import json, sys
root = sys.argv[1]; p = f'{root}/fairvalue/card_templates.json'; T = json.load(open(p, encoding='utf8'))
S = '{price_date:0}'
EDITS = {  # code: [(field, index or None, old, new)]
 'CCAP': [('method_ar', None, 'لجلسة 26 نوفمبر 2026', 'لجلسة ' + S)],
 'CRST': [('lines_ar', 3, 'بتاريخ 26 نوفمبر 2026، وحجم', 'بتاريخ ' + S + '، وحجم')],
 'DTPP': [('headline_ar', None, '(30 نوفمبر 2026)', '(' + S + ')'), ('lines_ar', 3, '(30 نوفمبر 2026)', '(' + S + ')'), ('lines_ar', 5, '(30 نوفمبر 2026)', '(' + S + ')')],
 'FIRE': [('method_ar', None, 'من جلسة 26 نوفمبر 2026', 'من جلسة ' + S)],
 'GRCA': [('lines_ar', 0, 'سوق 26 نوفمبر 2026', 'سوق ' + S)],
 'GTWL': [('lines_ar', 5, 'مرة منها (26 نوفمبر)', 'مرة منها (' + S + ')')],
 'MEPA': [('lines_ar', 2, '(30 نوفمبر 2026)', '(' + S + ')'), ('lines_ar', 3, 'طبعة TradingView ليوم 30 نوفمبر 2026', 'طبعة TradingView ليوم ' + S)],
 'PRCL': [('lines_ar', 5, 'على إغلاق 26 نوفمبر 2026', 'على إغلاق ' + S)],
 'UNIP': [('lines_ar', 2, '(30 نوفمبر 2026)', '(' + S + ')')],
}
n = 0
for code, es in EDITS.items():
    f = T['rows'][code]['fields']
    for field, idx, old, new in es:
        tgt = f[field]
        if idx is None:
            assert tgt.count(old) == 1, (code, field); f[field] = tgt.replace(old, new)
        else:
            assert tgt[idx].count(old) == 1, (code, field, idx); tgt[idx] = tgt[idx].replace(old, new)
        n += 1
T['slots']['price_date'] = 'price_date of the card (store close date), printed as "D month 2026"'
open(p, 'w', encoding='utf8').write(json.dumps(T, ensure_ascii=False, indent=1))
print(n, 'edits')
