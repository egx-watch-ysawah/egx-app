#!/usr/bin/env python3
"""flow_session_guard.py NEW.json [COMMITTED.json]: a refreshed flow_signal.json must never replace a NEWER one. Exit 1 when the new session is older than the committed session,
or when any stock in both files has an older date in the new file (an older Starta history must not overwrite a TradingView close of a later session).
Equal dates pass: Starta's official bar for the same session replaces the TradingView one ("Starta wins"). COMMITTED defaults to `git show HEAD:flow_signal.json`.
Usage: python3 scripts/flow_session_guard.py flow_signal.json"""
import json, subprocess, sys
new = json.load(open(sys.argv[1]))
if len(sys.argv) > 2: old = json.load(open(sys.argv[2]))
else:
    r = subprocess.run(['git', 'show', 'HEAD:' + sys.argv[1]], capture_output=True, text=True)
    if r.returncode != 0: print('no committed copy: pass'); sys.exit(0)
    old = json.loads(r.stdout)
bad = []
if (new.get('session') or '') < (old.get('session') or ''): bad.append('session %s older than committed %s' % (new.get('session'), old.get('session')))
for k, o in (old.get('stocks') or {}).items():
    n = (new.get('stocks') or {}).get(k)
    if n and (n.get('date') or '') < (o.get('date') or ''): bad.append('%s date %s older than committed %s' % (k, n.get('date'), o.get('date')))
if bad: print('FAIL: refusing to overwrite a newer flow signal:', bad[:8], '(%d)' % len(bad)); sys.exit(1)
print('ok: session %s, no stock older than the committed file' % new.get('session'))
