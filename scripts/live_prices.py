#!/usr/bin/env python3
"""live_prices.py: delayed (15 min) TradingView quotes for every app code -> live_prices.json.

Shape the app reads (livepx.ts): {source, note, fetched_at_utc, count, missing[], rejected[], prices:{CODE:{price, chg, chg_abs, prev, volume}}}.
Rules:
 - runs only inside the Cairo session (Sun-Thu 10:00-14:50, not on a holiday); otherwise exits 0 and leaves the file alone.
 - one POST to the /global/scan endpoint for all codes; a row needs update_mode delayed_streaming_900 or streaming and price > 0.
 - sanity guard identical to the UI: a price more than 12% from the reference close is dropped (listed in rejected[]); a feed prev
   that disagrees with our close is kept but listed in prev_mismatch[] (the UI then shows price only).
 - code list = pb/*.json file names plus every code with bars. HOLD_OLD_CLOSE codes, stocks with status not_trading_yet / no_trades_in_data / halted, and rows with |chg| over 10.5%, volume 0 and no-reference rows with no reference or too far from it (12% +3% per extra session, cap 25%) or a reference older than 5 sessions are not written (listed in held_back{}).
 - a code with bars gets price, chg, chg_abs, prev, has_ref:true. A code without bars gets price, volume, has_ref:false (price only, no day change).
 - every row also carries src ('tv'), ut (update time, epoch s) and date (its Cairo date) as display stamps; they never trigger a rewrite and change no other rule.
 - both-equal gate at write time: a row whose price AND volume both equal the previous session's bar is not today's print, it is that
   bar wearing today's stamp. The price is kept (dropping a real price for a thin name is the worse error), the row carries no chg/chg_abs at
   all, and it is flagged may_be_prev_session so the app can say the price may be the previous session's. Annotate, never drop.
 - freshness gate at write time: a row whose update time is outside today's Cairo session AND whose change is zero is held back as stale_feed (the feed is still serving the previous session's close). A row stamped today is fresh whatever its change, so a genuinely flat tape still publishes. A round in which no row passes writes nothing at all and logs the skip with the round time.
 - reference close: the last bar in idx/CODE.json before today; when Starta's bar for the previous session is missing and tv_close_rows.json holds that session for the code, its close is the reference and the row carries ref_src 'tv' and ref_date.
 - incomplete run (fewer than 90% of codes priced, or the request fails): exit 1, the old file stays.
 - the file is rewritten only when a price changed or the old stamp is older than 12 minutes (the app calls a stamp over 20 minutes old stale).
 - THE SETTLEMENT MARK (main, 25 December 2026). A capture taken before 15:30 Cairo holds the last price traded, not the close:
   on 24 December the 14:43 round left 23 of 224 rows between 1.5 and 5.2 per cent away from the settled close, and the app
   printed them as the session's price while the store held the close. The rows stay - in session they are the only price
   there is - but the file now says which kind of capture it is: `settled` from final_close_rule.is_final on its own stamp,
   and every row carrying `pre_settlement: true` when it does not. One settle round is allowed after the close (15:45 Cairo,
   because the feed is 15 minutes delayed), and it is the only round whose prices may be called the session's close.
"""

# BREAK TEST (1 January 2027, main's instruction): this branch makes the price step fail on purpose so the job's colour
# can be watched. It exits before writing anything, so no price file is produced and commit() has nothing to commit.
import sys as _bt
print('BREAK TEST: live_prices.py failing on purpose with exit 3')
_bt.exit(3)
import json, sys, time, os, re, glob, urllib.request
from datetime import datetime, timezone
from live_common import *
from final_close_rule import is_final

