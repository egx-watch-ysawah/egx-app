#!/usr/bin/env python3
# one-off: filled the days after Starta's last bar for the six codes in full_pages.json from TradingView daily bars. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""tv_gap6.py - fill the days after Starta's last bar for the 6 codes in full_pages.json only, from TradingView daily bars.

Approved scope (Youssef, relayed 30/11 09:41): those codes, nothing else. They are read from a private input, not from this file. One websocket request per code,
last N_BARS daily bars only, paced, no retry (any error stops the run and mkdata keeps the old data.json).
Starta bars always win per date: TradingView supplies only dates AFTER the last Starta bar (earlier TradingView
dates are kept or replaced by a fresher fetch), a TradingView day counts as finished only before today or from
15:20 Cairo, and only when its closes on the overlapping Starta dates agree (else it refuses). Volume from
TradingView is not final. The first failure stops all further requests in the run. Reads data.json rows passed in
by mkdata.py; this file never writes anything.
"""
import base64, json, os, random, re, socket, ssl, string, struct, time
from datetime import datetime
from zoneinfo import ZoneInfo

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent))
import full_pages
_codes = full_pages.codes()
if not _codes: raise SystemExit('full_pages.json names no codes: nothing to fill')
CODES = tuple(_codes)   # the rows with a full analysis page, from full_pages.json; this file holds no code list
N_BARS = 30       # daily bars requested per code
PACE_S = 1.0
VOL_BAND = (0.8, 1.25)  # median TradingView/Starta volume ratio on the overlapping dates; outside it TradingView volume is not trusted
MIN_OVERLAP = 5   # TradingView dates that must also exist in Starta bars and agree
STOP = [False]    # first TradingView failure: no further request in this run
INFO = {}         # code -> {'tv_dates': [...], 'fetched_at': iso, 'overlap': n}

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
        row = _clean(d, *v[1:6])
        if row is not None:
            rows.append(row)
    ds = [x['date'] for x in rows]
    if ds != sorted(set(ds)):
        raise ValueError('tv dates not unique/ascending')
    return rows

def _clean(d, o, h, l, c, v):
    if None in (o, h, l, c, v) or min(o, h, l, c) <= 0 or v <= 0 or h < l or not (l <= o <= h) or not (l <= c <= h):
        return None
    return {'date': d, 'open': round(o, 4), 'high': round(h, 4), 'low': round(l, 4), 'close': round(c, 4), 'volume': int(round(v))}


def tv_completed(day, now=None):
    """A TradingView bar counts as a finished session only before today, or today from 15:20 Cairo."""
    now = now or datetime.now(ZoneInfo('Africa/Cairo'))
    today = now.date().isoformat()
    return day < today or (day == today and (now.hour, now.minute) >= (15, 20))


def tv_frame_rows(code, prev_bars, prev_tv_dates=(), now=None):
    """prev_bars: stored rows [date, o, h, l, c, v] from data.json; prev_tv_dates: dates of those rows that came from
    TradingView on an earlier run (stocks[code].tvBars.dates). Returns merged rows (same shape, sorted) and records
    INFO[code] with ALL TradingView dates now in the bars. Starta rows are never replaced; earlier TradingView rows
    are replaced when the new fetch has the same date. Raises when TradingView disagrees with Starta or no overlap."""
    if code not in CODES:
        raise ValueError('tv_gap6: %s is not one of the 6 codes in full_pages.json' % code)
    if not prev_bars:
        raise ValueError('no stored bars to anchor on')
    ptv = set(prev_tv_dates)
    starta = [r for r in prev_bars if r[0] not in ptv]
    if not starta:
        raise ValueError('no Starta bars to anchor on')
    last = starta[-1][0]
    old = {r[0]: r for r in starta}
    keep = {r[0]: r for r in prev_bars if r[0] in ptv and r[0] > last}
    if STOP[0]:
        raise RuntimeError('tv_gap6: stopped after an earlier TradingView failure, no request')
    try:
        tv = tv_rows(code, N_BARS)
    except Exception:
        STOP[0] = True
        raise
    ov = [r for r in tv if r['date'] in old]
    if len(ov) < MIN_OVERLAP:
        raise ValueError('%s: only %d overlapping dates' % (code, len(ov)))
    for r in ov:
        c0 = old[r['date']][4]
        if abs(r['close'] - c0) > max(0.0015, 0.001 * c0):
            raise ValueError('%s: close mismatch on %s (tv %s, starta %s)' % (code, r['date'], r['close'], c0))
    ratios = sorted(r['volume'] / old[r['date']][5] for r in ov if old[r['date']][5] > 0)
    vmed = ratios[len(ratios) // 2] if len(ratios) % 2 else (ratios[len(ratios) // 2 - 1] + ratios[len(ratios) // 2]) / 2 if ratios else None
    vol_ok = vmed is not None and VOL_BAND[0] <= vmed <= VOL_BAND[1]
    for r in tv:
        if r['date'] > last and tv_completed(r['date'], now):
            keep[r['date']] = [r['date'], r['open'], r['high'], r['low'], r['close'], r['volume']]
    INFO[code] = {'tv_dates': sorted(keep), 'overlap': len(ov), 'vol_ratio_median': None if vmed is None else round(vmed, 3), 'vol_ratio_min': round(ratios[0], 3) if ratios else None, 'vol_ratio_max': round(ratios[-1], 3) if ratios else None, 'vol_ok': vol_ok,
                  'fetched_at': datetime.now(ZoneInfo('Africa/Cairo')).isoformat()}
    time.sleep(PACE_S)
    return starta + [keep[d] for d in sorted(keep)]
