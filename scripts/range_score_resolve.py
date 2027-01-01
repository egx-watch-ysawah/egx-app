#!/usr/bin/env python3
"""range_score_resolve.py: advance the range scorecard - fill outcome20 / outcome60 on every row whose sessions have closed.

THE DEFECT THIS EXISTS FOR (measured 1 January 2027). range_score_ledger.json is a hand-seeded pilot: 230 rows, all
published on 29 November 2026 against the 26 November close, every outcome field null on every row, counters saying
tracked 220 / resolved20 0 / resolved60 0. Twenty-five trading sessions closed between 2026-11-29 and 2026-12-31, so the
oldest rows are five sessions past their 20-session threshold and should have resolved. They did not, because nothing in
this tree computed them: the only writer of resolved20, resolved60, outcome20, outcome60 was the file itself, and
scripts/range_line_census.py reads the ledger and writes a census, never an outcome. The home card therefore printed
«0 من 220» for a month, and a count that cannot move is a count that means nothing.

WHAT A ROW MEANS, AND WHERE EACH DEFINITION COMES FROM. Nothing here is invented; each field is the one the existing
rows and ui2026/RangeCard.tsx already read:

  sessions          20 or 60 - how many sessions after the anchor close the outcome is measured at. RangeCard prints
                    «عدّى عليه 20 جلسة» and «هنقيّمه بعد 20 جلسة»; the ledger's own counters are resolved20/resolved60.
  price             the code's close on that session, from store/<CODE>.json - the same store every page reads.
  in_band           price inside [range.q1, range.q3]. RangeCard's containment group: «سعرهم لسه جوّه النطاق».
  direction_correct the price moved the way the marker implies: above -> lower 20 sessions later, below -> higher.
                    RangeCard's direction group: «اللي كان فوق نزل واللي كان تحت طلع», and the baseline it is compared
                    to (baseline_direction_definition) is a naive reversion rate measured the same way: closes that
                    were above their median "were lower 20 sessions later". A row published inside the band carries no
                    direction claim, so it stays null rather than being filled with a guess.
  gap_narrowed      the distance between the price and the band got smaller. The distance is gap_pct_at_publish, whose
                    arithmetic is fixed by the existing rows and verified against all 225 of them: above -> against
                    q3, below -> against q1, inside -> against the median (AALR 217.98 vs q3 80.98 = +169.2; COSG 1.34
                    vs q1 2.24 = -40.2; ABUK 73.49 vs median 56.23 = +30.7). Same function at the outcome price.
  vs_egx30_pct      the stock's return over the window minus the EGX30's return over the same window, in points: the
                    same excess measure score.py already uses for the signal card (ret_h5 - bench_ret_h5). The publish
                    level is the row's own egx30_at_publish (a published field, never re-read); the outcome level is
                    fairvalue/index_history.json, written by scripts/index_history.py each close. A missing level leaves
                    the field null with vs_egx30_note saying which side is missing - it does not stop the row resolving
                    on price, and it is never filled from a guess.

THE TRADING CALENDAR IS THE STORE'S, NOT THE WEEKEND'S. EGX trades Sunday to Thursday. The session list is the union of
the dates the store's own bars carry (the same rule build_records.py uses for the signal ledger's maturities), because
the store is the only calendar in this repo that is written every session and that cannot be edited by hand. What this
script checks it against, and reports on every run:

  * Friday and Saturday are never sessions. A store bar on one is a data defect; it is dropped from the calendar and
    named in the output rather than counted as a session.
  * egx_holidays.json (the EGX trading calendar 2026, read from egx.com.eg on 2026-12-28) must have no store bar on any
    of its dates. Where the two disagree the STORE WINS and the run says so, because the holiday file is a copy of a
    page and the store is the prices themselves. The file's own coverage line ends at 2026-12-31 - EGX has not
    published 2027 - so a session past that date is not a disagreement, it is simply not covered, and this script never
    needs it: a row whose 20th session has not happened yet is waiting, counted in sessions, never dated by weekday
    arithmetic (the fault score.py records for 28 December, where a fifth session was printed as «3 يناير», a session
    nobody has announced).
  * A session carried by fewer than QUORUM codes is not trusted. The store has real gaps (1 March 2025 to 9 April 2025
    is carried by between one and thirty-one codes), and resolving a row against a date only one code has would name an
    outcome session nobody can check. A row that lands on such a date is UNRESOLVABLE with the count named, not resolved
    against it.

A ROW THAT CANNOT BE RESOLVED IS NOT A ROW THAT RESOLVED TO ZERO. Every row carries score_state, one of:

  resolved20 / resolved60   the outcome is filled; the fields say what happened.
  waiting_sessions          the 20th (or 60th) session after the anchor has not happened yet. A row in the future, not a
                            row that failed. The run prints how many sessions are still missing.
  waiting_bar               the session has happened but this code's store series has no bar on it (a store that lags,
                            a halted code). It resolves when the bar arrives; it is never scored on a neighbouring day.
  calendar_thin             the session it needs is carried by too few codes to be trusted as a session.
  off_calendar              its price_date is not a session in the store's calendar at all.
  no_anchor_bar             the code's series exists but carries no bar on the row's price_date.
  no_series                 the store holds no price series for the code: the manifest lists it as 'none' (with the
                            manifest's own reason), or the code is not in the store's universe at all.
  no_range                  the row carries no band (its own reason field says why), so there is nothing to score.
  superseded / excluded_event   the states the file already had. These rows are never scored, never counted, and never
                            touched; they are reported by name every run so that "not resolved" is never the only word
                            they get.

ONCE A ROW IS RESOLVED IT IS NOT RECOMPUTED. The outcome is the record of what the published range did, the same way the
published range itself is a record; a store bar restated later must not rewrite a number a reader has already been
shown. This is the same rule score.py carries for the signal card (rule 15): a rebuild may fill what is empty, it may
not quietly move what is published. Only empty outcomes are filled.

THE RUN IS IDEMPOTENT. Persisted notes name what is missing, never how many sessions are left, so two runs in the same
session produce byte-identical files and a night with nothing to resolve commits nothing. A run that writes nothing says
so, and says why, in the same words as a run that writes.

Usage:
  python3 scripts/range_score_resolve.py [repo] [--dry-run]
  repo defaults to the parent of this script's directory. --dry-run prints the same report and writes nothing.
Exit: 0 the ledger is current (whether or not this run changed anything); 1 refused - the ledger or the store could not
      be read well enough to write a number, and nothing was written.
"""
import datetime as dt
import glob
import json
import os
import sys

