#!/usr/bin/env python3
"""fetch_flow_hist.py - cache Starta daily history for the flow jobs.

Writes HIST_DIR/chunk_0.json as {sym: [OHLCV rows]} - the format both
flow_signal.py (FLOW_HIST_DIR offline mode) and build_flow_stats.py read.
The symbol list is the SYMS literal in scripts/flow_signal.py (single source).

Incremental and resumable (Starta hard-throttles runner IPs with HTTP 429
for hours at a time, and a from-scratch 96-symbol backfill no longer fits in
one job): the cache is loaded at start, saved atomically after EVERY
successful symbol, and a sidecar chunk_0.meta records the Cairo date
each symbol was last fetched. Symbols already fetched today are skipped, so
repeated runs accumulate progress instead of restarting from zero. A partial
cache is a valid output: the workflow commits it so the next run resumes.
Exits 1 when symbols are still missing after retries (the flow-signal step
does not run then, so a partial cache can never produce a thin flow_signal).

Rate-limit handling (Starta returns HTTP 429 under burst load):
- 0.75s pacing between symbols,
- per-symbol backoff of 2s / 8s / 20s (4 attempts),
- if more than 3 symbols still fail, one whole-run retry of the failed
  symbols after a 180s cool-down.

Usage: python3 scripts/fetch_flow_hist.py [hist_dir]   (default flow_hist)
"""
import ast, base64, json, os, random, re, socket, ssl, string, struct, sys, time, urllib.request, urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo

ENDPOINT = 'https://startamarkets.com/api/v1/egx/history/'
PACE_S = 0.75          # delay between symbols
BACKOFF_S = (2, 8, 20) # sleep before each retry; attempts = 1 + len(BACKOFF_S)
RUN_RETRY_AFTER_S = 180
RUN_RETRY_MIN_FAILS = 3  # whole-run retry only if more than this many symbols failed
USE_TV_HISTORY = False  # TradingView chart history is off (no history requests). tv_rows() is never called while this is False
USE_YAHOO = False       # Yahoo is not approved: off. yahoo_rows() is never called while this is False
YAHOO_HOSTS = ('query1.finance.yahoo.com', 'query2.finance.yahoo.com')
YAHOO = 'https://%s/v8/finance/chart/%s.CA?range=5y&interval=1d'
MANUAL_REVIEW_MIN = 15    # a day with MORE than this many Yahoo/TradingView disagreeing symbols is flagged in the log
STOP_ON_DISAGREE = False  # True = reviewers' rule: Yahoo/TradingView close or volume disagreement drops the date and stops the symbol
FAILFAST_429 = 3         # first N symbols all ending in HTTP 429 -> stop calling Starta this run
S = {'streak': 0, 'ok': 0, 'down': False}
SRC = {}                 # sym -> 'starta' | 'fallback' (this run)

def syms():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flow_signal.py')
    for node in ast.parse(open(path).read()).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'SYMS':
            return [e.value for e in node.value.elts]
    raise SystemExit('SYMS not found in flow_signal.py')


def clean_row(d, o, h, l, c, v):
    """One row in the Starta shape (keys incl. adj_close), or None when it is not a trustworthy bar:
    zero volume (Yahoo writes flat placeholders; Starta may keep real zero-volume days, fallbacks never do),
    non-positive or null values, high < low, open or close outside [low, high]."""
    if None in (o, h, l, c, v) or c <= 0 or o <= 0 or h <= 0 or l <= 0 or v <= 0:
        return None
    o, h, l, c = round(o, 4), round(h, 4), round(l, 4), round(c, 4)
    if h < l or not (l <= o <= h) or not (l <= c <= h):
        return None
    return {'date': d, 'open': o, 'high': h, 'low': l, 'close': c, 'adj_close': c, 'volume': int(round(v))}

_HOL = None
def holidays():
    """Dates (key "dates") from egx_holidays.json at the repo root. A load or shape error is FATAL for the
    fallback (printed loudly, symbol fails): an empty holiday set would silently turn every closure into a gap."""
    global _HOL
    if _HOL is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'egx_holidays.json')
        try:
            dates = json.load(open(p))['dates']
            if not dates or not all(isinstance(x, str) and len(x) == 10 for x in dates):
                raise ValueError('"dates" empty or malformed')
            _HOL = set(dates)
        except Exception as e:
            print('!!! FATAL: cannot read holidays from %s: %s' % (p, e), file=sys.stderr, flush=True)
            raise RuntimeError('egx_holidays.json unreadable: %s' % e)
    return _HOL

