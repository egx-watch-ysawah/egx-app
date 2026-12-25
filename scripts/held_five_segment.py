#!/usr/bin/env python3
"""held_five_segment.py [--root .] --fetched ISO: one-off store completion for ISPH, ARCC, TAQA, OBRI, CIEB. Their store files stopped at 2026-11-26 because the five were on HOLD_OLD_CLOSE (nothing extended them), not because of a source fault.
Appends one TradingView segment per code with only the sessions whose close is confirmed by two sources: TradingView public chart (tv_gap6.tv_rows) and the stockanalysis.com history page, both read at the time given to --fetched (required: the tool refuses without it, and refuses a time before the 15:30 Cairo settlement of the last session it would append). 27 Nov was a Friday (no session).
Not stored (unconfirmed, flagged): OBRI 2026-12-01 and 2026-12-02 (stockanalysis not yet updated), CIEB 2026-11-29, 2026-12-01, 2026-12-02 (the two sources differ on the close). Bars are copied unchanged from TradingView; a bar is refused if its close differs from the second source.
Refreshes store/manifest.json for the five codes only. Then regenerate only these five index rows (node scripts/store_index.mjs, copy the five rows)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final
TV_BARS = {  # [date, open, high, low, close, volume] from TradingView
 'ISPH': [['2026-11-29',10.17,10.23,10.04,10.14,3155048],['2026-11-30',10.14,10.21,10.1,10.17,4264822],['2026-12-01',10.17,10.27,10.15,10.15,2406347],['2026-12-02',10.15,10.3,10.14,10.26,2731169]],
 'ARCC': [['2026-11-29',65.98,67.48,65.98,67.3,177510],['2026-11-30',67.3,67.84,66.53,67.15,260728],['2026-12-01',67.15,68.79,67.15,68.6,270802],['2026-12-02',68.6,69.5,67.8,67.88,402262]],
 'TAQA': [['2026-11-29',13.46,13.8,13.3,13.47,1258800],['2026-11-30',13.47,13.64,13.34,13.54,922805],['2026-12-01',13.54,13.9,13.54,13.62,661134],['2026-12-02',13.62,13.82,13.61,13.64,714852]],
 'OBRI': [['2026-11-29',21.12,24.2,21.12,23.54,1319949],['2026-11-30',23.54,24.8,22.91,24.68,883679]],
 'CIEB': [['2026-11-30',22.86,23.36,22.75,23.28,1223054]],
}
SA_CLOSE = {  # stockanalysis.com history closes, same dates
 'ISPH': {'2026-11-29':10.14,'2026-11-30':10.17,'2026-12-01':10.15,'2026-12-02':10.26},
 'ARCC': {'2026-11-29':67.30,'2026-11-30':67.15,'2026-12-01':68.60,'2026-12-02':67.88},
 'TAQA': {'2026-11-29':13.47,'2026-11-30':13.54,'2026-12-01':13.62,'2026-12-02':13.64},
 'OBRI': {'2026-11-29':23.54,'2026-11-30':24.68},
 'CIEB': {'2026-11-30':23.28},
}
SA_VOL = {'ISPH':{'2026-12-02':2731169},'ARCC':{'2026-12-02':402262},'TAQA':{'2026-12-02':714852},'OBRI':{'2026-11-30':883679},'CIEB':{'2026-11-30':1223054}}
TV = 'TradingView'; MAXMOVE = 0.12
# FETCHED is no longer a literal. It is the time the source's bars were taken, given on the command line, and the run
# refuses without it: a constant records when somebody typed the file, and a bar taken before 15:30 Cairo is not a close.
VIA = 'TradingView chart fetch (tv_gap6.tv_rows), close confirmed by stockanalysis.com history page'
NOTES = ['dividends_not_adjusted', 'adjustment_unverified_against_disclosure', 'closes_two_source_confirmed']
GAPS = {  # sessions left out because no second source confirms the close: explicit in the segment notes and in the extend report the close gate reads
 'OBRI': ('2026-12-01', '2026-12-02', 'unconfirmed sessions 2026-12-01 and 2026-12-02: TradingView only, stockanalysis not updated'),
 'CIEB': ('2026-11-29', '2026-12-02', 'unconfirmed sessions 2026-11-29, 2026-12-01 and 2026-12-02: TradingView and stockanalysis closes differ by 0.06 to 0.12'),
}
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
def ok(b):
    d, o, h, l, c, v = b
    return all(isinstance(x, (int, float)) and x == x for x in (o, h, l, c, v)) and 0 < l <= min(o, c) <= max(o, c) <= h and v > 0
def main(root, fetched=None):
    # THE TIME TEST COMES BEFORE ANY STORE FILE IS READ. A run that appends first and checks afterwards has already
    # written the bar it means to refuse.
    if not fetched:
        print('REFUSED: no --fetched time given. This tool appends source bars as a segment and must record when they were '
              'taken; a literal in the file is a guess about the settlement. Nothing was written.')
        return 2
    last_added = max(add[-1][0] for add in TV_BARS.values())
    if not is_final(fetched, last_added):
        print('REFUSED: --fetched %s is before the 15:30 Cairo settlement of %s, the last session this tool would append, '
              'so those bars are the last price traded and not closes. Nothing was written.' % (fetched, last_added))
        return 3
    FETCHED = fetched
    mp = os.path.join(root, 'store/manifest.json'); mraw = open(mp, encoding='utf8').read(); m = json.loads(mraw); assert dump(m) == mraw
    for c, add in TV_BARS.items():
        p = os.path.join(root, 'store/%s.json' % c); raw = open(p, encoding='utf8').read(); f = json.loads(raw)
        assert dump(f) == raw, c + ' not compact'
        if any(s['source'] == TV for s in f['segments']): print(c, 'already applied'); continue
        last = f['bars'][-1]; assert last[0] == '2026-11-26' and len(f['segments']) == 1 and f['segments'][0]['source'] == 'Starta Markets', c + ' unexpected state'
        prev = last[4]
        for b in add:
            assert ok(b), (c, b[0]); assert abs(b[4] / SA_CLOSE[c][b[0]] - 1) < 1e-9, (c, b[0], 'second source differs')
            assert abs(b[4] / prev - 1) <= MAXMOVE, (c, b[0], 'move'); prev = b[4]
        for d, v in SA_VOL[c].items(): assert [b for b in add if b[0] == d][0][5] == v
        bars = (f['bars'] + add)[-420:]
        notes = NOTES + (['gap_' + GAPS[c][0] + '_' + GAPS[c][1] + '_unconfirmed'] if c in GAPS else [])
        f['segments'][0]['from'] = bars[0][0]; f['segments'][0]['bars'] = len([b for b in bars if b[0] <= last[0]])
        f['segments'].append({'source': TV, 'from': add[0][0], 'to': add[-1][0], 'bars': len(add), 'as_of': add[-1][0], 'via': VIA, 'fetched_at': FETCHED, 'volume_final': is_final(FETCHED, add[-1][0]), 'notes': notes})
        f.update(bars=bars, as_of=add[-1][0], fetched_at=FETCHED, source='Starta Markets + ' + TV, notes=notes, bars_count=len(bars))
        open(p, 'w', encoding='utf8').write(dump(f))
        r = next(x for x in m['rows'] if x['code'] == c)
        r.update(source=f['source'], as_of=f['as_of'], bars=len(bars), notes=notes, segments=[{k: v for k, v in s.items() if k in ('source', 'from', 'to', 'bars', 'as_of')} for s in f['segments']])
        print(c, 'extended to', f['as_of'], 'bars', len(bars))
    open(mp, 'w', encoding='utf8').write(dump(m))
    rp = os.path.join(root, 'store/session_extend_report.json'); rraw = open(rp, encoding='utf8').read(); rep = json.loads(rraw); assert json.dumps(rep, ensure_ascii=False, indent=1) == rraw, 'report format'
    for c, g in GAPS.items(): rep['excluded'][c] = g[2]
    rep['excluded'] = dict(sorted(rep['excluded'].items())); rep['excluded_count'] = len(rep['excluded'])
    open(rp, 'w', encoding='utf8').write(json.dumps(rep, ensure_ascii=False, indent=1))
if __name__ == '__main__':
    args = sys.argv[1:]
    root = os.path.abspath(args[args.index('--root') + 1]) if '--root' in args else os.getcwd()
    fetched = args[args.index('--fetched') + 1] if '--fetched' in args else None
    sys.exit(main(root, fetched) or 0)
