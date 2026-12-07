#!/usr/bin/env python3
"""store_name_fill.py: give a store row a real Arabic name when the name it carries is the bare ticker.

Why: scripts/build_opportunities.py refuses any code whose store row has no Arabic name ("no Arabic name in the store"), and a bare
ticker is exactly that. On 7 December 2026 six codes that scored well enough for the opportunity card were dropped for that reason
alone, so a missing name cost the batch six names instead of one. The name belongs in the store row, so it is filled here, for every
code at once, rather than in the scan and rather than by editing six files.

Rule: when store/CODE.json has no name, or its name is the code itself, take the app's canonical name: name_contract.json first (a
name that already carries its own source note and is what the card shows), then company_names.json. A code whose name is genuinely held
(a row in names_conflicts.json with no contract name behind it) is left as the ticker on purpose: the store must not invent one. A
candidate that carries a former-name word or an index tag is refused outright, the same patterns the app's own name generator rejects,
so a provider label can never reach a store row. The file keeps the store's own compact byte form, and is only rewritten when the name
actually changes.
Usage: python3 scripts/store_name_fill.py [ROOT]"""
import json, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
cn = json.load(open(os.path.join(root, 'company_names.json'), encoding='utf-8'))
held = set()
cp = os.path.join(root, 'names_conflicts.json')
if os.path.exists(cp):
    nc = json.load(open(cp, encoding='utf-8'))
    held = {x[0] for x in (nc.get('conflicts') or [])} | {x[0] for x in (nc.get('rejected_text') or [])}
# The app's canonical name, each entry carrying its own source note; it is what the card already shows, so it wins over the legacy list.
contract = {}
kp = os.path.join(root, 'name_contract.json')
if os.path.exists(kp):
    for c, v in (json.load(open(kp, encoding='utf-8')).get('names') or {}).items():
        n = (v or {}).get('name_ar') if isinstance(v, dict) else None
        if n:
            contract[c] = n.strip()
# Never write a former-name suffix or an index tag into a store row: the same patterns gen_names.mjs rejects.
REJECT = re.compile(r'سابق|المعاشر باي|المؤشر للبرمجة|\(\s*EGX\s*\d+\s*\)')
SKIP = {'index', 'manifest', 'price_stamps', 'session_extend_report', 'tv_extend_report'}
dump = lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':'))

filled, kept, missing = [], [], []
for fn in sorted(os.listdir(os.path.join(root, 'store'))):
    if not fn.endswith('.json') or fn[:-5] in SKIP:
        continue
    code = fn[:-5]
    p = os.path.join(root, 'store', fn)
    raw = open(p, encoding='utf-8').read()
    d = json.loads(raw)
    name = (d.get('name') or '').strip()
    if name and name != code:
        continue
    want = (contract.get(code) or cn.get(code) or '').strip()
    if not want or want == code or (code in held and code not in contract) or REJECT.search(want):
        kept.append(code)
        continue
    if 'name' in d:
        d['name'] = want
    else:                                    # keep the store's own key order: the name sits next to the code it belongs to
        nd = {}
        for k, v in d.items():
            nd[k] = v
            if k == 'code':
                nd['name'] = want
        if 'name' not in nd:
            nd['name'] = want
        d = nd
    out = dump(d)
    if out != raw:
        open(p, 'w', encoding='utf-8').write(out)
        filled.append(code)

print('names filled: %d%s' % (len(filled), (' (' + ', '.join(filled) + ')') if filled else ''))
print('left as the ticker: %d%s' % (len(kept), (' (' + ', '.join(kept) + ')') if kept else ''))
