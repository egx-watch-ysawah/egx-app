#!/usr/bin/env python3
# one-off: EFIC, EOSB, KRDI and EGCH as peers: the frozen feed factor replaced by the peer's own card base. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_peer_basis2.py (idempotent). Usage: python3 scripts/fix_peer_basis2.py <root>
EFIC, EOSB, KRDI, EGCH as peers: the frozen feed factor is replaced by the peer's own card base from inputs.json (card base is a later period than the feed).
EFIC 31.045 -> 23.987 (30 Sep 2026); EOSB 0.3396 -> 0.411 (30 Sep 2026); KRDI 0.1157 -> 0.1466 (30 Sep 2026); EGCH 21.6396 -> 18.45."""
import json, sys
root = sys.argv[1]; p = root + '/fairvalue/pilot_peer_bvps.json'; raw = open(p, encoding='utf-8').read(); d = json.loads(raw)
inp = json.load(open(root + '/fairvalue/inputs.json', encoding='utf-8'))['rows']; n = 0
for card, peers in d['rows'].items():
    for pc in ('EFIC', 'EOSB', 'KRDI', 'EGCH'):
        f = peers.get(pc)
        if not f: continue
        kf = 'bvps' if 'bvps' in f else 'eps'; i = inp[pc]; assert i['method'] == 'pb' and kf == 'bvps'
        new = {'bvps': i['base'], 'source': 'inputs.json %s base (%s)' % (pc, i['base_source']), 'base_date': i['base_date']}
        if f != new: peers[pc] = new; n += 1; print(card, pc, round(f[kf], 4), '->', i['base'])
if n: open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=1, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
else: print('already')
