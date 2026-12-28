"""Report every card whose price is not the latest close in the store. Report only: it never fails a build.

A card's price is written by the repricing plan (fairvalue/ranges.json -> scripts/pb_reprice.py), and
scripts/ranges_reprice.py only fills the plan's price for rows that are computed and not withheld. A card
with no range, or with a base the model cannot compute, therefore keeps whatever price it last had: the
price stops moving because the range stopped existing, which is not a reason to freeze a price.

Prints one line per card that is behind, then a count. Exit code is 1 when any card that HAS store bars is
behind the latest store close, and 0 otherwise. Cards with no store bars (a data gap, nothing to compare with)
and a store that is itself a session behind (a store lag, not a card fault) never change the exit code.
"""
import glob, json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
cards = sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')))
behind, nodata, same, storelag = [], [], 0, []
for f in cards:
    d = json.load(open(f, encoding='utf8'))
    code = os.path.basename(f)[:-5]
    sp = os.path.join(root, 'store/%s.json' % code)
    bars = (json.load(open(sp, encoding='utf8')).get('bars') or []) if os.path.exists(sp) else []
    if not bars:
        nodata.append(code)
        continue
    last = bars[-1]
    ldate, lclose = str(last[0]), last[4]
    storelag.append((code, ldate))
    cdate = str(d.get('price_date') or '')
    if cdate == ldate:
        same += 1
        continue
    behind.append((code, cdate, ldate, d.get('price'), lclose, 'no range' if d.get('range') is None else 'range'))

print('price freshness: %d cards, %d on their own store close, %d cards behind their own store, %d with no store bars'
      % (len(cards), same, len(behind), len(nodata)))
for code, cdate, ldate, cprice, lclose, why in behind:
    print('  BEHIND %-6s card %s (%s) latest store %s (%s) %s' % (code, cdate or 'none', cprice, ldate, lclose, why))
if nodata:
    print('  NO STORE BARS: ' + ' '.join(nodata))
# a card cannot be behind its own store, so a store that stopped extending hides a frozen price: compare the
# store files with each other, not only with their card
newest = max([d for _, d in storelag], default='')
lag = sorted([x for x in storelag if x[1] < newest])
# A LAGGING STORE IS EXCUSED ONLY WHEN ITS OWN RECORD SAYS WHY AND THE PAGE PRINTS IT (main, 28 December 2026). The
# rule and the module are the same ones close-build's 6c uses, so the two gates cannot drift apart and leave one of
# them switched off later. No record, no excuse: a code behind the newest session with nothing recorded fails this
# gate now, where until today it was only printed. That is the half of the rule that makes it a gate.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import continuity_excuse as CE
excused, unexplained = CE.split(root, [c for c, _ in lag])
if lag:
    print('  STORE LAGGING the newest session, not a card fault: ' + ', '.join("%s's store ends %s" % (c, d) for c, d in lag))
    CE.report(excused, unexplained)
# hard gate: a card behind its own store fails, and so does a store behind the newest session with nothing recorded
sys.exit(1 if (behind or unexplained) else 0)
