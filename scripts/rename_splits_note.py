"""One-off migration for the note renamed in store_extend_tv.py. Idempotent: a second run changes nothing.

Usage: python3 scripts/rename_splits_note.py .
"""
import json, glob, os, sys

OLD, NEW = 'splits_unverified', 'adjustment_unverified_against_disclosure'
root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


files = rows = 0
for p in glob.glob(f'{root}/store/*.json'):
    if os.path.basename(p) in ('index.json', 'manifest.json'):
        continue
    raw = open(p, encoding='utf-8').read()
    d = json.loads(raw)
    changed = False
    if OLD in (d.get('notes') or []):
        d['notes'] = [NEW if n == OLD else n for n in d['notes']]
        changed = True
    for seg in d.get('segments') or []:
        if OLD in (seg.get('notes') or []):
            seg['notes'] = [NEW if n == OLD else n for n in seg['notes']]
            changed = True
    if changed:
        out = dump(d) + ('\n' if raw.endswith('\n') else '')
        open(p, 'w', encoding='utf-8').write(out)
        files += 1

ip = f'{root}/store/index.json'
raw = open(ip, encoding='utf-8').read()
idx = json.loads(raw)
for code, row in (idx.get('rows') or {}).items():
    if OLD in (row.get('notes') or []):
        row['notes'] = [NEW if n == OLD else n for n in row['notes']]
        rows += 1
open(ip, 'w', encoding='utf-8').write(dump(idx) + ('\n' if raw.endswith('\n') else ''))
print('store files rewritten:', files, '| index rows renamed:', rows)

mp = f'{root}/store/manifest.json'
raw = open(mp, encoding='utf-8').read()
man = json.loads(raw)
mrow = 0
for row in man.get('rows') or []:
    if OLD in (row.get('notes') or []):
        row['notes'] = [NEW if n == OLD else n for n in row['notes']]
        mrow += 1
    for seg in row.get('segments') or []:
        if OLD in (seg.get('notes') or []):
            seg['notes'] = [NEW if n == OLD else n for n in seg['notes']]
            mrow += 1
open(mp, 'w', encoding='utf-8').write(dump(man) + ('\n' if raw.endswith('\n') else ''))
print('manifest rows renamed:', mrow)
