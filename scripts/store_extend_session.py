#!/usr/bin/env python3
"""store_extend_session.py DATE: append the TradingView close of session DATE to every store file whose last bar is the previous session and whose last
segment is TradingView. OFFLINE except it reads two files already in the repo/work dir: tv_close_hist.json (post-15:20 scan bars) and, for
TradingView-only codes, an extra fetch file (--fetch FILE: {"rows": {CODE: [{date,open,high,low,close,volume}...]}}).
Per code, no bar is added (and the code is listed with the reason) when: it is on the hold list, no row for DATE, the bar is invalid, the close moves
more than 12 percent against the previous close, or the overlapping stored dates (last 3) disagree with the fetch by more than 0.5 percent.
Bars: [date, o, h, l, c, v]; the segment is final (volume_final true) when the bar's OWN recorded time is after 15:30 Cairo of DATE (final_close_rule.py), else not final. A bar from --fetch is stamped with the time the fetch records for it ("times": {CODE: iso}, else "fetched_at"), and refused when that time is missing or before the settlement; the scan path is judged on the scan's own built time, which is the whole-run refusal above. Refreshes store/manifest.json and writes store/session_extend_report.json."""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final, settlement, bar_clock
HELD = {}
TV = 'TradingView'; KEEP = 420; MAXMOVE = 0.12; OVL = 0.005
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
def ok(b):
    d, o, h, l, c, v = b
    return all(isinstance(x, (int, float)) and x == x for x in (o, h, l, c, v)) and 0 < l <= min(o, c) <= max(o, c) <= h and v > 0
def prev_session(root, date):
    """The session immediately before `date`: Sundays to Thursdays, skipping egx_holidays.json."""
    from datetime import date as _d, timedelta as _td
    try:
        hol = set(json.load(open(os.path.join(root, 'egx_holidays.json'), encoding='utf8'))['dates'])
    except Exception:
        hol = set()
    y, m, dd = (int(x) for x in str(date).split('-'))
    cur = _d(y, m, dd) - _td(days=1)
    for _ in range(14):
        if cur.weekday() not in (4, 5) and cur.isoformat() not in hol:
            return cur.isoformat()
        cur -= _td(days=1)
    return None


def store_as_of_max(root):
    """The newest bar date the store holds, read from store/index.json (rebuilt from the files)."""
    try:
        idx = json.load(open(os.path.join(root, 'store', 'index.json'), encoding='utf8'))
    except Exception:
        return None
    v = idx.get('as_of_max')
    if isinstance(v, str):
        return v
    rows = idx.get('rows') or []
    ds = [r.get('as_of') for r in rows if isinstance(r, dict) and r.get('as_of')]
    return max(ds) if ds else None


def sessions_between(root, after, upto):
    """Every session after `after` up to and including `upto`, from the same calendar prev_session uses."""
    from datetime import date as _d, timedelta as _td
    try:
        hol = set(json.load(open(os.path.join(root, 'egx_holidays.json'), encoding='utf8'))['dates'])
    except Exception:
        hol = set()
    y, m, dd = (int(x) for x in str(after).split('-'))
    cur = _d(y, m, dd) + _td(days=1)
    y2, m2, d2 = (int(x) for x in str(upto).split('-'))
    end = _d(y2, m2, d2)
    out = []
    while cur <= end and len(out) < 60:
        if cur.weekday() not in (4, 5) and cur.isoformat() not in hol:
            out.append(cur.isoformat())
        cur += _td(days=1)
    return out


def excl_entry(reason):
    """One excluded code's record: the class, the store date it ends at, and the run's own words unchanged.

    A list of bare sentences says fourteen codes were held back and cannot say which. The dict the report writes is keyed
    by code, and this makes each value carry the two things a reader needs next to it: WHY in one word - a gap the append
    would bridge, or a series too short to extend - and the date the store actually ends at, which was only ever inside
    the sentence (main, 25 December 2026). The reason text is the same string it was, so nothing that reads it changes.
    """
    m = re.match(r'store ends (\d{4}-\d{2}-\d{2})', reason)
    if m:
        return {'class': 'gap', 'store_ends': m.group(1), 'reason': reason}
    m = re.search(r'under the (\d+)-bar store floor', reason)
    if m:
        return {'class': 'under_floor', 'store_ends': None, 'reason': reason}
    return {'class': 'other', 'store_ends': None, 'reason': reason}


