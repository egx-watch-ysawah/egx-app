#!/usr/bin/env python3
"""nr_price_fix.py: move the recorded price on plain no-range pb cards to the store close of 2026-12-01 (provisional, TradingView). Wording is unchanged:
only the price figure and a date written in the text change. A card is skipped (and listed) if the old price still appears after the swap or the store close is not a 2026-12-01 bar.
Usage: python3 scripts/nr_price_fix.py <root>"""
import json, re, sys
root = sys.argv[1]; I = json.load(open(f'{root}/store/index.json'))['rows']
CODES = 'MOSC RAKT RUBX FIRE DGTZ TYCN AIH APSW CERA CSAG DSCW EGREF EGTS EPCO IFAP OIH PRCL SPIN TWSA'.split()
DT = '1 ديسمبر 2026'; skipped = []; moved = []
def fmt(x, ref):   # same decimals as the old figure when it was printed with trailing zero (7.50)
    return x
for code in CODES:
    f = f'{root}/studies_rest/studies_rest/pb/{code}.json'; d = json.load(open(f, encoding='utf-8')); r = I.get(code) or {}
    if r.get('date') != '2026-12-01' or d['status'] not in ('no_range', 'recorded_point'): skipped.append((code, 'store/status')); continue
    old, p = d['price'], r['close']
    if old == p and d['price_date'] == '2026-12-01': continue
    pat = re.compile(r'(?<![\d.])' + re.escape(('%.2f' % old) if re.search(r'%s0\b' % re.escape(str(old)), json.dumps(d, ensure_ascii=False)) and False else str(old)) + r'(?![\d])')
    oldd = d['price_date']; day = int(oldd[-2:]); odt = '%d نوفمبر 2026' % day
    new = dict(d); fields = []
    sw = lambda v: pat.sub(str(p), v).replace(odt, DT)
    for k, v in d.items():
        if isinstance(v, str) and (pat.search(v) or odt in v):
            nv = sw(v)
            if nv != v: new[k] = nv; fields.append(k)
        elif isinstance(v, list) and v and all(isinstance(x, str) for x in v) and any(pat.search(x) or odt in x for x in v):
            new[k] = [sw(x) for x in v]; fields.append(k)
    new['price'] = p; new['price_date'] = '2026-12-01'
    if new.get('as_of') == oldd: new['as_of'] = '2026-12-01'   # a recorded-point card is as of its price session
    txt = json.dumps({k: v for k, v in new.items() if isinstance(v, (str, list))}, ensure_ascii=False)
    if re.search(r'(?<![\d.])' + re.escape(str(old)) + r'(?![\d])', txt) and str(old) not in str(p): skipped.append((code, 'old price still in text')); continue
    open(f, 'w', encoding='utf-8').write(json.dumps(new, ensure_ascii=False, indent=2) + '\n'); moved.append((code, old, p, fields))
print('moved', len(moved)); [print(m) for m in moved]; print('skipped', skipped)
# flag: these cards now show a TradingView close, so the ranges.json row carries price_provisional (format kept: compact + newline); counts recounted
rp = f'{root}/fairvalue/ranges.json'; raw = open(rp, encoding='utf8').read(); R = json.loads(raw)
for code in CODES:
    if (I.get(code) or {}).get('date') == '2026-12-01' and not any(x[0] == code for x in skipped): R['rows'][code]['price_provisional'] = True
R['counts']['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional'))
open(rp, 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if raw.endswith('\n') else ''))
print('ranges price_provisional', R['counts']['price_provisional'])
