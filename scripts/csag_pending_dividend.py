#!/usr/bin/env python3
# one-off: restored pending_dividend on pb/CSAG.json after commit 4a830c6 replaced the file and left the facts in dividend_line. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""Restore pending_dividend on pb/CSAG.json (dropped when commit 4a830c6 replaced the file; the facts survived only as dividend_line).
Values are the pre-4a830c6 object (4a830c6^), with the line index re-pointed at the dividend line in the new 5-line array (lines_ar[3]).
Also rewrites headline_ar (reviewer fix) and sets pct_of_price 8.2 (3.1644/38.74 = 8.17%). Effect: DecisionCard hides lines_ar[3] once last_day_with_right (2026-12-01) is past, and test_v55 T13 has its key again.
Run from repo root. Byte round-trip checked (indent 1, no trailing NL)."""
import json
p = 'studies_rest/studies_rest/pb/CSAG.json'
raw = open(p, 'rb').read()
d = json.loads(raw.decode('utf8'))
assert json.dumps(d, ensure_ascii=False, indent=1).encode('utf8') == raw, 'round-trip mismatch'
assert 'pending_dividend' not in d
assert d['lines_ar'][3].startswith('فيه توزيع نقدي 3.1644 جنيه للسهم'), d['lines_ar'][3][:40]
pd = {"tag": "cash_dividend_in_price", "coupon": 55, "per_share": 3.1644, "total_m": 949.28,
      "last_day_with_right": "2026-12-01", "payment_date": "2026-12-06", "show_until": "2026-12-01",
      "line_index_in_lines_ar": 3,
      "expiry_rule": "drop this line and the pending_dividend key after show_until (last day with the right, 2026-12-01 close); line is lines_ar[3]",
      "pct_of_price": 8.2, "source": "https://www.youlyou.com/93115"}
# Reviewer fix 2 Dec: the headline must stand alone once line 3 expires (ex-dividend from 2 Dec). Wording is the market reviewer's, plus the original weak-data sentence kept verbatim.
OLD_H = 'السعر 38.74 داخل النطاق التقريبي (34.8 إلى 78.19) وبعد خصم التوزيع (3.16) هيبقى حوالي 35.58، قريب من أول النطاق. النطاق ضعيف لأن معظم الربح مش من الإيرادات.'
NEW_H = 'السعر 38.74 (إقفال 1 ديسمبر 2026، كان شامل توزيع 3.16 آخر يوم مع الحق) داخل النطاق التقريبي (34.8 إلى 78.19). من 2 ديسمبر السهم بدون التوزيع، فالسعر المقابل حوالي 35.58، قريب من أول النطاق. النطاق ضعيف لأن معظم الربح مش من الإيرادات.'
assert d['review_status'] == 'DRAFT (engineer, pod10)', d['review_status']
d['review_status'] = 'PASS (market reviewer 14:10)'   # real reviewer PASS relayed 2 Dec 14:10 EET
assert d['headline_ar'] == OLD_H
d['headline_ar'] = NEW_H
# insert right after dividend_line to keep key order stable
out = {}
for k, v in d.items():
    out[k] = v
    if k == 'dividend_line': out['pending_dividend'] = pd
assert 'pending_dividend' in out
open(p, 'wb').write(json.dumps(out, ensure_ascii=False, indent=1).encode('utf8'))
print('CSAG pending_dividend restored (line index 3, pct 8.2) and headline rewritten')