def recorded_no_trade(root, code):
    """The sessions a code's own record says existed and had no trade.

    A STOPPED ROW IS THREE STATES, NOT ONE (31 December 2026). A fetch that returns nothing is consistent with the
    source having ended, with the source having a hole the store never took, and with the store being ahead of the
    source. Only a second published history separates them, and `blocked: no_fetch_row_for_<date>` states the first
    fact only. Measured on the eight codes of the 2026-12-30 session: ELNA ends at 2026-12-10 in both histories and is
    a dormant name; MPRC has 13-16 December published and absent from the store, a hole to backfill; AIH, CFGH, EGSA
    and ELEC are behind the store, where a second history proves nothing. See KNOWN_DEFECTS.md.

    A SESSION IN WHICH NOTHING TRADED IS NOT A MISSING SESSION (30 December 2026). The source prints a price with no
    volume on those days and the fetch returns no bar, so the series stops and the continuity gate calls the code
    behind - but the feed was never ahead of us. The record is written by scripts/no_trade_record.py with the source
    and the read stamp, and it is revisable: a late print for that session strikes the entry, because a no-trade claim
    that cannot be withdrawn becomes the next silent wrong number.
    """
    try:
        f = json.load(open(os.path.join(root, 'store', '%s.json' % code), encoding='utf8'))
    except Exception:
        return []
    out = []
    for e in (f.get('no_trade_sessions') or []):
        if isinstance(e, dict) and isinstance(e.get('session'), str) and not e.get('struck'):
            out.append(e['session'])
    return out


def build_continuity(root, date, excl, man, blocked=None):
    """A per-code record of every series that does not reach this session, and why.

    The market-level guard can pass with a dozen codes behind it, so the store carries the per-code answer here
    rather than leaving a reader to infer it from a chart that stops. A code that is contiguous has no entry.
    """
    codes = {}
    for r in man['rows']:
        c = r['code']
        as_of = r.get('as_of')
        if not as_of or r.get('status') == 'none':
            continue
        if as_of >= date:
            continue
        missing = sessions_between(root, as_of, date)
        if not missing:
            continue
        # a session recorded as having no trade is not a session we failed to collect: it leaves the missing list only
        # when every remaining session is accounted for, and the block then says which fact it is holding.
        _nt = [d for d in missing if d in recorded_no_trade(root, c)]
        # a recorded no-trade session is accounted for, so it leaves the missing count; the record keeps it by name so a
        # reader is told which sessions had no trade instead of being told they are missing.
        _rest = [d for d in missing if d not in _nt]
        if _nt and not _rest:
            rec = {'as_of': as_of, 'missing': [], 'kind': 'no_trade_session', 'no_trade': _nt,
                   'reason': ('the series stops at %s because no trade happened on %s: the source prints a price with no '
                              'volume and the fetch returns no bar, so there is nothing to write and nothing missing'
                              % (as_of, ', '.join(_nt))),
                   'computed_for': date}
            if blocked and blocked.get(c):
                rec['blocked'] = blocked[c]
            codes[c] = rec
            continue
        _v = excl.get(c)
        # the report writes an object per code since 25 December 2026; an older report still holds the bare sentence
        reason = (_v.get('reason') if isinstance(_v, dict) else _v) or 'no bar for %s reached the store' % date
        # kind is the stable key a page translates; reason is the run's own words for a person reading the file
        if reason.startswith('store ends'):
            kind = 'store_behind'
        elif 'no row' in reason or 'no series' in reason or 'no TradingView' in reason:
            kind = 'no_source_row'
        elif reason.startswith('move'):
            kind = 'move_not_reconciled'
        elif 'disagrees' in reason:
            kind = 'fetch_disagrees'
        elif 'invalid bar' in reason:
            kind = 'invalid_bar'
        else:
            kind = 'other'
        # computed_for dates the verdict to the run that wrote it. Without it a block inherited from an earlier run
        # reads exactly like one evaluated today, and a reader cannot tell whether the guard looked at this session
        # or the file simply carried the old answer forward. (main, 22 December 2026)
        # blocked names the one thing standing in the way, when there is one, so a refusal carries its own repair:
        # 'no_scan_for_2026-12-16' says the session that would unfreeze the series has no scan day, which is a
        # different problem from a fetch that returned nothing. (main, 22 December 2026)
        rec = {'as_of': as_of, 'missing': _rest, 'kind': kind, 'reason': reason, 'computed_for': date}
        if _nt:
            rec['no_trade'] = _nt
        if blocked and blocked.get(c):
            rec['blocked'] = blocked[c]
        codes[c] = rec
    # carried inside manifest.json rather than as a store/*.json file: four scripts glob that directory as stock
    # files and only two of them skip a name they do not recognise, so a new file there is a build risk with no
    # upside. The manifest is skipped by every one of those globs and is committed by the same `git add store`.
    # and into the code's own store file, because the page loads that file and not the manifest: a record the reader
    # cannot reach is the fault this entry is about. The field is removed the moment the code is contiguous again.
    for c, rec in codes.items():
        fp = os.path.join(root, 'store/%s.json' % c)
        try:
            f = json.load(open(fp, encoding='utf8'))
        except Exception:
            continue
        if f.get('continuity') != rec:
            f['continuity'] = rec
            open(fp, 'w', encoding='utf8').write(dump(f))
    for r in man['rows']:
        c = r['code']
        if c in codes:
            continue
        fp = os.path.join(root, 'store/%s.json' % c)
        try:
            f = json.load(open(fp, encoding='utf8'))
        except Exception:
            continue
        if 'continuity' in f:
            f.pop('continuity')
            open(fp, 'w', encoding='utf8').write(dump(f))
    return {'market_session': date, 'written_by': 'store_extend_session.py', 'gap_count': len(codes),
            'codes': dict(sorted(codes.items()))}


