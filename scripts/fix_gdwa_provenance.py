#!/usr/bin/env python3
# one-off: GDWA basis q1/median/q3 at the card's multiples and the DAPH peer source date. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_gdwa_provenance.py (idempotent). Usage: python3 scripts/fix_gdwa_provenance.py <root>
GDWA: pb.basis q1 / median / q3 follow the card's multiples (3 decimals, half-up); the DAPH peer source "سعر 26 نوفمبر 2026" follows the peer's date."""
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def ar(d): return '%d %s %d' % (int(d[8:]), MON[int(d[5:7]) - 1], int(d[:4]))
def r3(x): return str(Decimal(repr(round(x, 8))).quantize(Decimal('0.001'), ROUND_HALF_UP))
f = root + '/studies_rest/studies_rest/pb/GDWA.json'; raw = open(f, encoding='utf-8').read(); d = json.loads(raw); m = d['multiples']
d['basis'] = re.sub(r'q1 [\d.]+ / median [\d.]+ / q3 [\d.]+', 'q1 %s / median %s / q3 %s' % (r3(m['low']), r3(m['base']), r3(m['high'])), d['basis'])
for p in d['peers']:
    s = p.get('source') or ''
    if s.startswith('سعر 26 نوفمبر 2026') and p['date'] != '2026-11-26': p['source'] = s.replace('سعر 26 نوفمبر 2026', 'سعر ' + ar(p['date']), 1)
open(f, 'w', encoding='utf-8').write(json.dumps(d, indent=2, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
