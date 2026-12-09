#!/usr/bin/env python3
"""headline_guard.py ROOT [--check]: a card prints no position claim the live price contradicts, and no sentence that renders to nothing.

Owner rule (9 Dec 2026): the card's price stays the confirmed store close and the headline names that date. A delayed print that can still
revise never becomes the number the card claims, but a claim that the live price has already crossed must not be published either. So the
headline is withdrawn (the card keeps its lines and its confidence, and loses only the price sentence) and the withdrawal is reported with
both numbers, the bound and both dates. When the next confirmed close catches up, the sentence comes back by itself from the template.

It also withdraws a headline that renders empty at the card's own price: silence is honest, a stale sentence is not.

A card check never blocks the market (owner rule, 9 Dec): this reports and withdraws, it never exits non-zero on a card. Idempotent.
--check lists without writing."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_templates as ct

root = sys.argv[1] if len(sys.argv) > 1 else '.'
CHECK = '--check' in sys.argv
PB = os.path.join(root, 'studies_rest/studies_rest/pb')
LOG = os.path.join(root, 'fairvalue/headline_withdrawn.json')
inp = json.load(open(os.path.join(root, 'fairvalue/inputs.json'), encoding='utf-8'))['rows']
T = json.load(open(os.path.join(root, 'fairvalue/card_templates.json'), encoding='utf-8'))['rows']
LP = json.load(open(os.path.join(root, 'live_prices.json'), encoding='utf-8'))
PRICES = LP.get('prices') or {}
EXCLUDED = set(LP.get('rejected') or []) | set(LP.get('prev_mismatch') or []) | set((LP.get('held_back') or {}).keys())


def marker(p, lo, hi):
    if p is None or not lo or not hi:
        return None
    return 'below' if p < lo else 'above' if p > hi else 'inside'


def near_low(p, lo, hi):
    return p is not None and lo and hi and abs(p / lo - 1) * 100 <= ct.NEAR_PCT


withdrawn, restored, kept, log = [], [], 0, []
for name in sorted(os.listdir(PB)):
    if not name.endswith('.json'):
        continue
    code = name[:-5]
    f = os.path.join(PB, name)
    d = json.load(open(f, encoding='utf-8'))
    if d.get('status') != 'range' or not d.get('range') or d.get('price') is None:
        continue
    t = T.get(code) or {}
    H = (t.get('fields') or {}).get('headline_ar')
    if not H or not t.get('templated'):
        continue
    lo, hi = d['range'].get('low'), d['range'].get('high')
    c = ct.ctx_of(d, inp.get(code), d.get('price'), d.get('price_date'))
    txt = ct.render(H, c)
    card_mk = marker(d['price'], lo, hi)
    why, live = None, PRICES.get(code) or {}
    if not txt.strip():
        why = 'renders empty at the card price'
    elif live.get('price') is not None and live.get('date') and str(live['date']) > str(d.get('price_date') or '') and code not in EXCLUDED:
        live_mk = marker(live['price'], lo, hi)
        if live_mk != card_mk:
            why = 'the card says %s and the live price makes it %s' % (card_mk, live_mk)
        elif 'قريب من حده الأدنى' in txt and not near_low(live['price'], lo, hi):
            why = 'live price is no longer near the lower bound'
        elif 'قريب من حده الأعلى' in txt and not near_low(live['price'], hi, hi):
            why = 'live price is no longer near the upper bound'
    if why:
        withdrawn.append(code)
        log.append({'code': code, 'reason': why, 'card_price': d['price'], 'card_date': d.get('price_date'),
                    'live_price': live.get('price'), 'live_date': live.get('date'), 'low': lo, 'high': hi,
                    'withdrawn_text': txt})
        if not CHECK:
            d['headline_ar'] = ''
            open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    else:
        kept += 1
        if not (d.get('headline_ar') or '').strip():
            # a card withdrawn on an earlier run whose condition has cleared gets its sentence back from the template
            restored.append(code)
            if not CHECK:
                d['headline_ar'] = txt
                open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')

print('headline_guard: %d cards speak, %d withdrawn, %d restored%s'
      % (kept, len(withdrawn), len(restored), ' (--check: nothing written)' if CHECK else ''))
for row in log:
    print('  WITHDRAWN %s: %s | card %s on %s vs live %s on %s, band %s..%s'
          % (row['code'], row['reason'], row['card_price'], row['card_date'], row['live_price'], row['live_date'], row['low'], row['high']))
if restored:
    print('  restored: ' + ' '.join(restored))
if not CHECK:
    open(LOG, 'w', encoding='utf-8').write(json.dumps({'withdrawn': log}, ensure_ascii=False, indent=1) + '\n')
    print('  log: fairvalue/headline_withdrawn.json')