def fetch(codes):
    rows = {}
    if os.environ.get('LIVE_SCAN_FILE'):      # tests only: {"rows": {CODE: [close, change, volume, update_mode, update_time]}}
        return json.load(open(os.environ['LIVE_SCAN_FILE']))['rows']
    for i in range(0, len(codes), 100):
        chunk = codes[i:i + 100]
        body = json.dumps({'symbols': {'tickers': ['EGX:' + c for c in chunk]}, 'columns': ['close', 'change', 'volume', 'update_mode', 'update_time']}).encode()
        last = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(SCAN_URL, data=body, headers={'Content-Type': 'text/plain', 'User-Agent': 'Mozilla/5.0'})
                j = json.load(urllib.request.urlopen(req, timeout=30))
                for r in j.get('data', []):
                    rows[r['s'].split(':')[1]] = r['d']
                break
            except Exception as e:
                last = e; time.sleep(3 * (attempt + 1))
        else:
            raise SystemExit('scanner failed: %s' % last)
    return rows

PB_DIR = 'studies_rest/studies_rest/pb'
NO_TRADE_STATUS = ('not_trading_yet', 'no_trades_in_data', 'halted', 'dormant', 'feed_lag', 'temporary_listing_sme')   # held back: no real trade, a scan price would be a par or stale price
MAX_CHG = 20.5                                                          # the exchange's daily band is 20%; beyond that, and with no candle to check it against, a move is held back

def app_codes():
    """Every app code: the pb/*.json file names (all stocks), plus any code that has bars."""
    out = set()
    for p in glob.glob(PB_DIR + '/*.json'):
        c = os.path.basename(p)[:-5]
        if re.fullmatch(r'[A-Z0-9]+', c):
            out.add(c)
    return out

MAX_REF_SESSIONS = 5   # a reference close older than this many sessions is not used

def study_ref(c, index_rows, today, allow_today_pb=False):
    """(price, 'YYYY-MM-DD') reference for a code with no bars: the later-dated of the idx/index.json close and the pb/CODE.json price.
    An idx row dated today is an intraday snapshot, not a last-session close, so it is skipped.
    A pb card dated today is a close, not a snapshot: the card is priced from the session close. It counts when
    allow_today_pb is set, which is the first session of a new listing, where the only reference close IS today's close."""
    ok = lambda p, dt: p > 0 and re.fullmatch(r'\d{4}-\d{2}-\d{2}', dt) and dt < today
    ok_pb = lambda p, dt: p > 0 and re.fullmatch(r'\d{4}-\d{2}-\d{2}', dt) and (dt < today or (allow_today_pb and dt == today))
    cands = []
    r = index_rows.get(c)
    if r and r.get('ok') is not False:
        try:
            p = float(r.get('close') if r.get('close') is not None else r.get('price'))
            dt = str(r.get('date') or '')[:10]
            if ok(p, dt):
                cands.append((dt, 1, p))
        except Exception:
            pass
    d = load_json(PB_DIR + '/' + c + '.json', {}) or {}
    dt = str(d.get('price_date') or d.get('as_of') or '')[:10]
    try:
        p = float(d.get('price'))
        if ok_pb(p, dt):
            cands.append((dt, 0, p))
    except Exception:
        pass
    if not cands:
        return None
    dt, _, p = max(cands)   # later date wins; on a tie the idx row wins
    return p, dt

def sessions_between(ref_date, today, hol):
    """Trading sessions after ref_date up to and including today (Sun-Thu, not a holiday)."""
    from datetime import date, timedelta
    a, b = date.fromisoformat(ref_date), date.fromisoformat(today)
    n, d = 0, a + timedelta(days=1)
    while d <= b:
        if d.weekday() not in (4, 5) and d.isoformat() not in hol:
            n += 1
        d += timedelta(days=1)
    return n

SETTLE_FROM = 15 * 60 + 45   # 15:45 Cairo: the feed is 15 minutes delayed, so this capture carries the 15:30 settlement


