#!/usr/bin/env python3
"""signals_gen.py: price-based signals (شرارة) from the shared bar layer. Standard library only.

Inputs : idx/*.json and data.json bars (official, history), prelim_bars.json (today's PRELIMINARY candle when the official one is missing),
         flow_signal.json (only to stamp the paused flow part), signals_live_ledger.json and signals_tab.json (state to extend).
Outputs: signals_live_ledger.json  confirmed fires on OFFICIAL bars only + outcomes. Never written from a preliminary bar.
         signals_provisional.json  fires on the preliminary candle of today (label "أولية"), replaced when the official bar arrives.
         signals_tab.json          evidence file: same fields as before (backtests and news carried over) + build stamp + flow status.
Rules (same text as the ledger's rules; first fire only, edge triggered):
  breakout60: close > highest close of the previous 60 sessions, and the previous session's close was not itself above its previous-60 high.
  volspike  : volume >= 3x the average of the previous 20 sessions, close above the previous close, and the previous session was not a spike.
  rsi30     : RSI14 (same formula as indic.ts rows()) crosses below 30: yesterday >= 30, today < 30. direction down, warning label.
  locked_combo: breakout60 and volspike on the same day and average traded value (close x volume) of the last 20 sessions >= 1,000,000.
  outcome   : as the published ledger text: checked at each CLOSE for up to 20 sessions after the fire. Up signals: worked = a later session CLOSE at or above +5% from the fire
              close before a CLOSE at or below -5%; failed = the other side first, or neither within 20 sessions. rsi30 is mirrored (-5% first = worked).
              Highs and lows are not used. One close cannot be on both sides, so there is no both-sides rule.
  provisional: only breakout60 and rsi30 (they use the close only). volspike and locked_combo need volume, and the preliminary volume is not final, so they are never provisional.
              A provisional fire needs the code's last official bar to be exactly as_of_close (the session right before the preliminary date).
  advance   : the confirmed ledger moves to an official session only if at least 90% of the codes that had a bar the session before also have a bar for it
              (and at least 20 codes; 90% is the market reviewer's figure, QA had 80%). Otherwise as_of_close stays on the last complete session and nothing is lost: the next run processes that session when it is complete.
Stamping: build.built_at_cairo, as_of_close (latest official session), signals_date (session the fires belong to), basis official | preliminary,
          official_missing (sessions after as_of_close with only a preliminary bar), flow {status paused | fresh, last_data_date}.
Guards  : a code is skipped for the day if its bar is invalid, its move vs the previous close is over 12%,
          or it has fewer than 62 official bars. Skips are listed in the output with a reason. The guards are also written to the ledger as rules.guards.
Env for tests: FAKE_NOW, SIG_AS_OF (compute only up to this official date), SIG_OUT_DIR (write there instead of the repo root).
"""
import collections, glob, json, os, re, sys
from datetime import datetime, timezone, timedelta
from live_common import *
from zoneinfo import ZoneInfo
import tv_reconcile_guard as _rguard   # may this stored scan date be reconciled at all (scripts/tv_reconcile_guard.py)
AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def ar_date(d):
    try:
        y, m, dd = str(d)[:10].split('-'); return '%d %s %s' % (int(dd), AR_MONTHS[int(m) - 1], y)
    except Exception:
        return 'التاريخ مش معروف'
def cairo_time(d, hh=14, mm=30):
    y, m, dd = [int(x) for x in str(d)[:10].split('-')]; return datetime(y, m, dd, hh, mm, tzinfo=ZoneInfo('Africa/Cairo')).isoformat()
def flow_session_check(flow_last, need):
    """The flow read-back: a flow_signal.json older than the newest session the signals show is a gap, not a delay.

    The close-build gates (flow_session_guard.py, check_flow_session.py) only cover the build that runs. On 13 December 2026
    every close-build failed, flow_signal.json stayed on the 10th while prices moved on, and nothing here noticed: the file was
    read only to stamp the flow status. This is that read-back, and a lag fails the run with both dates named.
    Returns (message, exit_code); exit_code 1 means the run must fail.
    """
    if not need:
        return (None, 0)
    if not flow_last:
        return ('flow_signal.json has no session stamp, but the signals show the %s session' % need, 1)
    if str(flow_last) < str(need):
        # PAUSED, NOT BROKEN (main's ruling, 24 December 2026). The flow file is readable and says which session it
        # holds; it is behind because the source behind it stopped answering (Starta's last official bar is
        # 2026-11-26). A pause that keeps a workflow permanently red stops meaning "something is broken" - the red
        # has to stay available for a genuine break. So a lag returns 2: reported with its date, the page says
        # «موقوفة», and the run does not fail. A missing stamp still returns 1 and still fails, because that is the
        # file saying nothing rather than saying "20 December".
        return ('flow_signal.json session %s is older than the %s session the signals show: the flow signals are paused, not published behind the prices' % (flow_last, need), 2)
    return (None, 0)


MIN_COMPLETE = 0.9     # an official session counts as complete when at least this share of the codes that had a bar the session before also have one

LOOK, VOLX, WIN, MOVE = 60, 3.0, 20, 0.05
# THE VOLUME RULE NO LONGER OPENS AN ENTRY (Youssef, 25 December 2026, chatevent-01MAPGGXZD0000000000000000, on the study
# in spark_threshold_test.py: 225 codes, 88,740 stock-sessions, baseline 48.6%, volume 51.5% and flat from 2.0x to 4.0x
# against breakout's 55.9%). A spike on its own no longer puts a stock in the tab. It still counts where it always did
# something: the combined rule needs the spike AND the breakout AND the traded value, and that rule is untouched. Sparks
# already in the ledger under 'volspike' stay there and keep resolving - they are the evidence for the decision and the tab
# shows them in their own group until they settle. 1 = the old behaviour, for a comparison run, never for a deploy.
ENTRY_VOLSPIKE = os.environ.get('ENTRY_VOLSPIKE', '0') == '1'
MIN_VALUE = 1_000_000
MAX_MOVE = 0.12
KIND_AR = {'breakout60': 'اختراق أعلى إقفال في 60 جلسة', 'rsi30': 'تشبع بيع (RSI تحت 30)'}
PENDING, WORKED, FAILED = 'pending', 'worked', 'failed'
TV_CLOSE = os.environ.get('TV_CLOSE', '1') == '1'            # design switch, NOT an approval record: after 15:20 Cairo the TradingView scan bar counts as the close until Starta's bar arrives. Set TV_CLOSE=0 to turn off
TV_VOLUME_RULES = os.environ.get('TV_VOLUME_RULES', '1') == '1'   # volspike and the combined rule use the TradingView volume, labelled not final (vol_basis) and re-checked when Starta's bar arrives. 0 = those wait for Starta
TV_SRC = 'TradingView scan (delayed 15 min)'
FINAL_MIN = 15 * 60 + 30   # a TradingView bar taken at or after 15:30 Cairo is the final close, its volume final (the standing final-close rule, scripts/final_close_rule.py)
def tv_row_final(ut):
    try:
        z = datetime.fromtimestamp(ut, ZoneInfo('Africa/Cairo')); return z.hour * 60 + z.minute >= FINAL_MIN
    except Exception: return False