N20, N60 = 20, 60
QUORUM = 10          # codes that must carry a session before it is trusted as a session
WEEKEND = (4, 5)     # Friday, Saturday - EGX never trades
SKIP_FILES = ('index.json', 'manifest.json', 'session_extend_report.json')
CAIRO = dt.timezone(dt.timedelta(hours=2))


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def build_calendar(root, notes):
    """The session calendar, from the dates the store's own bars carry. Returns (sessions, pos, quorum)."""
    quorum = {}
    for p in sorted(glob.glob(os.path.join(root, 'store', '*.json'))):
        if os.path.basename(p) in SKIP_FILES:
            continue
        try:
            j = load(p)
        except Exception:
            continue
        for b in j.get('bars') or []:
            if isinstance(b, list) and b and isinstance(b[0], str):
                quorum[b[0]] = quorum.get(b[0], 0) + 1
    if not quorum:
        return [], {}, {}

    def wd(d):
        return dt.date.fromisoformat(d).weekday()

    weekend = sorted(d for d in quorum if wd(d) in WEEKEND)
    if weekend:
        notes.append('store bars on a Friday or Saturday, dropped from the calendar as non-sessions: %s'
                     % ', '.join('%s (%d codes)' % (d, quorum[d]) for d in weekend))
    sessions = sorted(d for d in quorum if wd(d) not in WEEKEND)
    pos = {d: i for i, d in enumerate(sessions)}

    try:
        hol = load(os.path.join(root, 'egx_holidays.json'))
        hdates = [d for d in (hol.get('dates') or []) if isinstance(d, str)]
        covered_until = str(hol.get('coverage_until') or '')
        both = sorted(set(hdates) & set(sessions))
        if both:
            notes.append('DISAGREEMENT: egx_holidays.json calls these dates holidays and the store carries a bar on '
                         'them; the store wins and they stay sessions: %s'
                         % ', '.join('%s (%d codes)' % (d, quorum[d]) for d in both))
        else:
            notes.append('egx_holidays.json agrees with the store: none of its %d holiday dates carries a bar'
                         % len(hdates))
        notes.append('egx_holidays.json covers up to %s; the store calendar runs to %s and is the authority past it'
                     % (covered_until or 'no coverage line', sessions[-1]))
    except Exception as e:
        notes.append('egx_holidays.json could not be read (%s); the calendar is the store alone' % type(e).__name__)
    return sessions, pos, quorum


