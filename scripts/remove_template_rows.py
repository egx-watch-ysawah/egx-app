#!/usr/bin/env python3
"""remove_template_rows.py: delete the ODIN and PRMH rows from fairvalue/card_templates.json.

One-shot and hardcoded, the same shape as template_ratio_literals.py and template_slot_fix.py: it removes
two rows and creates none, and it refuses to run unless both are still present. Serialization follows
pilot_peer_reprice.py's load()/dump(), so the bytes keep the format main already has.

Usage: python3 scripts/remove_template_rows.py <root>
"""
import json, re, sys

def fmt_of(raw):
    lines = raw.split('\n'); ind = None
    if len(lines) > 3:
        m = re.match(r'^( +)\S', lines[1]); ind = len(m.group(1)) if m else None
    return {'indent': ind, 'nl': raw.endswith('\n'), 'ascii': not re.search(r'[^\x00-\x7f]', raw)}

def load(p):
    raw = open(p, encoding='utf-8').read(); return json.loads(raw), fmt_of(raw)

def dump(p, o, f):
    s = json.dumps(o, ensure_ascii=f['ascii'], indent=f['indent'], separators=None if f['indent'] else (',', ':'))
    open(p, 'w', encoding='utf-8').write(s + ('\n' if f['nl'] else ''))

CODES = ('ODIN', 'PRMH')

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    p = root + '/fairvalue/card_templates.json'
    T, f = load(p)
    rows = T['rows']
    missing = [c for c in CODES if c not in rows]
    assert not missing, 'refusing: ' + ', '.join(missing) + ' not in rows'
    before = len(rows)
    for c in CODES:
        del rows[c]
    dump(p, T, f)
    print('rows %d -> %d; removed %s' % (before, len(rows), ', '.join(CODES)))

if __name__ == '__main__':
    main()
