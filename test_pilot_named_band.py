#!/usr/bin/env python3
"""test_pilot_named_band.py: the named-band branch in pilot_peer_reprice, in both directions.

The fault this covers is constructed, never waited for: a card whose stored range does not equal base x the band it
prints, which is the state 51 cards are in and which the pilot's own gate used to refuse (issue #107). The branch may
fire only for a code named in fairvalue/peer_reprice_codes.json, must record on the row that it adopted the band, and
must leave a card whose printed band does not reproduce from its peers refused.
"""
import json, os, shutil, sys, tempfile, importlib.util

ROOT = os.path.dirname(os.path.abspath(__file__))
fails = []
def t(name, ok, x=None):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + repr(x)))
    if not ok: fails.append(name)

def load_mod(root):
    spec = importlib.util.spec_from_file_location('ppr_' + str(abs(hash(root))), os.path.join(root, 'scripts/pilot_peer_reprice.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def ctx_for(m, root):
    P = lambda *a: os.path.join(root, *a)
    inp_top, _ = m.load(P('fairvalue/inputs.json')); rng, _ = m.load(P('fairvalue/ranges.json'))
    idx = json.load(open(P('store/index.json'), encoding='utf-8'))['rows']
    bv = json.load(open(P('fairvalue/pilot_peer_bvps.json'), encoding='utf-8'))
    nmf = P('fairvalue/peer_name_map.json')
    names = {k: v['code'] for k, v in json.load(open(nmf, encoding='utf-8'))['names'].items()} if os.path.exists(nmf) else {}
    return {'inp': inp_top['rows'], 'rng': rng, 'idx': idx, 'bv': bv, 'names': names}

def fresh(root):
    """A working copy of the tree, with MASR's stored range deliberately disagreeing with its printed band."""
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, 'repo')
    shutil.copytree(root, dst, ignore=shutil.ignore_patterns('node_modules', 'dist', '.git', '__pycache__', 'data.ts'))
    p = os.path.join(dst, 'studies_rest/studies_rest/pb/MASR.json')
    card = json.load(open(p, encoding='utf-8'))
    card['range'] = {k: round(v - 0.13, 2) for k, v in card['range'].items()}
    json.dump(card, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return dst, card

def set_codes(root, codes):
    p = os.path.join(root, 'fairvalue/peer_reprice_codes.json')
    d = json.load(open(p, encoding='utf-8')); d['band_adopt'] = codes
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

rootA, cardA = fresh(ROOT)
set_codes(rootA, ['MASR'])
mA = load_mod(rootA)
PlA = mA.plan(rootA, 'MASR', ctx_for(mA, rootA))
baseA = PlA['base']; nrA = PlA['nr']
wantA = {w: round(baseA * PlA['mu'][PlA['mk'][w]], 2) for w in ('low', 'base', 'high')}
t('A1 the named code is adopted, not refused', PlA.get('adopted') is not None, PlA.get('adopted'))
t('A2 the range becomes base x the printed band at all three points', nrA == wantA, (nrA, wantA, baseA))
t('A3 the row records the adoption with its base and the printed range it replaced',
  bool(PlA['adopted'] and PlA['adopted'].get('base') == baseA and PlA['adopted'].get('printed_range') == cardA['range']), PlA.get('adopted'))
t('A4 the adopted band is the band the card prints, not a new one', PlA['adopted']['band'] == {k: PlA['mu'][PlA['mk'][k]] for k in ('low', 'base', 'high')}, PlA['adopted']['band'])

rootB, cardB = fresh(ROOT)
set_codes(rootB, ['MASR'])
p = os.path.join(rootB, 'studies_rest/studies_rest/pb/MASR.json')
card = json.load(open(p, encoding='utf-8'))
card['multiples']['low'] = round(card['multiples']['low'] + 0.9, 2)
json.dump(card, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
mB = load_mod(rootB)
try:
    mB.plan(rootB, 'MASR', ctx_for(mB, rootB)); gotB = 'no refusal'
except Exception as e:
    gotB = str(e.args[0]) if e.args else type(e).__name__
t('B1 a printed band that does not reproduce from the peers is still refused', gotB.startswith('printed band does not reproduce'), gotB)

rootC, _ = fresh(ROOT)
set_codes(rootC, ['CCRS'])   # named in the pilot's scope, absent from band_adopt
mC = load_mod(rootC)
try:
    mC.plan(rootC, 'MASR', ctx_for(mC, rootC)); gotC = 'no refusal'
except Exception as e:
    gotC = str(e.args[0]) if e.args else type(e).__name__
t('C1 a code that is not named in band_adopt is not adopted', gotC == 'card range is not base x printed band', gotC)

for d in (rootA, rootB, rootC): shutil.rmtree(os.path.dirname(d), ignore_errors=True)
print('FAILED %d' % len(fails) if fails else 'all 6 checks passed')
sys.exit(1 if fails else 0)
