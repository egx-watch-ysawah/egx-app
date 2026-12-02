#!/usr/bin/env python3
"""slim_regen.py: refresh fairvalue/ranges_slim.json from the pb cards and ranges.json. Starts from the live slim file and changes only values: every key already in a slim row is copied from its pb card;
price_provisional and direction_withheld come from the ranges.json row when it has them. Format kept: one line, ensure_ascii False, trailing newline.
Usage: python3 scripts/slim_regen.py <root>"""
import json, sys
root = sys.argv[1]; p = f'{root}/fairvalue/ranges_slim.json'; raw = open(p, encoding='utf8').read(); S = json.loads(raw)
R = json.load(open(f'{root}/fairvalue/ranges.json'))['rows']; n = 0
for code, s in S['rows'].items():
    d = json.load(open(f'{root}/studies_rest/studies_rest/pb/{code}.json', encoding='utf-8')); before = json.dumps(s, ensure_ascii=False, sort_keys=True)
    for k in ('price_provisional', 'direction_withheld', 'price_unconfirmed'):
        if k in R[code]: s[k] = R[code][k]
        elif k in ('price_unconfirmed', 'direction_withheld'): s.pop(k, None)   # a flag that lapsed on the ranges.json row must lapse in slim too (2 Dec 2026: KABO, SCTS stayed True)
    for k in list(s):
        if k in ('price_provisional', 'direction_withheld', 'price_unconfirmed'): continue
        elif k in d and (k != 'as_of' or (d.get('status') in ('no_range', 'recorded_point') and d.get('as_of') == d.get('price_date'))): s[k] = d[k]
    n += before != json.dumps(s, ensure_ascii=False, sort_keys=True)
open(p, 'w', encoding='utf8').write(json.dumps(S, ensure_ascii=False) + '\n')
print('rows changed', n)