def sessions_between(after, upto):
    """Expected EGX sessions (Sun-Thu, not in egx_holidays.json) with after < date <= upto (ISO strings)."""
    from datetime import date, timedelta
    d, end, out = date.fromisoformat(after) + timedelta(days=1), date.fromisoformat(upto), []
    while d <= end:
        if d.weekday() in (6, 0, 1, 2, 3) and d.isoformat() not in holidays():
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out

def yahoo_rows(sym):
    # Free fallback. Rows in the Starta shape. A null close (session not final) is never turned into a row.
    r, err = None, None
    for host in YAHOO_HOSTS:
        try:
            req = urllib.request.Request(YAHOO % (host, sym), headers={'User-Agent': 'Mozilla/5.0'})
            r = json.loads(urllib.request.urlopen(req, timeout=25).read())['chart']['result'][0]
            r['timestamp']
            break
        except Exception as e:
            err, r = e, None
            time.sleep(2)
    if r is None:
        raise err
    off = r['meta'].get('gmtoffset', 7200)
    q = r['indicators']['quote'][0]
    rows = []
    for t, o, h, l, c, v in zip(r['timestamp'], q['open'], q['high'], q['low'], q['close'], q['volume']):
        if None in (o, h, l, c) or v is None:
            continue
        d = datetime.utcfromtimestamp(t + off).date().isoformat()
        row = clean_row(d, o, h, l, c, v)
        if row is None:
            continue
        rows.append(row)
    ds = [x['date'] for x in rows]
    if ds != sorted(set(ds)):
        raise ValueError('yahoo dates not unique/ascending')
    return rows

# ---- TradingView anonymous chart feed (3rd source; stdlib websocket, no key, no sign-up) ----
def _ws_send(sock, text):
    b = text.encode()
    mask = os.urandom(4)
    n = len(b)
    head = b'\x81' + (bytes([0x80 | n]) if n < 126 else b'\xfe' + struct.pack('>H', n))
    sock.sendall(head + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(b)))

def _recv_n(sock, n):
    buf = b''
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError('ws closed')
        buf += chunk
    return buf

def _ws_recv(sock):
    msg = b''
    while True:
        b1, b2 = _recv_n(sock, 2)
        n = b2 & 0x7f
        if n == 126:
            n = struct.unpack('>H', _recv_n(sock, 2))[0]
        elif n == 127:
            n = struct.unpack('>Q', _recv_n(sock, 8))[0]
        data = _recv_n(sock, n)
        op = b1 & 0x0f
        if op == 8:
            raise ConnectionError('ws closed by server')
        if op in (1, 0):
            msg += data
            if b1 & 0x80:
                return msg.decode('utf-8', 'replace')

def tv_rows(sym, n_bars):
    host = 'data.tradingview.com'
    raw = socket.create_connection((host, 443), timeout=15)  # recv timeout 15 s: a stalled feed raises, never hangs
    sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall(('GET /socket.io/websocket HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                      'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nOrigin: https://data.tradingview.com\r\n'
                      'User-Agent: Mozilla/5.0\r\n\r\n' % (host, key)).encode())
        resp = b''
        while b'\r\n\r\n' not in resp:
            part = sock.recv(1024)
            if not part:
                raise ConnectionError('tv handshake: connection closed')
            resp += part
            if len(resp) > 16384:
                raise ConnectionError('tv handshake: oversized response')
        if b' 101 ' not in resp.split(b'\r\n')[0]:
            raise RuntimeError('tv handshake: ' + resp.split(b'\r\n')[0].decode())
        body = resp.split(b'\r\n\r\n', 1)[1]
        def m(name, p):
            t = json.dumps({'m': name, 'p': p}, separators=(',', ':'))
            return '~m~%d~m~%s' % (len(t), t)
        cs = 'cs_' + ''.join(random.choice(string.ascii_lowercase) for _ in range(12))
        for name, p in (('set_auth_token', ['unauthorized_user_token']), ('chart_create_session', [cs, '']),
                        ('resolve_symbol', [cs, 'sds_sym_1', '={"symbol":"EGX:%s","adjustment":"splits"}' % sym]),
                        ('create_series', [cs, 'sds_1', 's1', 'sds_sym_1', '1D', n_bars, ''])):
            _ws_send(sock, m(name, p))
        buf, t0 = '', time.time()
        while 'series_completed' not in buf and time.time() - t0 < 25:
            part = _ws_recv(sock)
            if part.startswith('~m~') and '~h~' in part:
                _ws_send(sock, part)  # heartbeat echo
            buf += part
            if 'symbol_error' in buf or 'critical_error' in buf:
                raise RuntimeError('tv symbol error')
        if 'series_completed' not in buf:
            raise RuntimeError('tv timeout')
    finally:
        sock.close()
    rows = []
    for x in re.findall(r'"i":\d+,"v":\[([^\]]*)\]', buf):
        v = [float(a) for a in x.split(',')]
        d = datetime.utcfromtimestamp(v[0]).date().isoformat()
        row = clean_row(d, *v[1:6])
        if row is not None:
            rows.append(row)
    ds = [x['date'] for x in rows]
    if ds != sorted(set(ds)):
        raise ValueError('tv dates not unique/ascending')
    return rows