def main(root, date, fetch, backfill=False, codes=None):
    J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
    hist = J('tv_close_hist.json')['days'].get(date, {}).get('rows', {}); man = J('store/manifest.json')
    # THE SETTLEMENT GATE. A scan bar is not a close. On 16 December the scan was built at 15:26:55 and its rows carried
    # 15:24 prices, so appending them stored wherever each stock was trading at 15:24 as that day's close: 51 of 221
    # codes differed from the settled close, median 0.90 per cent, largest 7.50 (UNIT 15.73 against 16.91). The fix is
    # not a field index - the prelim row is [date, open, high, low, last, volume, ut] and index 4 is right - it is a
    # time: a scan built before 15:30 Cairo on the session it carries has no close in it to store.
    # REFUSAL rather than a re-read. This run writes nothing, so the site shows a store one session behind, which it
    # says, instead of a session of wrong closes, which nothing said. The evening runs are the retry. The refusal is
    # the whole file and not a per-code exclusion: every code in a pre-settlement scan is equally not a close, and a
    # store half extended from a 15:24 scan is harder to reason about than a store that did not move.
    day = J('tv_close_hist.json')['days'].get(date) or {}
    scan_built = day.get('built')
    if not day: why = 'no_scan_for_session'
    elif not scan_built: why = 'scan_build_time_missing'
    elif not is_final(scan_built, date): why = 'scan_built_before_settlement'
    else: why = None
    if why:
        # the source's own words, not a summary of them: the next reader sees the build time the scan recorded
        if why == 'no_scan_for_session':
            sys.stderr.write('REFUSED: tv_close_hist.json holds no scan for %s, so there is no close to store. Nothing was written.\n' % date)
        elif why == 'scan_build_time_missing':
            sys.stderr.write('REFUSED: the scan for %s records no build time, so whether it was taken after the 15:30 Cairo settlement cannot be established. Nothing was written.\n' % date)
        else:
            sys.stderr.write('REFUSED: the scan for %s was built at %s, before the 15:30 Cairo settlement, so its rows are the last price traded and not the close. Nothing was written.\n' % (date, scan_built))
        print(json.dumps({'refused': True, 'reason': why, 'date': date, 'scan_built': scan_built,
                          'settlement': settlement(date).isoformat()}))
        return 3
    # THE GUARD THAT WAS MISSING: four guards watched the bar being added and none asked whether the session before
    # it was already in the store. On 16 December this build would have appended 16 December onto a store whose last
    # bar was 14 December, leaving 15 December out for good while its bars sat in tv_close_hist unused. The run stops
    # here and names both dates, because a hole appended silently is found weeks later and cannot be dated.
    want_prev = prev_session(root, date)
    have_max = store_as_of_max(root)
    only = set(x.strip().upper() for x in (codes or []) if x.strip()) or None
    # --backfill DATE --codes A,B: repair named codes that fell behind, one session at a time. The market-level guard
    # is skipped because a repair is by definition a run against a store that has moved past DATE; the per-code
    # adjacency check below still holds, so a code two sessions behind refuses and cannot be repaired in a chain.
    if not backfill and want_prev and have_max and have_max != want_prev:
        sys.stderr.write('REFUSED: the store ends at %s and this run appends %s, whose previous session is %s. '
                         'Appending would leave %s out of the store. Nothing was written.\n'
                         % (have_max, date, want_prev, want_prev))
        print(json.dumps({'refused': True, 'date': date, 'store_as_of_max': have_max, 'expected_previous': want_prev}))
        return 2
    fdoc = json.load(open(fetch, encoding='utf8')) if fetch else {}
    extra = fdoc.get('rows') or {}
    ext, excl, src, blocked = {}, {}, {}, {}
    cur, names = {}, {}
    try:
        for x in J('stock_currency.json').get('stocks', []): cur[x.get('code')] = x.get('currency')
    except Exception: pass
    try: names = J('company_names.json')
    except Exception: pass
    created = {}
    for r in man['rows']:
        c = r['code']
        if only is not None and c not in only:
            continue
        if r['status'] == 'none':
            # A code the manifest records as having no series has no store file, so the extend path below can never reach it and no
            # other step creates one: the twelve status-none rows sat on the 26 November card close for ten sessions. The chart fetch
            # now asks the source for these codes (tv_close_fetch.py), and the first bars it returns become the file.
            if c in HELD: excl[c] = HELD[c]; continue
            if c not in extra: excl[c] = 'no series in the fetch'; continue
            nb = [[x['date'], x['open'], x['high'], x['low'], x['close'], x['volume']] for x in extra[c]]
            nb = [b for b in nb if ok(b)][-KEEP:]
            # storeToStock refuses a file under 60 bars, so a shorter series would be a file the app never reads: the code keeps
            # its status and the report says what the source actually returns.
            if len(nb) < 60: excl[c] = 'source returns %d bars, under the 60-bar store floor' % len(nb); continue
            # THE MOVE GUARD APPLIES TO A SERIES THIS RUN CREATES, TOO (main, 30 December 2026). The append path and the
            # repair path both refuse a bar that moves more than MAXMOVE against the previous close and name the move;
            # this path wrote 'status': 'normal' with empty jumps, so a code whose first fetched series ended on an
            # unexplained move entered the store as a normal file and every reader, the continuity record included, was
            # told it was normal. Same guard, same words, and the allowance file stays the only way past it: a code the
            # guard stops keeps its 'none' status and the report says which move stopped it.
            _mv = nb[-1][4] / nb[-2][4] - 1
            _allowed = None
            if abs(_mv) > MAXMOVE:
                _allow = (_allowances(root).get(c) or {}).get(nb[-1][0])
                if not (_allow and abs(abs(_mv) * 100 - float(_allow.get('move_pct') or 0)) <= 0.5):
                    excl[c] = 'move %+.1f%% vs previous close %s (not reconciled)' % (_mv * 100, nb[-2][4])
                    continue
                _allowed = {'session': nb[-1][0], 'move_pct': round(_mv * 100, 1),
                            'approved': _allow.get('approved'), 'evidence': _allow.get('evidence')}
            from datetime import datetime as _dt
            from zoneinfo import ZoneInfo as _ZI
            now = _dt.now(_ZI('Africa/Cairo')).isoformat(timespec='seconds')
            seg = {'source': TV, 'from': nb[0][0], 'to': nb[-1][0], 'bars': len(nb), 'as_of': nb[-1][0],
                   'via': 'TradingView chart fetch', 'fetched_at': now, 'volume_final': is_final(now, nb[-1][0])}
            f = {'code': c, 'status': 'normal', 'source': TV, 'as_of': nb[-1][0], 'fetched_at': now, 'segments': [seg],
                 'limits': [], 'notes': ['dividends_not_adjusted', 'adjustment_unverified_against_disclosure'], 'historyCount': len(nb), 'bars': nb, 'schema': 2,
                 'name': names.get(c, c), 'bars_count': len(nb), 'currency': cur.get(c), 'adjustment': 'splits',
                 'zero_volume_dropped': 0, 'zero_volume_dates': [], 'zero_volume_last60': 0, 'jumps': [], 'jumps_detail': []}
            if _allowed:
                f['allowed_moves'] = [_allowed]
            open(os.path.join(root, 'store/%s.json' % c), 'w', encoding='utf8').write(dump(f))
            r.update(status='normal', reason=None, source=TV, as_of=nb[-1][0], bars=len(nb), historyCount=len(nb),
                     segments=[{k: v for k, v in seg.items() if k in ('source', 'from', 'to', 'bars', 'as_of')}],
                     input=None, input_sha256=None, notes=['created_from_chart_fetch'])
            created[c] = '%d bars to %s' % (len(nb), nb[-1][0])
            continue
        if r['segments'][-1]['source'] != TV: continue
        f = J('store/%s.json' % c); last = f['bars'][-1]
        if c in HELD: excl[c] = HELD[c]; continue
        if last[0] >= date: excl[c] = 'already has %s' % date; continue
        # PER CODE, not only for the market: a code whose last bar is not the session before this one is a refusal
        # for that code. Appending over the hole is how a series loses a session it can never get back, and the
        # reader sees a chart that skips without saying why. One stale code does not block the other 220.
        if want_prev and last[0] != want_prev:
            excl[c] = 'store ends %s, not %s, so appending %s would skip %s' % (last[0], want_prev, date, want_prev)
            # A refusal that carries no repair is how nine series froze while 216 moved. Say which session is the hole
            # and what is missing for it: the scan day, or the previous session itself. (main, 22 December 2026)
            try:
                _has_scan = bool((J('tv_close_hist.json')['days'].get(want_prev) or {}).get('rows'))
            except Exception:
                _has_scan = False
            blocked[c] = ('no_scan_for_%s' % want_prev) if not _has_scan else 'previous_session_not_stored'
            continue
        b = None
        if c in hist and c not in extra: b = [date] + list(hist[c][:5]); src[c] = 'tv_close_hist.json'; built = J('tv_close_hist.json')['days'][date]['built']
        elif c in extra:
            rows = {x['date']: x for x in extra[c]}
            if date not in rows: excl[c] = 'no row for %s in the fetch' % date; continue
            # THE BAR'S OWN CLOCK, not the scan's. A bar this run takes from the chart fetch is stamped with the time the
            # fetch records, and refused when that time is missing or before the settlement - the scan's build time used
            # to be stamped on it instead, so a fetch taken at 15:10 was stored as a close because the scan for that date
            # happened to be built at 16:18. (main, 25 December 2026)
            t, why_bar = bar_clock(fdoc, c, date)
            if not t: excl[c] = why_bar; continue
            for d0 in [x[0] for x in f['bars'][-3:]]:
                if d0 in rows and abs(rows[d0]['close'] / [x for x in f['bars'] if x[0] == d0][0][4] - 1) > OVL: excl[c] = 'fetch disagrees with stored close on %s' % d0; b = 'x'; break
            if b == 'x': continue
            x = rows[date]; b = [date, x['open'], x['high'], x['low'], x['close'], x['volume']]; src[c] = 'TradingView chart fetch'; built = t
        else: excl[c] = 'no TradingView row for %s' % date; continue
        if not ok(b): excl[c] = 'invalid bar'; continue
        mv = b[4] / last[4] - 1
        if abs(mv) > MAXMOVE: excl[c] = 'move %+.1f%% vs previous close %s (not reconciled)' % (mv * 100, last[4]); continue
        bars = (f['bars'] + [b])[-KEEP:]
        seg = f['segments'][-1]; seg['to'] = date; seg['as_of'] = date; seg['bars'] = seg['bars'] + 1; seg['via'] = seg['via'] + ' + ' + src[c]; seg['fetched_at'] = built; seg['volume_final'] = is_final(built, date)   # TradingView close taken after 15:30 Cairo is final (standing rule)
        if len(f['segments']) == 1: seg['from'] = bars[0][0]; seg['bars'] = len(bars)
        else: f['segments'][0]['from'] = bars[0][0]; f['segments'][0]['bars'] = len([x for x in bars if x[0] <= f['segments'][0]['to']]); seg['bars'] = len([x for x in bars if x[0] > f['segments'][0]['to']])
        f.update(bars=bars, as_of=date, fetched_at=built, bars_count=len(bars))
        open(os.path.join(root, 'store/%s.json' % c), 'w', encoding='utf8').write(dump(f))
        ext[c] = src[c]
        r.update(as_of=date, bars=len(bars), segments=[{k: v for k, v in s.items() if k in ('source', 'from', 'to', 'bars', 'as_of')} for s in f['segments']])
    cont = build_continuity(root, date, excl, man, blocked)
    man['continuity'] = cont
    man["counts"]={k: sum(1 for r in man["rows"] if r.get("status")==k) for k in ("normal","short","flagged","none")}
    man["with_bars"]=sum(1 for r in man["rows"] if (r.get("bars") or 0)>0)
    _nr={}
    for r in man["rows"]:
        if r.get("status")=="none":
            k=r.get("reason") or "unknown"
            _nr[k]=_nr.get(k,0)+1
    man["none_reasons"]=_nr
    open(os.path.join(root, 'store/manifest.json'), 'w', encoding='utf8').write(dump(man))
    rep = {'date': date, 'extended_count': len(ext), 'extended': ext, 'created_count': len(created), 'created': dict(sorted(created.items())), 'excluded_count': len(excl), 'excluded': {c: excl_entry(r) for c, r in sorted(excl.items())}}
    if backfill:
        rep['backfill'] = True
        rep['codes'] = sorted(only or [])
        rep['note'] = 'backfill run: named codes only, market-level adjacency guard skipped, per-code adjacency enforced'
        open(os.path.join(root, 'store/backfill_report.json'), 'w', encoding='utf8').write(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        open(os.path.join(root, 'store/session_extend_report.json'), 'w', encoding='utf8').write(json.dumps(rep, ensure_ascii=False, indent=1))
    if ext or created:
        # store/index.json is built from the store files, so any refresh that moves a bar has to rebuild it here:
        # a single-name refresh run outside the build used to leave that name's index row on an older close
        try:
            subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'store_index.mjs'), '--root', root],
                           cwd=root, check=True, stdout=subprocess.DEVNULL)
            print('store/index.json rebuilt for %d extended code(s)' % len(ext))
        except Exception as e:
            print('warning: store/index.json NOT rebuilt (%s); close-build step 2 rebuilds it, a manual run must rerun node scripts/store_index.mjs' % e)
    print(json.dumps({k: rep[k] for k in ('extended_count', 'excluded_count')}), json.dumps(rep['excluded'], ensure_ascii=False))
    print('store/manifest.json continuity: %d code(s) do not reach %s' % (cont['gap_count'], date))
