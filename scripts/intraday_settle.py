#!/usr/bin/env python3
"""intraday_settle.py SESSION [--root .]: after the close the in-session files must not carry intraday readings. close-build runs this after the signals step.
signals_prelim.json (preliminary sparks of the delayed live feed): settled true, entries empty (a spark that held at the close is in the ledger by now; one that did not is gone).
signals_votes_intraday.json (intraday technical votes): stocks empty, as_of_close SESSION, stale false.
Both get the real run time. Only a file of SESSION is touched; a file of another session is left alone. Keeps each file's key order. Standard library only."""
import argparse, json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
def main(root, session):
    now = datetime.now(ZoneInfo('Africa/Cairo')).isoformat(timespec='seconds'); out = []
    for fn, f in (('signals_prelim.json', lambda d: d.update(generated_at=now, settled=True, entries=[], pending={}, state_label_ar=None)),
                  ('signals_votes_intraday.json', lambda d: d.update(generated_at=now, as_of_close=session, stale=False, stocks=[]))):
        p = os.path.join(root, fn)
        try: d = json.load(open(p, encoding='utf8'))
        except FileNotFoundError: continue
        if d.get('session_date') != session: out.append('%s: session %s is not %s, left alone' % (fn, d.get('session_date'), session)); continue
        f(d); open(p, 'w', encoding='utf8').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n'); out.append('%s: settled' % fn)
    print('; '.join(out))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('session'); ap.add_argument('--root', default='.'); a = ap.parse_args(); main(os.path.abspath(a.root), a.session)
