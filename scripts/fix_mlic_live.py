#!/usr/bin/env python3
# one-off: wrote MLIC's first-session price row into live_prices.json on its listing day. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_mlic_live.py: write MLIC's first-session price row into live_prices.json.

MLIC (Misr Life Insurance) took its first trade on 3 Dec 2026 and has no bars, so live_prices.py writes it only
through its no-bars branch, which needs a reference close dated before the run day. MLIC's only reference is its own
pb card price, dated the run day, so the 14:49 run could not write the row and the stock page has no price for it.

This script writes the one row the writer would write for MLIC, from the two numbers the pb card itself uses:
  price 13.06 and date 2026-12-03  from studies_rest/studies_rest/pb/MLIC.json (price / price_date)
  volume 92,818,485               from MLIC's 3 Dec TradingView daily bar in comeback_report.json
It is price only (has_ref false): the 3 Dec session is MLIC's first, so there is no previous close and no day change.
count / with_change / price_only / last_trade are recomputed from the rows. The file keeps its byte format
(ensure_ascii False, indent 1, trailing newline), checked before anything is written. Idempotent: a second run writes nothing.

Usage: python3 scripts/fix_mlic_live.py [--root .]
"""
import argparse
import collections
import json
import os

CODE = 'MLIC'


def load(root, p):
    with open(os.path.join(root, p), encoding='utf8') as f:
        return json.load(f)


def dump_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=1) + '\n').encode('utf8')


def main(root):
    path = os.path.join(root, 'live_prices.json')
    with open(path, 'rb') as f:
        raw = f.read()
    lp = json.loads(raw.decode('utf8'))
    if dump_bytes(lp) != raw:
        raise SystemExit('live_prices.json is not in the writer format; leaving it alone')

    pb = load(root, 'studies_rest/studies_rest/pb/%s.json' % CODE)
    rep = load(root, 'comeback_report.json')
    price, pdate = float(pb['price']), str(pb['price_date'])
    bar = next((x for x in (rep.get('candidates') or []) if x.get('code') == CODE), None)
    if not bar:
        raise SystemExit('comeback_report.json has no %s bar' % CODE)
    if str(bar.get('date')) != pdate:
        raise SystemExit('bar date %s is not the pb price_date %s' % (bar.get('date'), pdate))
    if abs(float(bar['close']) - price) > 1e-9:
        raise SystemExit('bar close %s is not the pb price %s' % (bar['close'], price))
    vol = int(bar['volume'])

    row = {'price': round(price, 4), 'volume': vol, 'has_ref': False, 'src': 'tv', 'date': pdate}
    prices = dict(lp['prices'])
    if prices.get(CODE) == row:
        print('%s already has the row; nothing to write' % CODE)
        return
    prices[CODE] = row
    lp['prices'] = {c: prices[c] for c in sorted(prices)}
    lp['count'] = len(lp['prices'])
    lp['with_change'] = sum(1 for v in lp['prices'].values() if v.get('has_ref'))
    lp['price_only'] = sum(1 for v in lp['prices'].values() if not v.get('has_ref'))
    lp['last_trade'] = sum(1 for v in lp['prices'].values() if v.get('last_trade'))
    lp['missing'] = [c for c in (lp.get('missing') or []) if c != CODE]
    hb = lp.get('held_back') or {}
    if CODE in hb:
        hb = {k: v for k, v in hb.items() if k != CODE}
        lp['held_back'] = hb
        lp['held_by_reason'] = dict(collections.Counter(hb.values()))

    out = dump_bytes(lp)
    with open(path + '.tmp', 'wb') as f:
        f.write(out)
    os.replace(path + '.tmp', path)
    print('wrote %s: price %s on %s, volume %d; count %d, with_change %d, price_only %d, last_trade %d' % (
        CODE, price, pdate, vol, lp['count'], lp['with_change'], lp['price_only'], lp['last_trade']))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    main(ap.parse_args().root)
