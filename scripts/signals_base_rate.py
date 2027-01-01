#!/usr/bin/env python3
"""signals_base_rate.py: how often the signals' own test clears for anything, over the store we hold.

WHY (main, 1 January 2027). The card printed "10 of 37 correct (27%)" with no reference beside it. The test is strict -
the stock must rise AND beat EGX30 over 5 sessions - so 27% alone reads as "wrong three times in four" when the honest
question is how often that test clears for a stock picked at random over the same horizon. This script answers that and
writes the answer where the card can read it, with the sample and the window attached, because a reference with no sample
is the same fault as a rate with no reference.

WHAT IT COMPUTES. For every code in store/ that has bars, and every index session in egx30_history.json that has a fifth
session after it: the stock rose (close[t+5] > close[t]) AND beat the index over the same window. A stock-session counts
only when that code has a close on both dates, so a code that stops trading stops contributing rather than counting as a
failure.

WHAT IT IS NOT. It is not a claim that the signals work or do not work. The window is the store's depth (about two years
today), not the index's 1998 start, and the output says so.

Run: python3 scripts/signals_base_rate.py            writes fairvalue/signals_reference.json
     python3 scripts/signals_base_rate.py --check     recompute and exit 1 if the committed file disagrees
"""
import collections
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(ROOT, 'egx30_history.json')
OUT = os.path.join(ROOT, 'fairvalue', 'signals_reference.json')
HORIZON = 5


def compute():
    closes = json.load(open(HISTORY, encoding='utf-8'))['closes']
    sessions = sorted(closes)
    level = {d: float(v) for d, v in closes.items()}
    codes = {}
    for path in sorted(glob.glob(os.path.join(ROOT, 'store', '*.json'))):
        code = os.path.basename(path)[:-5]
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        bars = doc.get('bars') or []
        if not isinstance(bars, list):
            continue
        by_date = {}
        for b in bars:
            if isinstance(b, list) and len(b) >= 5 and b[4] is not None:
                by_date[str(b[0])] = float(b[4])
        if len(by_date) > 20:
            codes[code] = by_date

    rows = win = 0
    per_year = collections.defaultdict(lambda: [0, 0])
    first = last = None
    for i in range(len(sessions) - HORIZON):
        d0, d5 = sessions[i], sessions[i + HORIZON]
        bench = level[d5] / level[d0] - 1
        counted_here = False
        for by_date in codes.values():
            c0 = by_date.get(d0)
            c5 = by_date.get(d5)
            if c0 is None or c5 is None:
                continue
            stock = c5 / c0 - 1
            ok = stock > 0 and stock > bench
            rows += 1
            counted_here = True
            if ok:
                win += 1
            per_year[d0[:4]][0] += 1
            if ok:
                per_year[d0[:4]][1] += 1
        if counted_here:
            if first is None:
                first = d0
            last = d0
    return {
        'written_by': 'scripts/signals_base_rate.py',
        'rule': 'stock rose AND beat EGX30 over %d sessions, over every code in store/ with bars, entry dates following '
                'the egx30_history.json session calendar' % HORIZON,
        'horizon_sessions': HORIZON,
        'rows': rows,
        'successes': win,
        'rate_pct': round(100.0 * win / rows, 1) if rows else None,
        'from': first,
        'to': last,
        'codes': len(codes),
        'by_year': {y: {'rows': t, 'rate_pct': round(100.0 * w / t, 1) if t else None}
                    for y, (t, w) in sorted(per_year.items()) if t},
        'scope_note': 'the window is the store\'s depth, not the index history\'s; a reference over two years is a '
                      'different claim from one over twenty-eight',
    }


def main():
    result = compute()
    check = '--check' in sys.argv
    if check:
        try:
            committed = json.load(open(OUT, encoding='utf-8'))
        except FileNotFoundError:
            print('signals_reference.json is missing; run without --check to write it')
            return 1
        diffs = [k for k in ('rows', 'successes', 'rate_pct', 'from', 'to', 'codes')
                 if committed.get(k) != result.get(k)]
        if diffs:
            print('signals_reference.json disagrees with a fresh computation: %s' % ', '.join(diffs))
            for k in diffs:
                print('  %s: committed %r, computed %r' % (k, committed.get(k), result.get(k)))
            return 1
        print('signals_reference.json matches: %s%% over %d rows (%s -> %s)'
              % (result['rate_pct'], result['rows'], result['from'], result['to']))
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print('wrote fairvalue/signals_reference.json: %s%% over %d stock-sessions, %s -> %s, %d codes'
          % (result['rate_pct'], result['rows'], result['from'], result['to'], result['codes']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
