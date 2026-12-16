#!/usr/bin/env python3
# one-off: ODIN's peer names, numbers and confidence range from its own peer list, and the SCEM caveat on SVCE's book. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_odin_scem.py (idempotent). Usage: python3 scripts/fix_odin_scem.py <root>
ODIN: the highest/lowest peer names and numbers, the "two groups" sentence and the confidence range are computed from the card's own peers list (1 Dec 2026 multiples), not typed.
      Lowest and highest peer names come from NAMES; two groups = lower half and upper half of the sorted peers.
SCEM: caveat on SVCE book 7.70 (964.5m shares after the capital increase, listing unconfirmed)."""
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]
NAMES = {'ASPI': 'أسباير كابيتال', 'GRCA': 'جراند انفستمنت', 'EOSB': 'العروبة للسمسرة'}
def rw(p, fn):
    raw = open(p, encoding='utf-8').read(); d = json.loads(raw); fn(d)
    open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=(2 if 'pb/' in p else 1), ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
def f2(x): return str(Decimal(repr(round(x, 6))).quantize(Decimal('0.01'), ROUND_HALF_UP))
def odin_lines(L, pk, lo, hi, med):
    n = len(pk); h = n // 2; a, b = pk[:h], pk[-h:]
    assert n % 2 == 0 and a[-1] < b[0]
    for i, x in enumerate(L):
        if x.startswith('النشاط استثمارات مالية') and 'وأرخصهم' in x:
            L[i] = re.sub(r'وأرخصهم .* مرة\.$', 'وأرخصهم %s %s مرة وأغلاهم %s %s مرة.' % (NAMES[lo[0]], f2(lo[1]), NAMES[hi[0]], f2(hi[1])), x)
        if x.startswith('الوسيط ') and 'واقع في نص المجموعة' in x or x.startswith('الوسيط ') and 'بين مجموعتين' in x:
            L[i] = 'الوسيط %s مرة بين مجموعتين: %d شركات من %s لـ %s مرة و%d من %s لـ %s مرة، فالنطاق واسع.' % (f2(med), h, f2(a[0]), f2(a[-1]), h, f2(b[0]), f2(b[-1]))
def f_pb(d):
    pr = d['peers']; pk = sorted(p['pb'] for p in pr); assert len(pk) == 10
    lo = min(pr, key=lambda p: p['pb']); hi = max(pr, key=lambda p: p['pb'])
    odin_lines(d['lines_ar'], pk, (lo['name'], lo['pb']), (hi['name'], hi['pb']), d['peer_stats']['median'])
    d['confidence_ar'] = re.sub(r'من [\d.]+ لـ ?[\d.]+ مرة', 'من %s لـ %s مرة' % (f2(lo['pb']), f2(hi['pb'])), d['confidence_ar'], count=1)
def f_t(d):
    p = json.load(open(root + '/studies_rest/studies_rest/pb/ODIN.json', encoding='utf-8')); f_pb(p)
    r = d['rows']['ODIN']['fields']; r['lines_ar'][3:5] = p['lines_ar'][3:5]; r['confidence_ar'] = p['confidence_ar']
CAV = 'دفترية جنوب الوادي (SVCE) 7.70 جنيه على 964.5 مليون سهم بعد زيادة رأس المال، وقيد الأسهم الجديدة لسه مش مؤكد، فالحد الأدنى للنطاق بيتأثر بيها.'
def f_s(d):
    if CAV not in d['open_caveats']: d['open_caveats'].append(CAV)
rw(root + '/studies_rest/studies_rest/pb/ODIN.json', f_pb)
rw(root + '/fairvalue/card_templates.json', f_t)
rw(root + '/studies_rest/studies_rest/pb/SCEM.json', f_s)
