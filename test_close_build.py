#!/usr/bin/env python3
"""Offline tests for the after-close scripts: final-close rule, gate, flow session guard, close-build checks, merge. Run: python3 test_close_build.py"""
import datetime, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, 'scripts')
from zoneinfo import ZoneInfo
import final_close_rule as F, close_build_gate as G
def strip_comments(text, lang):
    """Comment text is not code (1 January 2027).

    THIS CHECK PASSED WITH THE THING IT MEASURES COMMENTED OUT. test_card_status_wiring.py asserted that the card_status
    generator is wired into the close build by matching substrings line by line, and a '#' line carrying the script name
    and --write satisfied every condition: the build could lose both writers and the suite still printed PASS. The same
    shape sits in any check that decides a wiring by finding a name in a file's text, so comments are stripped before
    the match, per language: # to end of line for yaml, py and sh; // and /* */ for js and ts. Quotes are tracked, so a
    '#' inside a string and the // in https:// are left alone.
    """
    out, i, n, quote = [], 0, len(text), ''
    js = lang in ('js', 'ts', 'tsx', 'mjs')
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == '\\' and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if ch == quote: quote = ''
            i += 1; continue
        if ch in ('"', "'", '`'):
            quote = ch; out.append(ch); i += 1; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        if not js and ch == '#':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        out.append(ch); i += 1
    return ''.join(out)

bad = 0
# THE SUMMARY LINE CARRIES THE SKIPS (main, 30 December 2026). A suite that ends «ALL PASS» with seven SKIPs reads as
# green, and seven fixtures pinned to 2026-12-02 will keep skipping until somebody re-pins them: 89 PASS and 7 SKIP is
# not the same result as 96 and 0, and the difference has to be in the line a reader takes away. This wraps print so the
# last line can say both numbers without every SKIP site carrying a counter.
import builtins as _bi
_COUNT = {'PASS': 0, 'FAIL': 0, 'SKIP': 0}
_print = _bi.print


def print(*a, **k):
    if a and isinstance(a[0], str):
        for _key in _COUNT:
            if a[0].startswith(_key + ' '):
                _COUNT[_key] += 1
                break
    _print(*a, **k)

# Two gates, one file. --side data runs only the assertions that read data files, --side card only the ones that read
# rendered card or page text, so a card assertion can never hold the data commit: close-build step 6 commits and pushes
# the data first, and step 7 then runs the card gate against a tree whose data is already on main. No flag runs every
# assertion, which is what a person running this file by hand gets. The two sides together are the whole file: nothing
# is dropped, and no assertion is skipped by both.
SIDE = 'all'
for _i, _a in enumerate(sys.argv):
    if _a == '--side' and _i + 1 < len(sys.argv): SIDE = sys.argv[_i + 1]
_CARD = set(('PS1 PS2 PS3 PS4 PS5 PP1 PP2 PP3 PP4 PP5 PP6 PP7 PP8 PP9 PP10 PP11 PP12 PP15 PP16 PP17 PP19 PP20 PP21 PP22 PP24 PP25 '
             'PP26 PP27 PP28 PP29 PP30 PP31 PP32 PP33 PP34 PP35 U5 U8 U8b U9 U9b U10 Z1 Z2 Z3 Z3b Z4 Z5').split())
def _side(name): return 'card' if name.split(' ')[0].rstrip(':') in _CARD else 'data'
def t(name, ok, x=None):
    global bad
    if SIDE != 'all' and _side(name) != SIDE: return
    print(('PASS ' if ok else 'FAIL ') + name, '' if ok else repr(x)); bad += 0 if ok else 1
# final-close rule: 15:30 Cairo of the session date
t('R1 16:36 Cairo on the session date is final', F.is_final('2026-12-01T16:36:50+02:00', '2026-12-01'))
t('R2 15:29 Cairo is not final', not F.is_final('2026-12-01T15:29:59+02:00', '2026-12-01'))
t('R3 15:30 Cairo is final', F.is_final('2026-12-01T15:30:00+02:00', '2026-12-01'))
t('R4 a fetch made the day BEFORE the session is not final', not F.is_final('2026-11-30T18:00:00+02:00', '2026-12-01'))
t('R5 UTC time is converted (13:40Z = 15:40 Cairo winter)', F.is_final('2026-12-01T13:40:00+00:00', '2026-12-01') and not F.is_final('2026-12-01T13:20:00+00:00', '2026-12-01'))
t('R6 unreadable input is not final', not F.is_final(None, '2026-12-01') and not F.is_final('x', 'y'))
# gate
d = tempfile.mkdtemp(); os.makedirs(d + '/store')
def w(p, o): json.dump(o, open(d + '/' + p, 'w'))
w('egx_holidays.json', {'dates': ['2026-12-03']}); w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-11-30'}]})
w('tv_close_hist.json', {'days': {'2026-12-01': {'rows': {('C%d' % i): [1] for i in range(30)}}}})
now = lambda s: datetime.datetime.fromisoformat(s).replace(tzinfo=ZoneInfo('Africa/Cairo'))
t('G1 Tuesday 16:45 with the scan present runs', G.decide(d, now('2026-12-01T16:45:00')) == (True, '2026-12-01', 'ok'))
t('G2 16:39 waits', G.decide(d, now('2026-12-01T16:39:00'))[0] is False)
t('G3 Friday never runs', G.decide(d, now('2026-12-04T17:00:00'))[0] is False)
t('G4 a holiday never runs', G.decide(d, now('2026-12-03T17:00:00'))[0] is False)
w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-12-01'}]})
# THE FOURTH QUESTION (27 December 2026), and it changes what "nothing left to do" means in every case below: the store
# holding the day is only half of it. Step 2b commits the store with fairvalue/data_publish.json UNCHECKED, step 6 checks
# it and 6b upgrades it, so a store can hold the session with no run having blessed it. On 27 December run 117 died at 2b,
# the marker stayed unchecked, and every later run declined on 'store already has the day' - the one run that could have
# blessed it could never start, and twenty daily-build runs then refused to deploy a store no deploy may publish. So the
# cases that assert a second run is refused now say the marker names the session checked, and the cases below it say what
# an unblessed marker must do instead.
os.makedirs(d + '/fairvalue', exist_ok=True)
w('fairvalue/data_publish.json', {'checked': True, 'session': '2026-12-01'})
# THE THIRD QUESTION, AND IT IS THE ONE THAT COST THE NIGHT OF 31 DECEMBER 2026 (2 January 2027). The store and the
# analysis can both hold the session while the CARD is a session behind: that night the store and card_status both said
# 2026-12-31, result_card.json said 2026-12-30, and all four evening runs declined on the two questions that agreed -
# four green runs that published nothing. The gate now asks the card too, so every case that asserts a second run is
# refused carries the card on the session, and the two cases below it say what a card behind the store, and a card that
# is not there at all, must do instead.
w('result_card.json', {'session_date': '2026-12-01'})
t('G5 store already has the day: no second run', G.decide(d, now('2026-12-01T18:05:00'))[0] is False)
w('result_card.json', {'session_date': '2026-11-30'})
_g5b = G.decide(d, now('2026-12-01T18:05:00'))
t('G5b the store and the analysis hold the day but the card is behind it: this run is that rebuild',
  _g5b[0] is True and 'card is at 2026-11-30' in _g5b[2], _g5b)
os.remove(d + '/result_card.json')
_g5c = G.decide(d, now('2026-12-01T18:05:00'))
t('G5c no card at all is not a card that matches: this run is the rebuild',
  _g5c[0] is True and 'missing' in _g5c[2], _g5c)
w('result_card.json', {'session_date': '2026-12-01'})
# THE SECOND QUESTION (22 December 2026). The store can hold the session while the analysis does not: that night the
# store committed 2026-12-22 in step 2b, the run died at the card tests, and every later run declined on 'store already
# has 2026-12-22', so 7b could never run. The guard keeps its job - nothing is appended twice - and says which of the two
# states it is in, naming both dates, so a run that is only the missing analysis is allowed and a duplicate still is not.
os.makedirs(d + '/fairvalue', exist_ok=True)
w('fairvalue/card_status.json', {'computed_for': '2026-12-01'})
t('G8 store has the day and the analysis has it too: still no second run', G.decide(d, now('2026-12-01T18:05:00'))[0] is False)
w('fairvalue/card_status.json', {'computed_for': '2026-11-30'})
_g9 = G.decide(d, now('2026-12-01T18:05:00'))
t('G9 store has the day and the analysis does not: this run is the analysis, and the reason names both dates',
  _g9[0] is True and '2026-12-01' in _g9[2] and '2026-11-30' in _g9[2])
# THE THIRD QUESTION (24 December 2026). Store and analysis can both claim the session while the after-close pass never
# ran: on 23 December both said 2026-12-23, all six runs declined, and the intraday files were still unsettled at 07:54
# the next morning. The settle files are written by the pass itself, so they are the state a declined run cannot fake.
w('fairvalue/card_status.json', {'computed_for': '2026-12-01'})
w('signals_prelim.json', {'session_date': '2026-12-01', 'settled': False, 'entries': [{'code': 'AAA'}]})
w('signals_votes_intraday.json', {'session_date': '2026-12-01', 'as_of_close': '2026-11-30'})
_g10 = G.decide(d, now('2026-12-01T18:05:00'))
t('G10 store and analysis claim the day but the intraday files were never settled: this run is the after-close pass',
  _g10[0] is True and 'settled' in _g10[2], _g10)
w('signals_prelim.json', {'session_date': '2026-12-01', 'settled': True, 'entries': []})
w('signals_votes_intraday.json', {'session_date': '2026-12-01', 'as_of_close': '2026-12-01'})
t('G11 both settled for the day: still no second run', G.decide(d, now('2026-12-01T18:05:00'))[0] is False)
w('fairvalue/data_publish.json', {'checked': False, 'session': '2026-12-01'})
_g11b = G.decide(d, now('2026-12-01T18:05:00'))
t('G11b store, analysis and settle all claim the day but the marker never blessed it: this run is the one that can',
  _g11b[0] is True and 'checked' in _g11b[2], _g11b)
w('fairvalue/data_publish.json', {'checked': True, 'session': '2026-11-30'})
_g11c = G.decide(d, now('2026-12-01T18:05:00'))
t('G11c the marker names a different session: this run is the one that can bless this one',
  _g11c[0] is True and 'checked' in _g11c[2], _g11c)
w('fairvalue/data_publish.json', {'checked': True, 'session': '2026-12-01'})
w('signals_prelim.json', {'session_date': '2026-12-02', 'settled': False, 'entries': [{'code': 'BBB'}]})
t('G12 a later session unsettled file is that session business, not a reason to rebuild this one',
  G.decide(d, now('2026-12-01T18:05:00'))[0] is False)
os.remove(d + '/signals_prelim.json'); os.remove(d + '/signals_votes_intraday.json')
w('fairvalue/card_status.json', {'computed_for': '2026-12-01'})
w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-11-30'}]}); w('tv_close_hist.json', {'days': {}})
t('G6 scan not stored yet: waits for the retry', G.decide(d, now('2026-12-01T16:45:00'))[0] is False)
t('G7 21:00 or later: too late', G.decide(d, now('2026-12-01T21:00:00'))[0] is False)
# flow session guard
def guard(new, old):
    w('n.json', new); w('o.json', old); return subprocess.run([sys.executable, 'scripts/flow_session_guard.py', d + '/n.json', d + '/o.json'], capture_output=True, text=True).returncode
S = lambda sess, **st: {'session': sess, 'stocks': {k: {'date': v} for k, v in st.items()}}
t('S1 an older Starta session cannot overwrite a newer one', guard(S('2026-11-26', A='2026-11-26'), S('2026-12-01', A='2026-12-01')) == 1)
t('S2 one stock older than the committed file fails', guard(S('2026-12-01', A='2026-12-01', B='2026-11-26'), S('2026-12-01', A='2026-12-01', B='2026-12-01')) == 1)
t('S3 same session passes (Starta official replaces TradingView)', guard(S('2026-12-01', A='2026-12-01'), S('2026-12-01', A='2026-12-01')) == 0)
t('S4 a newer session passes', guard(S('2026-12-02', A='2026-12-02'), S('2026-12-01', A='2026-12-01')) == 0)
# history merge: only dates after the last row, twice = once
os.makedirs(d + '/h'); json.dump({'A': [{'date': '2026-11-26', 'close': 1}]}, open(d + '/h/chunk_0.json', 'w')); w('add.json', {'A': [{'date': '2026-11-26', 'close': 9}, {'date': '2026-11-29', 'close': 2}]})
for _ in range(2): subprocess.run([sys.executable, 'scripts/flow_hist_merge.py', d + '/h', d + '/add.json'], capture_output=True)
h = json.load(open(d + '/h/chunk_0.json'))['A']
t('M1 merge adds only the later date, never rewrites the old row, and is idempotent', [r['date'] for r in h] == ['2026-11-26', '2026-11-29'] and h[0]['close'] == 1, h)
# the live data: the real checks on the committed tree
SESSION = json.load(open('store/index.json'))['as_of_max']   # the committed build's own session, not a pinned day
# PP5, PP9, PP10, PP12, PP22, PP28 and PP33 state the 2 Dec 2026 prices and peer dates of MASR and its peers; on any other session they stand down and say so (same rule as test_v51_multiples.mts)
_PIN = '2026-12-02'
def tp(name, ok, x=None):
    if SESSION == _PIN: t(name, ok, x)
    else: print('SKIP ' + name + ' (pinned to ' + _PIN + ', store session is ' + SESSION + ')')
