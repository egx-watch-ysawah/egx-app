#!/usr/bin/env python3
"""Tests for the continuity block: what it says about a code is what that code's own store says.

The property, in words: a code's continuity block is derived from that code's store as the run left it, so a code that
was healed carries no block, a code still behind carries one that names its gap, and a block is never built before the
thing that changes the answer.

Why it exists (28 December 2026): the block was built inside the extend pass, which runs before the per-code repair.
EASB was backfilled across all seven of its missing sessions on 27 December and its page still read «آخرها إقفال 27
ديسمبر 2026، وناقصها 7 جلسات من 17 ديسمبر 2026 لـ 27 ديسمبر 2026» - the last close and the missing sessions the same
date, on a page a reader sees. The block was right about the store it had read and silent about the store that existed.
"""
import json, os, subprocess, sys, tempfile

bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import store_extend_session as S

SESSION = '2026-12-27'


def tree(heal_reaches, behind_ends, stale_block_on_heal=True):
    """A minimal repo: two codes, one that reaches the session and one that does not."""
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'store'))
    json.dump({'dates': []}, open(os.path.join(d, 'egx_holidays.json'), 'w'))
    # the scan days the blocked field is read from: present for the session that would unfreeze the series
    json.dump({'days': {'2026-12-17': {'rows': {'X': {'close': 1.0}}}}}, open(os.path.join(d, 'tv_close_hist.json'), 'w'))
    rows = [{'code': 'TOP', 'status': 'normal', 'as_of': SESSION, 'bars': 5, 'segments': []},
            {'code': 'HEAL', 'status': 'normal', 'as_of': heal_reaches, 'bars': 5, 'segments': []},
            {'code': 'BEH', 'status': 'normal', 'as_of': behind_ends, 'bars': 5, 'segments': []}]
    json.dump({'rows': rows}, open(os.path.join(d, 'store', 'manifest.json'), 'w'))
    json.dump({'excluded': {'BEH': {'class': 'gap', 'store_ends': behind_ends,
                                    'reason': 'store ends %s, not 2026-12-24, so appending 2026-12-27 would skip 2026-12-24' % behind_ends}}},
              open(os.path.join(d, 'store', 'session_extend_report.json'), 'w'))
    for code, ends in (('TOP', SESSION), ('HEAL', heal_reaches), ('BEH', behind_ends)):
        f = {'code': code, 'status': 'normal', 'as_of': ends,
             'segments': [{'source': 'TradingView', 'from': '2025-01-01', 'to': ends, 'bars': 2, 'as_of': ends, 'volume_final': True}],
             'bars': [['2026-12-16', 10.0, 10.0, 10.0, 10.0, 100], [ends, 10.0, 10.0, 10.0, 10.0, 100]]}
        if code == 'HEAL' and stale_block_on_heal:
            # the shape the fault left behind: a block naming a gap that no longer exists
            f['continuity'] = {'as_of': '2026-12-16', 'missing': ['2026-12-17', '2026-12-20'], 'kind': 'store_behind',
                               'reason': 'store ends 2026-12-16, not 2026-12-24, so appending 2026-12-27 would skip 2026-12-24',
                               'computed_for': SESSION}
        json.dump(f, open(os.path.join(d, 'store', code + '.json'), 'w'))
    return d


# C1: a healed code carries no block, in either file. This is the EASB shape.
d = tree(SESSION, '2026-12-16')
cont = S.recompute_continuity(d, SESSION)
t('C1 a code whose store reaches the session carries no continuity block, in the store file and in the manifest',
  'HEAL' not in cont['codes'] and json.load(open(os.path.join(d, 'store', 'HEAL.json'))).get('continuity') is None,
  (cont['codes'].keys(), json.load(open(os.path.join(d, 'store', 'HEAL.json'))).get('continuity')))

# C2: a code still behind keeps one, and it names the gap rather than saying "behind".
beh = json.load(open(os.path.join(d, 'store', 'BEH.json'))).get('continuity') or {}
t('C2 a code still behind carries a block naming its own last session, every missing session, the kind and what blocks it',
  beh.get('as_of') == '2026-12-16' and beh.get('missing') == ['2026-12-17', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-27']
  and beh.get('kind') == 'store_behind' and beh.get('blocked') == 'previous_session_not_stored'
  and beh.get('computed_for') == SESSION and 'store ends 2026-12-16' in (beh.get('reason') or ''), beh)
t('C3 the manifest block and the store block are the same record, so the page and the manifest cannot disagree',
  cont['gap_count'] == 1 and cont['codes'].get('BEH') == beh, (cont['codes'].get('BEH'), beh))

# C4: the repair recomputes in the run that fills, so a healed code cannot keep the label it earned before the repair.
# This is the defect itself: before this change the block was written by the extend pass and the repair never touched it.
d2 = tree('2026-12-24', '2026-12-16')   # HEAL is one session short and the fetch holds that session
fetch = os.path.join(d2, 'fetch.json')
json.dump({'rows': {'HEAL': [{'date': SESSION, 'open': 10.2, 'high': 10.4, 'low': 10.1, 'close': 10.3, 'volume': 5000}]},
           'times': {'HEAL': '2026-12-27T16:30:00+02:00'}, 'errors': {}, 'stopped': None, 'fetched_at': '2026-12-27T16:31:00+02:00'},
          open(fetch, 'w'))
p = subprocess.run([sys.executable, os.path.join('scripts', 'store_extend_session.py'), SESSION, '--repair',
                    '--fetch', fetch, '--root', d2], capture_output=True, text=True, cwd=ROOT)
heal = json.load(open(os.path.join(d2, 'store', 'HEAL.json')))
t('C4 the repair fills the code and clears its block in the same run',
  heal['as_of'] == SESSION and heal.get('continuity') is None
  and 'HEAL' not in (json.load(open(os.path.join(d2, 'store', 'manifest.json'))).get('continuity') or {}).get('codes', {}),
  (heal['as_of'], heal.get('continuity'), p.stdout[-400:], p.stderr[-300:]))
t('C5 the repair says in its own output that it recomputed the block, so a silent skip is not possible',
  'continuity after repair: 1 code(s) do not reach %s' % SESSION in p.stdout, p.stdout[-400:])

# C6: a check that cannot read what it measures fails, it never returns clean.
try:
    S.recompute_continuity(tempfile.mkdtemp(), SESSION)
    raised = False
except Exception:
    raised = True
t('C6 no manifest is a failure, not an empty block: the writer raises instead of reporting zero codes behind', raised)

print('bad=%d' % bad)
sys.exit(1 if bad else 0)