def recompute_continuity(root, date, man=None, rep=None, blocked=None):
    """Rebuild the continuity block from the stores as they stand, and write it where both readers read it.

    ONE WRITER FOR THE BLOCK, CALLED BY EVERY PATH THAT CAN CHANGE THE ANSWER. It used to be built only inside the extend
    pass, which runs BEFORE the per-code repair: a code the repair filled kept the label it earned an hour earlier. On 27
    December EASB was backfilled across all seven missing sessions to the 27th and its page still read «آخرها إقفال 27
    ديسمبر 2026، وناقصها 7 جلسات من 17 ديسمبر 2026 لـ 27 ديسمبر 2026» - a sentence that contradicts itself on a page a
    reader sees, written by a block that had not looked at the store since before it was healed. The property this
    function protects: what the block says about a code is what that code's own store says. (main, 28 December 2026)
    """
    if man is None:
        man = json.load(open(os.path.join(root, 'store', 'manifest.json'), encoding='utf8'))
    if rep is None:
        _p = os.path.join(root, 'store', 'session_extend_report.json')
        rep = json.load(open(_p, encoding='utf8')) if os.path.exists(_p) else {}
    # The continuity-only path writes the same record the full run does, so it must carry the same blocked field:
    # a record that says 'store_behind' and nothing about what is missing is the half that froze nine series.
    blk = {}
    try:
        days = json.load(open(os.path.join(root, 'tv_close_hist.json'), encoding='utf8')).get('days') or {}
    except Exception:
        days = {}
    for r in man['rows']:
        as_of = r.get('as_of')
        if not as_of or r.get('status') == 'none' or as_of >= date:
            continue
        miss = sessions_between(root, as_of, date)
        if miss:
            blk[r['code']] = ('no_scan_for_%s' % miss[0]) if not (days.get(miss[0]) or {}).get('rows') else 'previous_session_not_stored'
    # WHAT THE RUN ITSELF FOUND OUTRANKS WHAT THE SCAN WINDOW SUGGESTS. The rule above infers the blocker from whether a
    # scan day exists, which says what the pipeline was missing and not what stopped the code: CPCI was stopped by a 12.2
    # per cent move, and the guess wrote 'no_scan_for_2026-12-16' once the seven-day scan had rolled past that session. The
    # repair knows the real line per code, so it hands it in and it wins. (main, 28 December 2026)
    for _c, _b in (blocked or {}).items():
        if _b:
            blk[_c] = _b
    cont = build_continuity(root, date, rep.get('excluded') or {}, man, blk)
    man['continuity'] = cont
    return cont


