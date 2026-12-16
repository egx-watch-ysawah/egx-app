#!/usr/bin/env python3
# one-off: SVCE and EASB as peers: the frozen feed factor replaced by the peer's own card base. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_peer_basis.py (idempotent). Usage: python3 scripts/fix_peer_basis.py <root>
SVCE and EASB as peers: the frozen factor (derived from the feed's printed multiple) is replaced by the peer's own card base from inputs.json.
SVCE: feed book 15.66 = equity after the capital increase over the OLD share count; the card divides by 964.5m shares (7.70).
EASB: feed 1.5584 is an older quarter; the card 1.8523 = equity 30 Sep 2026 185.23m / 100.0m shares."""
import json, sys
root = sys.argv[1]; p = root + '/fairvalue/pilot_peer_bvps.json'; raw = open(p, encoding='utf-8').read(); d = json.loads(raw)
inp = json.load(open(root + '/fairvalue/inputs.json', encoding='utf-8'))['rows']; n = 0
for card, peers in d['rows'].items():
    for pc in ('SVCE', 'EASB'):
        f = peers.get(pc)
        if not f: continue
        kf = 'bvps' if 'bvps' in f else 'eps'; i = inp[pc]; assert i['method'] == 'pb' and kf == 'bvps'
        new = {'bvps': i['base'], 'source': 'inputs.json %s base (%s)' % (pc, i['base_source']), 'base_date': i['base_date']}
        if f != new: peers[pc] = new; n += 1; print(card, pc, round(f[kf], 4), '->', i['base'])
if n: open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=1, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
else: print('already')
