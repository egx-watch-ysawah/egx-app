#!/usr/bin/env python3
"""ranges_reprice.py: moves the price marker of an existing fairvalue/ranges.json to the store's current close, and touches nothing else.
For every computed, not withheld row with a store price: price, price_date, marker and gap_pct are set from store/index.json against the row's own DISPLAYED range edges
(the printed low/high), per the T5 card-level rule; the row's panel block (if any) gets the same treatment against its own range.
Ranges, bases, multipliers and every other field are copied unchanged. counts (marker_*, no_price), markers_by_price_date and above_high_over_100 are recounted.
Usage: python3 scripts/ranges_reprice.py [--root .] [--in fairvalue/ranges.json] [--out fairvalue/ranges.json] [--prices store/index.json]"""
import argparse, json, os, sys

class F:
    # the three helpers copied from fair_value_range.py, so this script runs on its own
    @staticmethod
    def rnd(x, dp): return None if x is None else round(x + 0.0, dp)
    @staticmethod
    def marker(price, lo, hi):
        if price is None or lo is None or hi is None: return None, None
        if price < lo: return 'below', (price / lo - 1) * 100
        if price > hi: return 'above', (price / hi - 1) * 100
        return 'inside', None
    @staticmethod
    def prices_from_store(path):
        try: I = json.load(open(path, encoding='utf8'))
        except FileNotFoundError: return {}
        out = {}
        for c, r in (I.get('rows') or {}).items():
            if isinstance(r.get('close'), (int, float)): out[c] = (r['close'], r.get('date'))
        return out
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.'); ap.add_argument('--in', dest='inp', default='fairvalue/ranges.json')
    ap.add_argument('--out', default='fairvalue/ranges.json'); ap.add_argument('--prices', default='store/index.json'); ap.add_argument('--codes', default='')
    a = ap.parse_args()
    only = set(x for x in a.codes.replace(',', ' ').split() if x)  # scoped mode: only these rows are re-priced; the flag sweep and above_high_over_100 rebuild stay off (QA 2 Dec 2026: flag rows and over100 changes are their own reviewed scope)
    raw = open(os.path.join(a.root, a.inp), encoding='utf8').read(); R = json.loads(raw); nl = raw.endswith('\n'); P = F.prices_from_store(os.path.join(a.root, a.prices))
    changed = 0
    def last_tv(code):
        # the price is a TradingView print when the last stored segment of the code is TradingView (segment volume_final false or not recorded)
        try: f = json.load(open(os.path.join(a.root, 'store', code + '.json'), encoding='utf8'))
        except Exception: return False
        sg = f.get('segments') or []
        return bool(sg) and sg[-1].get('source') == 'TradingView' and sg[-1].get('volume_final') is not True
    for code, r in R['rows'].items():
        if only and code not in only: continue
        # a hand range is a displayed band like any other, so its price must follow the close too; rows with no band
        # at all (no base, base_invalid) belong to their own steps (csag_close_step, price_only_sync) and are left alone
        if r.get('withheld') or (not r.get('computed') and not r.get('hand_reason')): continue
        pr = P.get(code)
        if not pr: continue
        price, pdate = pr
        if r.get('price') != price or r.get('price_date') != pdate: changed += 1
        rr = r.get('range') or {}; lo, hi = rr.get('low'), rr.get('high')   # the DISPLAYED edges (T5 rule): marker and gap_pct are computed from the printed band, never from base x mult
        mk, gap = F.marker(price, lo, hi)
        prov = last_tv(code); lo_, hi_ = lo, hi
        near = min(abs(price / lo_ - 1), abs(price / hi_ - 1)) <= 0.05 if (lo_ and hi_) else False
        r['price_provisional'] = prov; r['direction_withheld'] = bool(prov and near)
        r['price'] = price; r['price_date'] = pdate; r['marker'] = mk; r['gap_pct'] = None if gap is None else F.rnd(gap, 2)
        p = r.get('panel')
        if p:
            prng = p.get('range') or {}; plo, phi = prng.get('low'), prng.get('high'); mk2, gap2 = F.marker(price, plo, phi)   # displayed panel edges, same rule
            p['marker'] = mk2; p['gap_pct'] = None if gap2 is None else F.rnd(gap2, 2)
    if not only:
        for code, r in R['rows'].items():   # rows the loop above skipped (no range, withheld): the provisional flag follows the same store rule; the unconfirmed flag is set again by unconfirmed_flags.py
            r.pop('price_unconfirmed', None)
            if 'price_provisional' in r and code in P: r['price_provisional'] = last_tv(code)
    c = R['counts']
    c['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional')); c['direction_withheld'] = sum(1 for r in R['rows'].values() if r.get('direction_withheld'))
    for k in ('marker_above', 'marker_inside', 'marker_below', 'no_price'): c[k] = 0
    by = {}
    for r in R['rows'].values():
        if r.get('computed'):
            if r.get('marker') is None: c['no_price'] += 1
            else:
                c['marker_' + r['marker']] += 1; d = str(r.get('price_date')); by[d] = by.get(d, 0) + 1
    R['markers_by_price_date'] = dict(sorted(by.items()))
    over = []
    for code, r in (R['rows'].items() if not only else []):
        if not r.get('computed') or r.get('price') is None or r.get('withheld'): continue
        hi = (r.get('range') or {}).get('high')
        if not hi or hi <= 0: continue
        ratio = r['price'] / hi
        if ratio > 2.0:
            over.append({'code': code, 'base': r['base'], 'base_source': r.get('base_source'), 'price': r['price'], 'price_date': r.get('price_date'), 'high': hi, 'ratio': F.rnd(ratio, 2),
                         'flag': ('check the base' if (ratio >= 5 or (isinstance(r['base'], (int, float)) and r['base'] < 0.05)) else None)})
    if not only: over.sort(key=lambda x: -x['ratio']); R['above_high_over_100'] = over
    open(os.path.join(a.root, a.out), 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if nl else ''))
    print(json.dumps({'rows_price_changed': changed, 'counts': {k: c[k] for k in ('computed', 'marker_above', 'marker_inside', 'marker_below', 'no_price', 'computed_valid', 'price_provisional', 'direction_withheld')}, 'by_date': R['markers_by_price_date'], 'over100': len(over)}))
if __name__ == '__main__': main()
