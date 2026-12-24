#!/usr/bin/env python3
"""test_engine_date_guard.py: the sources[].date writer re-stamps only when the card's OWN price session moved.

Rebuilt 24 December 2026 to name no code and no date. The previous version was written around one card and two literal
sessions (the live case from git history that produced the guard: a batch re-stamped a card's source to a newer session
while its price stayed pinned to an older one), so it stopped testing the guard the moment that card's own dates moved -
which they have. This version picks its subject from the tree at run time and constructs the two states instead:

  A. PINNED: the card's price session sits on the session its peer-multiples source row names, while the peer scan has
     moved on. The reprice must move as_of to the peer session and leave the source row's date and label alone. A writer
     that re-stamps here is telling the reader the multiples were re-read at a close the card never took.
  B. MOVED: the same card with its price session advanced to the peer session. Now the source row must be re-stamped:
     the guard blocks a stale re-stamp, not a real one.

The subject is the first card in fairvalue/peer_reprice_codes.json whose card carries a peer-multiples source row, so the
fixture follows the data instead of a list. If no such card exists the suite fails with that reason rather than passing
on nothing.

Run: python3 test_engine_date_guard.py ROOT
"""
import importlib.util, io, json, os, subprocess, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
_OUT = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')   # kept alive for the module run
sys.stdout = _OUT
PEER_TAG = 'ومضاعفات'      # the peer-multiples source row, by the label the writer itself matches on


def jload(p):
    return json.load(open(p, encoding='utf-8'))


def candidates():
    """Every reprice code whose card carries a peer-multiples source row: the shape the guard acts on."""
    out = []
    codes = jload(os.path.join(SRC, 'fairvalue/peer_reprice_codes.json'))['codes']
    for c in codes:
        p = os.path.join(SRC, 'studies_rest/studies_rest/pb/%s.json' % c)
        if not os.path.exists(p):
            continue
        d = jload(p)
        rows = [s for s in (d.get('sources') or []) if isinstance(s, dict) and PEER_TAG in (s.get('label') or '')]
        if rows and isinstance(rows[0].get('date'), str):
            out.append((c, rows[0]['date'], rows[0].get('label') or ''))
    return out


CANDS = candidates()
if not CANDS:
    print('FAIL no card in fairvalue/peer_reprice_codes.json carries a peer-multiples source row: the fixture has no subject')
    print('---'); print('FAILURES: 1'); sys.exit(1)


def setup(tmp, code, price_date, as_of):
    # cp -r, not shutil.copytree: a local checkout can carry a dangling node_modules symlink that copytree refuses
    subprocess.check_call(['bash', '-c', 'rm -rf %s && cp -r %s %s' % (tmp, SRC, tmp)])
    cfp = os.path.join(tmp, 'fairvalue/peer_reprice_codes.json')
    cf = jload(cfp); cf['codes'] = [code]      # scoped to the subject for speed; the other keys are preserved
    json.dump(cf, open(cfp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    p = os.path.join(tmp, 'studies_rest/studies_rest/pb/%s.json' % code)
    pb = jload(p)
    pb['price_date'] = price_date
    pb['as_of'] = as_of        # the writer block is reached only when as_of equals the source row's date
    json.dump(pb, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(p, 'a', encoding='utf-8').write('\n')


def run(tmp, code):
    spec = importlib.util.spec_from_file_location('eng', os.path.join(SRC, 'scripts/pilot_peer_reprice.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    rep = m.run(tmp, dry=False)
    pb = jload(os.path.join(tmp, 'studies_rest/studies_rest/pb/%s.json' % code))
    rows = [s for s in (pb.get('sources') or []) if isinstance(s, dict) and PEER_TAG in (s.get('label') or '')]
    return rep, pb, rows


fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: ' + str(detail)))
    if not ok:
        fails.append(name)


# A. the card's price is pinned on the session its source row names, and the peer scan has moved past it.
# The subject is the first candidate the reprice actually converts: a code its parser skips never reaches the writer,
# so it cannot test the guard. Tried in file order, at most eight, and every skip is reported if none converts.
CODE = ROW_DATE = ROW_LABEL = None
repA = pbA = rowsA = None
skips = []
for c, rd, rl in CANDS[:8]:
    setup('/tmp/t46dgA', c, rd, rd)
    rep, pb, rows = run('/tmp/t46dgA', c)
    if 'before' in (rep.get(c) or {}):
        CODE, ROW_DATE, ROW_LABEL, repA, pbA, rowsA = c, rd, rl, rep, pb, rows
        break
    skips.append('%s: %s' % (c, rep.get(c)))
if not CODE:
    print('FAIL no candidate card reaches the writer (the reprice skipped all eight tried): ' + ' | '.join(skips))
    print('---'); print('FAILURES: 1'); sys.exit(1)
print('# subject %s, its peer-multiples source row is dated %s, chosen from %d candidates' % (CODE, ROW_DATE, len(CANDS)))
check('the reprice moved as_of off the source row date (the writer block was reached)',
      isinstance(pbA.get('as_of'), str) and pbA['as_of'] > ROW_DATE, [ROW_DATE, pbA.get('as_of')])
check('GUARD: a pinned-price card does not re-stamp its source row',
      len(rowsA) == 1 and rowsA[0].get('date') == ROW_DATE, [s.get('date') for s in rowsA])
check('the label is untouched while its date is', len(rowsA) == 1 and rowsA[0].get('label') == ROW_LABEL,
      (rowsA[0].get('label') if rowsA else None))
PEER_SESSION = pbA.get('as_of')

# B. control: the same card with its price advanced to the peer session must re-stamp
if isinstance(PEER_SESSION, str) and PEER_SESSION > ROW_DATE:
    setup('/tmp/t46dgB', CODE, PEER_SESSION, ROW_DATE)
    repB, pbB, rowsB = run('/tmp/t46dgB', CODE)
    check('%s converts in the moved state' % CODE, 'before' in (repB.get(CODE) or {}), repB.get(CODE))
    check('CONTROL: a moved-price card re-stamps its source row to the new session',
          len(rowsB) == 1 and rowsB[0].get('date') == PEER_SESSION, [s.get('date') for s in rowsB])
else:
    check('control state could be constructed (as_of moved forward in case A)', False, PEER_SESSION)

print('---')
print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