r = subprocess.run([sys.executable, 'scripts/close_build_check.py', SESSION], capture_output=True, text=True)
t('C1 close_build_check passes on the committed ' + SESSION + ' build', r.returncode == 0, r.stdout[-400:])
# signals: the shared bar layer includes the store, the ledger rewinds, the close check sees the spark tab
import importlib, live_common as LC, shutil
cwd0 = os.getcwd(); e = tempfile.mkdtemp(); os.makedirs(e + '/idx'); os.makedirs(e + '/store'); os.chdir(e)
json.dump({'bars': [['2026-11-25', 1, 1, 1, 1, 1], ['2026-11-26', 1, 1, 1, 2, 1]]}, open('idx/AAA.json', 'w')); json.dump({'bars': [['2026-11-26', 1, 1, 1, 3, 1], ['2026-12-01', 1, 1, 1, 4, 1]]}, open('store/AAA.json', 'w')); json.dump({'bars': [['2026-12-01', 1, 1, 1, 5, 1]]}, open('store/BBB.json', 'w')); json.dump({'rows': {}}, open('store/index.json', 'w'))
B = LC.bars_by_code()
t('L1 bars_by_code merges store into idx by date, the store wins on a shared date', [x[0] for x in B['AAA']] == ['2026-11-25', '2026-11-26', '2026-12-01'] and B['AAA'][1][4] == 3, B.get('AAA'))
t('L2 a store-only code is included, store/index.json is not read as a code', set(B) == {'AAA', 'BBB'}, sorted(B))
json.dump({'official_through': '2026-11-29', 'processed_through': '2026-11-29', 'entries': [{'id': 'a', 'fired_at': '2026-11-26'}, {'id': 'b', 'fired_at': '2026-11-29'}], 'held_back': {'x': 1}, 'partial_sessions': [1], 'tv_reconcile': [1]}, open('signals_live_ledger.json', 'w'))
r2 = subprocess.run([sys.executable, cwd0 + '/scripts/ledger_rewind.py', '2026-11-26', '--root', e], capture_output=True, text=True); LG = json.load(open('signals_live_ledger.json'))
t('L3 ledger_rewind keeps entries up to the date and clears the partial state', r2.returncode == 0 and LG['processed_through'] == '2026-11-26' and [x['id'] for x in LG['entries']] == ['a'] and 'held_back' not in LG and LG['partial_sessions'] == [] and LG['tv_reconcile'] == [], (r2.stdout, LG))
os.chdir(cwd0)
import close_build_check as CC
src = strip_comments(open('scripts/close_build_check.py').read(), 'py')
t('L4 close check fails when the spark tab is not on the session (source check)', "signals_tab as_of_close" in src and "processed_through" in src and "held-back or partial" in src)
t('L5 close-build runs the index pass with INDEX_CLOSE_PASS and commits egx30_level.json', 'INDEX_CLOSE_PASS=1 python3 scripts/egx30_level.py' in open('.github/workflows/close-build.yml').read() and 'egx30_level.json' in open('.github/workflows/close-build.yml').read().split('Commit and push')[1])
t('L6 signals-gen also runs after flow-signal and close-build', all(x in open('.github/workflows/signals-gen.yml').read().split('workflow_run:')[1].split('schedule:')[0] for x in ('prelim-bar', 'flow-signal', 'close-build')))
# L7/L8: the price freshness gate must run after the card commit and independent of the card checks. It exists to report
# the very failure that skips a card commit, and on 10 Dec 2026 it was skipped by it: step 7 refused two card texts and the
# site went live with cards a session behind and nothing shouted. Its condition names the data commit, never the card steps.
_cb = open('.github/workflows/close-build.yml', encoding='utf8').read()
_steps = _cb.split('\n      - name: ')
_g8 = [x for x in _steps if x.startswith('8. Price freshness gate')]
_g8head = _g8[0].split('\n        run:')[0] if _g8 else ''
t('L7 the price freshness gate runs whatever the card checks did (a card-check failure cannot skip it)', len(_g8) == 1 and 'steps.commit_data.outcome' in _g8head and 'commit_cards' not in _g8head and '!cancelled()' in _g8head, _g8head or 'step 8 not found')
t('L8 the freshness gate still follows the card commit, and the card commit still waits for the card checks', _cb.index('7b. Commit and push the card text') < _cb.index('8. Price freshness gate') < _cb.index('Open the blocked issue') and _g8head.index('commit_data') > 0 and 'id: commit_cards' in _cb)
# L9: one rounding rule, in the sync and in the check that reports what the sync left behind. When the check's
# tolerance was the wider of the two it could not report the very shapes the sync kept: on 10 Dec 2026 UTOP's page
# printed 79.19 against a card price of 79.23 and the check passed it, and FAIT's 15 survived as a rounding accident.
import pages_price_sync as _PPS, pages_price_check as _PPC
_probes = [(14.49, '15'), (320.3, '321'), (48.2, '48.20'), (60.42, '61'), (79.19, '79.23'), (11.29, '11.37'), (99.2, '99.01')]
_rule = [(a, b) for a, b in _probes if _PPS.same(a, b) != _PPC.same(a, b)]
# A gate whose exit code is piped into tee is not a gate: the shell reports tee's status. On 24 December 2026 step 7a3
# ran `page_price_vs_slim.py | tee` with no pipefail, CSAG's page printed 34.42 against a slim of 34.98, the script
# exited 1, the step reported success, and 7b then committed the page the check had just refused.
_cbs = open('.github/workflows/close-build.yml', encoding='utf8').read().split('\n')
_steps, _cur = [], None
for _l in _cbs:
    if re.match(r'^      - name:', _l): _cur = [_l]; _steps.append(_cur)
    elif _cur is not None: _cur.append(_l)
_leaky = []
for _s in _steps:
    _blk = '\n'.join(_s)
    if '| tee' not in _blk or 'continue-on-error: true' in _blk or 'set -o pipefail' in _blk: continue
    for _l in _s:
        if re.search(r'python3 .*\|\s*tee', _l) and '|| true' not in _l: _leaky.append(_s[0].strip()[:60] + ' :: ' + _l.strip()[:80])
# The extend report's excluded entries: a code, the store date it ends at, the class, and the run's own words. The
# served file was already keyed by code, but each value was a bare sentence, so the date and the class existed only
# inside prose (main, 25 December 2026).
import store_extend_session as _SE
_g = _SE.excl_entry('store ends 2026-12-16, not 2026-12-23, so appending 2026-12-24 would skip 2026-12-23')
_f = _SE.excl_entry('source returns 39 bars, under the 60-bar store floor')
_o = _SE.excl_entry('move -23.6% vs previous close 5.47 (not reconciled)')
t('L11 an excluded code carries its class, the store date it ends at, and the reason unchanged',
  _g == {'class': 'gap', 'store_ends': '2026-12-16', 'reason': 'store ends 2026-12-16, not 2026-12-23, so appending 2026-12-24 would skip 2026-12-23'}
  and _f['class'] == 'under_floor' and _f['store_ends'] is None and _o['class'] == 'other' and _o['reason'].startswith('move'), (_g, _f, _o))
_rep = json.load(open('store/session_extend_report.json'))
# The reader still understands an older report, whose values are bare sentences: the same code must land on the same
# kind from either shape, or a report written before today and a continuity record written after it would disagree.
_man = {'rows': [{'code': 'CFGH', 'as_of': '2026-12-16', 'status': 'normal'}]}
# A SCRATCH ROOT, NOT '.'. build_continuity writes the record into the code's own store file, so calling it on the repo
# rewrote the committed store/CFGH.json in the working tree every time this suite ran - and a test that mutates the
# committed store can put a stray store change into any commit made after it. (main, 25 December 2026)
_croot = tempfile.mkdtemp(); os.makedirs(_croot + '/store')
json.dump({'code': 'CFGH', 'bars': []}, open(_croot + '/store/CFGH.json', 'w'))
_orig = _SE.sessions_between
_SE.sessions_between = lambda root, a, b: ['2026-12-23']
try:
    _k1 = _SE.build_continuity(_croot, '2026-12-24', {'CFGH': 'store ends 2026-12-16, not 2026-12-23, so appending 2026-12-24 would skip 2026-12-23'}, _man, {})['codes']['CFGH']['kind']
    _k2 = _SE.build_continuity(_croot, '2026-12-24', {'CFGH': _SE.excl_entry('store ends 2026-12-16, not 2026-12-23, so appending 2026-12-24 would skip 2026-12-23')}, _man, {})['codes']['CFGH']['kind']
    # the record has to REACH the code's own file, which is why the root is not free: assert it landed in the scratch
    # tree, so pointing this at a temp dir cannot quietly turn the test into a call that writes nowhere.
    _k3 = json.load(open(_croot + '/store/CFGH.json')).get('continuity', {}).get('kind')
finally:
    _SE.sessions_between = _orig
t('L13 the continuity reader gives the same kind for an old sentence and the new object', _k1 == _k2 == 'store_behind', (_k1, _k2))
t('L13b the continuity record is written into the code\'s own store file, and this suite writes it in a scratch root', _k3 == 'store_behind', _k3)
t('L12 the report keys every exclusion by code (the class and date are the new fields, the key is not)',
  isinstance(_rep.get('excluded'), dict) and len(_rep['excluded']) == _rep['excluded_count'] and all(len(c) <= 5 for c in _rep['excluded']), list(_rep.get('excluded', {}))[:5])
t('L10 a gating command piped into tee carries pipefail (a gate whose exit code is swallowed is not a gate)', not _leaky, _leaky)
t('L9 the page sync and the page check use one rounding rule (the check reports what the sync refuses to keep)',
  not _rule and not _PPS.same(79.19, '79.23') and not _PPS.same(320.3, '321') and _PPS.same(48.2, '48.20'), _rule)
# provenance, final volume, settle
import signals_gen as SG
e2 = tempfile.mkdtemp(); os.makedirs(e2 + '/store'); os.chdir(e2)
json.dump({'segments': [{'source': 'Starta Markets', 'from': '2025-01-01', 'to': '2026-11-26'}, {'source': 'TradingView', 'from': '2026-11-29', 'to': '2026-12-01', 'volume_final': True}]}, open('store/AAA.json', 'w'))
json.dump({'segments': [{'source': 'TradingView', 'from': '2026-11-29', 'to': '2026-12-01', 'volume_final': False}]}, open('store/BBB.json', 'w'))
t('P1 a fire on a Starta bar says Starta, confirmed, volume starta for volspike only', SG.bar_provenance('AAA', '2026-11-26', 'volspike', False) == {'source': 'Starta Markets', 'confirmed_by_starta': True, 'vol_basis': 'starta'} and SG.bar_provenance('AAA', '2026-11-26', 'breakout60', False)['vol_basis'] is None)
t('P2 a fire on a final TradingView bar says tv_final (volspike and locked combo), none for a close-only signal', SG.bar_provenance('AAA', '2026-12-01', 'volspike', False) == {'source': 'TradingView', 'confirmed_by_starta': False, 'vol_basis': 'tv_final'} and SG.bar_provenance('AAA', '2026-12-01', 'breakout60', True)['vol_basis'] == 'tv_final' and SG.bar_provenance('AAA', '2026-12-01', 'rsi30', False)['vol_basis'] is None)
t('P3 a non-final TradingView segment says tv_not_final', SG.bar_provenance('BBB', '2026-12-01', 'volspike', False)['vol_basis'] == 'tv_not_final')
t('P4 no store file: Starta', SG.bar_provenance('ZZZ', '2026-12-01', 'volspike', False)['source'] == 'Starta Markets')
ep = lambda h, m: int(datetime.datetime(2026, 12, 1, h, m, tzinfo=ZoneInfo('Africa/Cairo')).timestamp())
t('P5 scan row final only from 15:30 Cairo', SG.tv_row_final(ep(15, 30)) and SG.tv_row_final(ep(16, 36)) and not SG.tv_row_final(ep(15, 29)) and not SG.tv_row_final(ep(15, 20)))
json.dump({'session_date': '2026-12-01', 'settled': False, 'entries': [{'code': 'X'}], 'generated_at': 'old'}, open('signals_prelim.json', 'w')); json.dump({'session_date': '2026-12-01', 'as_of_close': '2026-11-30', 'stocks': [{'code': 'ORHD'}], 'generated_at': 'old'}, open('signals_votes_intraday.json', 'w'))
r3 = subprocess.run([sys.executable, cwd0 + '/scripts/intraday_settle.py', '2026-12-01'], capture_output=True, text=True); SP = json.load(open('signals_prelim.json')); SV = json.load(open('signals_votes_intraday.json'))
t('P6 intraday_settle empties both intraday files for the session and stamps the real time', r3.returncode == 0 and SP['settled'] is True and SP['entries'] == [] and SV['stocks'] == [] and SV['as_of_close'] == '2026-12-01' and SP['generated_at'] != 'old', (r3.stdout, SP, SV))
json.dump({'session_date': '2026-11-30', 'settled': False, 'entries': [1]}, open('signals_prelim.json', 'w'))
subprocess.run([sys.executable, cwd0 + '/scripts/intraday_settle.py', '2026-12-01'], capture_output=True, text=True)
t('P7 a file of another session is left alone', json.load(open('signals_prelim.json'))['entries'] == [1])
os.chdir(cwd0)
cb = open('.github/workflows/close-build.yml').read()
t('P8 close-build runs the settle step before the index step and commits both intraday files', 'intraday_settle.py' in cb and cb.index('intraday_settle.py') < cb.index('INDEX_CLOSE_PASS') and 'signals_prelim.json signals_votes_intraday.json' in cb.split('Commit and push')[1])
# fires on a price still قيد التأكيد: flagged, not counted, not called confirmed; counted again when the flag clears
e3 = tempfile.mkdtemp(); RJ = json.load(open('fairvalue/ranges.json'))
# the flagged set is chosen here, not read from the day's data: strip every flag, find the codes that fired on the session, flag up to two of them
for _r in RJ['rows'].values(): _r.pop('price_unconfirmed', None)
def run_sig(rj, out):
    os.makedirs(out, exist_ok=True); json.dump(rj, open(out + '/r.json', 'w'))
    env = dict(os.environ, FAKE_NOW=datetime.datetime.fromisoformat(SESSION + 'T19:40:00').replace(tzinfo=ZoneInfo('Africa/Cairo')).isoformat(), SIG_OUT_DIR=out, SIG_RANGES=out + '/r.json')
    r = subprocess.run([sys.executable, 'scripts/signals_gen.py'], capture_output=True, text=True, env=env); return r.returncode, json.load(open(out + '/signals_live_ledger.json')), json.load(open(out + '/signals_tab.json'))
