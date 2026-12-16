# one-off: peer_stats.set on the four repriced loss-maker cards, where "feed 26 Nov" had gone stale. Run by hand and not wired to any workflow (marked 16 Dec 2026).
# batch 11: peer_stats.set on the 4 repriced loss-maker cards still said "feed 26 Nov".
# peers are now repriced to the 1 Dec 2026 close, so the date word goes stale; minimal wording reuse.
import json, io
CODES = ['ADPC', 'ADRI', 'EEII', 'UPMS']
OLD = 'listed loss-makers feed 26 Nov'
NEW = 'listed loss-makers feed 1 Dec'
n = 0
for c in CODES:
    p = 'studies_rest/studies_rest/pb/%s.json' % c
    d = json.load(open(p, encoding='utf8'))
    ps = d.get('peer_stats') or {}
    if ps.get('set') == OLD:
        ps['set'] = NEW
        with io.open(p, 'w', encoding='utf8') as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.write('\n')
        n += 1
print(n)
