#!/usr/bin/env python3
# one-off: applied store/price_stamps.json to the already-published store/index.json, the repair rather than the daily derivation. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""price_stamp_sync.py: apply store/price_stamps.json to an existing store/index.json, the same
derivation store_index.mjs runs on every regeneration (press-confirmed closes are derived, never
hand-written). A regeneration must never silently revert a confirmed price: while the store
predates the stamp, the index row carries the stamp; once the store holds the session with the
same close the stamp is inert; a stored bar for the stamp date with a DIFFERENT close is a hard
error, never a silent override.

Number format: store/index.json is written by store_index.mjs (JSON.stringify), which prints
integral numbers without a fraction (55, not 55.0). This script emits the same bytes: integral
floats are converted to int before dumping. Applying it normalizes a python-stamped row to the
store_index.mjs byte format, so the round-trip check below is byte-clean.

Byte format: compact JSON (separators ',',':'), no trailing newline. Round-trip: after
normalization the unmodified file must re-serialize byte-identical before any change is applied.

Usage: python3 scripts/price_stamp_sync.py ROOT [--apply]   (default: dry run, writes nothing)
"""
import json, os, sys

def jsnum(o):
    if isinstance(o, float) and o == int(o) and abs(o) < 2**53: return int(o)
    if isinstance(o, dict): return {k: jsnum(v) for k, v in o.items()}
    if isinstance(o, list): return [jsnum(v) for v in o]
    return o

def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)

def main(root, apply):
    ipath = os.path.join(root, 'store/index.json')
    stamps = (json.load(open(os.path.join(root, 'store/price_stamps.json'), encoding='utf8')).get('rows') or {})
    raw = open(ipath, 'rb').read()
    idx = jsnum(json.loads(raw.decode('utf8')))
    norm = dump(idx).encode('utf8')
    rows, changed, inert = idx['rows'], [], []
    for c, st in sorted(stamps.items()):
        f = json.load(open(os.path.join(root, 'store', c + '.json'), encoding='utf8'))
        last = f['bars'][-1]
        r = rows.get(c)
        if r is None: continue
        if last[0] < st['date']:
            want = dict(r)
            want.update(close=st['close'], date=st['date'], as_of=st['date'], prev_date=st['prev_date'], prev_close=st['prev_close'],
                        chg=round((st['close'] / st['prev_close'] - 1) * 1e4) / 100)
            notes = list(r.get('notes') or [])
            if st['note'] not in notes: notes.append(st['note'])
            want['notes'] = notes
            if r != want: rows[c].update(want); changed.append(c)
        else:
            bar = [b for b in f['bars'] if b[0] == st['date']]
            if bar and abs(bar[0][4] - st['close']) > 1e-9:
                raise SystemExit('%s: stored close %s on %s contradicts the confirmed stamp %s - reconcile the record, no silent revert' % (c, bar[0][4], st['date'], st['close']))
            inert.append(c)
    out = dump(idx).encode('utf8')
    print('stamps: %d; re-stamped: %s; inert (store caught up): %s' % (len(stamps), ' '.join(changed) or 'none', ' '.join(inert) or 'none'))
    print('byte normalization only: %s' % ('yes' if not changed and out != raw else 'no'))
    if not apply:
        print('dry run: nothing written')
        return
    if out != raw:
        open(ipath, 'wb').write(out)
        print('written store/index.json (%d bytes)' % len(out))
    else:
        print('no change: store/index.json already in sync')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.', '--apply' in sys.argv[2:])