_SEG = {}
def _ref_sources(codes, date):
    """Which source the compared bar of each code came from: the store segment covering the date. Never assumes Starta."""
    out = collections.Counter()
    for c in codes:
        if c not in _SEG:
            f = load_json('store/%s.json' % c, {}) or {}; _SEG[c] = f.get('segments') or []
        seg = next((g for g in _SEG[c] if str(g.get('from') or '') <= date <= str(g.get('to') or '')), None)
        if seg: out[seg.get('source') or 'unknown'] += 1
    return out
def _recon_label(srcs):
    """The sources a reconciliation actually compared (owner, 8 Dec 2026). A date whose reference bar is the TradingView
    bar is not corroboration: the entry says so instead of reading as two sources agreeing. `compared` stays the count."""
    keys = sorted(k for k in srcs if k)
    ref = keys[0] if len(keys) == 1 else ('mixed: ' + ', '.join(keys) if keys else 'unknown')
    ok = ref == 'Starta Markets'
    # The entry names the two values it compared and where each came from, in its own text: the label used to be the only
    # place a reader could learn that the second value was not Starta's (17 Dec 2026).
    lab = ('المقارنة: إقفال المسح المخزّن (TradingView) مقابل إقفال المتجر (%s)، فده مقارنة بين مصدرين.' % ref if ok
           else 'المقارنة: إقفال المسح المخزّن (TradingView) مقابل إقفال المتجر (%s)، فالمصدر واحد والفرق هنا معناه اتفاق قراءتين مش مصدرين متطابقين.' % ref)
    return {'ref_source': ref, 'scan_source': TV_SRC, 'compared_sources': 'TradingView vs ' + ref, 'corroborated': ok, 'label_ar': lab}
def _recon_block(recon, ledger, n):
    """What tv_close_rows.json carries as `reconcile`. A run that reconciled nothing says so and names the last session it
    did reconcile; it does not reprint an old entry in the shape of a current one (17 Dec 2026: the page carried the
    17:25:49 entry with date null for hours after that run had finished)."""
    if recon: return recon
    last = (ledger.get('tv_reconcile') or [None])[-1]
    prev = None
    if isinstance(last, dict) and last.get('date'):
        prev = {'date': last.get('date'), 'checked_at': last.get('checked_at'), 'compared': last.get('compared'),
                'differ': len(last.get('closes_differ') or []), 'scan_source': last.get('scan_source') or TV_SRC,
                'store_source': last.get('ref_source'), 'corroborated': last.get('corroborated')}
    return {'date': None, 'reconciled': False, 'checked_at': n.isoformat(timespec='seconds'),
            'label_ar': 'مفيش جلسة اتقارنت في التشغيل ده.', 'last': prev}
def starta_last_bar():
    """The last date the store's own segment record says Starta supplied a bar for. Read, never assumed."""
    last = ''
    for p in glob.glob('store/*.json'):
        c = os.path.basename(p)[:-5]
        if not re.fullmatch(r'[A-Z0-9]+', c): continue
        if c not in _SEG: _SEG[c] = (load_json(p, {}) or {}).get('segments') or []
        for g in _SEG[c]:
            if 'TradingView' not in str(g.get('source') or ''):
                last = max(last, str(g.get('to') or ''))
    return last
def chained_dates():
    """The dates the chain covered in the previous run. A reconcile may only describe a session that was chained."""
    old = load_json('tv_close_rows.json', {}) or {}
    out = set(str(x) for x in (old.get('chain') or []))
    for bl in (old.get('series') or {}).values():
        for b in (bl or []):
            try: out.add(str(b[0]))
            except Exception: pass
    return out
def bar_provenance(code, date, k, locked):
    """Where the bar of a confirmed fire comes from: the store segment that covers the date (Starta or TradingView, with its volume_final), else Starta (idx)."""
    if code not in _SEG:
        f = load_json('store/%s.json' % code, {}) or {}; _SEG[code] = f.get('segments') or []
    seg = next((g for g in _SEG[code] if str(g.get('from') or '') <= date <= str(g.get('to') or '')), None)
    vols = k == 'volspike' or bool(locked)
    if seg and seg.get('source') == 'TradingView':
        return {'source': 'TradingView', 'confirmed_by_starta': False, 'vol_basis': (('tv_final' if seg.get('volume_final') is True else 'tv_not_final') if vols else None)}
    return {'source': 'Starta Markets', 'confirmed_by_starta': True, 'vol_basis': 'starta' if vols else None}
CAIRO_TZ = ZoneInfo('Africa/Cairo')

def num(x): return isinstance(x, (int, float)) and not isinstance(x, bool)

def rsi_series(c):
    out, ag, al = [], 0.0, 0.0
    for i in range(len(c)):
        if i == 0: out.append(50.0); continue
        d = c[i] - c[i - 1]; g, l = max(d, 0), max(-d, 0)
        ag = ag * 13 / 14 + g / 14; al = al * 13 / 14 + l / 14
        out.append(50.0 if i < 14 else (100.0 if al == 0 else 100 - 100 / (1 + ag / al)))
    return out

def valid_bar(b):
    try:
        d, o, h, l, c, v = b[:6]
        return all(num(x) for x in (o, h, l, c, v)) and 0 < l <= min(o, c) <= max(o, c) <= h and v >= 0
    except Exception:
        return False

