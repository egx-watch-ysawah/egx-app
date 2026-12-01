#!/usr/bin/env python3
"""flow_hist_merge.py HIST_DIR ADD.json: adds the rows of flow_hist_append_tv.py's output ({code: [rows]}) to the chunk_*.json files in HIST_DIR
(only dates after the code's last row; older rows are never touched; running it twice changes nothing). Work copy only: the Actions cache is never saved from it,
so the TradingView rows never become Starta history. Prints the number of codes and rows added."""
import json, os, sys, glob
hd, add_p = sys.argv[1], sys.argv[2]; add = json.load(open(add_p)); codes = rows_n = 0
for fn in sorted(glob.glob(os.path.join(hd, 'chunk_*.json'))):
    ch = json.load(open(fn)); touched = False
    for c, rows in add.items():
        if c not in ch or not ch[c]: continue
        last = ch[c][-1]['date']; new = [r for r in rows if r['date'] > last]
        if new: ch[c].extend(new); codes += 1; rows_n += len(new); touched = True
    if touched:
        json.dump(ch, open(fn + '.tmp', 'w'), separators=(',', ':')); os.replace(fn + '.tmp', fn)
print(json.dumps({'codes': codes, 'rows': rows_n}))