def repair_codes(root, codes, fetch, dry=False):
    """Fill the holes inside one code's own series, oldest session first.

    The market-level --backfill entry point cannot reach these: close_build_gate validates the store's TOP row, so a hole
    inside a code's series while the market is ahead of it is invisible to it - and nine files sat frozen behind exactly
    that gap while every run reported healthy. This walks the code's own missing sessions and applies the two guards the
    extend step already uses for the session being appended: the bar must agree with the stored close on the last three
    sessions to 0.5%, and it must not move more than 12% against the previous close. A code stops at the FIRST bar that
    does not reconcile and its continuity block records which session stayed empty - a series that stops early and says
    so is honest, one that skips a session to catch up is not. (main, 22 December 2026)
    """
    fdoc = json.load(open(fetch, encoding='utf8')) if fetch else {}
    extra = fdoc.get('rows') or {}
    man = json.load(open(os.path.join(root, 'store/manifest.json'), encoding='utf8'))
    top = max((r.get('as_of') or '' for r in man['rows'] if r.get('status') != 'none'), default='')
    # No --codes: derive the set from the manifest, so a code that falls behind tomorrow is repaired without anyone
    # remembering to add it here. A list of nine would be the same fault as a list of three codes.
    if not codes:
        codes = [r['code'] for r in man['rows']
                 if r.get('status') != 'none' and (r.get('as_of') or '') and (r.get('as_of') or '') < top]
    out = {}
    _MANIFEST_CHANGED = [False]
    for c in codes:
        # ONE CODE FAILING IS DATA, THE STEP FAILING IS A BUG (main, 22 Dec 2026). The repair runs after the extend, so
        # by the time it is reached the store is already as good as the run made it. A code that throws - a shape it
        # does not expect, a missing field - becomes that code's blocked line and the loop carries on, because a
        # recovery that can block the thing it is recovering would cost 228 cards their publish to protect nine holes.
        try:
            res = _repair_one(root, c, fdoc, top, dry)
        except Exception as e:
            res = {'filled': [], 'blocked': 'error: %s' % e, 'as_of_after': None}
        out[c] = res
        filled, blocked = res['filled'], res['blocked']
        # THE MANIFEST FOLLOWS THE STORE, for every code this run touched and not only the ones it filled. A repair that
        # moves the series and leaves the manifest row on the old session is a store that has advanced and a record that
        # says it has not: on 25 December COSG was repaired to 2026-12-24 and backfill_behind still reported it behind,
        # so the count could never go down. The row is rebuilt from the file, which is the authority.
        if not dry:
            try:
                _f = json.load(open(os.path.join(root, 'store', '%s.json' % c), encoding='utf8'))
                for _r in man['rows']:
                    if _r.get('code') != c:
                        continue
                    _new = {'as_of': _f.get('as_of'), 'bars': _f.get('bars_count') or len(_f.get('bars') or []),
                            'segments': [{k: v for k, v in _s.items() if k in ('source', 'from', 'to', 'bars', 'as_of')}
                                         for _s in (_f.get('segments') or [])]}
                    if any(_r.get(k) != v for k, v in _new.items()):
                        _r.update(_new); _MANIFEST_CHANGED[0] = True
                    break
            except Exception:
                pass
        print('repair %-6s filled %d%s%s%s' % (
            c, len(filled),
            (' (' + ' '.join(x['session'] for x in filled) + ')') if filled else '',
            (' (stepped over no-trade ' + ' '.join(res.get('skipped_no_trade') or []) + ')') if res.get('skipped_no_trade') else '',
            (', blocked: ' + blocked) if blocked else ', now at %s' % res['as_of_after']))
    # THE BLOCK FOLLOWS THE STORE, AFTER THE THING THAT CHANGES IT. The extend pass built the continuity record before
    # this repair ran, so a code filled here kept its old label - EASB's page said its last close was the 27th and that
    # it was seven sessions short of the 27th, both at once. Recomputing from the stores as this run leaves them is the
    # same call --continuity-only makes; the difference is the moment. It fails soft and loud for the same reason the
    # repair does: a repair that can cost 215 good rows their publish to correct a label is a worse fault than the
    # label. A stale label is caught by the check that asserts the block agrees with the store, not by this step.
    if not dry:
        try:
            cont = recompute_continuity(root, top, man, None, {c: v.get('blocked') for c, v in out.items()})
            print('continuity after repair: %d code(s) do not reach %s' % (cont['gap_count'], top))
        except Exception as e:
            print('CONTINUITY NOT RECOMPUTED AFTER THE REPAIR (%s): a healed code may still carry its old label' % e)
        open(os.path.join(root, 'store', 'manifest.json'), 'w', encoding='utf8').write(dump(man))
    return out