def events_at(bars, i):
    """Events on bars[i] using bars[:i+1]. -> ({signal: info}, reason|None)."""
    if i < 62: return {}, 'short_history'
    b = bars[i]
    if not valid_bar(b) or b[5] <= 0: return {}, 'invalid_bar'
    c = [float(x[4]) for x in bars[:i + 1]]; v = [float(x[5]) for x in bars[:i + 1]]
    if abs(c[i] / c[i - 1] - 1) > MAX_MOVE: return {}, 'move_over_%d_pct' % int(MAX_MOVE * 100)
    out = {}
    lvl = max(c[i - LOOK:i]); lvl_prev = max(c[i - 1 - LOOK:i - 1])
    avg20 = sum(v[i - WIN:i]) / WIN; avg20p = sum(v[i - 1 - WIN:i - 1]) / WIN
    ratio = v[i] / avg20 if avg20 > 0 else 0; ratio_prev = v[i - 1] / avg20p if avg20p > 0 else 0
    val20 = sum(c[j] * v[j] for j in range(i - WIN + 1, i + 1)) / WIN
    if c[i] > lvl and not (c[i - 1] > lvl_prev):
        out['breakout60'] = {'level': round(lvl, 4), 'vol_ratio': round(ratio, 2)}
    spike = ratio >= VOLX and c[i] > c[i - 1] and ratio_prev < VOLX
    if spike and ENTRY_VOLSPIKE:
        out['volspike'] = {'level': None, 'vol_ratio': round(ratio, 2)}
    r = rsi_series(c)
    if r[i - 1] >= 30 and r[i] < 30:
        out['rsi30'] = {'level': None, 'vol_ratio': round(ratio, 2), 'rsi': round(r[i], 1)}
    combo = 'breakout60' in out and spike and val20 >= MIN_VALUE   # the spike still decides the combined rule, whether or not it opens an entry of its own
    for k, e in out.items():
        e['price'] = c[i]; e['locked_combo'] = combo; e['avg_value20'] = round(val20)
    return out, None

def signal_ar(k, e):
    return KIND_AR.get(k) or ('حجم التداول %d%% من متوسط 20 جلسة في يوم صاعد' % round(e['vol_ratio'] * 100))

def make_entry(code, name, d, k, e, basis):
    up = k != 'rsi30'
    x = {'id': '%s-%s-%s' % (code, d, k), 'code': code, 'name_ar': name, 'signal': k, 'signal_ar': signal_ar(k, e), 'direction': 'up' if up else 'down',
         'fired_at': d, 'fire_type': 'close_confirmed' if basis == 'official' else 'preliminary_candle', 'price': round(e['price'], 3), 'fire_close': e['price'], 'level': round(e['level'], 3) if e['level'] is not None else None,
         'vol_ratio': e['vol_ratio'], 'locked_combo': bool(e['locked_combo'])}
    if k == 'breakout60' and not e['locked_combo'] and e['vol_ratio'] is not None and e['vol_ratio'] < VOLX:
        x['locked_combo_note'] = 'حجم التداول يوم الشرارة %d%% من المتوسط، أقل من 300%%، فدي اختراق لوحده مش القاعدة المجمعة.' % round(e['vol_ratio'] * 100)
    x.update({'status': PENDING, 'sessions_elapsed': 0, 'target_up': round(e['price'] * 1.05, 3), 'target_down': round(e['price'] * 0.95, 3), 'resolved_at': None, 'resolved_price': None})
    return x

def resolve(entry, later):
    """later = official bars after the fire date. Updates status in place."""
    if entry['status'] != PENDING: return
    n = 0; up = entry['direction'] == 'up'; tu, td = entry['target_up'], entry['target_down']
    if entry.get('fire_close'): tu, td = entry['fire_close'] * 1.05, entry['fire_close'] * 0.95   # unrounded close; the stored targets are for display (entries made before this rule have none)
    for b in later[:WIN]:
        n += 1
        hit_up, hit_dn = b[4] >= tu, b[4] <= td          # CLOSE only, as the published ledger text says
        good, bad = (hit_up, hit_dn) if up else (hit_dn, hit_up)
        if good:
            entry.update(status=WORKED, resolved_at=str(b[0]), resolved_price=b[4]); break
        if bad:
            entry.update(status=FAILED, resolved_at=str(b[0]), resolved_price=b[4]); break
    entry['sessions_elapsed'] = min(n, WIN)
    if entry['status'] == PENDING and n >= WIN:
        entry.update(status=FAILED, resolved_at=str(later[WIN - 1][0]), resolved_price=None, resolve_note='ما قفلش على 5% فوق أو تحت خلال 20 جلسة')

