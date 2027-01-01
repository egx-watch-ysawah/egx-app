#!/usr/bin/env python3
"""test_range_score_resolve.py: the range scorecard's outcomes are computed, and every state reads differently.

THE FAULT THIS EXISTS FOR (1 January 2027). range_score_ledger.json carried 230 rows and 230 null outcomes for a month
while twenty-five sessions closed, and nothing in the tree wrote one: the card printed «0 من 220» because the only
writer of outcome20 was the file itself. A writer that fills them can fail in ways that all look like success, so this
suite pins the ones that matter:

  * a row is scored on the store's bar for exactly its 20th session, and every field is the one RangeCard reads;
  * a session that has not happened, a bar the series does not carry, a session too thin to trust, a code with no
    series, and a row with no band are five different states - none of them "resolved to zero";
  * a superseded row and an excluded_event row are never scored and never counted;
  * a resolved outcome is not recomputed when the store's bar moves underneath it;
  * a second run in the same session writes nothing;
  * the thresholds and min_sample are untouched.

Usage: python3 test_range_score_resolve.py
Exit: 0 all pass, 1 a check failed.
"""
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'scripts', 'range_score_resolve.py')
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + str(detail)) if detail else ''))
    if not ok:
        FAILS.append(name)


def sessions_from(start, n):
    """n EGX sessions (Sunday to Thursday) from `start`, which must itself be a session."""
    d = dt.date.fromisoformat(start)
    out = []
    while len(out) < n:
        if d.weekday() not in (4, 5):
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def bars(dates, close_by_date):
    return [[d, close_by_date[d], close_by_date[d], close_by_date[d], close_by_date[d], 1000]
            for d in dates if d in close_by_date]


def entry(code, p0, rng, marker, gap, price_date, status='open', extra=None):
    e = {'id': '%s@%s-v1' % (code, price_date), 'code': code, 'published_at': price_date, 'range': rng,
         'price_at_publish': p0, 'price_date': price_date, 'marker_at_publish': marker,
         'gap_pct_at_publish': gap, 'egx30_at_publish': 1000.0, 'egx30_date': price_date + ' close',
         'status': status,
         'outcome20': {k: None for k in ('sessions', 'price', 'in_band', 'gap_narrowed', 'direction_correct',
                                         'vs_egx30_pct')},
         'outcome60': {k: None for k in ('sessions', 'price', 'in_band', 'gap_narrowed', 'direction_correct',
                                         'vs_egx30_pct')}}
    if extra:
        e.update(extra)
    return e


