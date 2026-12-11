"""The jump records must be episodes, not legs.

Before scripts/build_jump_events.py ran, this file fails and names how many series carry legs and no episode. After it
runs, it passes and prints the counts it checked. Usage: python3 test_jump_events.py [root]
"""
import json, glob, os, sys, datetime

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
EXPECTED_EPISODES = 31
EXPECTED_LEGS = 38  # 37 recorded legs plus the MOIN down leg the detector's threshold missed, supplied by the audit

series = legs = episodes = 0
missing = []
problems = []
seen = {}

for p in sorted(glob.glob(f'{root}/store/*.json')):
    if os.path.basename(p) in ('index.json', 'manifest.json'):
        continue
    d = json.load(open(p, encoding='utf-8'))
    code = d.get('code') or os.path.basename(p)[:-5]
    rec = d.get('jumps_detail') or []
    ev = d.get('jump_events')
    if not rec:
        continue
    series += 1
    legs += len(rec)
    if not ev:
        missing.append(code)
        continue
    episodes += len(ev)
    for e in ev:
        seen[code + ' ' + e['first_date']] = e
        if not e.get('cause') or not e.get('cause_basis'):
            problems.append('%s %s has no cause or no basis' % (code, e['first_date']))
        if len(e['legs']) > 1:
            ds = [datetime.date.fromisoformat(l['date']) for l in e['legs']]
            if (ds[-1] - ds[0]).days > 12:
                problems.append('%s %s spans %d days' % (code, e['first_date'], (ds[-1] - ds[0]).days))
        for l in e['legs']:
            if not (-1 < l['move'] < 20):
                problems.append('%s %s leg move %s out of range' % (code, l['date'], l['move']))

if missing:
    print('FAIL: %d series carry %d legs and no jump_events: %s' % (len(missing), legs, ', '.join(missing)))
    print('FAIL: episodes 0 of an expected %d, legs 0 of an expected %d' % (EXPECTED_EPISODES, EXPECTED_LEGS))
    sys.exit(1)

m = seen.get('MOIN 2026-01-06')
if not m:
    problems.append('MOIN 2026-01-06 episode missing')
else:
    moves = [l['move'] for l in m['legs']]
    if len(m['legs']) != 2 or -0.2308 not in moves or m['cause'] != 'reversed_print':
        problems.append('MOIN 2026-01-06 is not one record holding both legs with a reversed_print cause: %s %s' % (moves, m['cause']))

for key in ('CRST 2025-09-22', 'HBCO 2026-09-21', 'INEG 2026-11-16'):
    e = seen.get(key)
    if not e:
        problems.append('%s episode missing' % key)
    elif e['cause'] != 'one_bar_basis_break_unresolved' or 'audit' not in e['cause_basis']:
        problems.append('%s cause is %s' % (key, e['cause']))

if episodes != EXPECTED_EPISODES:
    problems.append('episodes %d, expected %d' % (episodes, EXPECTED_EPISODES))
if legs + 1 != EXPECTED_LEGS:
    problems.append('recorded legs %d plus the audited one is not %d' % (legs, EXPECTED_LEGS))
if problems:
    print('FAIL: %d problem(s)' % len(problems))
    for q in problems:
        print('  -', q)
    sys.exit(1)

print('PASS: %d series, %d recorded legs plus 1 audited leg = %d legs in %d episodes, every episode with a cause' %
      (series, legs, legs + 1, episodes))
print('PASS: reversed_print %d, one_bar_basis_break_unresolved %d, unresolved_partial_reversal %d, unknown %d' % (
    sum(1 for e in seen.values() if e['cause'] == 'reversed_print'),
    sum(1 for e in seen.values() if e['cause'] == 'one_bar_basis_break_unresolved'),
    sum(1 for e in seen.values() if e['cause'] == 'unresolved_partial_reversal'),
    sum(1 for e in seen.values() if e['cause'] == 'unknown')))