def main():
    n = now_cairo(); out_dir = os.environ.get('SIG_OUT_DIR', '.'); os.makedirs(out_dir, exist_ok=True)
    as_of_cap = os.environ.get('SIG_AS_OF')
    bars = {c: [b for b in v if (not as_of_cap or str(b[0]) <= as_of_cap)] for c, v in bars_by_code().items()}
    names = {}
    for c in bars:
        d = load_json('idx/%s.json' % c) or ((load_json('data.json', {}) or {}).get('stocks') or {}).get(c) or {}
        names[c] = d.get('name') or c
    ledger = load_json('signals_live_ledger.json', {}) or {}
    for e in ledger.get('entries') or []: names.setdefault(e['code'], e.get('name_ar') or e['code'])
    cnt = collections.Counter(str(b[0]) for v in bars.values() for b in v)      # codes with a bar on each date
    alld = sorted(cnt)
    tv_old = {e['id']: e for e in (ledger.get('entries') or []) if e.get('fire_type') == 'close_tv'}   # rebuilt from scratch every run; Starta's bar always wins
    entries = {e['id']: e for e in (ledger.get('entries') or []) if e.get('fire_type') != 'close_tv'}
    if not alld: raise SystemExit('no official session found')
    done_through = ledger.get('processed_through') or max([e['fired_at'] for e in entries.values()] + [ledger.get('launched_at') or alld[-1]])   # processed_through is its own field, not the date of the last fire
    dup = 0
    def complete(d):
        i = alld.index(d)
        return cnt[d] >= 20 and (i == 0 or cnt[d] >= MIN_COMPLETE * cnt[alld[i - 1]])
    as_of = done_through if done_through in cnt else max([d for d in alld if d <= done_through], default=alld[0])
    held = None; partial = []
    newd = [d for d in alld if d > done_through]
    okd = [d for d in newd if complete(d)]
    if okd: as_of = okd[-1]                       # the latest session that passes the 90% check; earlier incomplete ones are processed with it
    tail = [d for d in newd if d > as_of]         # sessions after the latest complete one (at most the newest, incomplete one)
    if tail:
        # age is counted in official trading sessions (dates present in the shared bars), not calendar days:
        # an incomplete session becomes partial only when at least 2 later official sessions exist; the newest ones stay held back
        elig = [d for d in tail if len([x for x in alld if x > d]) >= 2]
        if elig:
            as_of = elig[-1]; partial.extend(elig)
        rest = [d for d in tail if d > as_of]
        if rest:
            d = rest[-1]; prevc = cnt[alld[alld.index(d) - 1]]
            held = {'date': d, 'codes_with_bar': cnt[d], 'codes_previous_session': prevc, 'label_ar': 'جلسة جزئية %d من %d، مستنية باقي الأسهم' % (cnt[d], prevc)}
    partial = sorted(set(partial + [d for d in newd if d <= as_of and not complete(d)]))
    partial_info = [{'date': d, 'codes_with_bar': cnt[d], 'codes_previous_session': cnt[alld[alld.index(d) - 1]], 'label_ar': 'جلسة جزئية %d من %d' % (cnt[d], cnt[alld[alld.index(d) - 1]])} for d in partial]
    skipped = collections.defaultdict(dict)
    # 1) confirmed fires on official sessions after done_through
    dates = sorted({str(b[0]) for v in bars.values() for b in v if done_through < str(b[0]) <= as_of})
    for d in dates:
        for c, v in bars.items():
            i = next((j for j in range(len(v) - 1, -1, -1) if str(v[j][0]) == d), None)
            if i is None: continue
            ev, why = events_at(v, i)
            if why and why != 'short_history': skipped[d][c] = why
            for k, e in ev.items():
                x = make_entry(c, names[c], d, k, e, 'official')
                if x['id'] in entries: dup += 1
                else: entries[x['id']] = x
    # 2) outcomes, official bars only
    for x in entries.values():
        v = bars.get(x['code']) or []
        resolve(x, [b for b in v if str(b[0]) > x['fired_at']])
    # 2b) TradingView close chain (TV_CLOSE). Every trading day's scan bar taken after 15:20 Cairo is stored in tv_close_hist.json (one entry per session date).
    #     The chain = consecutive sessions right after Starta's last official bar (as_of) that have a stored TV bar. A missing session ends the chain (shown as a gap, never filled).
    #     Chained bars count as closes for signals, analysis and the UI series, with no age limit. Never written to idx/ and never advances processed_through.
    #     When Starta's bar for a stored date arrives, that date is compared (tv_reconcile), Starta wins and the stored TV rows for it are dropped.
    pre_tv = load_json('prelim_bars.json', {}) or {}
    pbuilt_tv = str(pre_tv.get('built_at_cairo') or '')
    cand_date = str(pre_tv.get('date') or '')
    tvh = load_json('tv_close_hist.json', {}) or {}
    days = {d: v for d, v in (tvh.get('days') or {}).items() if isinstance(v, dict) and isinstance(v.get('rows'), dict)}   # {date: {built, rows: {code: [o,h,l,c,v,ut]}}}
    if not os.path.exists('tv_close_hist.json'):
        # migration, first run only: seed from the single TV close the earlier version kept (tv_close_rows.json, else ledger.tv_seen), read before this run overwrites them
        _old = load_json('tv_close_rows.json', {}) or {}
        _sd, _sr = str(_old.get('date') or ''), _old.get('rows')
        if not (_sd and isinstance(_sr, dict) and _sr):
            _sd, _sr = str((ledger.get('tv_seen') or {}).get('date') or ''), (ledger.get('tv_seen') or {}).get('rows')
        if _sd and isinstance(_sr, dict) and _sr:
            _rows = {}
            for c, r in _sr.items():
                try:
                    b = [_sd, r['open'], r['high'], r['low'], r['close'], r['volume']]
                    if valid_bar(b) and b[5] > 0 and num(r.get('ut')): _rows[c] = [r['open'], r['high'], r['low'], r['close'], r['volume'], r['ut']]
                except Exception: continue
            if _rows:
                days[_sd] = {'built': datetime.fromtimestamp(max(r[5] for r in _rows.values()), CAIRO_TZ).isoformat(timespec='seconds'), 'rows': _rows, 'seeded_from': 'tv_close_rows.json or ledger.tv_seen (earlier version)'}
                print('tv_close_hist.json seeded from the earlier TV close of %s (%d codes)' % (_sd, len(_rows)))
    def next_session(d):                                   # the trading day after d: not Fri/Sat, not in egx_holidays.json
        hol = holidays(); x = datetime.fromisoformat(str(d)[:10])
        for _ in range(14):
            x += timedelta(days=1)
            if x.weekday() not in (4, 5) and x.strftime('%Y-%m-%d') not in hol: return x.strftime('%Y-%m-%d')
        return None
    def is_session(d):
        try: x = datetime.fromisoformat(d)
        except Exception: return False
        return x.weekday() not in (4, 5) and d not in holidays()
    # (a) store today's post-15:20 scan bar for its own session date
    if TV_CLOSE and pre_tv.get('preliminary') and not as_of_cap and cand_date > as_of and is_session(cand_date) and pbuilt_tv[:10] == cand_date and pbuilt_tv[11:16] >= '15:20':
        new_rows = {}
        for c, lst in (pre_tv.get('bars') or {}).items():
            if not lst: continue
            b = lst[-1]
            if str(b[0]) != cand_date or b[1] is None or len(b) < 7 or not valid_bar(b) or not b[5] > 0: continue
            new_rows[c] = [b[1], b[2], b[3], b[4], b[5], b[6]]
        if new_rows and pbuilt_tv >= str((days.get(cand_date) or {}).get('built') or ''):
            days[cand_date] = {'built': pbuilt_tv, 'rows': new_rows}
    # (b) Starta's bar for a stored date has arrived (date <= as_of): compare, record, drop the TV rows of that date.
    #     Only when the record would be true: the date has a Starta bar (at or before Starta's last official bar, or a
    #     store segment saying Starta supplied it) AND it has a chained row. Without that guard the 16 December 2026
    #     build compared the 15:26:55 scan with the bar it had just written itself from the same TradingView feed,
    #     called it starta_close, recorded 51 differences of 221, and deleted the scan they were measured against.
    recons = []
    _unreconciled = []   # (date, why): sessions with no independent source. Kept and named, never silently passed.
    _starta_last = starta_last_bar(); _chained = chained_dates()
    for rd in sorted(d for d in days if d <= as_of):
        _srcs = _ref_sources(list(days[rd]['rows'].keys()), rd)
        _ok, _why = _rguard.decide(rd, _starta_last, bool(_srcs) and not [k for k in _srcs if 'TradingView' in str(k)], rd in _chained)
        if not _ok:
            print(_rguard.refusal_line(rd, _why, len(days[rd]['rows'])))
            _unreconciled.append({'date': rd, 'why': _why})
            continue
        diffs = []; cmp_n = 0; cmp_codes = []
        for c, r in days[rd]['rows'].items():
            ob = next((b for b in (bars.get(c) or []) if str(b[0]) == rd), None)
            if not ob: continue
            cmp_n += 1; cmp_codes.append(c)
            # scan_close is the stored scan's close, store_close is the store's close for the same date. Not «Starta»: on a
            # day Starta really supplies the bar the store close IS Starta's, and ref_source says which one it is here.
            if abs(ob[4] - r[3]) > 1e-9: diffs.append({'code': c, 'scan_close': r[3], 'store_close': ob[4], 'diff_pct': round((ob[4] / r[3] - 1) * 100, 2)})
        ids = [i for i, e in tv_old.items() if e['fired_at'] == rd]
        kept = sorted(i for i in ids if i in entries and entries[i].get('fire_type') != 'close_tv')
        withdrawn = sorted(i for i in ids if i not in entries)
        new = sorted(i for i, e in entries.items() if e['fired_at'] == rd and e.get('fire_type') != 'close_tv' and i not in tv_old)
        recons.append({'date': rd, 'checked_at': n.isoformat(timespec='seconds'), 'compared': cmp_n, 'closes_differ': diffs, 'signals_kept': kept, 'signals_withdrawn': withdrawn, 'signals_new_from_starta': new, **_recon_label(_ref_sources(cmp_codes, rd))})
        del days[rd]
    recon = recons[-1] if recons else None
    # (c) the chain: sessions after as_of, one by one, while a stored bar exists and the session is complete enough
    chain, chain_rows, chain_held, ext, tv_gap = [], {}, {}, {}, None
    chain_ent = []; held_codes = []
    if TV_CLOSE and not as_of_cap:
        alive = {c for c, v in bars.items() if v and str(v[-1][0]) == as_of}       # codes whose last official bar is as_of: only these can chain
        # Deliberately held out of the chain (reviewer ruling 2026-12-01): no row, no bar and no reference is taken from the scan for them.
        # old_close_hold = live_common.HOLD_OLD_CLOSE (prev-close mismatch under investigation, no 29 Nov bar either);
        # close_unconfirmed = SWDY and AMIA (post-cutoff scan print differs from the earlier 14:25 bar, same volume; reviewer ruling 2026-12-01) and ASCM, whose 30 Nov scan value is +25% on 26 Nov and only a 29 Nov bar chained, so its whole 29+30 chain is withheld.
        HELD_TV = {c: ('old_close_hold' if c in HOLD_OLD_CLOSE else 'close_unconfirmed') for c in list(HOLD_OLD_CLOSE)}
        held_codes = [{'code': c, 'reason': HELD_TV[c]} for c in sorted(HELD_TV) if c in alive]
        prev_n = cnt.get(as_of, 0); d = next_session(as_of)
        while d and d in days:
            rows_d = days[d]['rows']; c_rows, c_ent, c_held, c_ext, c_alive = {}, [], [], {}, set()
            # A code the capture can see but that is not in `alive` is outside the chain, and until 21 December 2026 the
            # file said nothing about it: tv_close_rows.json carried 216 of 228 rows and no record of the other 12, so a
            # file with twelve gaps read like a complete market (main, 21 December: eight codes traded and nothing said
            # so). Recorded, never given a row or a bar - this changes what the file SAYS, not what the chain does.
            for c in sorted(set(bars) - alive):
                if c in HELD_TV: continue
                skipped[d][c] = 'not_in_chain_captured' if c in rows_d else 'not_in_chain_no_capture_bar'
            for c in sorted(alive):
                if c in HELD_TV: continue                                  # deliberately held: never counted, never given a row or a bar
                r = rows_d.get(c)
                if not r:
                    skipped[d][c] = 'tv_no_bar'; continue
                b = [d, r[0], r[1], r[2], r[3], r[4]]
                if not valid_bar(b) or not b[5] > 0:
                    skipped[d][c] = 'invalid_bar'; continue
                cand = bars[c] + ext.get(c, []) + [b]
                ev, why = events_at(cand, len(cand) - 1)
                if why and why != 'short_history':
                    skipped[d][c] = why; continue                  # invalid or a move over 12%: this code leaves the chain (no hole is bridged)
                prevc = cand[-2][4]
                c_rows[c] = {'code': c, 'session_date': d, 'stamp_utc': datetime.fromtimestamp(r[5], timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'open': r[0], 'high': r[1], 'low': r[2], 'close': r[3],
                             'volume': r[4], 'prev_close': prevc, 'chg_pct': round((r[3] / prevc - 1) * 100, 2), 'ut': r[5], 'counted_as_close': True, 'source': TV_SRC,
                             'status': 'pending_starta', 'volume_basis': 'tv_final' if tv_row_final(r[5]) else 'tv_not_final'}
                c_ext[c] = [b]; c_alive.add(c)
                for k, e in ev.items():
                    if not TV_VOLUME_RULES:
                        if k == 'volspike':
                            c_held.append({'code': c, 'signal': 'volspike', 'tv_vol_ratio': e['vol_ratio']}); continue
                        if k == 'breakout60' and e['locked_combo']:
                            c_held.append({'code': c, 'signal': 'locked_combo', 'tv_vol_ratio': e['vol_ratio']})
                        e = dict(e, vol_ratio=None, locked_combo=False)
                    x = make_entry(c, names[c], d, k, e, 'official')
                    x.update(fire_type='close_tv', source=TV_SRC, confirmed_by_starta=False, vol_basis=('tv_final' if tv_row_final(r[5]) else 'tv_not_final') if (TV_VOLUME_RULES and (k == 'volspike' or e['locked_combo'])) else None,
                             label_ar='إقفال TradingView')
                    c_ent.append(x)
            base_n = prev_n if chain else len(alive) - len(held_codes)   # first step: the codes this run expects a row for today = alive minus the deliberately held
            need = max(20, -(-9 * base_n // 10))                   # same 90% rule as the official sessions, against the codes in the session before
            if len(c_rows) < need:
                skipped[d]['_tv_incomplete'] = '%d of %d needed' % (len(c_rows), need)
                tv_gap = {'date': d, 'reason': 'tv_session_incomplete', 'rows': len(c_rows), 'needed': need}; break
            for c, bl in c_ext.items(): ext.setdefault(c, []).extend(bl)
            chain.append(d); chain_rows[d] = c_rows; chain_held[d] = c_held; chain_ent.extend(c_ent)
            alive = c_alive; prev_n = len(c_rows); d = next_session(d)
        if tv_gap is None:
            later = sorted(x for x in days if x > (chain[-1] if chain else as_of))
            if later and d: tv_gap = {'date': d, 'reason': 'no_tv_close_stored_for_session', 'stored_after_gap': later}   # a session without a stored bar: shown as a gap, never filled
    for x in chain_ent:
        if x['id'] not in entries: entries[x['id']] = x
    tv_date = chain[-1] if chain else ''
    tv_rows = chain_rows[tv_date] if chain else {}
    for r in tv_rows.values(): r['chain_first'] = chain[0]
    tv_held = (chain_held[tv_date] if chain else []) + held_codes
    tv_series = {c: [[b[0], b[1], b[2], b[3], b[4], b[5]] for b in bl] for c, bl in ext.items()}
    _rr = ((load_json(os.environ.get('SIG_RANGES', 'fairvalue/ranges.json'), {}) or {}).get('rows') or {})
    for x in entries.values():   # a fire on a close the app marks قيد التأكيد (ranges.json price_unconfirmed on that close's date) is not counted and not called confirmed; when the flag clears it counts again
        r_ = _rr.get(x['code']) or {}
        if x.get('fire_type') != 'preliminary_candle' and str(r_.get('price_date')) == x['fired_at']:
            if r_.get('price_unconfirmed') is True: x['price_unconfirmed'] = True
            else: x.pop('price_unconfirmed', None)
    for x in entries.values():   # every confirmed fire says where its bar comes from (same fields on old and new entries)
        if x.get('fire_type') == 'close_confirmed' and 'source' not in x: x.update(bar_provenance(x['code'], x['fired_at'], x['signal'], x.get('locked_combo')))
    en = sorted(entries.values(), key=lambda x: (x['fired_at'], x['code'], x['signal']))
    cen = [x for x in en if not x.get('price_unconfirmed')]   # the counters leave out the fires on unconfirmed prices
    cn = collections.Counter(x['status'] for x in cen)
    built = n.isoformat(timespec='seconds')
    _old_counters = dict(ledger.get('counters') or {})
    ledger.update({'updated_at': built, 'entries': en, 'counters': {'discovered_stocks': len({x['code'] for x in cen}), 'worked': cn[WORKED], 'failed': cn[FAILED], 'pending': cn[PENDING], 'close_tv_pending': sum(1 for x in en if x.get('fire_type') == 'close_tv')}})
    ledger['official_through'] = as_of; ledger['processed_through'] = as_of
    ledger.pop('tv_seen', None); ledger.pop('tv_expired', None)
    ledger['tv_chain'] = {'dates': chain, 'gap': tv_gap}
    # Keep a year of sessions, not 20 dates (owner, 8 Dec 2026): a reconciled date's TradingView-vs-Starta comparison
    # must still be readable a year later, so the published ledger carries ~260 EGX sessions (a year plus holiday margin).
    if recons: ledger['tv_reconcile'] = ((ledger.get('tv_reconcile') or []) + recons)[-260:]
    _bd = {}
    for _c, _v in bars.items():
        for _b in _v: _bd.setdefault(str(_b[0]), []).append(_c)
    for _e in (ledger.get('tv_reconcile') or []):
        if isinstance(_e, dict) and _e.get('date') and 'compared_sources' not in _e:
            _e.update(_recon_label(_ref_sources(_bd.get(_e['date']) or [], _e['date'])))
    _r = ledger.setdefault('rules', {}); _c = _old_counters
    if not _r.get('outcome') or (_c.get('worked', 0) + _c.get('failed', 0)) == 0:
        _r['outcome'] = 'checked at each close for up to 20 sessions after the fire, on the CLOSE only: worked = a close at or above +5% from the fire close before a close at or below -5% (for rsi30: -5% before +5%); failed = the other side first, or no close at either level in 20 sessions; pending = window still open. Wording fixed on 2026-11-29 (close-based, unrounded fire close); no entry had been resolved before that date.'
    else: print('rules.outcome kept: some entries were already resolved under the old text')
    ledger.setdefault('rules', {})['guards'] = 'بيتخطى السهم لليوم لو: الشمعة مش صالحة، أو حركة فوق 12% بتتخطى لليوم، أو أقل من 62 جلسة رسمية. الدفتر بيتقدم لجلسة بس لما 90% على الأقل من الأسهم اللي كان ليها شمعة في الجلسة اللي قبلها ليها شمعة فيها.'
    if held and chain and tv_rows:
        # the count in `held` is the official (Starta) bars of that session: only the portfolio stocks have one. The chained TradingView bars cover the others, say so.
        held = dict(held, official_codes_with_bar=held['codes_with_bar'], tradingview_codes_with_bar=len(tv_rows), tradingview_chain=list(chain), waits_for='the official bar of %s for the other stocks' % held['date'],
                    label_ar='الإقفال الرسمي لـ%s وصل لـ %d أسهم بس. باقي الأسهم (%d) بتتحسب على إقفال TradingView لحد ما الإقفال الرسمي يوصل' % (ar_date(held['date']), held['codes_with_bar'], len(tv_rows)))
    if held: ledger['held_back'] = held
    else: ledger.pop('held_back', None)
    if partial_info: ledger['partial_sessions'] = (ledger.get('partial_sessions') or []) + [x for x in partial_info if x['date'] not in {y['date'] for y in (ledger.get('partial_sessions') or [])}]
    # 3) provisional fires on today's preliminary candle: only the last candle of the file, only when the file is from today in Cairo and built after 15:20,
    #    the code's last official bar is as_of_close (the very next session), and only breakout60 and rsi30 (close only)
    pre = load_json('prelim_bars.json', {}) or {}
    prov, pdate, info = [], None, {}
    today = n.date().isoformat(); pbuilt = str(pre.get('built_at_cairo') or '')
    fresh = bool(pre.get('preliminary') and not as_of_cap and str(pre.get('date')) == today and pbuilt[:10] == today and pbuilt[11:16] >= '15:20' and str(pre.get('date')) > as_of
                 and (datetime.fromisoformat(today) - datetime.fromisoformat(as_of)).days <= 4)
    if fresh and not tv_rows:
        for c, lst in (pre.get('bars') or {}).items():
            v = bars.get(c)
            if not lst or not v: continue
            b = lst[-1]
            if str(b[0]) != str(pre['date']) or b[1] is None or len(b) < 6: continue
            if str(v[-1][0]) != as_of:
                skipped[str(b[0])][c] = 'last_official_bar_is_not_the_session_before'; continue
            pdate = str(b[0]); vol = b[5] if num(b[5]) and b[5] > 0 else None
            if vol is None: info[c] = 'حجم أولي ناقص'     # breakout60 and rsi30 use the close only, so a missing preliminary volume is only noted
            cand = v + [[b[0], b[1], b[2], b[3], b[4], vol if vol is not None else v[-1][5]]]
            ev, why = events_at(cand, len(cand) - 1)
            if why and why != 'short_history': skipped[pdate][c] = why
            for k, e in ev.items():
                if k not in ('breakout60', 'rsi30'): continue      # volume is preliminary: no volspike, no locked combo
                e = dict(e, vol_ratio=None, locked_combo=False)
                x = make_entry(c, names[c], pdate, k, e, 'preliminary'); x.update(status='preliminary', label_ar='أولية من شمعة أولية، بتتأكد بإقفال البورصة الرسمي'); prov.append(x)
    prov.sort(key=lambda x: (x['code'], x['signal']))
    miss = [str(pre['date'])] if fresh else []
    fl = load_json('flow_signal.json', {}) or {}
    flow_last = str(fl.get('session') or fl.get('asof') or '') or None
    flow_need = miss[-1] if miss else as_of      # the newest session we show, the preliminary one included
    flow_msg, flow_code = flow_session_check(flow_last, flow_need)
    flow_fresh = bool(flow_last) and flow_code == 0
    flow_paused = flow_code == 2   # behind with a readable stamp: visible, not red. flow_code 1 (no stamp) still fails.
    _nf = sum(1 for v in ((load_json('flow_signal.json', {}) or {}).get('stocks') or {}).values() if isinstance(v, dict) and v.get('volumeFinal') is False)   # codes whose TradingView volume is still not final
    flow = {'status': 'fresh' if flow_fresh else 'paused', 'last_data_date': flow_last,
            'paused_since': (flow_last if flow_paused else None), 'reason': (flow_msg if flow_paused else None), 'source': (('Starta history + stored TradingView closes (volume %s), institutional flow rules' % (('final' if not _nf else 'not final for %d codes' % _nf))) if 'TradingView' in str((load_json('flow_signal.json', {}) or {}).get('source')) else 'Starta (institutional flow rules)'),
            'label_ar': None if flow_fresh else ('إشارات السيولة موقوفة: آخر بيانات %s. بتتحدث لما بيانات البورصة الرسمية توصل.' % ar_date(flow_last)) if flow_last else 'إشارات السيولة موقوفة: آخر بيانات السيولة مش معروفة. بتتحدث لما بيانات البورصة الرسمية توصل.'}
    sdate = tv_date if tv_rows else as_of
    build = {'built_at_cairo': built, 'as_of_close': as_of, 'signals_date': sdate, 'basis': 'tv_close' if tv_rows else 'official', 'official_missing': miss, 'flow': flow}
    if tv_rows: build['tv_close'] = {'date': tv_date, 'chain': chain, 'gap': tv_gap, 'source': TV_SRC, 'cutoff_cairo': '15:20', 'rows': len(tv_rows), 'volume_rules': TV_VOLUME_RULES, 'held_for_starta': tv_held}
    elif tv_gap: build['tv_close'] = {'date': None, 'chain': [], 'gap': tv_gap}
    if held: build['held_back'] = held
    if partial_info: build['partial_sessions'] = partial_info
    pbuild = dict(build, signals_date=pdate or sdate, basis='preliminary' if pdate else build['basis'], prelim_built_at_cairo=pbuilt if fresh and not tv_rows else None)
    prov_out = {'preliminary': True, 'build': pbuild, 'note_ar': 'شرارات أولية من شمعة أولية مش إقفال رسمي، واختراق 60 جلسة وتشبع البيع بس لأن حجم التداول لسه أولي. مش بتتحسب في العداد. بتتأكد أو بتتلغي لما إقفال البورصة الرسمي يوصل.',
                'entries': prov, 'info': info, 'skipped': {d: dict(v) for d, v in skipped.items()}}
    # 4) evidence file: keep backtests and news, add the stamp and the flow status
    tab = load_json('signals_tab.json', {}) or {}
    old = tab.get('signals') or []
    bt = {}
    for s in old:
        if s.get('backtest') and s['signal'] not in bt: bt[s['signal']] = s['backtest']
    newsk = {(s['code'], s['signal'], str(s.get('close_time') or s.get('time', ''))[:10]): s for s in old}
    sig = []
    for x in en:
        if x['fired_at'] != sdate: continue
        o = newsk.get((x['code'], x['signal'], x['fired_at'])) or {}
        s = {'code': x['code'], 'name_ar': x['name_ar'], 'signal': x['signal'], 'signal_ar': x['signal_ar'], 'direction': x['direction'], 'price': x['price'], 'level': x['level'],
             'close_time': cairo_time(x['fired_at']), 'status': 'tv_close' if x.get('fire_type') == 'close_tv' else 'price_unconfirmed' if x.get('price_unconfirmed') else 'confirmed', 'status_ar': ('إقفال TradingView' if x.get('fire_type') == 'close_tv' else 'إقفال ' + ar_date(x['fired_at']) + ' (قيد التأكيد)' if x.get('price_unconfirmed') else 'مؤكدة بإقفال ' + ar_date(x['fired_at'])), 'vol_ratio': x['vol_ratio']}
        if x.get('fire_type') == 'close_tv': s.update(source=TV_SRC, confirmed_by_starta=False, vol_basis=x.get('vol_basis'))
        elif 'source' in x: s.update(source=x['source'], confirmed_by_starta=x['confirmed_by_starta'], vol_basis=x.get('vol_basis'))
        if x.get('price_unconfirmed'): s['price_unconfirmed'] = True
        if x['signal'] in bt: s['backtest'] = bt[x['signal']]
        elif x.get('locked_combo') and isinstance(tab.get('locked_rule'), dict): s['backtest'] = dict({k: tab['locked_rule'].get(k) for k in ('n', 'move5_pct', 'base5_pct', 'worked20_pct', 'worked_base20_pct')}, of='locked_rule')   # the stored test of the combined rule
        elif x['signal'] == 'rsi30' and isinstance(tab.get('rsi30_stats'), dict): s['backtest'] = dict({k: tab['rsi30_stats'].get(k) for k in ('n', 'move5_pct', 'down_share_pct', 'base5_pct')}, of='rsi30_stats')
        for k in ('news_ar', 'news_url'):
            if o.get(k): s[k] = o[k]
        sig.append(s)
    tab.update({'generated_at': built, 'as_of_close': as_of, 'signals': sig, 'build': build})
    tvf = {'built_at_cairo': built, 'date': tv_date if tv_rows else None, 'chain': chain, 'chain_first': chain[0] if chain else None, 'gap': tv_gap, 'cutoff_cairo': '15:20', 'source': TV_SRC, 'confirmed_by_starta': False, 'volume_basis': (None if not tv_rows else 'tv_final' if all(v.get('volume_basis') == 'tv_final' for v in tv_rows.values()) else 'tv_not_final'),
           'note': 'Closes from the TradingView scan after 15:20 Cairo, one per session, chained right after the last Starta bar. Starta wins per date: its bar replaces the TradingView row and tv_reconcile says what differed. rows = the latest chained session; series = every chained bar per code to append after the Starta bars.',
           'rows': tv_rows, 'series': tv_series, 'held_for_starta': tv_held, 'reconcile': _recon_block(recon, ledger, n),
           # A SESSION WE COULD NOT RECONCILE IS NAMED, NOT LEFT AS A MISSING NUMBER (24 December 2026). Since Starta
           # stopped answering (its last official bar is 2026-11-26) every chained TradingView session is refused by the
           # guard, correctly: comparing a scan with a bar written from the same feed is one chain, not corroboration.
           # The record said only "reconciled: false", which cannot be told from a run that simply had nothing to do.
           'reconcile_unreconciled': ({'dates': [x['date'] for x in _unreconciled],
                                       'why': _unreconciled[0]['why'] if len({x['why'] for x in _unreconciled}) == 1 else 'several reasons, per date',
                                       'note': 'no independent source for these sessions, so no reconciliation is claimed. The stored scan rows are kept.'}
                                      if _unreconciled else None),
           'skipped': {d: dict(v) for d, v in skipped.items()}}
    # A SCAN'S OWN RECORD IS NOT THE NEXT RUN'S TO OVERWRITE. tv_close_rows.json is written by the post-15:20 scan and
    # then rewritten by every signals run, and a run with nothing new to chain writes an empty chain - so by 21:23 on
    # 23 December 2026 four runs had written over the 16:32 scan that produced the session's closes, and the only
    # record that a successful scan had happened was gone. Reading the last writer, pod10 correctly concluded the scan
    # had produced nothing. So: before an empty run overwrites a record that carried a chain, that record is kept
    # under its own name (tv_close_rows_<built_at>.json), and the new file names the scan it did not replace.
    _prev = load_json('tv_close_rows.json', {}) or {}
    if not chain and (_prev.get('chain') or _prev.get('series')):
        _stamp = re.sub(r'[^0-9A-Za-z]', '', str(_prev.get('built_at_cairo') or ''))[:13]
        if _stamp:
            _keep = os.path.join(out_dir, 'tv_close_rows_%s.json' % _stamp)
            if not os.path.exists(_keep):
                write_json(_keep, _prev)
            tvf['last_scan_record'] = os.path.basename(_keep)
            tvf['last_scan_note'] = 'this run chained nothing, so it did not replace the scan above: that scan is kept under its own name'
    for name, obj in (('signals_live_ledger.json', ledger), ('signals_provisional.json', prov_out), ('signals_tab.json', tab), ('tv_close_rows.json', tvf),
                      ('tv_close_hist.json', {'note': 'TradingView post-15:20 scan bar per session date, kept until Starta has the date (then compared and dropped). Rows: [open, high, low, close, volume, update_time_epoch].', 'days': days})):
        write_json(os.path.join(out_dir, name), obj)
    print('as_of_close %s; ledger %d entries (%d new through %s, %d duplicate ids skipped); provisional %d (%s); flow %s; skipped %s' % (
        as_of, len(en), sum(1 for x in en if x['fired_at'] > done_through), as_of, dup, len(prov), pdate, build['flow']['status'], {d: len(v) for d, v in skipped.items()}))
    # The files are written first: the flow part is stamped paused, so the reader is told even on the run that fails.
    if flow_msg and flow_paused:
        print('FLOW PAUSED: ' + flow_msg + ' | paused_since %s | the signals tab says «موقوفة» and names that date; '
              'this run does not fail on a pause, only on a flow file that carries no stamp' % flow_last)
    elif flow_msg:
        print('::error::' + flow_msg)
        sys.exit(flow_code)

if __name__ == '__main__':
    main()