rc0, L0, T0 = run_sig(RJ, e3 + '/z'); flagged = sorted({x['code'] for x in L0['entries'] if x['fired_at'] == SESSION and x['code'] in RJ['rows']})[:2]
# the flag only reaches an entry whose fired_at equals its ranges row's price_date (signals_gen.py, the loop over
# entries), so the fixture writes that date itself: otherwise this test asks whether step 5 regenerated ranges.json in
# this tree, not whether the flag works - on a tree whose ranges still name an older close the flag lands on nothing
# and U1 fails in place of U4 (24 December 2026, found reading run #110's red)
RJ = json.loads(json.dumps(RJ)); [RJ['rows'][c].update({'price_date': SESSION, 'price_unconfirmed': True}) for c in flagged]
rc1, L1, T1 = run_sig(RJ, e3 + '/a'); fl1 = [x for x in L1['entries'] if x.get('price_unconfirmed') and x['code'] in flagged]   # only the flags this test set: older ledger entries keep the flag they were stored with
RJ2 = json.loads(json.dumps(RJ)); [RJ2['rows'][c].pop('price_unconfirmed', None) for c in flagged]
rc2, L2, T2 = run_sig(RJ2, e3 + '/b'); fl2 = [x for x in L2['entries'] if x.get('price_unconfirmed') and x['code'] in flagged]
t('U1 a fire on a flagged price carries price_unconfirmed', rc1 == 0 and {x['code'] for x in fl1} == {x['code'] for x in L1['entries'] if x['code'] in flagged and x['fired_at'] == SESSION} and len(fl1) >= 1, [(x['code'], x['signal']) for x in fl1])
t('U2 flagged fires are left out of every counter', L1['counters']['discovered_stocks'] == len({x['code'] for x in L1['entries'] if not x.get('price_unconfirmed')}) and sum(L1['counters'][k] for k in ('worked', 'failed', 'pending')) == len([x for x in L1['entries'] if not x.get('price_unconfirmed')]), L1['counters'])
# THE TAB HAS ONE ROW PER CODE AND THE LEDGER ONE PER FIRE (29 December 2026). A code that fires on two signals in one
# session is two ledger entries and one tab row, so comparing the tab's rows to the flagged ENTRIES compared a
# per-code view to a per-fire one - the same mistake U4's own comment describes for discovered_stocks. Both sides
# can agree on the set of CODES whose fire carried the flag, and len(scodes) >= 1 keeps the clause from passing
# vacuously on a tree where no flag was stamped at all.
scodes = {x['code'] for x in fl1 if x['fired_at'] == SESSION}
tf = [s for s in T1['signals'] if s.get('price_unconfirmed') and s['code'] in flagged]
t('U3 their tab status_ar has قيد التأكيد and not مؤكدة', len(tf) == len(scodes) and len(scodes) >= 1 and all('قيد التأكيد' in s['status_ar'] and 'مؤكدة' not in s['status_ar'] for s in tf), [s['status_ar'] for s in tf])
# U4 counted discovered_stocks, which is a set of distinct unflagged CODES: a code that was already in the ledger
# from an older fire adds no code when its flag clears, so the clause could never pass on a tree where the flag
# worked. On 24 December 2026 the run's own payload printed discovered 108 on both sides while pending moved
# 80 -> 82, and the build was red on a clause that was measuring the wrong quantity. What the assertion means is
# that the same FIRES are counted again, so it counts entries, not codes, and requires the rise to equal the
# fires that were left out - which also means it cannot pass when no flag was stamped at all (len(fl1) == 0).
_counted = lambda L: sum(L['counters'][k] for k in ('worked', 'failed', 'pending'))
# The counters count CODES (discovered_stocks is a set of codes and worked/failed/pending partition them), so the rise
# when the flag clears is the number of flagged CODES, not the number of flagged fires: two codes with two fires each
# give a rise of 2 against a fire count of 4, which is what made this clause red on 29 December. The flag on an
# older entry is expected to survive - the fixture's own note on fl1 says so - so only this session's entries are
# asked to have cleared.
t('U4 when the flag clears the same fires count and are called confirmed', rc2 == 0 and not [x for x in fl2 if x['fired_at'] == SESSION] and len(scodes) >= 1 and _counted(L2) - _counted(L1) == len(scodes) and all('مؤكدة' in s['status_ar'] for s in T2['signals'] if s['code'] in scodes), (_counted(L1), _counted(L2), len(scodes), L1['counters'], L2['counters']))
hs = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
t('U5 the Home cards: counts skip flagged fires, the price shows (قيد التأكيد)', "x.price_unconfirmed !== true) : []" in hs and "' (قيد التأكيد) '" in hs)
cb2 = open('.github/workflows/close-build.yml').read()
t('U6 close-build runs the signals step after unconfirmed_flags', cb2.index('unconfirmed_flags.py') < cb2.index('python3 scripts/signals_gen.py'))
eg = json.load(open('egx30_level.json'))
# U7: the tick has to be consistent with the file's OWN values, not with a fixed clock and not with the read's date. The
# file's date comes from the data in it (24 December 2026): at 10:00 on the 24th the loop legitimately wrote a file whose
# session_date is the 23rd, because the scanner had not printed the 24th yet, and a tick dated the 24th would be a lie. The scanner runs about 15
# minutes behind and its indices tick less often, so a read taken at 14:42 Cairo legitimately carries a 14:11 tick - which
# is what this file held on 23 December 2026, when the last write was the live loop and not the close pass. The assertion
# that every tick reads 14:25-14:35 was true only for a file written after the scanner caught up to the close, so it
# failed a correct file. What must hold: a tick is present, it is at or before our read, it is on the read's own date, and
# it is never after the close.
_eg_read = datetime.datetime.fromisoformat(str(eg['fetched_at_utc']).replace('Z', '+00:00')).astimezone(ZoneInfo('Africa/Cairo'))
_eg_tick = lambda v: datetime.datetime.fromtimestamp(v['scanner_update_time'], ZoneInfo('Africa/Cairo'))
t('U7 egx30_level carries the times note and a scanner tick consistent with its own values (a tick at or before the read, on the file\'s own session date, never after 14:35 Cairo)', 'times_note' in eg and all(isinstance(v.get('scanner_update_time'), int) for v in eg['indices'].values()) and all(_eg_tick(v) <= _eg_read and _eg_tick(v).strftime('%Y-%m-%d') == str(eg.get('session_date')) and _eg_tick(v).strftime('%H:%M') <= '14:35' for v in eg['indices'].values()), (_eg_read.strftime('%H:%M'), [(k, _eg_tick(v).strftime('%Y-%m-%d %H:%M')) for k, v in eg['indices'].items()], eg.get('session_date'), eg.get('times_note')))
# U8 the UI bundle must compile (esbuild); file-reading tests alone missed a comment that swallowed a function
import subprocess, os
_nm = os.path.exists('node_modules') or os.path.exists('/tmp/w/node_modules')
if _nm:
    _r = subprocess.run(['node', '-e', "const e=require('esbuild');for(const f of ['ui2026/HomeSignals.tsx','appbar.tsx','refresh.tsx','homeboard.tsx'])e.transformSync(require('fs').readFileSync(f,'utf8'),{loader:'tsx'})"], capture_output=True, text=True, env=dict(os.environ, NODE_PATH='/tmp/w/node_modules'))
    t('U8 HomeSignals.tsx and appbar.tsx compile (esbuild transform)', _r.returncode == 0, _r.stderr[:300])
    _src = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
    # the guarantee, not the shape: the badge counts distinct codes over rows that are neither flagged nor resolved. Pinning the
    # whole expression made a legitimate change (live-only) fail a test that was still true of the behaviour (25 Dec 2026).
    import re as _re
    _m = _re.search(r'useSignalStocks\s*=\s*\(\)\s*=>\s*\{(.*?)\};', _src, _re.S)
    _b = _m.group(1) if _m else ''
    t('U8b badge count (useSignalStocks) counts distinct codes, skips flagged fires and resolved sparks', bool(_b) and 'price_unconfirmed !== true' in _b and 'LIVE_ST(s)' in _b and '.code' in _b and 'size' in _b, _b[:200])
else:
    print('SKIP U8 (no node_modules)')

# U9 closed-market source line and spark count sentence (source checks; no browser render)
_rf = open('refresh.tsx', encoding='utf8').read(); _hs = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
t('U9 refresh srcLine: no "newer snapshot to come" line when the market is closed and a close date or TradingView close is known', "sourceState.tv === 'stale' ? (!inSessionNow() && (tvc || closeDate || !afterCloseCairo(fileAt)) ? ''" in _rf)
t('U9b spark count sentence uses the same rows as the counter: live and unflagged', "Object.keys(byc).length" in _hs and "crows.length" in _hs and "crows = liveRows" in _hs and "rows.filter(s => LIVE_ST(s) && s.price_unconfirmed !== true)" in _hs)

# U10 portfolio page: closed-market base sentence names both dates; stale line silent unless the file is after the close
_hb = open('homeboard.tsx', encoding='utf8').read()
t('U10 portfolio sentence says change of today date compared with the base close date', "!inSessionNow() && dataIsToday() && lastBarAr() && refDateAr()) ? <>النسبة = تغيّر {lastBarAr()} مقارنة بإقفال {refDateAr()}" in _hb)