def build(root, nsess):
    """A repo with a store, a manifest, a holiday file, an index history and a ledger."""
    sess = sessions_from('2026-11-01', nsess)
    anchor, s20 = sess[0], sess[20] if len(sess) > 20 else None
    # prices: ABOVE falls toward its band, BELOW rises, INSIDE stays inside, FAR moves further away
    px = {}
    px['ABOVE'] = {d: (100.0 if d <= anchor else 90.0) for d in sess}
    px['BELOW'] = {d: (10.0 if d <= anchor else 12.0) for d in sess}
    px['INSIDE'] = {d: 50.0 for d in sess}
    px['FAR'] = {d: (200.0 if d <= anchor else 240.0) for d in sess}
    px['NOBAR'] = {d: 30.0 for d in sess if d != s20}   # every session but the 20th, which is the one that counts
    # the store carries 225 codes, not 6: sessions below the writer's quorum are not trusted as sessions, so a fixture
    # with six codes would make every session thin and prove nothing about resolution.
    for k in range(12):
        px['FILL%02d' % k] = {d: 5.0 for d in sess}
    for code, p in px.items():
        write(os.path.join(root, 'store', code + '.json'), {'code': code, 'bars': bars(sess, p)})
    # a Friday bar: a data defect that must never become a session
    fri = dt.date.fromisoformat(sess[1]) + dt.timedelta(days=1)
    while fri.weekday() != 4:
        fri += dt.timedelta(days=1)
    write(os.path.join(root, 'store', 'FRI.json'),
          {'code': 'FRI', 'bars': [[fri.isoformat(), 1.0, 1.0, 1.0, 1.0, 1]] + bars(sess, {d: 1.0 for d in sess})})
    write(os.path.join(root, 'store', 'manifest.json'),
          {'rows': [{'code': c, 'status': 'normal'} for c in px] + [{'code': 'NOSER', 'status': 'none',
                                                                     'reason': 'under_60_traded_bars'}],
           'none_reasons': {'under_60_traded_bars': 3}})
    write(os.path.join(root, 'egx_holidays.json'), {'dates': [sess[3]], 'coverage_until': sess[-1]})
    write(os.path.join(root, 'fairvalue', 'index_history.json'),
          {'rows': {d: {'close': 1000.0 + i * 10} for i, d in enumerate(sess)}})
    band = {'q1': 40.0, 'median': 60.0, 'q3': 80.0}
    entries = [
        entry('ABOVE', 100.0, band, 'above', 25.0, anchor),
        entry('BELOW', 10.0, band, 'below', -75.0, anchor),
        entry('INSIDE', 50.0, band, 'inside', -16.7, anchor),
        entry('FAR', 200.0, band, 'above', 150.0, anchor),
        entry('NOBAR', 100.0, band, 'above', 25.0, anchor),
        entry('NOSER', 100.0, band, 'above', 25.0, anchor),
        entry('GONE', 100.0, band, 'above', 25.0, anchor, status='superseded',
              extra={'superseded_at': '2026-12-01', 'superseded_reason': 'replaced'}),
        entry('EVNT', 100.0, band, 'above', 25.0, anchor, status='excluded_event',
              extra={'event_flag': 'no_traded_price', 'removed_at': '2026-12-01'}),
        entry('NORANGE', 100.0, None, None, None, anchor, extra={'reason': 'no band'}),
    ]
    write(os.path.join(root, 'range_score_ledger.json'),
          {'version': 1, 'started_at': anchor, 'counters': {'tracked': 0, 'resolved20': 0, 'resolved60': 0,
                                                            'excluded_events': 1, 'min_sample': 30},
           'entries': entries})
    return sess, anchor, s20


