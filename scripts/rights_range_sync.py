#!/usr/bin/env python3
"""rights_range_sync.py ROOT: a card with a pending rights issue at par keeps pre_bonus_range (the band it prints today) and post_bonus_range (the same band
restated per share after the issue). Both are derived here from the card's band, never stored by hand:
  pre_bonus_range  = the card's range
  post_bonus_range = (pre x N0 + P x N_new) / (N0 + N_new), N0 = reference_shares_bn, N_new = N0 x (share_factor - 1), P = the subscription price in bonus_ratio ("بسعر 10 جنيه")
rounded to 1 decimal like the stored figures were. A record without N0, a factor or a readable price is left alone and named. Idempotent.
Reproduces the stored 10 Dec 2026 figures for MPCI and NIPH from their old bands exactly. Usage: python3 scripts/rights_range_sync.py <root>"""
import json, sys, glob, re
sys.path.insert(0, sys.argv[1] + '/scripts')
from price_only_sync import dump_like
root = sys.argv[1]; n = 0
for f in sorted(glob.glob(f'{root}/studies_rest/studies_rest/pb/*.json')):
    raw = open(f, 'rb').read(); d = json.loads(raw.decode('utf8')); p = d.get('pending_rights_issue')
    if not isinstance(p, dict) or 'pre_bonus_range' not in p: continue
    r = d.get('range'); n0 = p.get('reference_shares_bn'); fac = p.get('share_factor'); m = re.search(r'بسعر\s*([\d.]+)\s*جنيه', p.get('bonus_ratio') or '')
    if not (isinstance(r, dict) and isinstance(n0, (int, float)) and isinstance(fac, (int, float)) and m):
        print(f'{d["code"]}: pending_rights_issue left alone (no range, reference shares, factor or readable price)'); continue
    P = float(m.group(1)); nn = n0 * (fac - 1)
    pre = {k: r[k] for k in ('low', 'base', 'high')}
    post = {k: round((pre[k] * n0 + P * nn) / (n0 + nn), 1) for k in pre}
    if p['pre_bonus_range'] == pre and p.get('post_bonus_range') == post: continue
    d2 = json.loads(raw.decode('utf8')); d2['pending_rights_issue']['pre_bonus_range'] = pre; d2['pending_rights_issue']['post_bonus_range'] = post
    open(f, 'wb').write(dump_like(d2, raw, d)); n += 1
    print(f'{d["code"]}: pre {p["pre_bonus_range"]} -> {pre}; post {p.get("post_bonus_range")} -> {post}')
print(f'rights_range_sync: {n} card(s) changed')