def main():
    n = now_cairo()
    ph = phase(n, holidays())
    today = n.strftime('%Y-%m-%d')
    if ph != 'session':
        # ONE ROUND AFTER THE CLOSE, and only one: a capture taken before the 15:30 settlement may not present its prices as
        # the session's close. The round is allowed from 15:45 because the feed is delayed 15 minutes, and it is skipped
        # when the file already carries a settled capture for today, so a late start cannot rewrite a settled file.
        if not (ph == 'after' and (n.hour * 60 + n.minute) >= SETTLE_FROM):
            print('outside the session, nothing to do'); return
        old0 = load_json(os.environ.get('LIVE_OUT', 'live_prices.json'), {}) or {}
        if old0.get('settled') is True and str(old0.get('session_date') or '') == today:
            print('already settled for %s, nothing to do' % today); return
    bars = bars_by_code()
    codes = sorted(app_codes() | set(bars))
    hol = holidays()
    index_rows = {x.get('code'): x for x in ((load_json('idx/index.json', {}) or {}).get('rows') or []) if isinstance(x, dict)}
    status = {x.get('code'): x for x in ((load_json('stock_status.json', {}) or {}).get('stocks') or []) if isinstance(x, dict)}
    rows = fetch(codes)
    tvr, tv_top = {}, None
    if os.path.exists('tv_close_rows.json'):
        try:
            _t = json.load(open('tv_close_rows.json', encoding='utf-8'))
            tvr, tv_top = (_t.get('rows') or {}), str(_t.get('date') or '')
        except Exception as e:
            print('WARNING: tv_close_rows.json is unreadable (%s); day change uses the Starta close only' % e, file=sys.stderr)
    CA = corporate_actions()
    RESTATED = restated_codes()
    ca_applied = {}
    rejected_reasons = {}
    # A FLAG WITH NUMBERS IS A DIAGNOSTIC; A FLAG WITHOUT ONE IS A MOOD (main, 22 Dec 2026). rejected_reasons already
    # stated both closes and the distance for a rejected row; prev_mismatch stated nothing, so a code whose reference
    # close disagreed with the feed looked like a display quirk. On 22 December six of the nine store-behind codes were
    # on this list - the flag was announcing a frozen store every day and nothing read it that way.
    mism_reasons = {}
    prices, missing, rejected, mism, held, stale = {}, [], [], [], {}, 0
    for c in codes:
        d = rows.get(c)
        if c in HOLD_OLD_CLOSE:
            held[c] = 'old_close_hold'; continue
        st = (status.get(c) or {}).get('status')
        if st in NO_TRADE_STATUS:
            held[c] = 'status_' + st; continue
        if not d or not isinstance(d[0], (int, float)) or d[0] <= 0 or not isinstance(d[1], (int, float)) or d[3] not in ('delayed_streaming_900', 'streaming'):
            missing.append(c); continue
        price, chg, vol = float(d[0]), float(d[1]), d[2] if isinstance(d[2], (int, float)) else 0
        ut = d[4] if len(d) > 4 and isinstance(d[4], (int, float)) and d[4] > 1e9 else None
        stamp = {'src': 'tv'}   # per-row stamps (display only): src = TradingView scan; ut = the row's update time (epoch s); date = its Cairo date
        if ut: stamp.update(ut=int(ut), date=datetime.fromtimestamp(ut, timezone.utc).astimezone(now_cairo().tzinfo).strftime('%Y-%m-%d'))
        if stamp.get('date') and stamp['date'] != today and abs(chg) < 1e-9:
            # THE EARLY GATE IS THE ONE THAT HOLDS (main, 23 December 2026). It held on the stamp's date alone while its
            # comment said "before today and the change is zero", and that disagreement is what kept 166 codes off the
            # page at 10:21: TradingView's update_time lags the data and moves backwards, so MASR was held with
            # 52,512 shares traded. The cheap early hold now needs BOTH: a stale stamp and no move on the feed's own
            # change. A row that moved goes on to the real judgement below, where the change is recomputed against OUR
            # reference close and a row still sitting on yesterday's close is held there.
            held[c] = 'stale_feed'; stale += 1; continue
        if vol <= 0:
            held[c] = 'no_volume_today'; continue
        h = history_before(bars[c], today) if c in bars else []
        # A move beyond the band is held only when there is no candle of ours to check it against. With a confirmed
        # previous-session close the percentage is measured from our own reference, and a big move is the market's answer
        # rather than a data fault: the old line held anything over 10.5% before it ever looked at the candle, which is how
        # GIHD's +10.63% on 1.13 million shares went missing (QA 10 Dec 2026). No reference is now the only thing that holds.
        if abs(chg) > MAX_CHG and not h:
            held[c] = 'chg_over_%s' % MAX_CHG; continue
        # both-equal test: price AND volume exactly equal to the previous session's bar. A thin name can really repeat a price, so the
        # volume is what makes this a repeat of the whole bar rather than a quiet tape; the row keeps its price and loses its change.
        may_prev = False
        if h:
            try:
                may_prev = abs(price - float(h[-1][4])) < 1e-9 and abs(vol - float(h[-1][5])) < 1e-9
            except Exception:
                may_prev = False
        ref = float(h[-1][4]) if h else None
        ca = CA.get(c)
        ca_used = None
        if ref is not None and ca:
            f = ca_factor(ca, str(h[-1][0]), RESTATED.get(c))
            if f != 1.0:
                ca_used = {'ex_date': ca.get('ex_date'), 'factor': f, 'reference_before': ref}
                ca_applied[c] = ca_used
                ref = ref / f
        ref_tv = None
        t = tvr.get(c)
        if h and isinstance(t, dict) and t.get('counted_as_close') and t.get('status') == 'pending_starta' and isinstance(t.get('close'), (int, float)) and t['close'] > 0 and tv_top and str(t.get('session_date')) == tv_top:
            # Starta's bar for the previous session has not landed: the TradingView close (tv_close_rows.json, written by signals_gen.py) is the reference,
            # only when the chain (tv_close_rows.json: chain_first..session_date, consecutive sessions) starts right after our last bar AND session_date is the trading day right before today. Starta's own bar wins as soon as idx has it (then h[-1] is that date).
            sd = str(t.get('session_date') or '')
            if str(h[-1][0]) < sd < today and sessions_between(str(h[-1][0])[:10], str(t.get('chain_first') or sd), hol) == 1 and sessions_between(sd, today, hol) == 1:
                ref = float(t['close']); ref_tv = sd
        if ref is None:
            # no bars for this code: price only (no day change, no arrow). Reference = idx/index.json close, else pb/CODE.json price, each with its own date.
            # Allowed distance: 12% + 3% per extra session after the first since that date, capped at 25%; older than 5 sessions is held. Single source, so never a change.
            # the pb card dated today counts only when the scan row itself is today's (a row stamped with another date is not today's price)
            ref_ = study_ref(c, index_rows, today, allow_today_pb=(stamp.get('date') or today) == today)
            if not ref_:
                held[c] = 'no_study_close'; continue
            refp, refd = ref_
            ns = sessions_between(refd, today, hol)
            if ns > MAX_REF_SESSIONS:
                held[c] = 'study_close_too_old'; continue
            tol = min(0.25, 0.12 + 0.03 * max(0, ns - 1))
            if abs(price / refp - 1) > tol:
                held[c] = 'far_from_study_close'; continue
            prices[c] = {'price': round(price, 4), 'volume': int(vol), 'has_ref': False, **stamp}
            if (status.get(c) or {}).get('status') == 'thin' or vol < 1000:
                prices[c]['last_trade'] = True   # a price from a handful of shares is a last trade, not a market price
            continue
        prev = price / (1 + chg / 100)
        feed_prev = prev
        g = guard(price, prev, ref)
        refd = ref_tv or (str(h[-1][0])[:10] if h else None)
        if g == 'noPrev' and ref is not None and h and refd and sessions_between(refd, today, hol) == 1:
            # The feed's change is still the one of the session BEFORE our reference (its own previous close equals the close before the reference): the quote
            # has not moved on since that session. Use our reference close (last session) as prev and recompute the change from it; a price that
            # still equals the reference is not a trade of today, so its date stays the reference's date instead of today.
            pb = float(h[-1][4]) if ref_tv else (float(h[-2][4]) if len(h) > 1 else None)
            if pb and abs(prev - pb) <= max(0.005 * pb, 0.0015):
                prev = ref; chg = (price / ref - 1) * 100
                g = guard(price, prev, ref)
                if abs(price - ref) < 1e-9 and stamp.get('date'):
                    stamp['date'] = refd
        if g == 'bad':
            rejected.append(c)
            rejected_reasons[c] = ('price %.4f is %+.1f%% from the reference close %.4f%s' % (price, 100 * (price / ref - 1), ref, (' (reference divided by %g for the corporate action ex %s)' % (ca_used['factor'], ca_used['ex_date'])) if ca_used else ''))
            continue
        if g == 'noPrev':
            mism.append(c)
            last = ('%.4f on %s' % (float(h[-1][4]), str(h[-1][0])[:10])) if h else 'none stored'
            mism_reasons[c] = ('the feed\'s previous close %.4f is %+.1f%% from our reference close %.4f; '
                               'store last close %s' % (feed_prev, 100 * (feed_prev / ref - 1), ref, last))
        if stamp.get('date') and stamp['date'] != today:
            # A STALE STAMP IS NOT EVIDENCE OF A STALE PRICE (main, 23 December 2026). This gate held on the stamp's date
            # alone while its own comment said date AND zero change, and the two disagreed for a whole session: on 23
            # December 166 codes were held at 10:21, including MASR with 52,512 shares traded, because
            # TradingView's update_time column still carried 22 December - the stamp even moves backwards (AALR printed
            # at 10:01 was stamped 22 December 15:24 an hour later). The stamp is not a freshness signal for this feed;
            # the price is. So the row publishes when the change the card prints is not zero - recomputed against our
            # reference close, never the feed's raw change - and only when our reference close IS the previous session:
            # if our store is older than that, a nonzero change cannot tell today's trade from an older close, and the
            # row is held. A row stamped today is always fresh, so a genuinely flat tape still publishes.
            same_session_ref = bool(refd) and sessions_between(refd, today, hol) == 1
            moved = (not may_prev) and abs(chg) >= 1e-9
            if not (same_session_ref and moved):
                held[c] = 'stale_feed'; stale += 1; continue
            # THE DATE IS TODAY AND THE TIME IS UNKNOWN (main, 23 December 2026). Three independent facts put this print
            # after yesterday's close: our reference close is the previous session's, the price differs from it, and the
            # row carries volume. The feed's stamp is not one of them - it lags and moves backwards - so the date becomes
            # today and the time goes, because an unknown time does not make the date wrong and a stamp we cannot stand
            # behind is worse than no stamp. The row carries the facts that justify it, so the claim can be checked
            # without rerunning this logic: prev (the reference close), ref_date (that close's session), chg and volume.
            stamp.pop('ut', None)
            stamp['date'] = today
            stamp['date_derived'] = 'stale_stamp'
        row = {'price': round(price, 4), 'prev': round(prev, 4), 'volume': int(vol), 'has_ref': True, **stamp}
        if row.get('date_derived') and refd:
            row['ref_date'] = refd
        if may_prev:
            row['may_be_prev_session'] = True   # no chg, no chg_abs: this price may be the previous session's, so there is no day change to print
        else:
            row['chg'] = round(chg, 4); row['chg_abs'] = round(price - prev, 4)
        prices[c] = row
        if ref_tv: prices[c].update(ref_src='tv', ref_date=ref_tv)   # the day change is against a TradingView close that Starta has not confirmed yet
    if stale and not prices:
        print('freshness gate: round skipped at %s - %d rows carried an update time outside %s whatever their change, so the feed is still on the previous session; nothing written' % (n.strftime('%Y-%m-%d %H:%M'), stale, today))
        return
    need = len([c for c in codes if c not in held])
    if len(prices) < 0.9 * need:
        raise SystemExit('incomplete (%d of %d priced), keeping the old file' % (len(prices), need))
    old = load_json(os.environ.get('LIVE_OUT', 'live_prices.json'), {}) or {}
    age = 1e9
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(old['fetched_at_utc'].replace('Z', '+00:00'))).total_seconds() / 60
    except Exception:
        pass
    strip = lambda pp: {c: {k: v for k, v in r.items() if k not in ('ut', 'date', 'src', 'stu')} for c, r in (pp or {}).items()}   # stamps alone never cause a rewrite
    if strip(old.get('prices')) == strip(prices) and age < 12:
        print('unchanged'); return

    # A STAMP THAT DID NOT MOVE WITH ITS PRICE IS NOT A PRICE TIME (main, 31 December 2026, the user's «موافق»).
    # The chip prints «آخر تغيير في السعر <ut> · آخر قراءة <file>». The read half is ours and certain; the stamp half is the
    # source's update_time, and it only dates the last change if it moved when the price did. Between two rounds ten minutes
    # apart it often does not (41 of 218 rows on 31 December, 11:22 -> 11:32), so the row says so itself and the app drops that
    # half for that row alone. The comparison is against the file this round replaces; a stamp that does advance clears it.
    _oldp = old.get('prices') or {}
    _stu = []
    for _c, _v in prices.items():
        _o = _oldp.get(_c)
        if not isinstance(_o, dict):
            continue
        try:
            if float(_o.get('price')) != float(_v.get('price')) and str(_o.get('ut')) == str(_v.get('ut')):
                _v['stu'] = True
                _stu.append(_c)
        except (TypeError, ValueError):
            continue
    # THE FILE CARRIES ITS OWN EVIDENCE FOR ITS DATE (main, 24 December 2026). session_date was a claim whose proof lived
    # in the gate that wrote it, not in the file: a reader had to trust the round rather than read it. These four numbers
    # are that proof, computed from the rows actually published - how many the round read, how many carried the feed's own
    # stamp for today, how many passed without one (the gate judged them today's print on the move, and the row says so
    # with date_derived 'stale_stamp'), and the session date those rows support. A round that writes nothing leaves the
    # previous file with its own evidence intact, honestly dated. A file written before this field existed simply does not
    # have it, and a reader must say that rather than read a zero: absent is not zero.
    _moved = sum(1 for v in prices.values() if v.get('date_derived') == 'stale_stamp')
    _stamped = sum(1 for v in prices.values() if (v.get('date') or '') == today) - _moved
    # THE MARK GOES ON BEFORE THE WRITE, from the capture's own stamp against the session it carries.
    # THE ROUND'S OWN CLOCK, not the wall clock: the settlement mark is only as good as the time it is judged at, and a
    # test that fakes the clock must move the mark with it (FAKE_NOW drives now_cairo()).
    _stamp = n.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    _settled = is_final(_stamp, today)
    if not _settled:
        for _c in prices:
            prices[_c]['pre_settlement'] = True
    write_json(os.environ.get('LIVE_OUT', 'live_prices.json'), {
        'source': 'https://scanner.tradingview.com/global/scan', 'note': 'delayed 15 minutes, single source, not real-time. has_ref false = no official close in the repo: price only, no day change.',
        'settled': _settled, 'settlement_rule': '15:30 Cairo (final_close_rule.py)',
        'fetched_at_utc': _stamp, 'session_date': today,
        'session_evidence': {'rows_read': len(codes), 'rows_stamped_today': _stamped, 'rows_passed_on_move': _moved, 'session_date': today},
        'count': len(prices), 'pre_settlement_rows': sum(1 for v in prices.values() if v.get('pre_settlement')),
        'may_be_prev_session': sum(1 for v in prices.values() if v.get('may_be_prev_session')), 'with_change': sum(1 for v in prices.values() if v['has_ref']), 'last_trade': sum(1 for v in prices.values() if v.get('last_trade')), 'price_only': sum(1 for v in prices.values() if not v['has_ref']),
        'stamp_untrusted': len(_stu), 'stamp_untrusted_codes': sorted(_stu),
        'held_by_reason': dict(__import__('collections').Counter(held.values())), 'missing': missing, 'rejected': rejected, 'rejected_reasons': rejected_reasons, 'corporate_actions_applied': ca_applied, 'held_back': held, 'prev_mismatch': mism, 'prev_mismatch_reasons': mism_reasons, 'prices': prices})
    print('updated: %d priced (%d with change, %d price only), %d held back, %d missing, %d rejected, %d prev mismatch' % (
        len(prices), sum(1 for v in prices.values() if v['has_ref']), sum(1 for v in prices.values() if not v['has_ref']), len(held), len(missing), len(rejected), len(mism)))

if __name__ == '__main__':
    main()
