#!/usr/bin/env python3
# one-off: removed the "waiting for the final close" clause from the MEPA and UNIP templates. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""template_stale_clause.py: removes the clause "ولسه محتاج تأكيد من الإقفال النهائي" (and the sentence that depends on it) from the MEPA and UNIP templates.
Reason (parent ruling 1 Dec 2026, from the user's standing rule): a TradingView close taken after 15:30 Cairo is final, and the MEPA close in the store has no flag
(status normal, volume final, no jump, move -5.7 percent). The dated facts stay: MEPA's price is the TradingView close of its price date, and the 4.032 multiple in UNIP's band
is the one computed on the 30 Nov print. Usage: python3 scripts/template_stale_clause.py <root>"""
import json, sys
root = sys.argv[1]; p = f'{root}/fairvalue/card_templates.json'; T = json.load(open(p, encoding='utf8'))
E = {'MEPA': ('سعر MEPA اللي فوق هو طبعة TradingView ليوم {price_date:0}، ولسه محتاج تأكيد من الإقفال النهائي. لو الإقفال النهائي طلع مختلف، المضاعف 4.032 ونطاق UNIP يتغيروا معاه.', 'سعر MEPA اللي فوق هو طبعة TradingView ليوم {price_date:0}.'),
     'UNIP': ('وهو طبعة TradingView ليوم 30 نوفمبر 2026، ولسه محتاج تأكيد من الإقفال النهائي؛ تأكيده ممكن يحرك نطاق UNIP.', 'وهو طبعة TradingView ليوم 30 نوفمبر 2026.')}
n = 0
for code, (old, new) in E.items():
    L = T['rows'][code]['fields']['lines_ar']; hit = [i for i, x in enumerate(L) if old in x]
    if not hit: continue   # already applied
    assert len(hit) == 1, (code, hit); L[hit[0]] = L[hit[0]].replace(old, new); n += 1
open(p, 'w', encoding='utf8').write(json.dumps(T, ensure_ascii=False, indent=1)); print(n, 'template edits')
# the same sentence in the pb card (UNIP's line is a carried-over line that pb_restore_lines.py keeps, so it has to be changed here too; format indent=2 + newline as pb_reprice writes it)
m = 0
for code, (old, new) in E.items():
    f = f'{root}/studies_rest/studies_rest/pb/{code}.json'; d = json.load(open(f, encoding='utf-8')); L = d['lines_ar']; hit = [i for i, x in enumerate(L) if old in x]
    if not hit: continue
    L[hit[0]] = L[hit[0]].replace(old, new); open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n'); m += 1
print(m, 'pb edits')
