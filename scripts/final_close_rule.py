#!/usr/bin/env python3
"""final_close_rule.py: the user's standing rule (restated 1 Dec 2026): TradingView is the official source, and a TradingView close taken after 15:30 Cairo
is the FINAL close. A TradingView segment is therefore final (volume_final true) when its fetch time is at or after 15:30 Cairo on the segment's last session date.
Earlier bars of the same segment are closed sessions and follow the segment. A fetch made before 15:30 stays not final.
Library: is_final(fetched_at_iso, session_date). CLI: python3 scripts/final_close_rule.py <root>  sets volume_final on store/CODE.json segments and
data.json stocks[*].tvBars (only false -> true; never the other way), keeps each file's byte format, prints counts. Idempotent."""
import datetime, json, os, sys
from zoneinfo import ZoneInfo
CAIRO = ZoneInfo('Africa/Cairo'); FINAL_FROM = datetime.time(15, 30)
def parse_time(s):
    """An ISO timestamp as a datetime, with a trailing Z read as UTC.

    fromisoformat refused a trailing Z before Python 3.11, so the same file gave different answers on the runner
    (3.11) and on a machine with 3.10: a Z-stamped fetch was read as unreadable there and came out not final even
    when it was taken hours after the close. A rule that depends on which interpreter runs it is not a rule."""
    s = str(s).strip()
    if s[-1:] in ('Z', 'z'): s = s[:-1] + '+00:00'
    return datetime.datetime.fromisoformat(s)
def settlement(date):
    """15:30 Cairo on the session date: the moment a TradingView close becomes the final close."""
    return datetime.datetime.combine(datetime.date.fromisoformat(str(date)[:10]), FINAL_FROM, tzinfo=CAIRO)
def is_final(fetched_at, date):
    try:
        t = parse_time(fetched_at)
        if t.tzinfo is None: t = t.replace(tzinfo=CAIRO)
        s = settlement(date)
    except Exception: return False
    return t.astimezone(CAIRO) >= s
def main(root):
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    sd = os.path.join(root, 'store'); n_seg = n_files = 0
    for fn in sorted(os.listdir(sd)):
        if not fn.endswith('.json') or fn in ('manifest.json', 'index.json') or not fn[:1].isupper(): continue
        p = os.path.join(sd, fn); raw = open(p, encoding='utf8').read(); f = json.loads(raw); ch = 0
        for s in f.get('segments') or []:
            if s.get('source') == 'TradingView' and s.get('volume_final') is False and is_final(s.get('fetched_at'), s.get('to')): s['volume_final'] = True; ch += 1
        if ch: open(p, 'w', encoding='utf8').write(dump(f)); n_seg += ch; n_files += 1
    dp = os.path.join(root, 'data.json'); raw = open(dp, encoding='utf8').read(); D = json.loads(raw); n_d = 0
    for k, s in (D.get('stocks') or {}).items():
        t = s.get('tvBars')
        if t and t.get('volume_final') is False and t.get('dates') and is_final(t.get('fetched_at'), t['dates'][-1]): t['volume_final'] = True; n_d += 1
    if n_d: open(dp, 'w', encoding='utf8').write(dump(D) + ('\n' if raw.endswith('\n') else ''))
    print(json.dumps({'store_files_changed': n_files, 'segments_final': n_seg, 'data_json_tvBars_final': n_d}))
if __name__ == '__main__': main(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.'))