# P: peer-multiple reprice (stocks in fairvalue/peer_reprice_codes.json; MASR is the worked example)
_CODES = json.load(open('fairvalue/peer_reprice_codes.json'))['codes']
import shutil, hashlib
def _sha(p): return hashlib.sha1(open(p, 'rb').read()).hexdigest()
def _pilot_tree(mod=None):
    r = tempfile.mkdtemp()
    shutil.copytree('fairvalue', r + '/fairvalue'); shutil.copytree('scripts', r + '/scripts', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree('studies_rest/studies_rest/pb', r + '/studies_rest/studies_rest/pb'); shutil.copytree('store', r + '/store')
    if mod: mod(r)
    return r
def _pilot(r): return json.loads(subprocess.run([sys.executable, 'scripts/pilot_peer_reprice.py', r], capture_output=True, text=True, check=True, cwd=r).stdout)
def _tree_hash(r): return {os.path.relpath(os.path.join(a, f), r): _sha(os.path.join(a, f)) for a, _, fs in os.walk(r) for f in fs if '__pycache__' not in a and not a.endswith('scripts')}
r1 = _pilot_tree(); h0 = _tree_hash(r1); r0 = json.load(open(r1 + '/fairvalue/ranges.json'))['rows']; o1 = json.loads(subprocess.run([sys.executable, 'scripts/pilot_peer_reprice.py', r1, '--dry'], capture_output=True, text=True, check=True, cwd=r1).stdout); _pilot(r1); h1 = _tree_hash(r1)
changed = sorted(k for k in h1 if h0.get(k) != h1[k])
# fairvalue/card_number_baseline.json IS ON THIS LIST ON PURPOSE (2 January 2027). The writer took over the number
# ceiling on 30 December 2026 - pilot_peer_reprice.py writes it rather than a person editing it - and this allowlist was
# never told, so the assertion has been red since that day. It was invisible: on 31 December the run failed at 4zg
# before reaching the card side, and every run after it declined at the gate, so nothing ran this assertion at all.
t('PP1 reprice touches only the shared fairvalue tables, the frozen factor file, the number ceiling and the pb cards of the enabled codes', set(changed) <= {'fairvalue/inputs.json', 'fairvalue/ranges.json', 'fairvalue/card_templates.json', 'fairvalue/pilot_peer_bvps.json', 'fairvalue/card_number_baseline.json'} | {'studies_rest/studies_rest/pb/%s.json' % c for c in _CODES}, changed)
# A CARD THE PILOT REFUSES IS AN OUTCOME, NOT A CRASH. This test used to index o1['MASR']['after'] directly, so a
# legitimate refusal killed the whole suite with a KeyError and close-build step 6 died in a traceback that named
# nothing: on 20 December 2026 the MASR card's printed band did not reproduce its own range, the pilot said so, and
# the run went red with no failing assertion (main, 20 December 2026). A refusal now passes ONLY when it matches a
# refusal the pilot can actually produce, the reason is printed by name, and every refusal in the run is listed. An
# unnamed or unrecognised refusal fails. A card that returns an entry is checked exactly as before.
#
# The catalogue is derived from scripts/pilot_peer_reprice.py itself, one pattern per `raise No(...)` site, so a new
# refusal path cannot appear without being recognised here: it would fail PP0 on the run that introduced it. `%s` and
# `%d` become `.*` because those reasons interpolate codes, numbers and dates.
def _refusal_patterns(path='scripts/pilot_peer_reprice.py'):
    import re as _re
    out = []
    for _lit in _re.findall(r"raise No\(('[^']*'|\"[^\"]*\")", open(path, encoding='utf8').read()):
        _s = _lit[1:-1]
        if not _s: continue
        _rx = _re.escape(_s).replace('%%', '%').replace('%s', '.*').replace('%d', '.*')
        out.append((_s, _re.compile('^' + _rx + '$')))
    return out
_REFUSALS = _refusal_patterns()
def _refusal_name(reason):
    if not isinstance(reason, str) or not reason.strip(): return None
    for _s, _rx in _REFUSALS:
        if _rx.match(reason): return _s
    return None
_s1k = {c: v.get('skipped') for c, v in (o1 or {}).items() if isinstance(v, dict) and 'skipped' in v}
_e1k = {c: v for c, v in (o1 or {}).items() if isinstance(v, dict) and isinstance(v.get('after'), dict)}
print('pilot: %d card(s) returned an entry, %d refused' % (len(_e1k), len(_s1k)))
for _c in sorted(_s1k):
    print('  refused %s: %s%s' % (_c, _s1k[_c], '' if _refusal_name(_s1k[_c]) else '   <-- UNRECOGNISED REASON'))
print('refusals by kind: %s' % json.dumps({k: sum(1 for r in _s1k.values() if _refusal_name(r) == k) for k in sorted({_refusal_name(r) or '<unrecognised>' for r in _s1k.values()})}, ensure_ascii=False))
t('PP0 every card the pilot refused carries a refusal the pilot can produce (%d patterns from its own source)' % len(_REFUSALS),
  bool(_s1k) and not [c for c, r in _s1k.items() if _refusal_name(r) is None],
  {c: r for c, r in _s1k.items() if _refusal_name(r) is None})
A = (o1.get('MASR') or {}).get('after'); rr = json.load(open(r1 + '/fairvalue/ranges.json'))['rows']
if A is None: print('SKIP PP3 PP4 PP5 PP11 PP12: MASR was refused by the pilot (%r, recognised as %r), so the assertions that read its entry cannot run; PP0 is the check on that refusal' % ((o1.get('MASR') or {}).get('skipped'), _refusal_name((o1.get('MASR') or {}).get('skipped'))))
t('PP2 only enabled rows of ranges.json can change', all(rr[k] == r0[k] for k in r0 if k not in _CODES))
ix = json.load(open('store/index.json'))['rows']; bvf = json.load(open(r1 + '/fairvalue/pilot_peer_bvps.json'))['rows']['MASR']
def _q(v, p): v = sorted(v); i = p * (len(v) - 1); lo = int(i); return v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (i - lo)
def _rhu2(x):
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(round(x, 8))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))   # the pilot's own rhu: half-up at the decimals MASR's panel prints (2)
_pb_masr = json.load(open('studies_rest/studies_rest/pb/MASR.json'))
_pb_printed = {p['code']: p for p in _pb_masr['peers'] if p.get('applied')}
def _peer_mult(c):
    """A peer's multiple from its store close over the frozen book value, recomputed on every session: no pinned date, no reading of the card's own numbers. A peer with no newer close than its printed one keeps its printed multiple, which is the pilot's own rule."""
    row = ix.get(c) or {}
    if isinstance(row.get('close'), (int, float)) and (row.get('date') or '') >= (_pb_printed.get(c, {}).get('date') or ''):
        return _rhu2(row['close'] / bvf[c]['bvps'])
    return (_pb_printed.get(c) or {}).get('pb')
ms = [_peer_mult(c) for c in bvf]
if A is not None:
    t('PP3 band = interpolated quartiles of close / frozen book value (independent recompute)', None not in ms and all(abs(_rhu2(_q(ms, p_)) - A['mult'][k]) < 1e-9 for p_, k in ((.25, 'low'), (.5, 'base'), (.75, 'high'))), (ms, A['mult']))
if A is not None:
    # THE DATE IS THE STATEMENT'S OWN, NOT THE DAY THE NUMBER WAS READ (30 December 2026). This assertion pinned
    # 2026-11-26, which was the read date; the batch moved every such row to the date its own statement carries, and a
    # constant naming the fault the data has just stopped having is a test that fails when the fault is fixed. It reads
    # the date off the page's own book_value instead, so it checks the agreement rather than a remembered value.
    from base_from_field import ar_date as _ar_date
    try:
        _bv_pg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                             'studies_rest/studies_rest/pages/MASR.json'), encoding='utf-8'))
        _bv_s = (list((_bv_pg.get('stocks') or {}).values()) or [{}])[0].get('book_value') or {}
        _stmt_date = _ar_date(_bv_s.get('as_of_ar') or '')
    except Exception:
        _stmt_date = '2026-11-26'
    t('PP4 range = base x band multiple, base unchanged, and its date is the statement\'s own (%s)' % (_stmt_date or 'none'),
      rr['MASR']['base'] == 6.29 and rr['MASR']['base_date'] == _stmt_date and rr['MASR']['range']['low'] == round(6.29 * A['mult']['low'], 2) and rr['MASR']['range']['high'] == round(6.29 * A['mult']['high'], 2), rr['MASR'])
if A is not None:
    tp('PP5 multiple date is the real one: 2026-12-02 on 10 peers, OBRI is on 2026-11-30', rr['MASR']['mult_date'] == '2026-12-02' and rr['MASR']['mult_dates'] == {'2026-11-30': 1, '2026-12-02': 10} and A['peers']['OBRI'][1] == '2026-11-30', rr['MASR'].get('mult_dates'))
# PP6's payload used to be None: on a failure it printed "FAIL PP6 ... None", which says something moved and not what -
# the third red today that could not say what it measured. A second run that changes something is a bug in a writer, and the
# person reading the red needs the field, the before and the after, not a hash that differs.
_s1 = _tree_hash(r1)
_SNAP = {}
for _f6 in ('fairvalue/inputs.json', 'fairvalue/ranges.json', 'fairvalue/card_templates.json', 'fairvalue/pilot_peer_bvps.json'):
    if os.path.exists(os.path.join(r1, _f6)): _SNAP[_f6] = json.load(open(os.path.join(r1, _f6)))
for _c6 in _CODES:
    _p6 = 'studies_rest/studies_rest/pb/%s.json' % _c6
    if os.path.exists(os.path.join(r1, _p6)): _SNAP[_p6] = json.load(open(os.path.join(r1, _p6)))
def _delta6():
    out = []
    for _f6, _old in _SNAP.items():
        _new = json.load(open(os.path.join(r1, _f6)))
        if _old == _new: continue
        if isinstance(_old, dict) and isinstance(_new, dict):
            for _k6 in sorted(k for k in set(_old) | set(_new) if _old.get(k) != _new.get(k))[:4]:
                out.append('%s.%s: %s -> %s' % (_f6, _k6, json.dumps(_old.get(_k6), ensure_ascii=False)[:200], json.dumps(_new.get(_k6), ensure_ascii=False)[:200]))
        else:
            out.append('%s: rewritten' % _f6)
    if not out:
        _h6 = _tree_hash(r1)
        out = ['a file changed that this test does not snapshot: %s' % [k for k in _h6 if _s1.get(k) != _h6[k]]]
    return out[:12]
o2 = _pilot(r1)
t('PP6 second run changes nothing (idempotent)', _tree_hash(r1) == _s1, _delta6())
def _bump(r):
    j = json.load(open(r + '/store/index.json')); j['rows']['TMGH']['close'] = 100.0; json.dump(j, open(r + '/store/index.json', 'w'))
r2 = _pilot_tree(_bump); _pilot(r2); t('PP7 the frozen book value does not follow the price (a new close moves only that peer multiple)', json.load(open(r2 + '/fairvalue/pilot_peer_bvps.json'))['rows']['MASR']['TMGH']['bvps'] == bvf['TMGH']['bvps'] and json.load(open(r2 + '/fairvalue/inputs.json'))['rows']['MASR']['mult'] != json.load(open(r1 + '/fairvalue/inputs.json'))['rows']['MASR']['mult'])
def _unc(r):
    j = json.load(open(r + '/fairvalue/ranges.json')); j['rows']['TMGH']['price_unconfirmed'] = True; json.dump(j, open(r + '/fairvalue/ranges.json', 'w'), separators=(',', ':'))
r3 = _pilot_tree(_unc); _pt = [p for p in json.load(open(r3 + '/studies_rest/studies_rest/pb/MASR.json'))['peers'] if p['code'] == 'TMGH'][0]; o3 = _pilot(r3); _m8 = (o3.get('MASR') or {})
if isinstance(_m8.get('after'), dict):
    t('PP8 a peer whose close is still قيد التأكيد keeps its last multiple and date', o3['MASR']['after']['peers']['TMGH'] == [_pt['pb'], _pt['date']], o3['MASR']['after']['peers'].get('TMGH'))
else: print('SKIP PP8: MASR was refused by the pilot on the unconfirmed-peer tree (%r)' % _m8.get('skipped'))
def _hi(r):
    j = json.load(open(r + '/fairvalue/ranges.json')); j['rows']['MASR']['price'] = 10.5; json.dump(j, open(r + '/fairvalue/ranges.json', 'w'), separators=(',', ':')); k = json.load(open(r + '/store/index.json')); k['rows']['TMGH']['close'] = 0.01; json.dump(k, open(r + '/store/index.json', 'w'), separators=(',', ':'))
r4 = _pilot_tree(_hi); _h = _tree_hash(r4); o4 = _pilot(r4); _h2 = _tree_hash(r4); tp('PP9 a card whose marker would change is skipped and its card file is not written', 'skipped' in o4['MASR'] and _h2['studies_rest/studies_rest/pb/MASR.json'] == _h['studies_rest/studies_rest/pb/MASR.json'] and json.load(open(r4 + '/fairvalue/ranges.json'))['rows']['MASR']['mult'] == json.load(open(r1 + '/fairvalue/ranges.json'))['rows']['MASR']['mult'])
# PP37 mult_dates KeyError regression (14 Dec 2026): the plan record at the end of the pilot's run() read
# rR['mult_dates'] unconditionally, but the key is written only on the branch that RECOMPUTES the multiples.
# A row that keeps its stored range - a pe card over a pb ranges row, which is what range_kept_method lists -
# never gets it, so building the plan raised KeyError: 'mult_dates' and close-build step 5 died three times on
# 14 December (runs #63, #64 and the 15:00Z cron fire), each time after the gate and the slim check had passed.
# The fixture is the state a fresh ranges.json is in: no row has ever recorded mult dates. Scoping it to one code
# is not enough - the pilot skips some cards before it reaches the record builder ("card range is not base x
# printed band" on ADPC in run #66), and a skipped card never reaches the line under test. So the whole tree runs,
# and the assertion is that the run completes, every record it builds carries its range, and any record built without
# mult dates has None rather than a missing key. It does not require a kept-range row to exist in every tree: a check that
# reds on a tree where every row recomputes would be the same fault it is guarding against.
def _nomd(r):
    j = json.load(open(r + '/fairvalue/ranges.json'))
    for _row in (j.get('rows') or {}).values():
        if isinstance(_row, dict): _row.pop('mult_dates', None)
    json.dump(j, open(r + '/fairvalue/ranges.json', 'w'), ensure_ascii=False, indent=1)
