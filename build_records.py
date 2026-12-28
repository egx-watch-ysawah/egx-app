"""Rebuild records.csv from the app's own flow files, so the ledger and the app cannot disagree.

Fires are the A+B+C dates in the repo's flow_combo_<CODE>.json files, restricted to sessions from the tab's 26 November
2026 launch, deduped the way the app dedupes (no re-fire within five sessions). Nothing here reads a hand-kept list.

Fire closes are the app's own store bars: that is the number the signal was computed on. The fifth-session close is
taken from stockanalysis.com, named on every row, because the standing rule is that an outcome close needs a source
outside the app. The EGX30 level for each session is the investing.com history cross-checked against the app's own
scanner; investing.com stays a check, never a dependency of the app.

Usage: python3 build_records.py <repo> [outdir]
Writes records.csv. Run score.py after it to rebuild the card.
"""
import collections, csv, json, glob, os, sys

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/tmp/syncfix')
out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
LAUNCH = '2026-11-26'

# EGX30 closes, investing.com history checked against the app's scanner on every session it printed (see register.md)
IDX = {
    '2026-11-26': 50311.78, '2026-11-29': 50747.00, '2026-11-30': 51151.77, '2026-12-01': 51439.54,
    '2026-12-02': 51108.51, '2026-12-03': 50909.88, '2026-12-06': 50810.82, '2026-12-07': 51325.31,
    '2026-12-08': 51230.14, '2026-12-09': 50947.51, '2026-12-10': 50725.20,
    # The five sessions the December fires mature at. Without them a row that has its outside close still cannot get a
    # benchmark, so it would stay pending for want of the index rather than for want of the price.
    '2026-12-13': 50116.52, '2026-12-14': 49667.14, '2026-12-15': 49651.46, '2026-12-17': 50029.36,
    '2026-12-21': 50414.01,
}
# the fifth session after each fire session, and the outside close read for it: (close, source, note)
H5 = {
    '2026-11-26': ('2026-12-03', {
        'ACGC': (13.54, 'stockanalysis.com'),
        'HRHO': (26.70, 'stockanalysis.com'),
        'LCSW': (40.00, 'stockanalysis.com + egyptgazette citing EGX'),
        'VLMRA': (24.85, 'stockanalysis.com'),
    }),
    '2026-11-29': ('2026-12-06', {
        'ELKA': (1.42, 'stockanalysis.com'),
        'ORHD': (11.00, 'stockanalysis.com'),
    }),
    '2026-11-30': ('2026-12-07', {
        'ADIB': (47.70, 'stockanalysis.com + firstbankeg.com'),
        'ASCM': (55.00, 'stockanalysis.com'),
        'DAPH': (86.51, 'stockanalysis.com'),
        'EFID': (20.80, 'stockanalysis.com'),
        'FWRY': (18.50, 'stockanalysis.com'),
        'HDBK': (100.39, 'stockanalysis.com'),
        'ISMA': (20.61, 'stockanalysis.com'),
        'MOED': (0.516, 'stockanalysis.com statistics page'),
        'OBRI': (22.63, 'stockanalysis.com'),
        'RAYA': (6.41, 'stockanalysis.com'),
        'TMGH': (89.89, 'stockanalysis.com (investing.com prints 88.30, still a hit)'),
    }),
    '2026-12-01': ('2026-12-08', {
        'AIFI': (2.61, 'stockanalysis.com as ALRA'),
        'CSAG': (35.00, 'stockanalysis.com quote page'),
    }),
    '2026-12-02': ('2026-12-09', {
        'ICFC': (29.10, 'stockanalysis.com'),
        'IEEC': (0.67, 'stockanalysis.com'),
        'OCDI': (24.98, 'stockanalysis.com'),
    }),
}
PENDING_H5 = {
    '2026-12-06': '2026-12-13', '2026-12-07': '2026-12-14', '2026-12-08': '2026-12-15', '2026-12-10': '2026-12-17',
    '2026-12-14': '2026-12-21',
    # THE SIX FIRES AFTER 14 DECEMBER (28 December 2026). Without an entry here the writer marks the row pending and
    # writes 'matures None close', and the card then prints a maturity date of None: a sentence that says nothing, on the
    # one line whose job is to say when the count will move. Each date is the fifth trading session after its fire, from
    # the same calendar the store uses (egx_holidays.json, Sunday to Thursday).
    '2026-12-21': '2026-12-28',   # ETRS, matures at today's close
    '2026-12-22': '2026-12-29',   # COSG, KABO, NCCW
    '2026-12-27': '2027-01-03',   # BONY, ELEC
}
# One fire the app's own files disagree about: VLMRA's flow_combo lists 2026-11-26 as an A+B+C day, and the publisher's
# rebuild from the same files does not carry it. Kept, flagged, and reported as a dispute rather than silently dropped.
DISPUTED = {('2026-11-26', 'VLMRA')}

