#!/usr/bin/env python3
"""After-close opportunities block (home). Input: opportunities_picks.json from the scan (code, grade, size range, stop, nothing else).
Every number the app shows (close, day change, averages, volume ratio, traded value, stop distance) is computed here from store/CODE.json,
so the block reads the same data layer as every stock page. Exits non-zero (nothing written) on any illogical or unverifiable row.
Usage: python3 scripts/build_opportunities.py [picks.json] [out.json]"""
import json, sys, os, re
picks_path = sys.argv[1] if len(sys.argv) > 1 else 'opportunities_picks.json'
out_path = sys.argv[2] if len(sys.argv) > 2 else 'opportunities.json'
P = json.load(open(picks_path))
REMOVED = set(re.search(r"new Set\('([^']*)'", open('removedCodes.ts').read()).group(1).split())
GRADES = {'strong': 0, 'medium': 1, 'weak': 2}
MAX_STOP_PCT = 10.0
SIZE_OK = {'strong': (8, 15), 'medium': (5, 8), 'weak': (2, 3)}  # the scan's own grade->size bands; anything else is rejected
errs = []
FETCHED = []

def stats(code):
    d = json.load(open(f'store/{code}.json'))
    b = d['bars']
    if d.get('status') != 'normal' or len(b) < 52: raise ValueError('store row not normal or history short')
    if b[-1][0] != P['session_date']: raise ValueError('store last bar %s is not session %s' % (b[-1][0], P['session_date']))
    tv = [g for g in d.get('segments', []) if g.get('source') == 'TradingView']
    if not tv or tv[-1].get('to') != P['session_date'] or tv[-1].get('volume_final') is not True: raise ValueError('close is not the FINAL TradingView close (volume_final) of the session')
    FETCHED.append(tv[-1]['fetched_at'])
    cl = [x[4] for x in b]; v = [x[5] for x in b]
    sma = lambda n: sum(cl[-n:]) / n
    name = d.get('name') or ''
    if not name or name.upper() == code or re.fullmatch(r'[A-Za-z0-9 ]+', name): raise ValueError('no Arabic name in the store')
    return dict(name=name, close=cl[-1], chg=100 * (cl[-1] / cl[-2] - 1), sma20=sma(20), sma50=sma(50),
                rv=v[-1] / (sum(v[-21:-1]) / 20), val_m=v[-1] * cl[-1] / 1e6)

items, notes = [], []
for p in P['picks']:
    c = p['code']
    try:
        if c in REMOVED: raise ValueError('removed code')
        g = p['grade']; lo, hi = p['size_pct']
        if g not in GRADES: raise ValueError('bad grade')
        if (lo, hi) != SIZE_OK[g]: raise ValueError('size %s-%s does not match grade %s' % (lo, hi, g))
        s = stats(c); stop = float(p['stop'])
        if not (0 < stop < s['close']): raise ValueError('stop not below close')
        dist = 100 * (1 - stop / s['close'])
        if dist > MAX_STOP_PCT: raise ValueError('stop %.1f%% away, over %.0f%%' % (dist, MAX_STOP_PCT))
        items.append(dict(code=c, name_ar=s['name'], grade=g, size_pct=[lo, hi], close=round(s['close'], 3), chg_pct=round(s['chg'], 2),
                          stop=stop, stop_dist_pct=round(dist, 1), above_sma20=s['close'] > s['sma20'], above_sma50=s['close'] > s['sma50'],
                          sma50=round(s['sma50'], 3), vol_ratio=round(s['rv'], 1), value_m=round(s['val_m'])))
    except Exception as e:
        errs.append(f'{c}: {e}')
for n in P.get('notes', []):
    c = n['code']
    try:
        s = stats(c)
        if s['chg'] <= -1.5 and s['rv'] >= 2: kind = 'drop_volume'
        elif s['chg'] <= -3: kind = 'drop'
        else: raise ValueError('move too small to mention')
        notes.append(dict(code=c, name_ar=s['name'], kind=kind, chg_pct=round(s['chg'], 2), vol_ratio=round(s['rv'], 1)))
    except Exception as e:
        errs.append(f'note {c}: {e}')
if errs:
    print('REJECTED:\n ' + '\n '.join(errs)); sys.exit(1)
items.sort(key=lambda x: GRADES[x['grade']])
json.dump(dict(session_date=P['session_date'], as_of=max(FETCHED), source='TradingView (متأخر 15 دقيقة)', items=items, notes=notes), open(out_path, 'w'), ensure_ascii=False, indent=1)
print('ok', len(items), 'items', len(notes), 'notes')