r5 = _pilot_tree(_nomd)
try:
    o5 = _pilot(r5)
    _built5 = [c for c, v in (o5 or {}).items() if isinstance(v, dict) and isinstance(v.get('after'), dict)]
    _none5 = [c for c in _built5 if o5[c]['after'].get('mult_dates') is None]
    t('PP37 the plan record builds for rows that kept their range and never had mult_dates (KeyError regression, 14 Dec)', bool(_built5) and all(o5[c]['after'].get('range') for c in _built5) and all(o5[c]['after'].get('mult_dates') is None for c in _none5), {'built': len(_built5), 'without_mult_dates': len(_none5), 'sample': _none5[:4]})
except Exception as e:
    t('PP37 the plan record builds for rows that kept their range and never had mult_dates (KeyError regression, 14 Dec)', False, repr(e))

# full step 5 order on the tree: pilot, ranges, pb cards, restore lines
def _step5(r):
    sc = lambda *a: subprocess.run([sys.executable] + list(a), capture_output=True, text=True, check=True, cwd=r)
    sc('scripts/ranges_reprice.py', '--root', r); sc('scripts/pb_reprice.py', r)
_step5(r1); pbm = json.load(open(r1 + '/studies_rest/studies_rest/pb/MASR.json'))
# THE PANEL LINE IS FOUND BY WHAT IT SAYS, NOT BY ITS POSITION (2 January 2027). This read lines_ar[1] and the card
# gained a sentence above it - the treasury-share note - so the assertion started reading the shares line and failed on
# a card that was right. A line index is not a fact about the line.
_panel = [x for x in (pbm.get('lines_ar') or []) if 'ELKA' in x]
L = _panel[0] if _panel else ''
tp('PP10 card after step 5: headline range = card range, price 6.70 kept, as_of 2026-12-02', ('(%.2f لـ %.2f)' % (pbm['range']['low'], pbm['range']['high'])) in pbm['headline_ar'] and pbm['price'] == 6.7 and pbm['as_of'] == '2026-12-02' and pbm['price_marker'] == 'below', pbm['headline_ar'])
if A is not None:
    t('PP11 panel line lists the new multiples, ends with a full stop, 11 names', bool(_panel) and L.endswith('.') and L.count('،') == 10 and ('ELKA %.2f' % A['peers']['ELKA'][0]) in L, L)
def _bf(x):
    s = ('%.4f' % x).rstrip('0'); d = s.split('.')[1] if '.' in s else ''
    return s + '0' * (2 - len(d)) if len(d) < 2 else s
if A is not None:
    tp('PP12 the next day (templates re-render) keeps the new band: headline/method/confidence carry the new numbers', ('%s لـ %s' % (_bf(A['mult']['low']), _bf(A['mult']['high']))) in pbm['method_ar'] and ('%.2f لـ %.2f' % (min(m for m, d in A['peers'].values()), max(m for m, d in A['peers'].values()))) in pbm['confidence_ar'])
_wf = open('.github/workflows/close-build.yml', encoding='utf8').read()
t('PP13 workflow runs the pilot before the pb snapshot and ranges_reprice', 0 < _wf.index('pilot_peer_reprice.py') < _wf.index('cp -r studies_rest/studies_rest/pb /tmp/pb_main') < _wf.index('ranges_reprice.py'))
import re as _re
t('PP14 the enabled list is the codes file; the checker reads it; MASR and 16 others are in it', 'MASR' in _CODES and len(_CODES) == len(set(_CODES)) >= 17 and "peer_reprice_codes.json" in open('scripts/close_build_check.py', encoding='utf8').read() and 'import PILOT' not in open('scripts/close_build_check.py', encoding='utf8').read())
# a code that is not enabled is never touched, even when a peer moves
def _off(r):
    j = json.load(open(r + '/fairvalue/peer_reprice_codes.json')); j['codes'] = [c for c in j['codes'] if c != 'BONY']; json.dump(j, open(r + '/fairvalue/peer_reprice_codes.json', 'w'))
    j = json.load(open(r + '/store/index.json')); j['rows']['TMGH']['close'] = 100.0; json.dump(j, open(r + '/store/index.json', 'w'), separators=(',', ':'))
r5 = _pilot_tree(_off); _b0 = _sha(r5 + '/studies_rest/studies_rest/pb/BONY.json'); _pilot(r5)
t('PP15 a code that is not in the codes file is not touched', _sha(r5 + '/studies_rest/studies_rest/pb/BONY.json') == _b0)
# every enabled card: marker unchanged, range = base x printed band, no old date left beside a new one
_all = json.load(open(r1 + '/fairvalue/ranges.json'))['rows']
_RNG = [c for c in _CODES if isinstance((_all.get(c) or {}).get('range'), dict)]
def _bad16(c):
    r = _all[c]; rg = r['range']; lo, hi = rg.get('low'), rg.get('high')
    if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)) or lo > hi: return True
    p = r.get('price')
    if not isinstance(p, (int, float)): return r.get('marker') is not None
    return r.get('marker') != ('below' if p < lo else ('above' if p > hi else 'inside'))
def _bad16b(c):
    r = _all.get(c)
    if not r: return True
    rg = r.get('range')
    if rg is None: return False
    if not isinstance(rg, dict) or not isinstance(rg.get('low'), (int, float)) or not isinstance(rg.get('high'), (int, float)): return True
    # a row that says its band is hand-set carries the band, not a base and a band multiplier behind it
    if r.get('band_kind') == 'hand': return False
    return not isinstance(r.get('base'), (int, float)) or not isinstance(r.get('mult'), dict)
# A band is base x the peer band only on the rows whose band is a formula: a hand band (ALCN KORA RMDA TAQA ASPI UEGC VERT, which say so in their own words) is a printed band like any other,
# so PP16 checks each band's own integrity and the marker the row prints for its own price, and PP16b keeps a code that vanished from the index, or a band with nothing behind it, from hiding.
t('PP16 every enabled row that carries a range: low <= high, a marker only with a price, and the marker the price earns', not any(_bad16(c) for c in _RNG), [c for c in _RNG if _bad16(c)])
t('PP16b every enabled code is in the index, and every range has a band behind it (and a base and a mult unless the row says the band is hand-set)', not any(_bad16b(c) for c in _CODES), [c for c in _CODES if _bad16b(c)])
# PP16c: the base x band identity, asserted again, for exactly the rows that say their band is a formula (band_kind on the ranges.json row).
# It was dropped on 9 Dec because the widened enabled list mixed formula bands, hand bands and no-range codes into one all(); the marker is
# what makes the list exact, so the assertion comes back keyed on the rows themselves instead of a hardcoded list of codes. The rollout is one
# row at a time: an unmarked row is not asserted here, the marked count is printed, and an empty marked list fails rather than passing quietly.
from decimal import Decimal, ROUND_HALF_UP
def _dp16(r):
    if isinstance(r.get('dp'), int): return r['dp']
    rg = r.get('range') or {}
    return 4 if any(isinstance(rg.get(k), (int, float)) and abs(rg[k]) < 1 for k in ('low', 'base', 'high')) else 2
def _ident16(c):
    r = _all[c]; b, m, rg = r.get('base'), r.get('mult'), r.get('range')
    if not isinstance(b, (int, float)) or not isinstance(m, dict) or not isinstance(rg, dict): return 'no base, band or range'
    q = Decimal(1).scaleb(-_dp16(r))
    for k in ('low', 'base', 'high'):
        if not isinstance(m.get(k), (int, float)) or not isinstance(rg.get(k), (int, float)): return 'missing ' + k
        want = (Decimal(str(b)) * Decimal(str(m[k]))).quantize(q, rounding=ROUND_HALF_UP)
        if Decimal(str(rg[k])).quantize(q) != want: return '%s is %s, base x band is %s' % (k, rg[k], want)
    return None
_FORM = [c for c in _all if (_all[c] or {}).get('band_kind') == 'formula']
print('PP16c rows marked band_kind=formula: %d of %d' % (len(_FORM), len(_all)))
t('PP16c every row marked band_kind=formula: range = base x band at the row\'s own dp, all three points', bool(_FORM) and not any(_ident16(c) for c in _FORM), [(c, _ident16(c)) for c in _FORM if _ident16(c)] or 'no row is marked formula')
# PP35: a band the plan withdrew must not be printed. ranges.json is the authority on whether a stock has a band;
# the row's stored_range is the memory of the band it used to have, not the band. Six cards read that memory as live
# on 10 Dec 2026 (AIH APSW CERA EGTS SPIN TWSA: range null, computed false, band_kind none on the row) and printed a
# distance outside it that ran to hundreds of percent. The check is the invariant, not a list: no card may carry a
# band its own plan row does not carry.
_RGP = json.load(open('fairvalue/ranges.json'))['rows']
_bad35 = []
for _n35 in sorted(os.listdir('studies_rest/studies_rest/pb')):
    if not _n35.endswith('.json'): continue
    _d35 = json.load(open('studies_rest/studies_rest/pb/' + _n35)); _r35 = _RGP.get(_d35.get('code') or _n35[:-5]) or {}
    _pr35 = (_r35.get('range') or {}).get('low') is not None and (_r35.get('range') or {}).get('high') is not None
    _cr35 = (_d35.get('range') or {}).get('low') is not None and (_d35.get('range') or {}).get('high') is not None
    if not _pr35 and _cr35: _bad35.append(_d35.get('code'))
