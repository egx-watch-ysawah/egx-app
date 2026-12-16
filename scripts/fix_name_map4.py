#!/usr/bin/env python3
# one-off: added four printed peer names to fairvalue/peer_name_map.json, tied to a ticker by the store name and the printed multiple. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_name_map4.py (idempotent). Usage: python3 scripts/fix_name_map4.py <root>
Four peer names printed (without ticker) on seven cards (ADPC ADRI AJWA AMPI ECAP EEII UPMS) are added to fairvalue/peer_name_map.json.
Identity: the name matches the store name of the ticker, and the printed multiple on 26 Nov reproduces the same frozen factor as the GDWA card's table within 0.2% (SUGR 18.99, AIH 0.1308, SIPC 0.4279).
DAPH: the card's own note says its book is in dispute (statements 24.0 vs feed 27.59); the printed multiple 2.94 gives 27.585 on the 26 Nov close, the feed figure, so the card's feed basis is kept."""
import json, sys
root = sys.argv[1]; p = root + '/fairvalue/peer_name_map.json'; raw = open(p, encoding='utf-8').read(); d = json.loads(raw)
NEW = {'الدلتا للسكر': ('SUGR', 'name = store name; printed multiple on 26 Nov reproduces the GDWA table factor within 0.2%'),
       'أرابيا انفستمنتس هولدنج': ('AIH', 'name = store name (العربية للاستثمارات); printed multiple on 26 Nov reproduces the GDWA table factor within 0.2%'),
       'سبع الدولية للأدوية: مكررها عالي والمقارنة ضعيفة': ('SIPC', 'name = store name; printed multiple on 26 Nov reproduces the GDWA table factor within 0.2%'),
       'ديفيلوبمنت آند إنجينيرنج: رقمها الدفتري عليه خلاف مفتوح عند المراجعة': ('DAPH', 'name = store name (التعمير والاستشارات الهندسية); printed multiple 2.94 gives book 27.585 on the 26 Nov close = the feed figure of the GDWA table (statements 24.0 is the open dispute)')}
n = 0
for k, (c, b) in NEW.items():
    v = {'code': c, 'basis': b}
    if d['names'].get(k) != v: d['names'][k] = v; n += 1
if n: open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=1, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
print(n)
