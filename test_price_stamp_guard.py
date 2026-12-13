#!/usr/bin/env python3
"""test_price_stamp_guard.py: data-presence regression for the press-stamp guard (QA condition on the
ASCM package, 2 Dec 2026): a store/index regeneration must never silently revert a confirmed price.
Asserts the stamp record, the derived index row, and the store-contradiction rule."""
import json, os, sys
root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
bad = []; n = [0]
def chk(name, cond):
    n[0] += 1
    # One line per check, in the shape the card gate counts: a suite that prints only a summary is a suite the gate
    # cannot see, and an invisible suite is one that cannot fail a build (13 Dec 2026).
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond: bad.append(name)
stamps = J('store/price_stamps.json').get('rows') or {}
chk('at least one stamp', len(stamps) >= 1)
idx = J('store/index.json')['rows']
for c, st in sorted(stamps.items()):
    for k in ('close', 'date', 'prev_close', 'prev_date', 'note', 'basis'):
        chk('%s stamp has %s' % (c, k), st.get(k) not in (None, ''))
    chk(c + ' chg derives from the stamp', abs(round((st['close'] / st['prev_close'] - 1) * 1e4) / 100 - round((st['close'] / st['prev_close'] - 1) * 100, 2)) < 0.005)
    f = J('store/%s.json' % c); last = f['bars'][-1]; r = idx.get(c) or {}
    if last[0] < st['date']:
        chk('%s index row carries the stamp while the store predates it' % c,
            r.get('close') == st['close'] and r.get('date') == st['date'] and r.get('prev_close') == st['prev_close'] and r.get('prev_date') == st['prev_date'] and st['note'] in (r.get('notes') or []))
        chk('%s index chg matches the stamp' % c, abs(r.get('chg') - round((st['close'] / st['prev_close'] - 1) * 100, 2)) < 0.005)
    else:
        bar = [b for b in f['bars'] if b[0] == st['date']]
        chk('%s store confirms the stamp on %s' % (c, st['date']), bool(bar) and abs(bar[0][4] - st['close']) <= 1e-9)
chk('ASCM stamp present (the case that mandated the guard)', 'ASCM' in stamps)
# The summary must not start with PASS or FAIL: the gate counts assertion lines, and a summary counted as one would
# double the total and hide the real count.
print('ALL PASS (%d checks)' % n[0] if not bad else 'FAILED %d of %d checks' % (len(bad), n[0]))
sys.exit(1 if bad else 0)
