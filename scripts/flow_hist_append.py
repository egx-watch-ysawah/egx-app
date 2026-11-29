#!/usr/bin/env python3
"""flow_hist_append.py: keeps the flow_combo history current without Starta.
The long history stays in the seed chunks (FLOW_HIST_DIR/chunk_*.json, rows with date/open/high/low/close/adj_close/volume).
This step adds each new COMPLETE official session from the shared bars (idx/*.json, data.json via live_common.bars_by_code) to
flow_hist_append.json ({code: [rows]}), only for dates after the last row of the seed and of the file. Old rows are never rewritten.
Checks (fail loudly, exit 1, write nothing): any shared bar that falls on a date the seed already has must equal the seed bar
(prices within 0.05%, volume exact), because the shared layer rounds old prices to 4 decimals.
A session is complete when at least 90% of the codes that had a bar the session before have one (same rule as signals_gen.py).
Idempotent: running it twice gives the same file. Env: FLOW_HIST_DIR (required), FLOW_APPEND (default flow_hist_append.json).
"""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_common import bars_by_code
MIN_COMPLETE = 0.9
def main():
    hist = os.environ['FLOW_HIST_DIR']; out = os.environ.get('FLOW_APPEND', 'flow_hist_append.json')
    base = {}
    for fn in sorted(os.listdir(hist)):
        if fn.startswith('chunk_') and fn.endswith('.json'):
            for k, v in json.load(open(os.path.join(hist, fn))).items(): base[k] = v
    store = json.load(open(out)) if os.path.exists(out) else {}
    bars = bars_by_code()
    cnt = collections.Counter(str(b[0]) for v in bars.values() for b in v); alld = sorted(cnt)
    ok = {d for i, d in enumerate(alld) if cnt[d] >= 20 and (i == 0 or cnt[d] >= MIN_COMPLETE * cnt[alld[i - 1]])}
    new = {k: list(v) for k, v in store.items()}; added = 0; errors = []
    for c, v in bars.items():
        brows = {r['date']: r for r in base.get(c, [])}
        last = max([r['date'] for r in base.get(c, [])] + [r['date'] for r in new.get(c, [])] + [''])
        for b in v:
            d = str(b[0]); o, h, l, cl, vol = [float(x) for x in b[1:6]]
            if d in brows:
                r = brows[d]
                for nm, x in (('open', o), ('high', h), ('low', l), ('close', cl)):
                    if abs(x - float(r[nm])) > 0.0005 * max(abs(float(r[nm])), 1e-9) + 1e-4: errors.append('%s %s %s shared %s seed %s' % (c, d, nm, x, r[nm]))
                if abs(vol - float(r['volume'])) > 0.5: errors.append('%s %s volume shared %s seed %s' % (c, d, vol, r['volume']))
            elif d > last and d in ok:
                new.setdefault(c, []).append({'date': d, 'open': o, 'high': h, 'low': l, 'close': cl, 'adj_close': cl, 'volume': vol}); added += 1; last = d
    if errors:
        print('FAIL: shared bars disagree with the seed on %d value(s), nothing written. First: %s' % (len(errors), '; '.join(errors[:5]))); sys.exit(1)
    tmp = out + '.tmp'; json.dump(new, open(tmp, 'w'), separators=(',', ':')); os.replace(tmp, out)
    print('appended %d rows for %d codes (file now %d rows)' % (added, len([k for k in new if new[k]]), sum(len(x) for x in new.values())))
if __name__ == '__main__': main()
