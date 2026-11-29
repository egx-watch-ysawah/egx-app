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
AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def ar_date(d):
    try:
        y, m, dd = str(d)[:10].split('-'); return '%d %s %s' % (int(dd), AR_MONTHS[int(m) - 1], y)
    except Exception:
        return 'التاريخ مش معروف'
def cairo_time(d, hh=14, mm=30):
    y, m, dd = [int(x) for x in str(d)[:10].split('-')]; return datetime(y, m, dd, hh, mm, tzinfo=ZoneInfo('Africa/Cairo')).isoformat()
MIN_COMPLETE = 0.9     # an official session counts as complete when at least this share of the codes that had a bar the session before also have one

LOOK, VOLX, WIN, MOVE = 60, 3.0, 20, 0.05
MIN_VALUE = 1_000_000
MAX_MOVE = 0.12
KIND_AR = {'breakout60': 'اختراق أعلى إقفال في 60 جلسة', 'rsi30': 'تشبع بيع (RSI تحت 30)'}
PENDING, WORKED, FAILED = 'pending', 'worked', 'failed'
TV_CLOSE = os.environ.get('TV_CLOSE', '1') == '1'            # design switch, NOT an approval record: after 15:20 Cairo the TradingView scan bar counts as the close until Starta's bar arrives. Set TV_CLOSE=0 to turn off
TV_VOLUME_RULES = os.environ.get('TV_VOLUME_RULES', '1') == '1'   # volspike and the combined rule use the TradingView volume, labelled not final (vol_basis) and re-checked when Starta's bar arrives. 0 = those wait for Starta
TV_SRC = 'TradingView scan (delayed 15 min)'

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
    if ratio >= VOLX and c[i] > c[i - 1] and ratio_prev < VOLX:
        out['volspike'] = {'level': None, 'vol_ratio': round(ratio, 2)}
    r = rsi_series(c)
    if r[i - 1] >= 30 and r[i] < 30:
        out['rsi30'] = {'level': None, 'vol_ratio': round(ratio, 2), 'rsi': round(r[i], 1)}
    combo = 'breakout60' in out and 'volspike' in out and val20 >= MIN_VALUE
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
    tv_seen = ledger.get('tv_seen') or {}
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
    # 2b) TradingView close layer (TV_CLOSE): the scan bar after 15:20 Cairo counts as the close for the NEWEST session only, until Starta's bar arrives.
    #     Never written to idx/ and never advances processed_through. Fresh TV entries are rebuilt each run (tv_old is dropped above), so Starta's bar always wins.
    #     If the scan bar is gone before Starta arrives (new scan date, rebuilt file), the last TV version (ledger.tv_seen + tv_old) is carried until Starta's bar
    #     for that date arrives or 4 days pass (then it is dropped and logged in ledger.tv_expired, which is not the same as withdrawn after a comparison).
    pre_tv = load_json('prelim_bars.json', {}) or {}
    pbuilt_tv = str(pre_tv.get('built_at_cairo') or '')
    cand_date = str(pre_tv.get('date') or '')
    def next_session(d):                                   # the trading day after d: not Fri/Sat, not in egx_holidays.json
        hol = holidays(); x = datetime.fromisoformat(str(d)[:10])
        for _ in range(14):
            x += timedelta(days=1)
            if x.weekday() not in (4, 5) and x.strftime('%Y-%m-%d') not in hol: return x.strftime('%Y-%m-%d')
        return None
    # the TV bar must be for the very next session after the last Starta session (no gap), built after 15:20 that day, and not older than 4 days
    tv_fresh = bool(TV_CLOSE and pre_tv.get('preliminary') and not as_of_cap and cand_date == next_session(as_of) and pbuilt_tv[:10] == cand_date and pbuilt_tv[11:16] >= '15:20'
                    and (datetime.fromisoformat(n.date().isoformat()) - datetime.fromisoformat(cand_date)).days <= 4)
    tv_rows, tv_held, tv_date, tv_carried, tv_expired = {}, [], '', False, None
    if tv_fresh:
        c_rows, c_ent, c_held, c_skip = {}, [], [], collections.defaultdict(dict)
        for c, lst in (pre_tv.get('bars') or {}).items():
            v = bars.get(c)
            if not lst or not v: continue
            b = lst[-1]
            if str(b[0]) != cand_date or b[1] is None or len(b) < 7: continue
            if str(v[-1][0]) != as_of:
                c_skip[c] = 'last_official_bar_is_not_the_session_before'; continue
            if not valid_bar(b) or not b[5] > 0:
                c_skip[c] = 'invalid_bar'; continue
            cand = v + [[b[0], b[1], b[2], b[3], b[4], b[5]]]
            ev, why = events_at(cand, len(cand) - 1)
            if why and why != 'short_history':
                c_skip[c] = why; continue                    # invalid or a move over 12%: no TV close for this stock (not in rows, not compared later)
            prevc = v[-1][4]
            c_rows[c] = {'code': c, 'session_date': cand_date, 'stamp_utc': datetime.fromtimestamp(b[6], timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4],
                         'volume': b[5], 'prev_close': prevc, 'chg_pct': round((b[4] / prevc - 1) * 100, 2), 'ut': b[6], 'counted_as_close': True, 'source': TV_SRC,
                         'status': 'pending_starta', 'volume_basis': 'tv_not_final'}
            for k, e in ev.items():
                if not TV_VOLUME_RULES:
                    if k == 'volspike':
                        c_held.append({'code': c, 'signal': 'volspike', 'tv_vol_ratio': e['vol_ratio']}); continue
                    if k == 'breakout60' and e['locked_combo']:
                        c_held.append({'code': c, 'signal': 'locked_combo', 'tv_vol_ratio': e['vol_ratio']})
                    e = dict(e, vol_ratio=None, locked_combo=False)
                x = make_entry(c, names[c], cand_date, k, e, 'official')
                x.update(fire_type='close_tv', source=TV_SRC, confirmed_by_starta=False, vol_basis='tv_not_final' if (TV_VOLUME_RULES and (k == 'volspike' or e['locked_combo'])) else None,
                         label_ar='إقفال TradingView، بيتأكد من Starta')
                c_ent.append(x)
        need = max(20, -(-9 * cnt.get(as_of, 0) // 10))      # same 90% rule as the official sessions, against the codes that had a bar the session before
        if len(c_rows) >= need:
            tv_rows, tv_held, tv_date = c_rows, c_held, cand_date
            for x in c_ent:
                if x['id'] not in entries: entries[x['id']] = x
        else:
            skipped[cand_date]['_tv_incomplete'] = '%d of %d needed' % (len(c_rows), need)
    if not tv_rows and TV_CLOSE and not as_of_cap and tv_seen.get('date') and str(tv_seen['date']) > as_of:
        age = (datetime.fromisoformat(n.date().isoformat()) - datetime.fromisoformat(str(tv_seen['date']))).days
        if age <= 4 and tv_seen.get('rows'):
            tv_rows, tv_held, tv_date, tv_carried = tv_seen['rows'], tv_seen.get('held') or [], str(tv_seen['date']), True
            for i, x in tv_old.items():
                if x.get('fired_at') == tv_date: entries[i] = x
        else:
            tv_expired = {'date': str(tv_seen['date']), 'expired_at': n.isoformat(timespec='seconds'), 'ids': sorted(tv_old), 'note': 'no Starta bar within 4 days; dropped unconfirmed, not compared'}
    # reconcile: Starta's bar for a date we had counted from TradingView has arrived
    recon = None
    if tv_seen.get('date') and str(tv_seen['date']) <= as_of:
        rd = str(tv_seen['date']); diffs = []; cmp_n = 0
        for c, tr in (tv_seen.get('rows') or {}).items():
            ob = next((b for b in (bars.get(c) or []) if str(b[0]) == rd), None)
            if not ob: continue
            cmp_n += 1
            if abs(ob[4] - tr['close']) > 1e-9: diffs.append({'code': c, 'tv_close': tr['close'], 'starta_close': ob[4], 'diff_pct': round((ob[4] / tr['close'] - 1) * 100, 2)})
        kept = sorted(i for i in tv_old if i in entries and entries[i].get('fire_type') != 'close_tv')
        withdrawn = sorted(i for i in tv_old if i not in entries)
        new = sorted(i for i, e in entries.items() if e['fired_at'] == rd and e.get('fire_type') != 'close_tv' and i not in tv_old)
        recon = {'date': rd, 'checked_at': n.isoformat(timespec='seconds'), 'compared': cmp_n, 'closes_differ': diffs, 'signals_kept': kept, 'signals_withdrawn': withdrawn, 'signals_new_from_starta': new}
    tv_seen_out = {'date': tv_date, 'rows': tv_rows, 'held': tv_held} if tv_rows else {}
    en = sorted(entries.values(), key=lambda x: (x['fired_at'], x['code'], x['signal']))
    cn = collections.Counter(x['status'] for x in en)
    built = n.isoformat(timespec='seconds')
    _old_counters = dict(ledger.get('counters') or {})
    ledger.update({'updated_at': built, 'entries': en, 'counters': {'discovered_stocks': len({x['code'] for x in en}), 'worked': cn[WORKED], 'failed': cn[FAILED], 'pending': cn[PENDING], 'close_tv_pending': sum(1 for x in en if x.get('fire_type') == 'close_tv')}})
    ledger['official_through'] = as_of; ledger['processed_through'] = as_of
    ledger['tv_seen'] = tv_seen_out
    if tv_expired: ledger['tv_expired'] = ((ledger.get('tv_expired') or []) + [tv_expired])[-10:]
    if recon: ledger['tv_reconcile'] = ((ledger.get('tv_reconcile') or []) + [recon])[-10:]
    _r = ledger.setdefault('rules', {}); _c = _old_counters
    if not _r.get('outcome') or (_c.get('worked', 0) + _c.get('failed', 0)) == 0:
        _r['outcome'] = 'checked at each close for up to 20 sessions after the fire, on the CLOSE only: worked = a close at or above +5% from the fire close before a close at or below -5% (for rsi30: -5% before +5%); failed = the other side first, or no close at either level in 20 sessions; pending = window still open. Wording fixed on 2026-11-29 (close-based, unrounded fire close); no entry had been resolved before that date.'
    else: print('rules.outcome kept: some entries were already resolved under the old text')
    ledger.setdefault('rules', {})['guards'] = 'بيتخطى السهم لليوم لو: الشمعة مش صالحة، أو حركة فوق 12% بتتخطى لليوم، أو أقل من 62 جلسة رسمية. الدفتر بيتقدم لجلسة بس لما 90% على الأقل من الأسهم اللي كان ليها شمعة في الجلسة اللي قبلها ليها شمعة فيها.'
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
    flow_fresh = bool(flow_last and flow_last >= (miss[-1] if miss else as_of))   # flow data must reach the newest session we show, the preliminary one included
    flow = {'status': 'fresh' if flow_fresh else 'paused', 'last_data_date': flow_last, 'source': 'Starta (institutional flow rules)',
            'label_ar': None if flow_fresh else ('إشارات السيولة موقوفة: آخر بيانات %s. بتتحدث لما بيانات البورصة الرسمية توصل.' % ar_date(flow_last)) if flow_last else 'إشارات السيولة موقوفة: آخر بيانات السيولة مش معروفة. بتتحدث لما بيانات البورصة الرسمية توصل.'}
    sdate = tv_date if tv_rows else as_of
    build = {'built_at_cairo': built, 'as_of_close': as_of, 'signals_date': sdate, 'basis': 'tv_close' if tv_rows else 'official', 'official_missing': miss, 'flow': flow}
    if tv_rows: build['tv_close'] = {'date': tv_date, 'source': TV_SRC, 'cutoff_cairo': '15:20', 'rows': len(tv_rows), 'volume_rules': TV_VOLUME_RULES, 'held_for_starta': tv_held}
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
             'close_time': cairo_time(x['fired_at']), 'status': 'tv_close' if x.get('fire_type') == 'close_tv' else 'confirmed', 'status_ar': ('إقفال TradingView، بيتأكد من Starta' if x.get('fire_type') == 'close_tv' else 'مؤكدة بإقفال ' + ar_date(x['fired_at'])), 'vol_ratio': x['vol_ratio']}
        if x.get('fire_type') == 'close_tv': s.update(source=TV_SRC, confirmed_by_starta=False, vol_basis=x.get('vol_basis'))
        if x['signal'] in bt: s['backtest'] = bt[x['signal']]
        for k in ('news_ar', 'news_url'):
            if o.get(k): s[k] = o[k]
        sig.append(s)
    tab.update({'generated_at': built, 'as_of_close': as_of, 'signals': sig, 'build': build})
    tvf = {'built_at_cairo': built, 'date': tv_date if tv_rows else None, 'cutoff_cairo': '15:20', 'source': TV_SRC, 'confirmed_by_starta': False, 'volume_basis': 'tv_not_final',
           'note': 'Close from the TradingView scan after 15:20 Cairo, counted as the close until the Starta bar for the same date arrives. Starta wins: the row disappears and tv_reconcile says what differed.',
           'rows': tv_rows, 'held_for_starta': tv_held, 'reconcile': (ledger.get('tv_reconcile') or [None])[-1]}
    for name, obj in (('signals_live_ledger.json', ledger), ('signals_provisional.json', prov_out), ('signals_tab.json', tab), ('tv_close_rows.json', tvf)):
        write_json(os.path.join(out_dir, name), obj)
    print('as_of_close %s; ledger %d entries (%d new through %s, %d duplicate ids skipped); provisional %d (%s); flow %s; skipped %s' % (
        as_of, len(en), sum(1 for x in en if x['fired_at'] > done_through), as_of, dup, len(prov), pdate, build['flow']['status'], {d: len(v) for d, v in skipped.items()}))

if __name__ == '__main__':
    main()
