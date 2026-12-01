#!/usr/bin/env python3
"""template_ratio_literals.py: a price multiple printed as a number next to a price slot goes stale with the next price
(MEPA printed 4.03 on the book value for a price that is 3.80 times book). This turns those literals into slots ({x_vs:N:BASE}, price / the book value or earnings per share the template already records). Idempotent. Run once on card_templates.json, then pb_reprice.py.
Usage: python3 scripts/template_ratio_literals.py <root>"""
import json, sys
root = sys.argv[1]; p = f'{root}/fairvalue/card_templates.json'; T = json.load(open(p, encoding='utf8')); raw = open(p, encoding='utf8').read()
E = {  # code: (field, index, old text, new text, slot counts added)
 'MEPA': ('lines_ar', 'يعني 4.03 على القيمة الدفترية', 'يعني {x_vs:2:0.3497} على القيمة الدفترية', {'x_vs': 1}),
 'UNIP': ('lines_ar', 'يعني 1.51 على القيمة الدفترية', 'يعني {x_vs:2:0.2156} على القيمة الدفترية', {'x_vs': 1}),
 'DTPP': ('lines_ar', 'يعني حوالي 8.2 على الربح المحوّل لسنة، وحوالي 4.4 على القيمة الدفترية 13.48', 'يعني حوالي {x_vs:1:7.2388} على الربح المحوّل لسنة، وحوالي {x_vs:1:13.48} على القيمة الدفترية 13.48', {'x_vs': 2}),
}
n = 0
for code, (k, old, new, add) in E.items():
    r = T['rows'][code]; L = r['fields'][k]
    for i, x in enumerate(L):
        if old in x:
            L[i] = x.replace(old, new); n += 1
            for s, c in add.items(): r['slots_used'][s] = r['slots_used'].get(s, 0) + c
json.dump(T, open(p, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
if raw.endswith('\n') is False and open(p, encoding='utf8').read().endswith('\n'): pass
print('changed', n)