def gap_pct(price, rng, marker):
    """The signed distance the ledger already records in gap_pct_at_publish. Verified against all 225 rows that have it."""
    if not num(price) or not isinstance(rng, dict):
        return None
    q1, md, q3 = rng.get('q1'), rng.get('median'), rng.get('q3')
    if marker == 'above' and num(q3) and q3:
        return (price / q3 - 1.0) * 100.0
    if marker == 'below' and num(q1) and q1:
        return (price / q1 - 1.0) * 100.0
    if marker == 'inside' and num(md) and md:
        return (price / md - 1.0) * 100.0
    return None


def outcome_for(row, n, session, bar_close, idx_level, idx_note):
    """The outcome object for one horizon, from the row's published fields and the store's own bar."""
    rng = row.get('range') or {}
    p0 = row.get('price_at_publish')
    marker = row.get('marker_at_publish')
    o = {
        'sessions': n,
        'price': bar_close,
        'in_band': None,
        'gap_narrowed': None,
        'direction_correct': None,
        'vs_egx30_pct': None,
    }
    if num(bar_close) and num(rng.get('q1')) and num(rng.get('q3')):
        o['in_band'] = bool(rng['q1'] <= bar_close <= rng['q3'])
    g0 = gap_pct(p0, rng, marker)
    g1 = gap_pct(bar_close, rng, marker)
    if g0 is not None and g1 is not None:
        o['gap_narrowed'] = bool(abs(g1) < abs(g0))
    if marker in ('above', 'below') and num(p0) and num(bar_close):
        o['direction_correct'] = bool(bar_close < p0) if marker == 'above' else bool(bar_close > p0)
    # A row published inside the band makes no directional claim, so direction_correct stays null - the card's
    # direction group filters to the above/below rows for exactly this reason.
    i0 = row.get('egx30_at_publish')
    if num(i0) and i0 and num(idx_level) and idx_level and num(p0) and p0 and num(bar_close):
        o['vs_egx30_pct'] = round((bar_close / p0 - 1.0) * 100.0 - (idx_level / i0 - 1.0) * 100.0, 2)
    else:
        o['vs_egx30_note'] = idx_note
    o['date'] = session
    o['source'] = 'store/%s.json bar %s' % (row.get('code'), session)
    return o