# FIVE SESSIONS THE LEDGER WAS NEVER GIVEN AN OUTSIDE CLOSE FOR (24 December 2026). The eleven rows below were produced
# by this writer from the flow files the whole time and marked pending, not missing: H5 had no entry for their fire
# session, so there was no fifth-session close it could name a source for. The closes are the reviewer's, scored from
# stockanalysis.com like every entry above, and the two notes carried in the source string are the two disagreements
# that were reported with them: ASPI's store bar is 0.303 against 0.30 printed (rounding, still a miss), and CIEB's
# store bar says 23.13 for the session stockanalysis prints 22.89 for (about 1 per cent, still a miss either way).
H5.update({
    '2026-12-06': ('2026-12-13', {
        'AIH': (0.79, 'stockanalysis.com'),
        'ASPI': (0.30, 'stockanalysis.com (the store bar is 0.303 for the same session: rounding, still a miss)'),
        'MPCO': (2.21, 'stockanalysis.com'),
        'SCEM': (88.45, 'stockanalysis.com'),
    }),
    '2026-12-07': ('2026-12-14', {
        'HRHO': (24.41, 'stockanalysis.com'),
        'MPRC': (29.96, 'stockanalysis.com'),
    }),
    '2026-12-08': ('2026-12-15', {
        'CIEB': (22.89, 'stockanalysis.com (the store bar says 23.13 for the same session: about 1 per cent, and still a '
                        'miss at -3.26% against -3.08%)'),
    }),
    '2026-12-10': ('2026-12-17', {
        'CSAG': (33.47, 'stockanalysis.com'),
        'ETRS': (11.14, 'stockanalysis.com'),
        'ZEOT': (12.86, 'stockanalysis.com'),
    }),
    '2026-12-14': ('2026-12-21', {
        'AIFI': (2.80, 'stockanalysis.com'),
    }),
})

# A FIRE CLOSE THE STORE CANNOT SUPPORT. MPRC's store series stops at 10 December and its 7 December bar is the
# double-adjusted print (39.12), so a return computed off it would be about -23 per cent where the reviewer's -9.13 is
# right. The override carries its close, the date it was added, and its reason, and it is checked for liveness below:
# an override naming a fire the ledger does not carry is a stale row pretending to be a decision.
FIRE_OVERRIDE = {
    ('2026-12-07', 'MPRC'): (32.97, '2026-12-24',
                             "store series stops at 10 December; fire close from the outside source at 32.97; the "
                             "store's 7 December bar 39.12 is the double-adjusted print"),
}

# ---- the session calendar, from the app's store ----
sess = set()
for p in glob.glob(os.path.join(repo, 'store', '*.json')):
    if p.endswith('index.json'):
        continue
    d = json.load(open(p, encoding='utf-8'))
    for b in d.get('bars') or []:
        sess.add(b[0])
sess = sorted(sess)
pos = {d: i for i, d in enumerate(sess)}


def fire_close(code, day):
    ov = FIRE_OVERRIDE.get((day, code))
    if ov:
        return ov[0]
    d = json.load(open(os.path.join(repo, 'store', code + '.json'), encoding='utf-8'))
    for b in d['bars']:
        if b[0] == day:
            return b[4]
    return None


# ---- fires from the flow_combo ABC lists ----
per_code = collections.defaultdict(list)
for p in sorted(glob.glob(os.path.join(repo, 'flow_combo_*.json'))):
    code = os.path.basename(p)[len('flow_combo_'):-5]
    d = json.load(open(p, encoding='utf-8'))
    for x in ((d.get('combos') or {}).get('ABC') or {}).get('dates') or []:
        if x >= LAUNCH:
            per_code[code].append(x)

fires = collections.defaultdict(list)
for code, ds in per_code.items():
    kept = []
    for x in sorted(set(ds)):
        if kept and x in pos and kept[-1] in pos and pos[x] - pos[kept[-1]] <= 5:
            continue
        kept.append(x)
    for x in kept:
        fires[x].append(code)

rows = []
for day in sorted(fires):
    for code in sorted(fires[day]):
        fc = fire_close(code, day)
        if (day, code) in DISPUTED:
            note = 'fire disputed: flow_combo lists this date, the publisher\'s rebuild from the same files does not'
        else:
            note = ''
        if day in H5:
            h5date, closes = H5[day]
            if code not in closes:
                raise SystemExit('no outside close recorded for %s %s (h5 %s)' % (code, day, h5date))
            close, src = closes[code]
            ret = (close / fc - 1) * 100 if fc else None
            bench = (IDX[h5date] / IDX[day] - 1) * 100
            hit = 1 if (ret is not None and ret > 0 and ret > bench) else 0
            rows.append([day, code, h5date, fc, close, round(ret, 2), round(bench, 2), hit, src, 'scored'])
        else:
            mat = PENDING_H5.get(day)
            rows.append([day, code, mat or '', fc, '-', '-', '-', '-', 'matures %s close' % mat, 'pending'])

_seen = {(r[0], r[1]) for r in rows}
_stale = sorted(k for k in FIRE_OVERRIDE if k not in _seen)
if _stale:
    raise SystemExit('stale fire override(s) name no row in the ledger: %s'
                     % ' '.join('%s %s' % k for k in _stale))

path = os.path.join(out, 'records.csv')
with open(path, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    # EXIT_SESSION IS THE COLUMN THE CARD'S DATE WAS MISSING (24 December 2026). score.py already reads it and
    # omits scored_through when no row carries it, so the home card printed the flow file's session beside a
    # score whose last scored exit was a session later. The writer knows the date - it is the h5 date it takes
    # the outside close from - so it writes it, and the card's date becomes the last session actually scored.
    w.writerow(['session', 'symbol', 'exit_session', 'fire_close', 'close_h5', 'ret_h5', 'bench_ret_h5', 'hit',
                'source_h5', 'status'])
    w.writerows(rows)

scored = [r for r in rows if r[9] == 'scored']
hits = sum(1 for r in scored if r[7] == 1)
print('fires:', len(rows), '| scored:', len(scored), '| hits:', hits, '| pending:', len(rows) - len(scored))
for day in sorted(fires):
    print(' ', day, len(fires[day]), ' '.join(sorted(fires[day])))
print('wrote', path)