def starta_gate(path, hours=6):
    """Reason string when idx/source_status.json says Starta is blocked and checked_at is under `hours` old, else None.
    A missing or unreadable file means no gate. Reads a local file only, makes no request."""
    try:
        st = json.load(open(path))
        if st.get('status') != 'blocked':
            return None
        ts = datetime.fromisoformat(st['checked_at'])
        age = (datetime.now(ZoneInfo('Africa/Cairo')) - ts).total_seconds() / 3600
        if 0 <= age < hours:
            return 'source_status.json: blocked at %s (%.1f h ago): %s' % (st['checked_at'], age, st.get('reason'))
    except Exception:
        pass
    return None

def tol(c):
    return max(0.0015, 0.001 * c)

def fallback(sym, cached):
    """Rows for sessions after the cached last date from Yahoo and TradingView.
    Returns (rows, info). info = {'added': [(date, source)], 'dropped': [(date, reason)], 'stopped': bool, 'failed': reason|None}.
    Rules: both sources -> closes within max(0.0015, 0.1%) and volumes within 1%, else (STOP_ON_DISAGREE) the date is dropped, or (default) a warning is recorded and the TradingView row kept; one source ->
    the row must pass clean_row. A dropped date or a missing expected session STOPS the walk (rows before it are kept,
    nothing after it is added, so no permanent gap) and the symbol stays failed. Jump checks: first new row > 11% from the
    last cached close fails the symbol (split/bonus mismatch); later rows > 12% from the previous close stop the walk.
    Today's row: only from 15:00 Cairo and only when both sources have it."""
    if not USE_YAHOO and not USE_TV_HISTORY:
        raise RuntimeError('fallback off: Yahoo not approved, TradingView history not allowed; cache stays at its last good session')
    info = {'added': [], 'dropped': [], 'stopped': False, 'failed': None}
    last = max(x['date'] for x in cached) if cached else ''
    now = datetime.now(ZoneInfo('Africa/Cairo'))
    today_iso = now.date().isoformat()
    gap_sessions = len(sessions_between(last, today_iso)) if last else 0
    n_tv = min(1300, max(60, int(gap_sessions * 1.2) + 15)) if cached else 1300
    y = t = None
    errs = []
    if USE_YAHOO:
        try: y = {r['date']: r for r in yahoo_rows(sym)}
        except Exception as e: errs.append('yahoo: %s' % e)
    if USE_TV_HISTORY:
      try:
        t = {r['date']: r for r in tv_rows(sym, n_tv)}
        if cached and (not t or min(t) > last):
            errs.append('tv: %d bars do not reach back to cached last date %s' % (n_tv, last))
            t = None
      except Exception as e: errs.append('tv: %s' % e)
    if y is None and t is None:
        raise RuntimeError('; '.join(errs))
    if not cached:
        rows = [dict(r) for r in sorted(((t or y).values()), key=lambda r: r['date'])]
        if len(rows) < 250:
            raise ValueError('fallback insufficient history: %s' % len(rows))
        return rows, info
    prev = [x for x in cached if x['date'] == last][-1]['close']
    new = []
    dates = sorted(d for d in set(y or {}) | set(t or {}) if d > last)
    expected = [d for d in sessions_between(last, today_iso) if d < today_iso or (now.hour >= 15)]
    # walk every expected session in order, so a missing session is a visible stop, not a silent gap
    later = max(dates) if dates else ''
    for d in sorted(set(expected) | set(dates)):
        ry, rt = (y or {}).get(d), (t or {}).get(d)
        if d == today_iso and (now.hour < 15 or not (ry and rt)):
            continue
        reason = None
        if not ry and not rt:
            # no bar in any source: a no-trade day when a later bar exists (recorded), nothing to add when none does
            if later > d and t is not None:
                info.setdefault('skipped_no_bar', []).append(d)
                continue
            if later > d:  # TradingView unavailable: Yahoo alone lacks ~27% of days, so its silence is not evidence of a no-trade day
                reason = 'session missing and tradingview unavailable (yahoo alone is not proof of a no-trade day)'
            else:
                continue
        if reason is None and ry and rt and (abs(ry['close'] - rt['close']) > tol(rt['close'])
                            or abs(ry['volume'] - rt['volume']) > 0.01 * max(ry['volume'], rt['volume'])):
            note = 'yahoo vs tv: close %s/%s volume %s/%s' % (ry['close'], rt['close'], ry['volume'], rt['volume'])
            info.setdefault('warnings', []).append((d, note))
            if d == today_iso:
                continue  # today's row is never compared to Starta: a disagreement skips the day (retried next run), no stop
            if STOP_ON_DISAGREE:
                reason = note
        row = None
        if not reason:
            row = rt or ry
            jump = abs(row['close'] / prev - 1)
            if not new and jump > 0.11:
                info['failed'] = 'continuity: first new close %s is %.1f%% from last cached close %s (adjustment mismatch?)' % (row['close'], 100 * jump, prev)
                info['dropped'].append((d, info['failed']))
                return cached, info
            if jump > 0.12:
                reason = 'jump %.1f%% from previous close %s' % (100 * jump, prev)
        if reason:
            info['dropped'].append((d, reason))
            info['stopped'] = True
            print('stop %s at %s: %s' % (sym, d, reason), flush=True)
            break
        new.append(row)
        prev = row['close']
        info['added'].append((d, 'tv+yahoo' if (ry and rt) else ('tv' if rt else 'yahoo')))
    if not new and not info['stopped']:  # no source has any bar after the cached last date
        behind = len(sessions_between(last, today_iso if now.hour >= 15 else (now.date().__class__.fromordinal(now.date().toordinal() - 1)).isoformat()))
        if behind >= 2:
            info['failed'] = 'no new rows and cached last date %s is %d sessions behind' % (last, behind)
    return cached + new, info

