#!/usr/bin/env python3
"""spark_regen.py: rebuild idx/spark.json from store/index.json.

The index pages draw a 30-session line per row from idx/spark.json. Nothing wrote that file: its
contents stopped on 18 October 2026 while the page printed today's prices beside it, and the last
commit touching it was a hand edit on 28 November. The closes were never missing — store/index.json
carries a 30-close `spark` array on every row, ending at that row's own close date — so the file is
regenerated here from that, with its own asof, the last session any row's window ends on, so it can be dated where a reader sees it.

Format kept exactly: {CODE: {d, c}} plus "_asof", which the app ignores. d is the window's FIRST
session, c the closes in order.
Usage: python3 scripts/spark_regen.py <root>
"""
import json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
si = json.load(open(os.path.join(root, 'store/index.json'), encoding='utf-8')).get('rows') or {}
out, asof, skipped = {}, '', []
for code, r in si.items():
    sp = r.get('spark') if isinstance(r, dict) else None
    c = sp.get('c') if isinstance(sp, dict) else None
    if not isinstance(c, list) or len(c) < 2:
        skipped.append(code); continue
    d = str(sp.get('d') or '')
    out[str(code)] = {'d': d, 'c': c}
    end = str(r.get('date') or '')
    if end > asof:
        asof = end
out['_asof'] = asof
p = os.path.join(root, 'idx/spark.json')
open(p, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
print('spark: %d rows, asof %s, %d skipped' % (len(out) - 1, asof, len(skipped)))
