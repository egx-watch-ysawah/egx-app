#!/usr/bin/env python3
# one-off: NHPS peer_stats.high at the highest peer multiple and the peer source dates in inputs.json. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_nhps_leftover.py (idempotent). Usage: python3 scripts/fix_nhps_leftover.py <root>
NHPS: pb peer_stats.high = the highest peer multiple of the card (UTOP moved with its close); inputs.json peers[].source follows each peer's date ("إقفال D" instead of "مسح 26 نوفمبر 2026" where the peer date is later)."""
import json, sys
root = sys.argv[1]; MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def ar(d): return '%d %s %d' % (int(d[8:]), MON[int(d[5:7]) - 1], int(d[:4]))
f = root + '/studies_rest/studies_rest/pb/NHPS.json'; raw = open(f, encoding='utf-8').read(); d = json.loads(raw)
hi = max(p['pe'] for p in d['peers'])
if d['peer_stats']['high'] != hi: d['peer_stats']['high'] = hi; open(f, 'w', encoding='utf-8').write(json.dumps(d, indent=2, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else '')); print('high', hi)
f = root + '/fairvalue/inputs.json'; raw = open(f, encoding='utf-8').read(); j = json.loads(raw); n = 0
for p in j['rows']['NHPS']['peers']:
    s = p.get('source') or ''
    if 'مسح 26 نوفمبر 2026' in s and p['date'] != '2026-11-26': p['source'] = s.replace('مسح 26 نوفمبر 2026', 'إقفال ' + ar(p['date'])); n += 1
if n: open(f, 'w', encoding='utf-8').write(json.dumps(j, indent=1, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else '')); print('inputs sources', n)
