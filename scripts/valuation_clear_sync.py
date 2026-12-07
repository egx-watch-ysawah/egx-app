#!/usr/bin/env python3
"""valuation_clear_sync.py: stamp valuation_clear on store/index.json rows, derived from
fairvalue/card_status.json (card_release released / status release). card_status is the source
of truth; this field is never hand-written. The same derivation lives in scripts/store_index.mjs
so a regenerated index carries it too. Valuation gates (ui2026/ClosedValuation.tsx, multiples.ts)
open on valuation_clear even while the series stays flagged; series readers are untouched.

Byte format: store/index.json is compact JSON (separators ',',':'), no trailing newline, as
written by store_index.mjs (JSON.stringify). Round-trip: the unmodified file must re-serialize
byte-identical before any change is applied.

Usage: python3 scripts/valuation_clear_sync.py ROOT [--apply]
Default is a dry run: prints the planned changes, writes nothing.
"""
import json, os, sys

def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'))

def main(root, apply):
    ipath = os.path.join(root, 'store/index.json')
    cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8'))
    released = {c for c, r in (cs.get('rows') or {}).items()
                if r.get('card_release') == 'released' or r.get('status') == 'release'}
    raw = open(ipath, 'rb').read()
    nl = b'\n' if raw.endswith(b'\n') else b''  # the committed file owns the trailing newline; store_index.mjs writes none
    idx = json.loads(raw.decode('utf8'))
    assert dump(idx).encode('utf8') + nl == raw, 'store/index.json round-trip mismatch: file is not in store_index.mjs byte format'
    rows = idx['rows']
    added, removed = [], []
    for c, r in rows.items():
        has = r.get('valuation_clear') is True
        want = c in released
        if want and not has:
            r['valuation_clear'] = True; added.append(c)
        elif has and not want:
            del r['valuation_clear']; removed.append(c)
    out = dump(idx).encode('utf8') + nl
    print('released in card_status: %d' % len(released))
    print('valuation_clear added (%d): %s' % (len(added), ' '.join(sorted(added))))
    print('valuation_clear removed (%d): %s' % (len(removed), ' '.join(sorted(removed))))
    if not apply:
        print('dry run: nothing written')
        return
    if added or removed:
        open(ipath, 'wb').write(out)
        print('written store/index.json (%d bytes)' % len(out))
    else:
        print('no change: store/index.json already in sync')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.', '--apply' in sys.argv[2:])
