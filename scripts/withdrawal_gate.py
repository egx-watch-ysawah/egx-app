#!/usr/bin/env python3
"""withdrawal_gate.py ROOT: a withdrawn headline must stay withdrawn, and a card that prints one fails the build.

A withdrawal is a decision not to make a claim. It used to live only in the card file, which the card renderer rewrites
every build, so the next upload put the sentence back and nothing noticed for a day: eight of the ten cards withdrawn on
9 December were printing position sentences again on 10 December. fairvalue/headline_withdrawn.json is the record; this
gate makes it binding. It never edits a card - it fails, and the repair is to re-run the renderer with the withdrawal
in force.

Exit 1 if any withdrawn code carries a headline. Nothing here writes.
"""
import json
import os
import sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
LOG = os.path.join(root, 'fairvalue/headline_withdrawn.json')
PB = os.path.join(root, 'studies_rest/studies_rest/pb')

if not os.path.exists(LOG):
    print('withdrawal gate: no fairvalue/headline_withdrawn.json, nothing to enforce')
    sys.exit(0)

rows = json.load(open(LOG, encoding='utf-8')).get('withdrawn') or []
printing, withheld, missing = [], [], []
for r in rows:
    code = str(r.get('code') or '').upper()
    if not code:
        continue
    f = os.path.join(PB, code + '.json')
    if not os.path.exists(f):
        missing.append(code)
        continue
    card = json.load(open(f, encoding='utf-8'))
    text = str(card.get('headline_ar') or '').strip()
    if text:
        printing.append((code, r, text))
    else:
        withheld.append(code)

for code, r, text in printing:
    print('FAIL %s: withdrawn %s (%s) and the card prints a position sentence again: %s'
          % (code, r.get('withdrawn_on') or r.get('card_date') or 'date not recorded',
             r.get('reason') or 'reason not recorded', text[:160]))
print('withdrawal gate: %d withdrawn row(s), %d still withheld, %d printing again%s'
      % (len(rows), len(withheld), len(printing),
         (', %d with no card file' % len(missing)) if missing else ''))
sys.exit(1 if printing else 0)