def run(root, *flags):
    p = subprocess.run([sys.executable, SCRIPT, root] + list(flags), capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def ledger(root):
    return json.load(open(os.path.join(root, 'range_score_ledger.json'), encoding='utf-8'))


def row(led, code):
    return [e for e in led['entries'] if e['code'] == code][0]


def main():
    root = tempfile.mkdtemp(prefix='rstest-')
    try:
        sess, anchor, s20 = build(root, 25)
        rc, out = run(root)
        L = ledger(root)
        a = row(L, 'ABOVE')['outcome20']
        b = row(L, 'BELOW')['outcome20']
        i = row(L, 'INSIDE')['outcome20']
        f = row(L, 'FAR')['outcome20']

        check('T1 exit 0 and the ledger is written', rc == 0 and 'written:' in out, rc)
        check('T2 the outcome is the store bar of the 20th session', a['price'] == 90.0 and a['date'] == s20
              and a['sessions'] == 20, a)
        check('T3 in_band: 90 is outside 40-80, 50 is inside', a['in_band'] is False and i['in_band'] is True)
        check('T4 direction_correct: above and lower is right, below and higher is right',
              a['direction_correct'] is True and b['direction_correct'] is True)
        check('T5 a row published inside the band carries no direction claim', i['direction_correct'] is None, i)
        check('T6 gap_narrowed: 100->90 toward the band is true, 200->240 away is false',
              a['gap_narrowed'] is True and f['gap_narrowed'] is False)
        check('T7 direction_correct: above and higher is wrong', f['direction_correct'] is False)
        # vs_egx30: stock return minus index return over the same 20 sessions
        want = round((90.0 / 100.0 - 1) * 100 - ((1000.0 + 20 * 10) / 1000.0 - 1) * 100, 2)
        check('T8 vs_egx30_pct is the excess return over the same sessions', a['vs_egx30_pct'] == want,
              (a['vs_egx30_pct'], want))
        check('T9 every outcome names its source', a['source'] == 'store/ABOVE.json bar ' + s20, a['source'])
        check('T10 count_from is the first session counted, the one after the anchor',
              row(L, 'ABOVE')['count_from'] == sess[1], row(L, 'ABOVE').get('count_from'))

        check('T11 a resolved row is status resolved20', row(L, 'ABOVE')['status'] == 'resolved20')
        check('T12 counters count what is filled', L['counters']['resolved20'] == 4 and L['counters']['resolved60'] == 0,
              L['counters'])
        check('T13 min_sample is untouched', L['counters']['min_sample'] == 30)

        # the five states, each different
        check('T14 a series with no bar on the session WAITS, it does not resolve',
              row(L, 'NOBAR')['score_state'] == 'waiting_bar' and row(L, 'NOBAR')['outcome20']['sessions'] is None,
              row(L, 'NOBAR')['score_state'])
        check('T15 a code with no series is unresolvable, and the manifest reason is named',
              row(L, 'NOSER')['score_state'] == 'no_series' and 'under_60_traded_bars' in row(L, 'NOSER')['score_note'],
              row(L, 'NOSER')['score_note'])
        check('T16 a row with no band is its own state', row(L, 'NORANGE')['score_state'] == 'no_range')
        check('T17 a superseded row is never scored and keeps its status',
              row(L, 'GONE')['status'] == 'superseded' and row(L, 'GONE')['outcome20']['sessions'] is None
              and row(L, 'GONE')['score_state'] == 'superseded')
        check('T18 an excluded_event row is never scored and keeps its status',
              row(L, 'EVNT')['status'] == 'excluded_event' and row(L, 'EVNT')['outcome20']['sessions'] is None
              and row(L, 'EVNT')['score_state'] == 'excluded_event')
        states = {e['code']: e['score_state'] for e in L['entries']}
        check('T19 the states are distinct words, not one count that reads the same for two reasons',
              len({states['ABOVE'], states['NOBAR'], states['NOSER'], states['GONE'], states['EVNT'],
                   states['NORANGE']}) == 6, states)

        # the calendar: the Friday bar never becomes a session, the holiday that carries a bar is reported
        check('T20 a Friday bar is dropped, not counted as a session', 'Friday' in out and 'dropped' in out, out[:400])
        check('T21 a holiday the store contradicts is reported and the store wins', 'DISAGREEMENT' in out
              and row(L, 'ABOVE')['outcome20']['date'] == s20)
        check('T22 the report names every group with its reason',
              all(k in out for k in ('rows examined:', 'rows resolved this run:', 'rows still waiting:',
                                     'rows unresolvable:', 'counters written:')))

        # a resolved outcome is a record, not a recomputation
        p = os.path.join(root, 'store', 'ABOVE.json')
        j = json.load(open(p, encoding='utf-8'))
        for bar in j['bars']:
            if bar[0] == s20:
                bar[4] = 1.0
        write(p, j)
        rc2, out2 = run(root)
        check('T23 a resolved outcome is not recomputed when the store bar moves',
              rc2 == 0 and row(ledger(root), 'ABOVE')['outcome20']['price'] == 90.0)
        check('T24 the second run writes nothing and says so',
              'nothing written:' in out2 and rc2 == 0, out2[-200:])

        # a thin session is not a session
        root2 = tempfile.mkdtemp(prefix='rstest-thin-')
        sess2, anchor2, s202 = build(root2, 25)
        for name in sorted(os.listdir(os.path.join(root2, 'store'))):
            if not name.endswith('.json') or name in ('index.json', 'manifest.json'):
                continue
            if name[:-5] in ('ABOVE', 'BELOW'):
                continue   # two codes keep the session: present, but under the quorum
            p = os.path.join(root2, 'store', name)
            j = json.load(open(p, encoding='utf-8'))
            j['bars'] = [b for b in j.get('bars') or [] if b[0] != s202]
            write(p, j)
        rc3, out3 = run(root2)
        check('T25 a session only a few codes carry is not trusted, and the row says why',
              rc3 == 0 and row(ledger(root2), 'ABOVE')['score_state'] == 'calendar_thin'
              and row(ledger(root2), 'ABOVE')['outcome20']['sessions'] is None,
              row(ledger(root2), 'ABOVE').get('score_note'))
        shutil.rmtree(root2, ignore_errors=True)

        # a calendar that has not reached the 20th session: waiting, not resolved to zero
        root3 = tempfile.mkdtemp(prefix='rstest-short-')
        sess3, anchor3, _ = build(root3, 20)
        rc4, out4 = run(root3)
        L3 = ledger(root3)
        check('T26 a 20th session that has not happened is waiting_sessions',
              rc4 == 0 and row(L3, 'ABOVE')['score_state'] == 'waiting_sessions'
              and row(L3, 'ABOVE')['outcome20']['sessions'] is None, row(L3, 'ABOVE').get('score_note'))
        check('T27 nothing resolved means resolved20 is 0 and the counters say why',
              L3['counters']['resolved20'] == 0 and L3['counters']['by_state'].get('waiting_sessions', 0) >= 1,
              L3['counters'])
        shutil.rmtree(root3, ignore_errors=True)

        # the count start is the writer's field, not a map in the component (main, 1 January 2027)
        src = open(os.path.join(HERE, 'ui2026', 'RangeCard.tsx'), encoding='utf-8').read()
        # the identifier, not the prose that explains what it used to be: a comment mentioning the map is not a read of it
        uses_map = re.search(r'PLACED_BEFORE_CLOSE\s*[\[=:]', src) is not None
        check('T28 the page reads the count start from the ledger field the writer fills',
              'count_from' in src and not uses_map, 'the map is still read' if uses_map else '')
        # MEPA@2026-12-01-v2 is the row that map named. Its price_date is 2026-11-30, so the count starts on the next
        # session - which the store's own calendar puts at 2026-12-01, the date the map held. Run against the real
        # tree's calendar here, read only.
        led_real = json.load(open(os.path.join(HERE, 'range_score_ledger.json'), encoding='utf-8'))
        mepa = [e for e in led_real['entries'] if e.get('id') == 'MEPA@2026-12-01-v2'][0]
        sess_real, _, _ = None, None, None
        dates = set()
        for p in glob.glob(os.path.join(HERE, 'store', '*.json')):
            if os.path.basename(p) in ('index.json', 'manifest.json', 'session_extend_report.json'):
                continue
            j = json.load(open(p, encoding='utf-8'))
            dates |= {b[0] for b in j.get('bars') or [] if isinstance(b, list) and b}
        after = sorted(d for d in dates if d > mepa['price_date'])[0]
        check('T29 it reproduces the one row the map named: MEPA v2 counts from 2026-12-01',
              mepa['price_date'] == '2026-11-30' and after == '2026-12-01', (mepa['price_date'], after))

        # the two blocks that could print a verdict without a reference (main, 1 January 2027)
        check('T30 the direction rate is gated off until a like-for-like reference exists',
              'const DIRECTION_REFERENCE_READY = false' in src and 'const dirOk = DIRECTION_REFERENCE_READY &&' in src)
        check('T31 containment prints as a measurement, not against the median-band baseline',
              'f.baseline_containment_pct' not in src)
        check('T32 the "both still early" sentence prints only while nothing has resolved',
              '{nR === 0 ? <div style={sm}>' in src)
        # the panel append phase (docs/RANGE_SCORE_PANEL.md): one row per band, never one per session
        root4 = tempfile.mkdtemp(prefix='rstest-panel-')
        sess4, anchor4, _ = build(root4, 25)
        last4 = sess4[-1]
        for c in ('NEW', 'CHG'):
            src = json.load(open(os.path.join(root4, 'store', 'ABOVE.json'), encoding='utf-8'))
            write(os.path.join(root4, 'store', c + '.json'), {'code': c, 'bars': src['bars']})
        L4 = ledger(root4)
        L4['entries'].append(entry('CHG', 100.0, {'q1': 40.0, 'median': 60.0, 'q3': 80.0}, 'above', 25.0, anchor4))
        write(os.path.join(root4, 'range_score_ledger.json'), L4)
        write(os.path.join(root4, 'fairvalue', 'ranges.json'), {'rows': {
            'ABOVE': {'code': 'ABOVE', 'range': {'low': 40.0, 'base': 60.0, 'high': 80.0}, 'price': 90.0,
                      'price_date': last4, 'marker': 'above', 'gap_pct': 12.5, 'width_pct': 100.0},
            'NEW': {'code': 'NEW', 'range': {'low': 10.0, 'base': 20.0, 'high': 30.0}, 'price': 25.0,
                    'price_date': last4, 'marker': 'inside', 'gap_pct': 25.0, 'width_pct': 200.0},
            'CHG': {'code': 'CHG', 'range': {'low': 50.0, 'base': 70.0, 'high': 90.0}, 'price': 100.0,
                    'price_date': last4, 'marker': 'above', 'gap_pct': 11.1, 'width_pct': 80.0},
            'NOB': {'code': 'NOB', 'range': None, 'price': 5.0, 'price_date': last4},
            'OLD': {'code': 'OLD', 'range': {'low': 1.0, 'base': 2.0, 'high': 3.0}, 'price': 2.0,
                    'price_date': sess4[-2], 'marker': 'inside'},
        }})
        rc5, out5 = run(root4, '--append')
        L5 = ledger(root4)
        by_code = {}
        for e in L5['entries']:
            by_code.setdefault(e['code'], []).append(e)
        check('T33 a band with no open row is seeded from ranges.json',
              rc5 == 0 and any(e['id'] == 'NEW@%s-v1' % last4 for e in L5['entries']), out5[:300])
        check('T34 a band that has not changed is not seeded again',
              len(by_code['ABOVE']) == 1, [e['id'] for e in by_code['ABOVE']])
        check('T35 a changed band supersedes the open row and opens its own',
              any(e['id'] == 'CHG@%s-v2' % last4 for e in by_code['CHG'])
              and [e['status'] for e in by_code['CHG'] if e['id'].endswith('-v1')] == ['superseded'],
              [(e['id'], e['status']) for e in by_code['CHG']])
        check('T36 a row with no band and a row priced on an older close are skipped and named',
              'no band on the row 1' in out5 and 'not this session 1' in out5, out5[-400:])
        shutil.rmtree(root4, ignore_errors=True)

        # A STEP THAT RESOLVES NOTHING ON A SESSION WHERE ROWS WERE DUE MUST FAIL, NOT PASS QUIETLY (main, 1 January
        # 2027). The fixture's NOBAR row is overdue and blocked by a missing bar, so on a ledger holding only that row
        # the run resolves zero while the calendar says the horizon has passed: --require-resolved must refuse. This is
        # the one case the flag exists for, and it is reachable, which is the only reason to believe the flag works.
        root6 = tempfile.mkdtemp(prefix='rstest-required-')
        try:
            build(root6, 25)
            L6 = ledger(root6)
            L6['entries'] = [e for e in L6['entries'] if e['code'] == 'NOBAR']
            write(os.path.join(root6, 'range_score_ledger.json'), L6)
            rc6, out6 = run(root6, '--require-resolved')
            check('T37 zero resolved with rows overdue refuses under --require-resolved',
                  rc6 == 4 and 'FAIL:' in out6, (rc6, out6[-300:]))
            rc6b, out6b = run(root6)
            check('T38 the same run without the flag still exits 0, so the refusal is the flag and not the data',
                  rc6b == 0, (rc6b, out6b[-200:]))
        finally:
            shutil.rmtree(root6, ignore_errors=True)

    finally:
        shutil.rmtree(root, ignore_errors=True)

    print(('%d checks, %d failed' % (38, len(FAILS))) if FAILS else 'ALL PASS')
    return 0 if not FAILS else 1


if __name__ == '__main__':
    sys.exit(main())