t('PP35 no card prints a band its plan row does not carry (stored_range is a memory, not a band)', not _bad35, _bad35)
# PP36: a labelled block that stamps its number with the card's own close date must carry the card's price.
# pages_price_sync rewrote every close date in a page to the card's close, including a market_assumption
# block's as_of_ar, while the block's value stayed put: nine pages (ADIB BONY FAIT HDBK MASR MTIE ORHD PHAR
# SAUD) read "إغلاق 9 ديسمبر 2026" over a number that was the close of 26 November, and the page check only
# ever looked at the live market price block. This is the invariant over every page, not a list of nine.
_M36 = {'يناير': 1, 'فبراير': 2, 'مارس': 3,
        'أبريل': 4, 'ابريل': 4, 'مايو': 5,
        'يونيو': 6, 'يوليو': 7, 'أغسطس': 8,
        'اغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10,
        'اكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12}
_bad36 = []
for _n36 in sorted(os.listdir('studies_rest/studies_rest/pages')):
    if not _n36.endswith('.json'): continue
    _c36 = _n36[:-5]
    _pg36 = json.load(open('studies_rest/studies_rest/pages/' + _n36)).get('stocks', {}).get(_c36) or {}
    _pb36 = 'studies_rest/studies_rest/pb/' + _n36
    if not os.path.exists(_pb36): continue
    _cd36 = json.load(open(_pb36))
    _pr36 = _cd36.get('price')
    if not isinstance(_pr36, (int, float)): continue
    _dt36 = str(_cd36.get('price_date') or _cd36.get('as_of') or '')[:10]
    for _k36, _b36 in (_pg36.items() if isinstance(_pg36, dict) else []):
        if not isinstance(_b36, dict) or 'label_ar' not in _b36 or not isinstance(_b36.get('value'), (int, float)): continue
        _m36 = re.search(r'(\d{1,2})\s+(\S+)\s+(\d{4})', str(_b36.get('as_of_ar') or ''))
        _mo36 = _M36.get(_m36.group(2).strip('\u060c).')) if _m36 else None
        if not _mo36: continue
        if '%04d-%02d-%02d' % (int(_m36.group(3)), _mo36, int(_m36.group(1))) != _dt36: continue
        if abs(float(_b36['value']) - _pr36) > 0.005 + 1e-9: _bad36.append((_c36, _k36, _b36['value'], _pr36))
t('PP36 a block dated to the card\'s close carries the card\'s price (the date cannot walk over a number it does not describe)', not _bad36, _bad36[:6])

# QA round 1 fixes
_ax = json.load(open('studies_rest/studies_rest/pb/AXPH.json')); _lo = '%.2f' % _ax['range']['low']
t('PP20 AXPH: the range limit is printed with the same digits in headline and lines', _lo in _ax['headline_ar'] and _lo in _ax['lines_ar'][5], (_ax['headline_ar'], _ax['lines_ar'][5][:40]))
_co = json.load(open('studies_rest/studies_rest/pb/COSG.json')); _cr = json.load(open('fairvalue/ranges.json'))['rows']['COSG']
t('PP21 COSG: the price-to-book figure in the card is price / book value (not a stale literal)', ('يعني حوالي %.2f على القيمة الدفترية' % (_co['price'] / 0.7026)) in ' '.join(_co['lines_ar']), [l for l in _co['lines_ar'] if 'على القيمة الدفترية' in l])
# batch 2: peers without a ticker or store prices keep their printed multiple; no helper key is written into a card
_nocode = [c for c in _CODES if any(not p.get('code') for p in json.load(open('studies_rest/studies_rest/pb/%s.json' % c))['peers'])]
t('PP17 name-only cards are enabled, and no card gained a helper key on a peer', len(_nocode) >= 1 and all(not any('_attached' in p for p in json.load(open('studies_rest/studies_rest/pb/%s.json' % c))['peers']) for c in _CODES), _nocode)
_nm = json.load(open('fairvalue/peer_name_map.json'))['names']
t('PP18 name map: every mapped code has a store file and a basis', all(os.path.exists('store/%s.json' % v['code']) and v.get('basis') for v in _nm.values()), [k for k, v in _nm.items() if not os.path.exists('store/%s.json' % v['code'])][:5])
def _frz(r):
    j = json.load(open(r + '/store/index.json')); j['rows']['TMGH']['close'] = 100.0; json.dump(j, open(r + '/store/index.json', 'w'), separators=(',', ':'))
r6 = _pilot_tree(_frz); _pilot(r6)
_ac = json.load(open(r6 + '/studies_rest/studies_rest/pb/ACTF.json')); _ac0 = json.load(open('studies_rest/studies_rest/pb/ACTF.json'))
# PP19 was written on 1 Dec at 21:56, one minute before the peer name map gave ACTF's ten no-code peers a ticker
# (8106ed90, 21:57). A peer the map resolves is repriced on purpose - that is what PP18 and PP23 assert the map is
# for - so the old form of this assertion contradicted a later, reviewed feature and had been red since 2 Dec, which
# step 7 then turned into a card-commit blocker on 10 Dec. The invariant it was reaching for is narrower and is kept:
# a peer with no code AND no name-map entry cannot be repriced, so it must keep its printed multiple and date. AFDI is
# that peer on ACTF (not in the map, date stays 26 November), so the assertion is never vacuous.
_nm19 = {k: v['code'] for k, v in json.load(open('fairvalue/peer_name_map.json'))['names'].items()}
def _free19(p): return not p.get('code') and p.get('name') not in _nm19
_nn = [p for p in _ac['peers'] if _free19(p)]; _nn0 = [p for p in _ac0['peers'] if _free19(p)]
t('PP19 a peer with no ticker and no name-map entry keeps its printed multiple and date', bool(_nn) and [(p['name'], p.get('pb'), p.get('date')) for p in _nn] == [(p['name'], p.get('pb'), p.get('date')) for p in _nn0], [(p['name'], p.get('pb'), p.get('date')) for p in _nn])
t('PP23 EEII (8 of 8 peers repriced via the name map) is enabled', 'EEII' in _CODES)
_pa = json.load(open('studies_rest/studies_rest/pb/ASCM.json'))
t('PP32 ASCM: the displayed caveat line and the decision record do not diverge (lines_ar[5] == open_caveats[2])', len(_pa['lines_ar']) > 5 and len(_pa['open_caveats']) > 2 and _pa['lines_ar'][5] == _pa['open_caveats'][2])
_ta = json.load(open('fairvalue/card_templates.json'))['rows']['ASCM']['fields']['lines_ar']
t('PP32 ASCM: the render source carries the caveat line too (template lines_ar[5] == pb lines_ar[5] == open_caveats[2])', len(_ta) > 5 and _ta[5] == _pa['lines_ar'][5] == _pa['open_caveats'][2])
_mq = json.load(open('studies_rest/studies_rest/pb/MASR.json'))['open_caveats']; _mr = json.load(open('fairvalue/ranges.json'))['rows']
t('PP24 every caveat that names the upper quartile shows the card band high', all(re.search(r'\(q3 ([\d.]+)\)', x) is None or float(re.search(r'\(q3 ([\d.]+)\)', x).group(1)) == json.load(open('studies_rest/studies_rest/pb/%s.json' % c))['multiples'].get('q3', json.load(open('studies_rest/studies_rest/pb/%s.json' % c))['multiples'].get('high')) for c in ('MASR', 'BONY') for x in json.load(open('studies_rest/studies_rest/pb/%s.json' % c))['open_caveats']))
_me = json.load(open('studies_rest/studies_rest/pb/MEPA.json')); _mt = [x for x in _me['lines_ar'] if 'يعني' in x and 'على القيمة الدفترية' in x][0]
t('PP25 MEPA price-to-book line equals price / book value per share', ('يعني %.2f على القيمة الدفترية' % (_me['price'] / 0.3497)) in _mt, _mt[:80])
_pbd = lambda c: json.load(open('studies_rest/studies_rest/pb/%s.json' % c))
if 'CEFM' in _CODES:
    _cf = _pbd('CEFM'); _lo = [p for p in _cf['peers'] if p['code'] != 'MILS']; _lv = sorted(p['value'] for p in _lo); _cb = _cf['eps']['main']
    _cl = [x for x in _cf['lines_ar'] if 'لو شيلنا MILS' in x][0]; _cn = re.findall(r'النطاق يبقى (\d+\.?\d*) لـ (\d+\.?\d*)', _cl)[0]
    t('PP26 CEFM leave-one-out range = EPS x lowest and highest of the other peers (new prices)', abs(_cb * _lv[0] - float(_cn[0])) <= 0.06 and abs(_cb * _lv[-1] - float(_cn[1])) <= 0.06, (_cn, _cb, _lv))
# PP27: the sentence is a fact about the band, so it is checked when the band is printed and its absence is checked when the
# band is withheld. AIDC's band is withheld by band_guard_below (its low bound sits at 8.2x the market price), and a test that
# indexes the sentence unconditionally turns that withdrawal into an IndexError instead of an assertion.
_ai = _pbd('AIDC'); _am = _ai['multiples']; _al = [x for x in _ai['lines_ar'] if 'قيمة دفترية 2.81' in x]
if _al:
    _an = [float(v) for v in re.findall(r'النطاق (\d+\.\d+) / (\d+\.\d+) / (\d+\.\d+)', _al[0])[0]]
    t('PP27 AIDC alternative-base sentence = 2.81 x the band multiples', all(abs(2.81 * _am[k] - v) <= 0.006 for k, v in zip(('low', 'base', 'high'), _an)), (_an, _am))
else:
    t('PP27 AIDC prints no alternative-base band sentence, and its card is in the withheld shape', _ai.get('range') is None and _ai.get('status') == 'no_range', (_ai.get('status'), _ai.get('range')))
# PP34 (the same defect on the threshold path, 10 Dec): a threshold that is an alternative-base edge must be the printed base x the
# current multiple, the same number as the edge printed beside it - never the printed threshold times the ratio, which carries the
# printed threshold's rounding into the leg (ADCI printed 169.84 next to its own 169.86 edge, MILS 61.60 next to 61.58).
def _thr_base_edge(row, base_label):
    for x in ((row or {}).get('fields') or {}).get('lines_ar') or []:
        if not isinstance(x, str) or 'النطاق يبقى' not in x or '{{if:gt:' not in x: continue
        b = re.search(base_label + r' ([\d.]+)', x); e = re.search(r'النطاق يبقى ([\d.]+) / ([\d.]+) / ([\d.]+)', x) or re.search(r'النطاق يبقى ([\d.]+) لـ ([\d.]+)', x)
        if b and e: return float(b.group(1)), float(re.search(r'\{\{if:gt:([\d.]+)', x).group(1)), [float(v) for v in e.groups()]
    return None
import pilot_peer_reprice as _pr34
r7 = _pilot_tree(); _pilot(r7)
_tpl7 = json.load(open(r7 + '/fairvalue/card_templates.json'))['rows']; _rng7 = json.load(open(r7 + '/fairvalue/ranges.json'))['rows']
_pp34 = []
for _c7, _lab7 in (('ADCI', r'ربح السهم'), ('MILS', r'ربح سهم')):
    _g7 = _thr_base_edge(_tpl7.get(_c7), _lab7); _m7 = (_rng7.get(_c7) or {}).get('mult') or {}
    if not _g7: print('SKIP PP34 %s (no alternative-base sentence with a condition on this session)' % _c7); continue
    _b7, _t7, _e7 = _g7
    _pairs7 = list(zip(('low', 'base', 'high'), _e7)) if len(_e7) == 3 else [('low', _e7[0]), ('high', _e7[-1])]
    _pp34.append((_c7, _t7, [(k, _pr34.hup(_b7 * _m7[k], 2), e) for k, e in _pairs7]))
t('PP34 threshold on an alternative-base edge = printed base x the current multiple, the number printed beside it',
  bool(_pp34) and all(any(abs(t_ - float(w_)) < 1e-9 and abs(t_ - e_) < 1e-9 for _k, w_, e_ in _w7) for _c, t_, _w7 in _pp34), _pp34)
if SESSION == _PIN:   # PP28 reads the 2 Dec price text of EGCH; on any other session it stands down
    _eg = _pbd('EGCH'); _el = _eg['sensitivity']['label_ar']; _ex = float(re.search(r'والسعر ([\d.]+) جنيه \(إقفال 2 ديسمبر 2026\)', _el).group(1)) / 8.40; _er = [float(v) for v in re.search(r'النطاق على ده ([\d.]+) إلى ([\d.]+)', _el).groups()]
    t('PP28 EGCH sensitivity: price multiple = price / 8.40 and range = 8.40 x the band multiples', abs(_eg['price'] / 8.40 - _ex) < 0.006 and abs(8.40 * _eg['multiples']['low'] - _er[0]) <= 0.06 and abs(8.40 * _eg['multiples']['high'] - _er[1]) <= 0.06, (_ex, _er))
else: print('SKIP PP28 (pinned to ' + _PIN + ', store session is ' + SESSION + ')')
t('PP29 EASB card name is the store name (it carried KWIN\'s name)', _pbd('EASB')['name_ar'] == json.load(open('store/EASB.json'))['name'] and _pbd('EASB')['name_ar'] != _pbd('KWIN')['name_ar'])
_sc = _pbd('SCEM'); _sl = [x for x in _sc['lines_ar'] if 'بيدي' in x][0]
t('PP32 SCEM: the median-x-book-value result follows the median (33.8 x median)', ('بيدي %s جنيه' % ('%.2f' % (33.8 * _sc['multiples']['median'] + 1e-9) if 'median' in _sc['multiples'] else '%.2f' % (33.8 * _sc['multiples']['base'] + 1e-9))) in _sl, _sl)
_un = _pbd('UNIT'); _ul = _un['multiples']['labels']
tp('PP33 UNIT: quartiles print with at least 2 decimals, half up, no padding zeros (1.68, 2.03)', 'من 1.68 ' in _un['method_ar'] and 'لـ 2.03 ' in _un['method_ar'] and '1.700' not in _ul and '2.0 ' not in _ul, _ul)
_gm = _pbd('GMCI'); _gl = _gm['multiples']['labels']
t('PP30 GMCI: every peer multiple written in the label is that peer\'s current multiple', all(('%s %s' % (n, v)) in _gl for n, v in (('OFH', '%.2f' % [p for p in _gm['peers'] if p['name'] == 'OFH'][0]['pb']), ('كردي', '%.2f' % [p for p in _gm['peers'] if p['name'] == 'KRDI'][0]['pb']), ('كاتليست', '%.2f' % [p for p in _gm['peers'] if p['name'] == 'CPME'][0]['pb']))), _gl)
_od = _pbd('ODIN'); _om = _od['multiples']
t('PP31 ODIN: the median written in the label and in the lines is the card median (2.935 was printed as both 2.93 and 2.94)', ('الوسيط %s مرة' % __import__('decimal').Decimal(repr(_om['base'])).quantize(__import__('decimal').Decimal('0.01'), rounding='ROUND_HALF_UP')) in _om['labels'] and any(('الوسيط %s مرة' % __import__('decimal').Decimal(repr(_om['base'])).quantize(__import__('decimal').Decimal('0.01'), rounding='ROUND_HALF_UP')) in x for x in _od['lines_ar']), (_om['base'], _om['labels']))
_ue = _pbd('UEFM'); _ul = ' '.join(_ue['lines_ar'])
tp('PP22 UEFM: both sensitivity sentences are on the card EPS 32.4047 (8.9 x and 20 x; leave-out MILS = min-max of the other 3 x EPS)', 'النطاق يبقى 288.40 لـ 648.09' in _ul and '285.13' not in _ul and '640.74' not in _ul and ('النطاق يبقى %.1f لـ %.1f' % (round(9.8 * 32.4047 + 1e-9, 1), round(13.53 * 32.4047 + 1e-9, 1))) in _ul, _ul)
# csag_close_step.py: the headline is rewritten from the session close, every zone, never reused; no bar for the session writes nothing
def csag_run(close, session='2026-12-03'):
    T = tempfile.mkdtemp()
    for sub in ('store', 'studies_rest/studies_rest/pb', 'fairvalue', 'scripts'): os.makedirs(T + '/' + sub)
    for f in ('scripts/card_templates.py', 'studies_rest/studies_rest/pb/CSAG.json', 'fairvalue/ranges_slim.json'): shutil.copy(f, T + '/' + f)
    b = json.load(open('store/CSAG.json'))
    b['bars'] = [x for x in b['bars'] if x[0] != session]   # the committed store may already hold the session bar (the build ran step 2 before the checks): start from the days before it
    if close is not None: b['bars'].append([session, 1, 1, 1, close, 1])
    json.dump(b, open(T + '/store/CSAG.json', 'w'))
    r = subprocess.run([sys.executable, 'scripts/csag_close_step.py', T, session], capture_output=True, text=True)
    return r, json.load(open(T + '/studies_rest/studies_rest/pb/CSAG.json')), json.load(open(T + '/fairvalue/ranges_slim.json'))['rows']['CSAG']
import shutil
_r, _d, _s = csag_run(36.8); t('Z1 CSAG inside, near the low: price, date, marker, headline from the close', _d['price'] == 36.8 and _d['price_date'] == '2026-12-03' and _s['price'] == 36.8 and _d['headline_ar'].startswith('السعر 36.80 داخل النطاق التقريبي (34.8 إلى 78.19)، قريب من أول النطاق.') and _d['review_status'] == 'PASS (market reviewer 16:56)' and _s['review_status'] == 'PASS (market reviewer 16:56)', _d['headline_ar'])
_r, _d, _s = csag_run(33.5); t('Z2 CSAG below the low: "تحت ... بحوالي 3.7%", marker below, below_range_pct -3.7', 'تحت النطاق التقريبي (34.8 إلى 78.19) بحوالي 3.7%' in _d['headline_ar'] and _s['price_marker'] == 'below' and _s['below_range_pct'] == -3.7, _d['headline_ar'])
_r, _d, _s = csag_run(60.0); t('Z3 CSAG inside elsewhere (above base): "جوه" with no qualifier', 'جوه النطاق التقريبي (34.8 إلى 78.19). ' in _d['headline_ar'] and _s['price_marker'] == 'inside', _d['headline_ar'])
_r, _d, _s = csag_run(56.0); t('Z3b CSAG above base within NEAR of it: only "قريب من الوسط"', 'جوه النطاق التقريبي (34.8 إلى 78.19)، قريب من الوسط. ' in _d['headline_ar'] and 'تحت الوسط' not in _d['headline_ar'], _d['headline_ar'])
_r, _d, _s = csag_run(82.0); t('Z4 CSAG above the high: "فوق ... بحوالي 4.9%", flag true', 'فوق النطاق التقريبي (34.8 إلى 78.19) بحوالي 4.9%' in _d['headline_ar'] and _s['above_range_flag'] is True and _s['above_range_pct'] == 4.9, _d['headline_ar'])
_r, _d, _s = csag_run(None); t('Z5 CSAG no bar for the session: warns, writes nothing, card and slim row stay as they were', '::warning::' in _r.stdout and _d == json.load(open('studies_rest/studies_rest/pb/CSAG.json')) and _s == json.load(open('fairvalue/ranges_slim.json'))['rows']['CSAG'], _r.stdout)   # nothing written: the card and the slim row stay exactly as they were (the committed card may already carry the session date after the build)


# The reconcile guard (17 Dec 2026): a stored scan date may only be reconciled when the record would be true. On 16 December
# the writer compared the 15:26:55 scan with the bar it had itself just written from the same TradingView feed, called it
# starta_close, recorded 51 differences of 221 and deleted the scan they were measured against, on a session with no chain.
import tv_reconcile_guard as RG
t('RG1 16 December 2026 as it happened: no Starta bar since 26 November, so the date is refused and the reason names the last Starta bar',
  RG.decide('2026-12-16', '2026-11-26', False, True) == (False, "no Starta bar for the session (Starta's last official bar is 2026-11-26)"), RG.decide('2026-12-16', '2026-11-26', False, True))
t('RG2 a date at or before Starta\'s last official bar is compared', RG.decide('2026-11-26', '2026-11-26', False, True)[0] and RG.decide('2026-11-20', '2026-11-26', False, True)[0], RG.decide('2026-11-26', '2026-11-26', False, True))
t('RG3 a store segment that says Starta supplied the date is enough without the last-bar test', RG.decide('2026-12-16', '2026-11-26', True, True)[0])
t('RG4 a date the chain never covered is refused even when Starta has the bar', RG.decide('2026-12-16', '2026-12-16', False, False) == (False, 'no chained row for the session'), RG.decide('2026-12-16', '2026-12-16', False, False))
def _rg_tree(starta_to, prev_chain, prev_ledger=None):
    d = tempfile.mkdtemp(); os.makedirs(d + '/store'); os.makedirs(d + '/out')
    days = []; x = datetime.date(2026, 8, 3)
    while len(days) < 80:
        if x.weekday() not in (4, 5): days.append(x.isoformat())
        x += datetime.timedelta(days=1)
    codes = ['C%02d' % i for i in range(25)]
    for i, c in enumerate(codes):
        bars = [[y, 10 + i, 11 + i, 9 + i, 10.5 + i, 1000 + i] for y in days]
        json.dump({'code': c, 'source': 'TradingView', 'as_of': '2026-12-16',
                   'segments': [{'source': 'Starta Markets', 'from': days[0], 'to': starta_to},
                                {'source': 'TradingView', 'from': '2026-11-29', 'to': '2026-12-16', 'volume_final': True}],
                   'bars': bars + [['2026-12-16', 10 + i, 11 + i, 9 + i, 10.4 + i, 1200 + i]]}, open(d + '/store/%s.json' % c, 'w'))
    json.dump({'dates': []}, open(d + '/egx_holidays.json', 'w'))
    json.dump({'days': {'2026-12-16': {'built': '2026-12-16T15:26:55+02:00', 'rows': {c: [10 + i, 11 + i, 9 + i, 10.5 + i, 1000 + i, 1797427473] for i, c in enumerate(codes)}}}}, open(d + '/tv_close_hist.json', 'w'))
    json.dump({'built_at_cairo': '2026-12-16T17:10:35+02:00', 'date': '2026-12-16', 'preliminary': True, 'bars': {c: [['2026-12-16', 10 + i, 11 + i, 9 + i, 10.4 + i, 1200 + i, 1797427473]] for i, c in enumerate(codes)}}, open(d + '/prelim_bars.json', 'w'))
    json.dump(prev_ledger or {}, open(d + '/signals_live_ledger.json', 'w')); json.dump({}, open(d + '/signals_tab.json', 'w')); json.dump({'rows': {}}, open(d + '/r.json', 'w'))
    if prev_chain: json.dump({'chain': prev_chain, 'series': {}}, open(d + '/tv_close_rows.json', 'w'))
    env = dict(os.environ, FAKE_NOW='2026-12-16T19:40:00+02:00', SIG_OUT_DIR=d + '/out', SIG_RANGES=d + '/r.json')
    r = subprocess.run([sys.executable, cwd0 + '/scripts/signals_gen.py'], capture_output=True, text=True, env=env, cwd=d)
    return r, json.load(open(d + '/out/tv_close_rows.json')), json.load(open(d + '/out/tv_close_hist.json'))
_r5, _tv5, _h5 = _rg_tree('2026-11-22', ['2026-12-16'])
t('RG5 16 December as it happened: the writer refuses it, prints the reason, writes no reconcile entry and keeps the 25 scan rows',
  "reconcile refused 2026-12-16: no Starta bar for the session (Starta's last official bar is 2026-11-22); the 25 stored scan row(s) are kept" in _r5.stdout
  and not (_tv5.get('reconcile') or {}).get('date') and list(_h5['days'].keys()) == ['2026-12-16'] and len(_h5['days']['2026-12-16']['rows']) == 25, (_r5.stdout[-300:], _tv5.get('reconcile'), list(_h5['days'].keys())))
_r6, _tv6, _h6 = _rg_tree('2026-12-16', ['2026-12-16'])
t('RG6 Starta really supplies the bar: the guard lets the reconcile through, compares against Starta and drops the day',
  (_tv6.get('reconcile') or {}).get('date') == '2026-12-16' and (_tv6.get('reconcile') or {}).get('compared') == 25 and (_tv6.get('reconcile') or {}).get('compared_sources') == 'TradingView vs Starta Markets' and _h6['days'] == {}, (_tv6.get('reconcile'), list(_h6['days'].keys())))

# The record names the two values it compared and where each came from, and a run that reconciled nothing says so
# instead of reprinting an old entry in the shape of a current one (17 Dec 2026).
_r7, _tv7, _h7 = _rg_tree('2026-12-16', ['2026-12-16'])
_d7 = (_tv7.get('reconcile') or {}).get('closes_differ') or [{}]
t('RG7 the compared pair reads scan_close and store_close, with the scan and store sources named in the entry',
  set(_d7[0]) == {'code', 'scan_close', 'store_close', 'diff_pct'} and (_tv7.get('reconcile') or {}).get('scan_source', '').startswith('TradingView') and (_tv7.get('reconcile') or {}).get('ref_source') == 'Starta Markets' and 'إقفال المسح المخزّن' in ((_tv7.get('reconcile') or {}).get('label_ar') or '') and 'إقفال المتجر' in ((_tv7.get('reconcile') or {}).get('label_ar') or ''), (_d7[0], (_tv7.get('reconcile') or {}).get('label_ar')))
_seed = {'tv_reconcile': [{'date': '2026-12-15', 'checked_at': '2026-12-15T17:20:00+02:00', 'compared': 220, 'closes_differ': [{'code': 'X', 'scan_close': 1.0, 'store_close': 1.1, 'diff_pct': 10.0}], 'ref_source': 'TradingView', 'compared_sources': 'TradingView vs TradingView', 'corroborated': False}]}
_r8, _tv8, _h8 = _rg_tree('2026-11-22', ['2026-12-16'], prev_ledger=_seed)
_rc8 = _tv8.get('reconcile') or {}
t('RG8 a run that reconciled nothing says so and carries the last reconciled session with its result, not the old entry in current shape',
  _rc8.get('date') is None and _rc8.get('reconciled') is False and (_rc8.get('last') or {}).get('date') == '2026-12-15' and (_rc8.get('last') or {}).get('compared') == 220 and (_rc8.get('last') or {}).get('differ') == 1 and _rc8.get('compared') is None and not _rc8.get('closes_differ'), _rc8)
_tv9 = open('tvclose.tsx', encoding='utf8').read(); _ss9 = open('screen_stock.tsx', encoding='utf8').read()
t('RG9 the screen reads scan_close/store_close with the old names as a fallback, names both sources, and renders the nothing-reconciled line',
  'd.scan_close' in _tv9 and 'd.store_close' in _tv9 and 'd.tv_close' in _tv9 and 'd.starta_close' in _tv9 and 'على المسح' in _tv9 and 'في المتجر' in _tv9 and 'data-tv-recon' in _tv9 and 'TvReconNote' in _ss9 and 'tvs.recon' in _ss9)
# ---- the settlement gate: a scan bar is not a close (16 December 2026) --------------------------------------
# The 16 December scan was built at 15:26:55 with 15:24 rows and its last price was stored as the close: 51 of 221
# codes wrong, median 0.90 per cent. The rule is a time, so the tests are about times: the boundary in both Cairo
# offsets, the Z stamp that used to be unreadable, the refusal at the writer, and the store left exactly as it was.
import hashlib as _hl, store_extend_session as SE, store_extend_tv as STV
def _hash_store(d):
    h = {}
    for base, _, fs in os.walk(d + '/store'):
        for f in sorted(fs):
            pth = os.path.join(base, f); h[pth] = _hl.sha256(open(pth, 'rb').read()).hexdigest()
    return h
def _settle_tree(scan_built, code='ZZZ'):
    d = tempfile.mkdtemp(); os.makedirs(d + '/store')
    prev = SE.prev_session(d, '2026-12-01')          # egx_holidays.json absent: Sunday-Thursday, so 30 November
    json.dump({'dates': []}, open(d + '/egx_holidays.json', 'w'))
    json.dump({'rows': [{'code': code, 'status': 'ok', 'as_of': prev, 'source': 'TradingView',
                         'segments': [{'source': 'TradingView', 'from': prev, 'to': prev, 'bars': 1, 'as_of': prev}]}]},
              open(d + '/store/manifest.json', 'w'))
    day = {} if scan_built == 'absent' else {'built': scan_built, 'rows': {code: [1.0, 1.05, 0.99, 1.02, 100]}}
    if scan_built == 'nobuilt': day = {'rows': {code: [1.0, 1.05, 0.99, 1.02, 100]}}
    json.dump({'days': {'2026-12-01': day}}, open(d + '/tv_close_hist.json', 'w'))
    json.dump({'code': code, 'status': 'normal', 'source': 'TradingView', 'as_of': prev, 'fetched_at': prev + 'T17:00:00+02:00',
               'segments': [{'source': 'TradingView', 'from': prev, 'to': prev, 'bars': 1, 'as_of': prev,
                             'via': 'tv_close_hist.json', 'fetched_at': prev + 'T17:00:00+02:00', 'volume_final': True}],
               'bars': [[prev, 1.0, 1.2, 0.9, 1.0, 50]], 'bars_count': 1},
              open(d + '/store/%s.json' % code, 'w'))
    return d, prev
def _run_session(d, date='2026-12-01'):
    return subprocess.run([sys.executable, 'scripts/store_extend_session.py', date, '--root', d], capture_output=True, text=True)
_d1, _p1 = _settle_tree('2026-12-01T15:26:55+02:00')      # the 16 December scan: built 15:26:55, rows 15:24
_h1 = _hash_store(_d1); _r1 = _run_session(_d1); _h2 = _hash_store(_d1)
try: _j1 = json.loads(_r1.stdout.strip().splitlines()[-1])
except Exception: _j1 = {}
t('ST1 a scan built before the settlement refuses the whole run: exit 3, and the reason is named', _r1.returncode == 3 and _j1.get('refused') is True and _j1.get('reason') == 'scan_built_before_settlement', (_r1.returncode, _r1.stdout[-300:], _r1.stderr[-300:]))
t('ST2 the refusal leaves every store file byte-identical', _h1 == _h2, [k for k in _h1 if _h1.get(k) != _h2.get(k)])
t("ST3 the refusal carries the scan's own build time, not a summary of it", _j1.get('scan_built') == '2026-12-01T15:26:55+02:00' and '2026-12-01T15:26:55+02:00' in _r1.stderr, (_j1, _r1.stderr[-200:]))
t('ST4 a refusal prints one JSON object and nothing else, so a caller reads it without parsing prose', len([l for l in _r1.stdout.strip().splitlines() if l.strip()]) == 1, _r1.stdout[-300:])
_d5, _ = _settle_tree('absent'); _r5 = _run_session(_d5); _j5 = json.loads(_r5.stdout.strip().splitlines()[-1]) if _r5.stdout.strip() else {}
_d6, _ = _settle_tree('nobuilt'); _r6 = _run_session(_d6); _j6 = json.loads(_r6.stdout.strip().splitlines()[-1]) if _r6.stdout.strip() else {}
t('ST5 no scan for the date, and a scan that records no build time, each refuse with their own reason and write nothing',
  _r5.returncode == 3 and _j5.get('reason') == 'no_scan_for_session' and _r6.returncode == 3 and _j6.get('reason') == 'scan_build_time_missing' and not os.path.exists(_d6 + '/store/session_extend_report.json'),
  ((_r5.returncode, _j5), (_r6.returncode, _j6)))
_d4, _p4 = _settle_tree('2026-12-01T17:05:00+02:00'); _r4 = _run_session(_d4)
_f4 = json.load(open(_d4 + '/store/ZZZ.json')) if os.path.exists(_d4 + '/store/ZZZ.json') else {}
t('ST6 a scan built after the settlement extends the code and the bar lands on the session', _r4.returncode == 0 and _f4.get('as_of') == '2026-12-01' and _f4['bars'][-1][0] == '2026-12-01' and _f4['segments'][-1].get('volume_final') is True, (_r4.returncode, _f4.get('as_of'), _r4.stderr[-200:]))
t('ST7 a Z-stamped fetch is read as UTC: 13:40Z is 15:40 Cairo in winter, so it is final', F.is_final('2026-12-01T13:40:00Z', '2026-12-01'))
t('ST8 13:29:59Z is 15:29:59 Cairo and is not final', not F.is_final('2026-12-01T13:29:59Z', '2026-12-01'))
t('ST9 a Z stamp and the same instant written as +00:00 give the same answer at three instants',
  all(F.is_final(a, '2026-12-01') == F.is_final(b, '2026-12-01') for a, b in
      [('2026-12-01T13:29:59Z', '2026-12-01T13:29:59+00:00'), ('2026-12-01T13:30:00Z', '2026-12-01T13:30:00+00:00'), ('2026-12-01T16:00:00Z', '2026-12-01T16:00:00+00:00')]))
t('ST10 a summer session is judged in +03:00: 12:29Z is 15:29 EEST and not final, 12:30Z is 15:30 and final',
  (not F.is_final('2026-07-01T12:29:00Z', '2026-07-01')) and F.is_final('2026-07-01T12:30:00Z', '2026-07-01'))
t('ST11 the boundary in +03:00: 15:29:59 is not final, 15:30:00 is',
  (not F.is_final('2026-07-01T15:29:59+03:00', '2026-07-01')) and F.is_final('2026-07-01T15:30:00+03:00', '2026-07-01'))
t('ST12 the boundary in +02:00: 15:29:59 is not final, 15:30:00 is',
  (not F.is_final('2026-12-01T15:29:59+02:00', '2026-12-01')) and F.is_final('2026-12-01T15:30:00+02:00', '2026-12-01'))
t('ST13 settlement() is 15:30 Cairo on the date in both offsets',
  F.settlement('2026-12-01').isoformat() == '2026-12-01T15:30:00+02:00' and F.settlement('2026-07-01').isoformat() == '2026-07-01T15:30:00+03:00',
  (F.settlement('2026-12-01').isoformat(), F.settlement('2026-07-01').isoformat()))
# through the CLI the workflow actually runs (close-build step 2, `python3 scripts/final_close_rule.py .`): a Z-stamped
# segment taken after the settlement becomes final, and one taken before it stays not final
_d14 = tempfile.mkdtemp(); os.makedirs(_d14 + '/store')
json.dump({'segments': [
    {'source': 'TradingView', 'to': '2026-12-01', 'fetched_at': '2026-12-01T13:40:00Z', 'volume_final': False},
    {'source': 'TradingView', 'to': '2026-12-01', 'fetched_at': '2026-12-01T13:20:00Z', 'volume_final': False},
    {'source': 'Starta Markets', 'to': '2026-12-01', 'fetched_at': '2026-12-01T17:00:00+02:00', 'volume_final': False}]},
    open(_d14 + '/store/AAA.json', 'w'))
json.dump({'stocks': {}}, open(_d14 + '/data.json', 'w'))
_c14 = subprocess.run([sys.executable, 'scripts/final_close_rule.py', _d14], capture_output=True, text=True)
_s14 = json.load(open(_d14 + '/store/AAA.json'))['segments']
t('ST14 the CLI marks the post-settlement Z-stamped segment final, leaves the pre-settlement one alone and never touches a non-TradingView segment',
  _c14.returncode == 0 and [x['volume_final'] for x in _s14] == [True, False, False], (_c14.stdout[-200:], [x['volume_final'] for x in _s14]))
def _tv_tree(built):
    d = tempfile.mkdtemp(); os.makedirs(d + '/store')
    json.dump({'rows': [{'code': 'ZZZ', 'status': 'ok', 'as_of': '2026-11-30',
                         'segments': [{'source': 'Starta Markets', 'from': '2026-11-01', 'to': '2026-11-30', 'bars': 1, 'as_of': '2026-11-30'}]}]},
              open(d + '/store/manifest.json', 'w'))
    json.dump({'days': {'2026-12-01': {'built': built, 'rows': {'ZZZ': [1.0, 1.05, 0.99, 1.02, 100]}}}}, open(d + '/tv_close_hist.json', 'w'))
    json.dump({'code': 'ZZZ', 'status': 'normal', 'source': 'Starta Markets', 'as_of': '2026-11-30',
               'segments': [{'source': 'Starta Markets', 'from': '2026-11-01', 'to': '2026-11-30', 'bars': 1, 'as_of': '2026-11-30'}],
               'bars': [['2026-11-30', 1.0, 1.2, 0.9, 1.0, 50]], 'bars_count': 1}, open(d + '/store/ZZZ.json', 'w'))
    return d
_d17 = _tv_tree('2026-12-01T15:24:00+02:00'); _h17 = _hl.sha256(open(_d17 + '/store/ZZZ.json', 'rb').read()).hexdigest()
_c17 = subprocess.run([sys.executable, 'scripts/store_extend_tv.py', '--root', _d17], capture_output=True, text=True)
_rep17 = json.load(open(_d17 + '/store/tv_extend_report.json'))
t('ST15 the second-segment writer excludes a code by name when its date was scanned before the settlement, and the reason names the date and the build time',
  _rep17.get('extended_count') == 0 and 'ZZZ' in _rep17.get('excluded', {}) and '2026-12-01' in _rep17['excluded']['ZZZ'] and '2026-12-01T15:24:00+02:00' in _rep17['excluded']['ZZZ'],
  (_rep17.get('extended_count'), _rep17.get('excluded')))
t('ST16 that excluded code is left byte-identical', _hl.sha256(open(_d17 + '/store/ZZZ.json', 'rb').read()).hexdigest() == _h17)
_d19 = _tv_tree('2026-12-01T17:05:00+02:00')
subprocess.run([sys.executable, 'scripts/store_extend_tv.py', '--root', _d19], capture_output=True, text=True)
_f19 = json.load(open(_d19 + '/store/ZZZ.json'))
t('ST17 with the scan after the settlement the same code extends, as a second labelled segment marked final',
  _f19['as_of'] == '2026-12-01' and len(_f19['segments']) == 2 and _f19['segments'][-1]['source'] == 'TradingView' and _f19['segments'][-1]['volume_final'] is True,
  (_f19.get('as_of'), [(x['source'], x.get('volume_final')) for x in _f19['segments']]))
# PRICE_ONLY_SYNC'S REFUSAL ASKS THE RIGHT QUESTION (main, 28 December 2026). AMPI's price 2.86 was also its own peer
# multiple - peer_stats.q1 = 2.86, multiples.low = 2.86, and a label printing «(2.86 / 3.79 / 6.58 مرة)» about eight
# loss-making peers. The pass swapped the price in every string in the card, so it was one step from printing that peer
# quartile as the new close, and then refused the card because the peer quartile was still there. The refusal now
# refuses a survivor outside a multiples or peer block and names every survivor with its JSON path. Both directions are
# asserted here: a second field holding the price still refuses, and a multiple that happens to equal the price does not.
def _po_tree(**extra):
    d = tempfile.mkdtemp(prefix='po-')
    for sub in ('fairvalue', 'studies_rest/studies_rest/pb', 'store'):
        os.makedirs(d + '/' + sub)
    json.dump({'rows': {'TSTX': {'code': 'TSTX', 'price': 2.86, 'price_date': '2026-12-24', 'marker': None,
                                 'computed': False, 'range': None}}}, open(d + '/fairvalue/ranges.json', 'w'))
    json.dump({'rows': {}}, open(d + '/fairvalue/inputs.json', 'w'))
    json.dump({'rows': {}}, open(d + '/fairvalue/card_templates.json', 'w'))
    json.dump({'code': 'TSTX', 'bars': [['2026-12-24', 2.81, 2.88, 2.76, 2.86, 410527],
                                        ['2026-12-27', 2.86, 2.87, 2.80, 2.87, 53495]]}, open(d + '/store/TSTX.json', 'w'))
    card = {'code': 'TSTX', 'price': 2.86, 'price_date': '2026-12-24', 'status': 'no_range', 'range': None,
            'headline_ar': 'السعر 2.86 جنيه للسهم، والقيمة الدفترية 0.10 جنيه', 'lines_ar': ['سطر تاني'],
            'multiples': {'low': 2.86, 'base': 3.79, 'high': 6.58, 'labels': ['(2.86 / 3.79 / 6.58 مرة)']},
            'peer_stats': {'q1': 2.86, 'median': 3.79, 'q3': 6.58}}
    card.update(extra)
    json.dump(card, open(d + '/studies_rest/studies_rest/pb/TSTX.json', 'w'), ensure_ascii=False)
    return d


def _po_run(d):
    r = subprocess.run([sys.executable, 'scripts/price_only_sync.py', d], capture_output=True, text=True)
    return r.stdout, json.load(open(d + '/studies_rest/studies_rest/pb/TSTX.json', encoding='utf8'))


_d21 = _po_tree(price_market=2.86)   # a second field holding the price: a string swap can never reach a number
_raw21 = open(_d21 + '/studies_rest/studies_rest/pb/TSTX.json', 'rb').read()
_o21, _c21 = _po_run(_d21)
t('PS1 a card whose price also stands in a numeric field outside the peer blocks still refuses',
  '"refused": 1' in _o21 and '"moved": 0' in _o21 and 'price_market' in _o21, _o21.strip()[:300])
t('PS2 the refused card is left byte-identical', open(_d21 + '/studies_rest/studies_rest/pb/TSTX.json', 'rb').read() == _raw21)
_d22 = _po_tree()                    # the only survivors are the multiple and the peer quartile
_o22, _c22 = _po_run(_d22)
t('PS3 a card whose only survivor is a multiple does not refuse, and its price and sentence move',
  '"refused": 0' in _o22 and '"moved": 1' in _o22 and _c22['price'] == 2.87 and _c22['price_date'] == '2026-12-27'
  and '2.87' in _c22['headline_ar'], (_o22.strip()[:300], _c22.get('price'), _c22.get('price_date')))
t('PS4 and the peer multiple it collided with is untouched, never rewritten to the new close',
  _c22['multiples']['low'] == 2.86 and _c22['peer_stats']['q1'] == 2.86 and '2.86' in _c22['multiples']['labels'][0],
  (_c22['multiples']['low'], _c22['peer_stats']['q1'], _c22['multiples']['labels'][0]))
t('PS5 the plan row moves with the card, so the card, the plan row and the gate cannot disagree',
  json.load(open(_d22 + '/fairvalue/ranges.json'))['rows']['TSTX']['price'] == 2.87
  and json.load(open(_d22 + '/fairvalue/ranges.json'))['rows']['TSTX']['price_date'] == '2026-12-27')
_asserts = _COUNT['PASS'] + _COUNT['FAIL']
print(('FAILED %d of %d assertions, %d skipped' % (max(bad, _COUNT['FAIL']), _asserts, _COUNT['SKIP'])) if bad
      else ('ALL PASS: %d assertions, %d skipped' % (_COUNT['PASS'], _COUNT['SKIP']))); sys.exit(1 if bad else 0)