def fetch(sym):
    # one request per symbol; 429 or 403 = blocked: no retry, no backoff, Starta is not called again in this run
    if S['down']:
        raise RuntimeError('starta skipped (fail-fast)')
    last = None
    for attempt in range(1 + len(BACKOFF_S)):
        if attempt:
            time.sleep(BACKOFF_S[attempt - 1])
        try:
            req = urllib.request.Request(ENDPOINT + sym, headers={'User-Agent': 'Mozilla/5.0'})
            raw = json.loads(urllib.request.urlopen(req, timeout=25).read())
            if not isinstance(raw, list) or len(raw) < 250:
                raise ValueError('insufficient history: %s' % len(raw))
            S['streak'] = 0
            S['ok'] += 1
            return raw
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                S['down'] = True
                print('Starta HTTP %d: blocked, no retry, Starta is skipped for the rest of this run' % e.code, flush=True)
                raise
            last = e
        except Exception as e:
            last = e
    raise last

def save(out_dir, H, meta):
    tmp = os.path.join(out_dir, 'chunk_0.json.tmp')
    with open(tmp, 'w') as fh:
        json.dump(H, fh)
    os.replace(tmp, os.path.join(out_dir, 'chunk_0.json'))
    mtmp = os.path.join(out_dir, 'chunk_0.meta.tmp')
    with open(mtmp, 'w') as fh:
        json.dump(meta, fh)
    os.replace(mtmp, os.path.join(out_dir, 'chunk_0.meta'))

INFO = {}  # sym -> fallback info (added / dropped / stopped / failed) for status.json

def pass_symbols(todo, H, meta, today, out_dir):
    failed = []
    for s in todo:
        try:
            try:
                H[s] = fetch(s)
                SRC[s] = 'starta'
                meta[s] = today          # only a Starta fetch counts as fresh today
            except Exception as e1:
                print('starta failed %s: %s; trying yahoo and tradingview' % (s, e1), flush=True)
                rows, info = fallback(s, H.get(s))
                INFO[s] = info
                if info['failed']:
                    raise RuntimeError(info['failed'])
                H[s] = rows               # rows before a stop are banked, nothing after it
                SRC[s] = 'fallback'
                meta[s] = today + '-fb'   # distinct stamp: the next run tries Starta again
                if info['stopped']:
                    raise RuntimeError('stopped at %s: %s' % info['dropped'][0])
            save(out_dir, H, meta)  # bank progress after every symbol
            print('cached %s (%d/%d cached)' % (s, len(H), len(H) + len(todo)), flush=True)
        except Exception as e:
            if SRC.get(s) == 'fallback':
                save(out_dir, H, meta)
            print('FAIL %s: %s' % (s, e), flush=True)
            failed.append(s)
        time.sleep(PACE_S)
    return failed

