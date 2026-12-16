#!/usr/bin/env python3
# one-off: replaced KWIN's name in pb/EASB.json with EASB's own name from canonicalNames.ts and the store. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_name_easb.py: pb/EASB.json name_ar carried KWIN's name. The name in canonicalNames.ts and store/EASB.json is used.
Idempotent. Usage: python3 scripts/fix_name_easb.py <root>"""
import json, sys
root = sys.argv[1]; p = root + '/studies_rest/studies_rest/pb/EASB.json'
NEW = json.load(open(root + '/store/EASB.json', encoding='utf-8'))['name']
raw = open(p, encoding='utf-8').read(); d = json.loads(raw)
if d.get('name_ar') != NEW:
    old = json.dumps(d['name_ar'], ensure_ascii='\\u' in raw); new = json.dumps(NEW, ensure_ascii='\\u' in raw)
    assert raw.count('"name_ar": ' + old) == 1
    open(p, 'w', encoding='utf-8').write(raw.replace('"name_ar": ' + old, '"name_ar": ' + new))
    print('changed')
else: print('already')