def _allowances(root):
    """{CODE: {session: entry}} from fairvalue/move_allowances.json: the moves a person has allowed past the 12 per cent
    guard, with the evidence. A guard that cannot be satisfied is an off switch, so the way past it is a written decision
    recorded beside the bar - never a wider threshold. (main, 25 December 2026)"""
    try:
        return ((json.load(open(os.path.join(root, 'fairvalue', 'move_allowances.json'), encoding='utf8')) or {}).get('rows') or {})
    except Exception:
        return {}


def _repair_one(root, c, fdoc, top, dry):
    """One code's repair. Raises only on something the caller turns into that code's blocked line.

    fdoc is the fetch document, not its rows: a bar may only be stored as a close when the time the fetch records for it
    is after 15:30 Cairo on that session. This path used to have no time test at all - it wrote a bar from a fetch taken
    at any hour, and the bar joined a segment a settled session had already marked final. (main, 25 December 2026)"""
    if True:
        fp = os.path.join(root, 'store/%s.json' % c)
        if not os.path.exists(fp):
            return {'filled': [], 'blocked': 'no store file', 'as_of_after': None}
        f = json.load(open(fp, encoding='utf8'))
        rows = {x['date']: x for x in ((fdoc.get('rows') or {}).get(c) or [])}
        filled, blocked, skipped = [], None, []
        _nt = set(recorded_no_trade(root, c))
        for sess in sessions_between(root, f['bars'][-1][0], top):
            x = rows.get(sess)
            if not x:
                # A SESSION IN WHICH NOTHING TRADED IS STEPPED OVER, NOT WRITTEN (30 December 2026). The code's own
                # record names the session and the source it was read from; a bar with no volume would be a trade that
                # did not happen, and refusing to step over it froze the whole series behind one quiet day.
                if sess in _nt:
                    skipped.append(sess)
                    continue
                blocked = 'no_fetch_row_for_%s' % sess
                break
            t, why_bar = bar_clock(fdoc, c, sess)
            if not t:
                blocked = 'not_settled_%s: %s' % (sess, why_bar)
                break
            b = [sess, x['open'], x['high'], x['low'], x['close'], x['volume']]
            if not ok(b):
                blocked = 'invalid_bar_%s' % sess
                break
            mv = b[4] / f['bars'][-1][4] - 1
            if abs(mv) > MAXMOVE:
                _allow = (_allowances(root).get(c) or {}).get(sess)
                if not (_allow and abs(abs(mv) * 100 - float(_allow.get('move_pct') or 0)) <= 0.5):
                    blocked = 'move_%+.1f%%_vs_%s_on_%s' % (mv * 100, f['bars'][-1][4], sess)
                    break
                # ALLOWED, AND THE STORE SAYS SO: which move, on which session, who allowed it and on what evidence, so a
                # bar that crossed the guard never reads like one that did not.
                f.setdefault('allowed_moves', []).append({'session': sess, 'move_pct': round(mv * 100, 1),
                                                          'approved': _allow.get('approved'), 'evidence': _allow.get('evidence')})
            bad = None
            for d0 in [y[0] for y in f['bars'][-3:]]:
                if d0 in rows and abs(rows[d0]['close'] / [y for y in f['bars'] if y[0] == d0][0][4] - 1) > OVL:
                    bad = d0
                    break
            if bad:
                blocked = 'fetch_disagrees_on_%s' % bad
                break
            f['bars'] = (f['bars'] + [b])[-KEEP:]
            f['as_of'] = sess
            f['bars_count'] = len(f['bars'])
            # A reconstructed bar must never read like an observed one: the store is a record of what was seen, and a
            # repair that looks identical to a scan is how the next person loses the distinction. (main, 22 Dec 2026)
            f['backfilled'] = sorted(set((f.get('backfilled') or []) + [sess]))
            if isinstance(f.get('continuity'), dict):
                f['continuity']['backfilled'] = f['backfilled']
            seg = f['segments'][-1]
            seg['to'] = sess; seg['as_of'] = sess; seg['bars'] = seg.get('bars', 0) + 1
            seg['via'] = seg.get('via', '') + ' + repair from the chart fetch'
            # THE FLAG FOLLOWS THE BAR THAT WAS LANDED, from the same recorded time the refusal above was judged on.
            # Left alone it kept describing the segment's previous last bar, so a repaired bar carried a flag that
            # belonged to a different session.
            seg['fetched_at'] = t; seg['volume_final'] = is_final(t, sess)
            filled.append({'session': sess, 'close': b[4], 'move_pct': round(mv * 100, 2)})
        if filled and not dry:
            open(fp, 'w', encoding='utf8').write(dump(f))
        return {'filled': filled, 'blocked': blocked, 'skipped_no_trade': skipped, 'as_of_after': f['bars'][-1][0]}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.'); ap.add_argument('--fetch')
    ap.add_argument('--backfill', action='store_true', help='repair named codes that fell behind (needs --codes)')
    ap.add_argument('--continuity-only', action='store_true', help='recompute the per-code continuity record, append nothing')
    ap.add_argument('--codes', default='', help='comma-separated codes for --backfill or --repair')
    ap.add_argument('--repair', action='store_true', help='fill holes inside named codes own series, oldest first (needs --codes and --fetch)')
    ap.add_argument('--dry', action='store_true', help='with --repair: report what would be appended, write nothing')
    a = ap.parse_args()
    if a.backfill and not a.codes.strip():
        ap.error('--backfill needs --codes')
    if a.repair:
        pass
        root = os.path.abspath(a.root)
        if not a.fetch or not os.path.exists(a.fetch):
            print('repair cannot run: no fetch file at %r - that is a build fault, not a per-code outcome' % (a.fetch,))
            sys.exit(4)
        res = repair_codes(root, [c.strip().upper() for c in a.codes.split(',') if c.strip()], a.fetch, a.dry)
        # THE SET IT DERIVED, WHAT IT DID WITH EACH, AND THAT IT RAN - on every run, filled or not (main, 22 Dec 2026).
        # A soft failure must not be silent: QA read nine byte-identical stores and could not tell a repair that found
        # nothing from a repair that never ran, because both printed the same nothing. A step that cannot block the
        # build must be able to say what it did, or it becomes invisible by design.
        filled_codes = sum(1 for v in res.values() if v.get('filled'))
        blocked = [(c, v['blocked']) for c, v in sorted(res.items()) if v.get('blocked')]
        if res:
            line = 'repair: %d code(s) in the derived set, %d filled, %d blocked%s' % (
                len(res), filled_codes, len(blocked),
                (' (' + ', '.join('%s %s' % (c, b) for c, b in blocked) + ')') if blocked else '')
        else:
            line = 'repair: 0 codes in the derived set, nothing to repair'
        print(line)
        summary = os.environ.get('GITHUB_STEP_SUMMARY')
        if summary:
            try:
                with open(summary, 'a', encoding='utf8') as f:
                    f.write('- %s\n' % line)
            except Exception as e:
                print('warning: the repair line did not reach the step summary (%s)' % e)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        if not a.dry:
            try:
                subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'store_index.mjs'), '--root', root],
                               cwd=root, check=True, stdout=subprocess.DEVNULL)
                print('store/index.json rebuilt')
            except Exception as e:
                print('warning: store/index.json NOT rebuilt (%s)' % e)
        sys.exit(0)
    if a.continuity_only:
        root = os.path.abspath(a.root)
        man = json.load(open(os.path.join(root, 'store/manifest.json'), encoding='utf8'))
        cont = recompute_continuity(root, a.date, man)
        open(os.path.join(root, 'store/manifest.json'), 'w', encoding='utf8').write(dump(man))
        print('continuity recomputed: %d code(s) do not reach %s' % (cont['gap_count'], a.date))
        sys.exit(0)
    # a refusal is an exit code, not a line in the log: step 2 of close-build runs this file unguarded, so a refusal
    # that exited 0 would let the run carry on and go green having written nothing (the 21 Dec lesson: a job whose
    # steps all skipped reports success). 2 is the adjacency refusal, 3 the settlement refusal.
    sys.exit(main(os.path.abspath(a.root), a.date, a.fetch, a.backfill, a.codes.split(',')))