out_dir = sys.argv[1] if len(sys.argv) > 1 else 'flow_hist'
os.makedirs(out_dir, exist_ok=True)
try:
    os.remove(os.path.join(out_dir, 'chunk_0.src.json'))  # stale source record must not survive a failed run
except OSError:
    pass
today = datetime.now(ZoneInfo('Africa/Cairo')).date().isoformat()

H, meta = {}, {}
try:
    H = json.load(open(os.path.join(out_dir, 'chunk_0.json')))
    meta = json.load(open(os.path.join(out_dir, 'chunk_0.meta')))
    print('resuming: %d symbols already cached' % len(H), flush=True)
except Exception:
    print('no existing cache, full fetch', flush=True)

todo = [s for s in syms() if not (s in H and meta.get(s) == today)]
print('%d symbols to fetch, %d skipped (fresh today)' % (len(todo), len(syms()) - len(todo)), flush=True)

_gate = starta_gate(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'idx', 'source_status.json'))
if _gate:
    S['down'] = True
    print('Starta skipped for this run, no request made: ' + _gate, flush=True)
failed = pass_symbols(todo, H, meta, today, out_dir)
if len(failed) > RUN_RETRY_MIN_FAILS and not S['down']:
    print('%d symbols failed; cooling down %ds before one whole-run retry' % (len(failed), RUN_RETRY_AFTER_S), flush=True)
    time.sleep(RUN_RETRY_AFTER_S)
    failed = pass_symbols(failed, H, meta, today, out_dir)
def write_status(failed):
    st = {'run_cairo_date': today, 'failed': failed,
          'last_good_date': {x: max(r['date'] for r in H[x]) for x in failed if H.get(x)},
          'sources': SRC,
          'fallback': {x: {'added': i['added'], 'dropped': i['dropped'], 'warnings': i.get('warnings', []),
                           'skipped_no_bar': i.get('skipped_no_bar', []), 'stopped': i['stopped'], 'failed': i['failed']}
                       for x, i in INFO.items() if i['added'] or i['dropped'] or i['failed'] or i.get('warnings') or i.get('skipped_no_bar')}}
    # a session skipped by every fallback symbol = market-wide no-session (holiday not in egx_holidays.json), not a failure
    cnt = {}
    for i in INFO.values():
        for d in set(i.get('skipped_no_bar', [])):
            cnt[d] = cnt.get(d, 0) + 1
    st['market_wide_no_session'] = sorted(d for d, c in cnt.items() if INFO and c == len(INFO) and len(INFO) >= 3)
    # warnings: count, symbols, and a manual-review flag for any day with more than 5 disagreeing symbols
    wsyms, wdays = {}, {}
    for x, i in INFO.items():
        for d, note in i.get('warnings', []):
            wsyms.setdefault(x, []).append(d)
            wdays.setdefault(d, []).append(x)
    st['warning_count'] = sum(len(v) for v in wsyms.values())
    st['manual_review_days'] = sorted(d for d, v in wdays.items() if len(v) > MANUAL_REVIEW_MIN)
    print('yahoo/tradingview disagreement warnings: %d on %d symbols: %s' % (st['warning_count'], len(wsyms), ', '.join(sorted(wsyms)) or '-'), flush=True)
    for d in st['manual_review_days']:
        print('MANUAL REVIEW: %s has %d symbols with yahoo/tradingview disagreement' % (d, len(wdays[d])), flush=True)
    if st['market_wide_no_session']:
        print('market-wide no-session days (treated as holidays): %s' % st['market_wide_no_session'], flush=True)
    json.dump(st, open(os.path.join(out_dir, 'status.json'), 'w'), ensure_ascii=False)

write_status(failed)
if failed:
    print('FAIL: history fetch errors: %s (partial cache of %d symbols kept)' % (failed, len(H)), flush=True)
    sys.exit(1)
json.dump(SRC, open(os.path.join(out_dir, 'chunk_0.src.json'), 'w'))
save(out_dir, H, meta)
print('sources this run: starta %d, fallback %d' % (list(SRC.values()).count('starta'), list(SRC.values()).count('fallback')), flush=True)
print('cached %d symbols to %s/chunk_0.json' % (len(H), out_dir), flush=True)