def append_panel(root, entries, session, notes):
    """One row per BAND, not per session (docs/RANGE_SCORE_PANEL.md). Returns (added, superseded, skipped, why).

    A band that has not changed is not re-seeded: the row opened when it was first published is still measuring it, and
    twenty overlapping copies of one observation is not a sample. A band that changed supersedes the open row and opens
    its own, because two different bands were published and both were claims.
    """
    added, superseded, skipped, why = [], [], 0, {}
    try:
        rj = load(os.path.join(root, 'fairvalue', 'ranges.json'))
    except Exception as e:
        notes.append('ranges.json could not be read (%s): no rows appended' % type(e).__name__)
        return added, superseded, 0, {'ranges.json unreadable': 1}
    rows = rj.get('rows') if isinstance(rj.get('rows'), dict) else {}
    if not rows:
        notes.append('ranges.json carries no rows: nothing appended')
        return added, superseded, 0, {}
    for code in sorted(rows):
        r = rows[code] if isinstance(rows[code], dict) else {}
        rng = r.get('range') if isinstance(r.get('range'), dict) else {}
        low, base, high = rng.get('low'), rng.get('base'), rng.get('high')
        if not (num(low) and num(base) and num(high)):
            skipped += 1
            why['no band on the row'] = why.get('no band on the row', 0) + 1
            continue
        if str(r.get('price_date') or '') != session:
            skipped += 1
            why['priced on a close that is not this session'] = why.get('priced on a close that is not this session', 0) + 1
            continue
        if r.get('price_provisional') is True:
            skipped += 1
            why['price marked provisional'] = why.get('price marked provisional', 0) + 1
            continue
        band = (round(float(low), 6), round(float(base), 6), round(float(high), 6))
        open_rows = [e for e in entries if e.get('code') == code and str(e.get('status')) == 'open']
        same = [e for e in open_rows if isinstance(e.get('range'), dict)
                and (round(float(e['range'].get('q1') or 0), 6), round(float(e['range'].get('median') or 0), 6),
                     round(float(e['range'].get('q3') or 0), 6)) == band]
        if same:
            skipped += 1
            why['the open row already measures this band'] = why.get('the open row already measures this band', 0) + 1
            continue
        for old in open_rows:
            old['status'] = 'superseded'
            old['superseded_at'] = session
            old['superseded_reason'] = 'band changed in the %s publication; this row keeps its own window' % session
            superseded.append(old.get('id'))
        n = 1 + max([int(str(e.get('id', '')).rsplit('-v', 1)[-1]) for e in entries
                     if e.get('code') == code and str(e.get('id', '')).rsplit('-v', 1)[-1].isdigit()] or [0])
        marker = str(r.get('marker') or '') or None
        row = {'id': '%s@%s-v%d' % (code, session, n), 'code': code, 'name_ar': r.get('name_ar') or '',
               'published_at': session,
               'range': {'q1': low, 'median': base, 'q3': high},
               'width_pct': r.get('width_pct'), 'method': r.get('method'), 'n_peers': None, 'tier': None,
               'price_at_publish': r.get('price'), 'price_date': session,
               'marker_at_publish': marker, 'gap_pct_at_publish': r.get('gap_pct'),
               'egx30_at_publish': r.get('egx30_at_publish'), 'egx30_date': r.get('egx30_date'),
               'status': 'open',
               'outcome20': {k: None for k in ('sessions', 'price', 'in_band', 'gap_narrowed', 'direction_correct',
                                               'vs_egx30_pct')},
               'outcome60': {k: None for k in ('sessions', 'price', 'in_band', 'gap_narrowed', 'direction_correct',
                                               'vs_egx30_pct')},
               'event_flag': None, 'event_note_ar': None}
        entries.append(row)
        added.append(row['id'])
    return added, superseded, skipped, why


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in argv[1:]
    append = '--append' in argv[1:]
    # A STEP THAT QUIETLY DOES NOTHING LOOKS EXACTLY LIKE A STEP WITH NOTHING TO DO (main, 1 January 2027). The first
    # run of this script resolved 201 rows that had been waiting since 29 November, and before it ran there was no way
    # to tell a scheduled resolve from a scheduled no-op. With --require-resolved the script refuses when the file
    # still shows nothing resolved while the calendar says rows are overdue: that is the state this step exists to end,
    # and a run that leaves the file in it has not done its job. It stops firing once anything has resolved, which is
    # why it is a floor and not a per-session expectation: a session with no row due must still pass.
    require_resolved = '--require-resolved' in argv[1:]
    root = os.path.abspath(args[0]) if args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, 'range_score_ledger.json')
    try:
        led = load(path)
    except Exception as e:
        print('REFUSED: range_score_ledger.json could not be read (%s). Nothing written.' % e)
        return 1
    entries = led.get('entries')
    if not isinstance(entries, list) or not entries:
        print('REFUSED: range_score_ledger.json carries no entries. Nothing written.')
        return 1
    before = json.dumps(entries, ensure_ascii=False, sort_keys=True)

    notes = []
    sessions, pos, quorum = build_calendar(root, notes)
    if not sessions:
        print('REFUSED: the store carries no bars, so there is no session calendar to resolve against. Nothing written.')
        return 1
    last = sessions[-1]

    # The append phase runs before the resolve phase, so a band first published this session is measured from this
    # session's close and not from tomorrow's. Off by default: docs/RANGE_SCORE_PANEL.md explains why the retirement
    # half has to land with the card reading counters, and until it does a file that only grows is worse than no panel.
    added, superseded, skip_n, skip_why = [], [], 0, {}
    if append:
        added, superseded, skip_n, skip_why = append_panel(root, entries, last, notes)

    try:
        man = load(os.path.join(root, 'store', 'manifest.json'))
        man_rows = {r['code']: r for r in man.get('rows') or [] if isinstance(r, dict) and r.get('code')}
        none_reasons = man.get('none_reasons') or {}
    except Exception:
        man_rows, none_reasons = {}, {}
    try:
        idx_rows = (load(os.path.join(root, 'fairvalue', 'index_history.json')) or {}).get('rows') or {}
        idx = {d: float(r['close']) for d, r in idx_rows.items() if isinstance(r, dict) and num(r.get('close'))}
    except Exception:
        idx = {}

    series = {}

    def bars_of(code):
        if code not in series:
            try:
                series[code] = {b[0]: b[4] for b in (load(os.path.join(root, 'store', code + '.json')).get('bars') or [])
                                if isinstance(b, list) and len(b) > 4}
            except Exception:
                series[code] = None
        return series[code]

    by_state, detail = {}, {}
    resolved_now = []

    def settle(row, state, note):
        row['score_state'] = state
        row['score_note'] = note
        by_state[state] = by_state.get(state, 0) + 1
        detail.setdefault(state, []).append('%s %s' % (row.get('id'), note))

    for row in entries:
        code = row.get('code') or ''
        status = str(row.get('status') or '')
        if status in ('superseded', 'excluded_event'):
            why = row.get('superseded_reason') or row.get('removed_reason') or row.get('event_note_ar') or ''
            settle(row, status, 'never scored: %s' % (str(why)[:140] or 'the row is ' + status))
            continue
        rng = row.get('range') or {}
        if not (num(rng.get('q1')) and num(rng.get('median')) and num(rng.get('q3'))):
            settle(row, 'no_range', 'the row carries no band: %s'
                   % str(row.get('reason') or 'no range on the row')[:140])
            continue
        bars = bars_of(code)
        if not bars:
            m = man_rows.get(code)
            if m is not None and str(m.get('status')) == 'none':
                reason = str(m.get('reason') or '')
                why = none_reasons.get(reason)
                why = ('%s (%s)' % (reason, why)) if (reason and why) else (reason or 'no price series')
                settle(row, 'no_series', 'the store lists %s as no series: %s' % (code, why))
            else:
                settle(row, 'no_series', 'the store holds no series for %s (not in its universe)' % code)
            continue
        pdate = str(row.get('price_date') or '')
        if pdate not in bars:
            settle(row, 'no_anchor_bar', 'the series has no bar on the anchor date %s (it runs %s to %s)'
                   % (pdate or 'none', min(bars), max(bars)))
            continue
        if pdate not in pos:
            settle(row, 'off_calendar', 'the anchor date %s is not a session in the store calendar' % pdate)
            continue

        # Fill only what is empty. A resolved outcome is a published record and is never recomputed.
        pending = []
        for n, key, label in ((N20, 'outcome20', '20'), (N60, 'outcome60', '60')):
            cur = row.get(key) if isinstance(row.get(key), dict) else None
            if cur and num(cur.get('sessions')):
                continue
            i = pos[pdate] + n
            if i > len(sessions) - 1:
                pending.append(('waiting_sessions', n, i, None, 0))
                continue
            sess = sessions[i]
            q = quorum.get(sess, 0)
            if q < QUORUM:
                pending.append(('calendar_thin', n, i, sess, q))
                continue
            if sess not in bars:
                pending.append(('waiting_bar', n, i, sess, max(bars)))
                continue
            note = ''
            if not (num(row.get('egx30_at_publish')) and row.get('egx30_at_publish')):
                note = 'the row carries no egx30_at_publish'
            elif sess not in idx:
                note = 'no EGX30 level for %s in fairvalue/index_history.json' % sess
            row[key] = outcome_for(row, n, sess, bars[sess], idx.get(sess), note)
            if not row.get('count_from'):
                # The first session counted: the one after the anchor close. For the one row whose publication time
                # someone recorded (MEPA@2026-12-01-v2, placed before that session's close) this is exactly the date
                # ui2026/RangeCard.tsx holds in PLACED_BEFORE_CLOSE, which is the check that this is the right session.
                row['count_from'] = sessions[pos[pdate] + 1]
            resolved_now.append((row.get('id'), key, sess, row[key]['price']))
            if row[key].get('vs_egx30_note'):
                detail.setdefault('vs_egx30_null', []).append('%s %s: %s' % (row.get('id'), key,
                                                                             row[key]['vs_egx30_note']))

        o20 = row.get('outcome20') if isinstance(row.get('outcome20'), dict) else {}
        o60 = row.get('outcome60') if isinstance(row.get('outcome60'), dict) else {}
        r20, r60 = num(o20.get('sessions')), num(o60.get('sessions'))
        nxt = pending[0] if pending else None
        if r60:
            row['status'] = 'resolved60'
            settle(row, 'resolved60', 'resolved at 20 and 60 sessions')
        elif r20:
            row['status'] = 'resolved20'
            note = 'resolved at 20 sessions'
            if nxt:
                note += '; ' + describe(nxt, last)
            settle(row, 'resolved20', note)
        elif nxt:
            settle(row, nxt[0], describe(nxt, last))
        else:
            # No horizon left to fill and none filled: the row is already at 60 and its outcomes are present.
            settle(row, 'resolved60', 'resolved at 20 and 60 sessions')

    # counters: the file's own keys keep their meaning; resolved20/resolved60 are the rows whose outcome is filled.
    live = [r for r in entries if str(r.get('status')) != 'excluded_event']
    counters = dict(led.get('counters') or {})
    counters['tracked'] = len({r.get('code') for r in live})
    counters['resolved20'] = sum(1 for r in entries if isinstance(r.get('outcome20'), dict)
                                 and num(r['outcome20'].get('sessions')))
    counters['resolved60'] = sum(1 for r in entries if isinstance(r.get('outcome60'), dict)
                                 and num(r['outcome60'].get('sessions')))
    counters['excluded_events'] = sum(1 for r in entries if str(r.get('status')) == 'excluded_event')
    counters['by_state'] = {k: by_state[k] for k in sorted(by_state)}
    led['counters'] = counters
    led['calendar'] = {'source': "the store's own bar dates (union over store/*.json), Sunday to Thursday",
                       'last_session': last, 'sessions': len(sessions), 'quorum_min': QUORUM}
    after = json.dumps(entries, ensure_ascii=False, sort_keys=True)
    changed = after != before
    now = dt.datetime.now(CAIRO).strftime('%Y-%m-%dT%H:%M:%S+02:00')
    if changed:
        led['updated_at'] = now
    old_bytes = open(path, encoding='utf-8').read()
    new_bytes = json.dumps(led, ensure_ascii=False, indent=1) + '\n'
    changed = new_bytes != old_bytes

    # ---- the report: every row is in exactly one line, and every count names its rows ----
    print('range score ledger, %s | calendar: %d sessions, %s to %s' % (now, len(sessions), sessions[0], last))
    for nline in notes:
        print('  calendar: %s' % nline)
    print('  rows examined: %d' % len(entries))
    if append:
        print('  panel append: %d row(s) added, %d superseded, %d skipped%s'
              % (len(added), len(superseded), skip_n,
                 (': ' + '; '.join('%s %d' % (k, v) for k, v in sorted(skip_why.items()))) if skip_why else ''))
        for rid in added:
            print('    ADDED %s' % rid)
    print('  rows resolved this run: %d (outcome20 %d, outcome60 %d)'
          % (len(resolved_now), sum(1 for r in resolved_now if r[1] == 'outcome20'),
             sum(1 for r in resolved_now if r[1] == 'outcome60')))
    for rid, key, sess, px in resolved_now:
        print('    RESOLVED %s %s at %s, close %s' % (rid, key, sess, px))
    done = by_state.get('resolved20', 0) + by_state.get('resolved60', 0)
    waiting = sum(v for k, v in by_state.items() if k.startswith('waiting'))
    stuck = sum(v for k, v in by_state.items() if k in ('no_series', 'no_anchor_bar', 'no_range', 'off_calendar',
                                                        'calendar_thin'))
    never = sum(v for k, v in by_state.items() if k in ('superseded', 'excluded_event'))
    print('  rows resolved in the file now: %d' % done)
    print('  rows still waiting: %d' % waiting)
    for k in ('waiting_sessions', 'waiting_bar'):
        if by_state.get(k):
            print('    %s %d: %s' % (k, by_state[k], '; '.join(detail.get(k, [])[:6]) +
                                     (' ...' if by_state[k] > 6 else '')))
    print('  rows unresolvable: %d' % stuck)
    for k in ('no_series', 'no_range', 'no_anchor_bar', 'off_calendar', 'calendar_thin'):
        if by_state.get(k):
            print('    %s %d: %s' % (k, by_state[k], '; '.join(detail.get(k, [])[:8]) +
                                     (' ...' if by_state[k] > 8 else '')))
    print('  rows never scored by design: %d' % never)
    for k in ('superseded', 'excluded_event'):
        if by_state.get(k):
            print('    %s %d: %s' % (k, by_state[k], '; '.join(str(x) for x in detail.get(k, []))))
    if detail.get('vs_egx30_null'):
        print('  rows resolved with vs_egx30_pct left null: %d' % len(detail['vs_egx30_null']))
        for x in detail['vs_egx30_null'][:6]:
            print('    %s' % x)
    print('  counters written: tracked %d, resolved20 %d, resolved60 %d, excluded_events %d, min_sample %s'
          % (counters['tracked'], counters['resolved20'], counters['resolved60'], counters['excluded_events'],
             counters.get('min_sample')))
    if require_resolved and not counters['resolved20']:
        overdue = 0
        for r in entries:
            rng = r.get('range') or {}
            p0 = str(r.get('price_date') or '')
            if not (num(rng.get('q1')) and num(rng.get('median')) and num(rng.get('q3'))) or p0 not in pos:
                continue
            o = r.get('outcome20') if isinstance(r.get('outcome20'), dict) else {}
            if not num(o.get('sessions')) and pos[p0] + N20 <= len(sessions) - 1:
                overdue += 1
        if overdue:
            print('FAIL: %d row(s) are past their 20-session horizon and the ledger still shows resolved20 = 0. '
                  'Nothing was resolved this run, so the step did nothing on a session where rows were due. '
                  'Nothing written.' % overdue)
            return 4
    if not changed:
        print('nothing written: no row changed state this run and range_score_ledger.json is already current for '
              'session %s' % last)
        return 0
    if dry:
        print('DRY RUN: range_score_ledger.json would be written (%d row outcome(s) filled this run). Nothing written.'
              % len(resolved_now))
        return 0
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_bytes)
    print('written: range_score_ledger.json (%d row outcome(s) filled this run)' % len(resolved_now))
    return 0


def describe(p, last):
    """What a pending horizon is waiting for, in words that do not change between runs in the same session."""
    kind, n, i, sess, extra = p
    if kind == 'waiting_sessions':
        return ('the %dth session after the anchor has not happened yet (the store calendar ends %s)'
                % (n, last))
    if kind == 'waiting_bar':
        return ('the %dth session is %s and this series has no bar on it (it ends %s)' % (n, sess, extra))
    return ('the %dth session is %s and only %d codes in the store carry it, so it is not trusted as a session'
            % (n, sess, extra))


if __name__ == '__main__':
    sys.exit(main(sys.argv))
