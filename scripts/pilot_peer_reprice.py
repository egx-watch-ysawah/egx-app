#!/usr/bin/env python3
"""pilot_peer_reprice.py: PILOT (one stock only). Recomputes the peer P/B multiples behind a fair-value range from the store close
after each final close, then rebuilds the band. Book value never moves: the range base stays on its filing date, and each peer's book value
per share is frozen in fairvalue/pilot_peer_bvps.json (made once from the peer's own stored book value, or from its printed price / printed P/B).
Per run: peer multiple = peer's store close / peer's frozen book value per share, rounded to 2 decimals (the card's printed precision);
band = interpolated quartiles at p x (n-1) over the n applied peers (the card's stated method); range = base x band multiple (ranges.json rule).
A peer with no newer close keeps its last multiple and its own date. A peer flagged price_unconfirmed keeps its last multiple.
Runs BEFORE ranges_reprice / pb_reprice in close-build step 5, so those re-render price, marker and templated text from the new band.
If the new range would put the price inside or above it, the pilot is skipped for that run (the card keeps its last band) and says so.
Usage: python3 scripts/pilot_peer_reprice.py [root] [--dry]   (stdout: one JSON summary)"""
import json, os, re, sys

PILOT = ['MASR']   # one stock only; nothing else is ever touched
BVPS_FILE = 'fairvalue/pilot_peer_bvps.json'
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def fmt_of(raw):
    lines = raw.split('\n')
    ind = None
    if len(lines) > 3:
        m = re.match(r'^( +)\S', lines[1])
        ind = len(m.group(1)) if m else None
    return {'indent': ind, 'nl': raw.endswith('\n'), 'ascii': not re.search(r'[^\x00-\x7f]', raw)}


def load(p):
    raw = open(p, encoding='utf-8').read()
    return json.loads(raw), fmt_of(raw)


def dump(p, o, f):
    s = json.dumps(o, ensure_ascii=f['ascii'], indent=f['indent'], separators=None if f['indent'] else (',', ':'))
    open(p, 'w', encoding='utf-8').write(s + ('\n' if f['nl'] else ''))


def quart(v, p):
    v = sorted(v); i = p * (len(v) - 1); lo = int(i); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def r4(x): return round(x + 1e-12, 4)
def r2(x): return round(x + 1e-12, 2)


def lit(x):
    s = repr(round(x, 4)); return s[:-2] if s.endswith('.0') else s


