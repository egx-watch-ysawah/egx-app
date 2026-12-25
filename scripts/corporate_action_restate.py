#!/usr/bin/env python3
"""corporate_action_restate.py: carry a store's bars before a corporate action's ex-date into post-action units.

A RESTATEMENT IS NOT DONE WHEN THE STORE IS RESTATED (main, 25 December 2026). It is done when every surface that printed
the old units prints the new ones. EASB on 24 December is the case: the store was restated 5.47 -> 4.376 on 2026-12-16 and
its card kept printing 5.47 at that same date for a day, because price_only_sync skipped a card whose price_date matched
the store's bar date and never compared the prices. Nothing was red. The restater's own record says what it moved; what
carries it to the cards is price_only_sync's same-date case, and a restatement that changes a close is not finished until
that has run.

A free-share distribution multiplies the share count, so a bar from before the ex-date is in different units from one
after it: its price is too high by the factor and its volume too low. Left alone, the series has a cliff at the ex-date and
every indicator that crosses it (5, 20 and 60 day changes, RSI, ATR, relative volume) reports a move that never happened.
ADRI is the case: 8 December closes at 13.78 pre-distribution, 9 December opens around 10.60, and 13.78 / 1.3 = 10.60.

Prices divide by the factor, volumes multiply, and the store file records what was done so a second run is a no-op. The
factors come from fairvalue/corporate_actions.json and nowhere else: a factor is never inferred from a price jump.

Usage:
  python3 scripts/corporate_action_restate.py .            # report what would change
  python3 scripts/corporate_action_restate.py . --write    # restate and write the store files
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
from final_close_rule import is_final  # noqa: E402
from live_common import ca_factor, corporate_actions, load_json, write_json  # noqa: E402

MARKER = 'restated_for'


def _segment_of(store, bar_date):
    """The segment a stored bar belongs to: the one whose range covers its date, else the last one.

    A bar's own recorded time is its segment's fetched_at - the store records no time per bar, and the segment is the
    only place the fetch that produced it is written down."""
    segs = [s for s in (store.get('segments') or []) if isinstance(s, dict)]
    for s in segs:
        if str(s.get('from') or '') <= bar_date <= str(s.get('to') or ''):
            return s
    return segs[-1] if segs else None


def restate(root, write=False):
    actions = corporate_actions(root)
    report = []
    for code, row in sorted(actions.items()):
        path = os.path.join(root, 'store', code + '.json')
        store = load_json(path)
        if not isinstance(store, dict) or not isinstance(store.get('bars'), list):
            report.append({'code': code, 'status': 'no store file'})
            continue
        ex = str(row.get('ex_date') or '')
        done = store.get(MARKER) or {}
        if isinstance(done, dict) and done.get(ex):
            report.append({'code': code, 'status': 'already restated for %s' % ex})
            continue
        bars = store['bars']
        changed = 0
        out = []
        refused = None
        for bar in bars:
            if not isinstance(bar, list) or len(bar) < 6:
                out.append(bar)
                continue
            f = ca_factor(row, str(bar[0]))
            if f == 1.0:
                out.append(bar)
                continue
            # A CLOSE THAT WAS NEVER A CLOSE IS NOT RESTATED INTO ONE. Restating multiplies a stored close by the factor,
            # so a bar taken before the settlement would be carried into post-action units looking exactly like a settled
            # one. The bar's own recorded time is its segment's fetched_at; a bar with no recorded time is refused too,
            # because "probably after 15:30" is the fault this rule exists to remove. (main, 25 December 2026)
            t = (_segment_of(store, str(bar[0])) or {}).get('fetched_at')
            if not t:
                refused = ('the bar dated %s records no fetch time, so whether it was taken after the 15:30 Cairo settlement '
                           'cannot be established' % str(bar[0]))
                break
            if not is_final(t, str(bar[0])):
                refused = ('the bar dated %s was recorded at %s, before the 15:30 Cairo settlement of that session, so it is '
                           'the last price traded and not a close' % (str(bar[0]), t))
                break
            date, o, h, l, c, v = bar[:6]
            rest = bar[6:]
            out.append([date, round(o / f, 4), round(h / f, 4), round(l / f, 4), round(c / f, 4),
                        int(round(v * f))] + list(rest))
            changed += 1
        if refused:
            report.append({'code': code, 'status': 'refused', 'reason': refused, 'ex_date': ex, 'factor': row.get('factor')})
            continue
        if not changed:
            report.append({'code': code, 'status': 'no bars before the ex-date'})
            continue
        report.append({'code': code, 'status': 'restated %d bars' % changed, 'factor': row.get('factor'), 'ex_date': ex,
                       'first': out[0][:6] if out else None, 'last_before_ex': None})
        if write:
            store['bars'] = out
            store[MARKER] = {**(done if isinstance(done, dict) else {}),
                             ex: {'factor': row.get('factor'), 'bars': changed,
                                  'source': 'fairvalue/corporate_actions.json'}}
            if store.get('adjustment') in (None, 'splits'):
                store['adjustment'] = 'splits+free_shares'
            write_json(path, store)
    return report


def main(argv):
    root = '.'
    write = '--write' in argv
    for a in argv[1:]:
        if not a.startswith('--'):
            root = a
            break
    report = restate(root, write=write)
    # A store rewritten silently is a store whose next diff nobody can explain, so every line says what moved: which
    # code, which ex-date, which factor, and how many bars. A no-op says that too, so a reader can tell "nothing to do"
    # from "the step did not run". (main, 25 December 2026)
    moved = 0
    refused_n = 0
    for row in report:
        if row.get('factor') is not None and str(row.get('status', '')).startswith('restated'):
            moved += 1
            print('%-6s %s: ex-date %s, factor %s, %s bars carried into post-action units'
                  % (row['code'], row['status'], row.get('ex_date'), row.get('factor'), row['status'].split()[1]))
        elif row.get('status') == 'refused':
            # A refusal that prints only the word is the shape this repo spent December removing: say which bar, which
            # time, and why it is not a close.
            refused_n += 1
            print('%-6s REFUSED: %s' % (row['code'], row.get('reason')))
        else:
            print('%-6s %s' % (row['code'], row['status']))
    print('corporate actions: %d code(s) restated this run, %d refused for a bar recorded before its settlement, %d row(s) checked'
          % (moved, refused_n, len(report)))
    if not write:
        print('(report only; pass --write to restate)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