def run(root, dry=False):
    P = lambda *a: os.path.join(root, *a)
    inp_top, fi = load(P('fairvalue/inputs.json')); inp = inp_top['rows']; rng, fr = load(P('fairvalue/ranges.json')); tpl, ft = load(P('fairvalue/card_templates.json'))
    idx = json.load(open(P('store/index.json'), encoding='utf-8'))['rows']
    out = {}
    bvp_path = P(BVPS_FILE)
    bv = json.load(open(bvp_path, encoding='utf-8')) if os.path.exists(bvp_path) else {'schema': 1, 'contract': 'Frozen book value per share of each pilot peer. Never changes with the price. Source: the peer\'s own stored book value (inputs.json, method pb) when it reproduces the printed P/B, else printed price / printed P/B (error up to half a unit of the printed 2-decimal multiple).', 'rows': {}}
    bv_new = False; updated = False
    for code in PILOT:
        pbp = P(f'studies_rest/studies_rest/pb/{code}.json')
        pb, fp = load(pbp)
        iR = inp[code]; rR = rng['rows'][code]; tR = tpl['rows'][code]
        if rR.get('withheld') or not rR.get('computed'): out[code] = {'skipped': 'row withheld or not computed'}; continue
        base = rR['base']; dp = rR.get('dp', 2)
        old_peers = {p['code']: p for p in iR['peers'] if p.get('source', '').startswith('canonical')}
        applied = [p for p in pb['peers'] if p.get('applied')]
        rows = bv['rows'].setdefault(code, {})
        for p in applied:
            if p['code'] in rows: continue
            ip = inp.get(p['code']) or {}
            if ip.get('method') == 'pb' and ip.get('base') and abs(p['price'] / ip['base'] - p['pb']) <= 0.006:
                rows[p['code']] = {'bvps': ip['base'], 'source': 'inputs.json %s base (%s)' % (p['code'], ip.get('base_source')), 'base_date': ip.get('base_date'), 'check_pb': r2(p['price'] / ip['base'])}
            else:
                rows[p['code']] = {'bvps': p['price'] / p['pb'], 'source': 'printed price %s / printed P/B %s on %s (rounded P/B: up to +-%.1f%% error)' % (p['price'], p['pb'], p['date'], 0.005 / p['pb'] * 100), 'base_date': p['date']}
            bv_new = True
        before = {'mult': dict(rR['mult']), 'mult_date': rR.get('mult_date'), 'range': dict(rR['range']), 'as_of': pb.get('as_of'), 'marker': rR['marker'], 'gap_pct': rR['gap_pct'],
                  'pb_range': dict(pb['range']), 'peers': {p['code']: [p['pb'], p['date']] for p in applied}}
        newp = []; dates = {}
        for p in applied:
            c = p['code']; row = idx.get(c) or {}; close = row.get('close'); d = row.get('date')
            unconf = bool((rng['rows'].get(c) or {}).get('price_unconfirmed'))
            if isinstance(close, (int, float)) and d and not unconf:
                m = r2(close / rows[c]['bvps']); newp.append((c, m, d, close))
            else:
                newp.append((c, p['pb'], p['date'], p['price']))   # no usable close: keep the last multiple and its own date
            dates[newp[-1][2]] = dates.get(newp[-1][2], 0) + 1
        ms = [x[1] for x in newp]
        q1, md, q3 = r4(quart(ms, .25)), r4(quart(ms, .5)), r4(quart(ms, .75))
        new_range = {'low': round(base * q1 + 1e-12, dp), 'base': round(base * md + 1e-12, dp), 'high': round(base * q3 + 1e-12, dp)}
        price = rR['price']
        if price is not None and not (price < new_range['low']):
            out[code] = {'skipped': 'price %s would not be below the new range %s: pilot left the card on its last band' % (price, new_range)}; continue
        as_of = max(dates)
        # --- ranges.json row
        rR['mult'] = {'low': q1, 'base': md, 'high': q3}; rR['mult_date'] = as_of; rR['mult_dates'] = dict(sorted(dates.items()))
        rR['range'] = new_range; rR['width_pct'] = round((new_range['high'] / new_range['low'] - 1) * 100, 2)
        rR['gap_pct'] = round((price / new_range['low'] - 1) * 100, 2)
        # --- inputs.json row (the row pb_reprice reads for the range context)
        iR['mult'] = dict(rR['mult']); iR['mult_date'] = as_of; iR['as_of'] = as_of
        sr = {'low': r2(pb_base(pb) * q1), 'base': r2(pb_base(pb) * md), 'high': r2(pb_base(pb) * q3)}
        iR['stored_range'] = sr; iR['stored_width_pct'] = round((sr['high'] / sr['low'] - 1) * 100, 1)
        byc = {x[0]: x for x in newp}
        for p in iR['peers']:
            if p['code'] in byc: p['multiple'] = byc[p['code']][1]; p['date'] = byc[p['code']][2]
        # --- pb card (structured fields)
        pb['range'] = sr; pb['width_pct'] = iR['stored_width_pct']; pb['as_of'] = as_of
        pb['multiples'].update({'low': q1, 'base': md, 'high': q3, 'min': min(ms), 'max': max(ms)})
        pb['peer_stats'].update({'q1': q1, 'median': md, 'q3': q3})
        if 'quartile_method' in pb['peer_stats']:
            pb['peer_stats']['quartile_method'] = re.sub(r'q1 [\d.]+, median [\d.]+, q3 [\d.]+', 'q1 %s, median %s, q3 %s' % (lit(q1), lit(md), lit(q3)), pb['peer_stats']['quartile_method'])
        for sc in pb.get('sources') or []:
            if 'ومضاعفات' in (sc.get('label') or '') and re.search(r'\d{1,2} \S+ \d{4}', sc['label']):
                sc['label'] = re.sub(r'\d{1,2} \S+ \d{4}', '%d %s %d' % (int(as_of[8:]), MONTHS[int(as_of[5:7]) - 1], int(as_of[:4])), sc['label'], count=1); sc['date'] = as_of
        for p in pb['peers']:
            if p['code'] in byc: p['pb'] = byc[p['code']][1]; p['date'] = byc[p['code']][2]; p['price'] = byc[p['code']][3]
        # --- text: the same literal swaps on the card and on its template (no new wording, only the numbers and their order)
        order = sorted(newp, key=lambda x: (x[1], [a['code'] for a in applied].index(x[0])))
        plist = '، '.join('%s %.2f' % (x[0], x[1]) for x in order)
        def sw(s, tmpl):
            s = re.sub(r'من [\d.]+ لـ [\d.]+ مرة \(الربع', 'من %.4f لـ %.4f مرة (الربع' % (q1, q3), s)
            s = re.sub(r'(منتشرة من )[\d.]+( لـ )[\d.]+( مرة)', lambda m: m.group(1) + '%.2f' % min(ms) + m.group(2) + '%.2f' % max(ms) + m.group(3), s)
            if s.startswith('لوحة') and 'بدفاتر متطابقة مع القوائم:' in s:
                head, tail = s.split('بدفاتر متطابقة مع القوائم: ', 1); s = head + 'بدفاتر متطابقة مع القوائم: ' + plist + ('.' if tail.endswith('.') else '')
            s = re.sub(r'(النطاق التقريبي \()[\d.]+( لـ )[\d.]+(\))', lambda m: m.group(1) + '%.2f' % sr['low'] + m.group(2) + '%.2f' % sr['high'] + m.group(3), s)
            if tmpl: s = re.sub(r'(lt:|gt:)[\d.]+', lambda m: m.group(1) + (lit(sr['low']) if m.group(1) == 'lt:' else lit(sr['high'])), s)
            return s
        for k in ('headline_ar', 'method_ar', 'confidence_ar'):
            if isinstance(pb.get(k), str): pb[k] = sw(pb[k], False)
            if isinstance(tR['fields'].get(k), str): tR['fields'][k] = sw(tR['fields'][k], True)
        pb['lines_ar'] = [sw(x, False) for x in pb['lines_ar']]; tR['fields']['lines_ar'] = [sw(x, True) for x in tR['fields']['lines_ar']]
        out[code] = {'before': before, 'after': {'mult': rR['mult'], 'mult_date': as_of, 'mult_dates': rR['mult_dates'], 'range': new_range, 'pb_range': sr, 'marker': rR['marker'], 'gap_pct': rR['gap_pct'], 'price': price, 'price_date': rR['price_date'], 'peers': {x[0]: [x[1], x[2]] for x in newp}}}
        updated = True
        if not dry: dump(pbp, pb, fp)
    if not dry and updated:
        dump(P('fairvalue/inputs.json'), inp_top, fi); dump(P('fairvalue/ranges.json'), rng, fr); dump(P('fairvalue/card_templates.json'), tpl, ft)
        if bv_new: open(bvp_path, 'w', encoding='utf-8').write(json.dumps(bv, ensure_ascii=False, indent=1) + '\n')
    return out


def pb_base(pb):
    m = re.search(r'للسهم (\d+\.\d+)', pb.get('method_ar') or ''); return float(m.group(1))


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    print(json.dumps(run(os.path.abspath(a[0] if a else '.'), '--dry' in sys.argv), ensure_ascii=False, indent=1))
