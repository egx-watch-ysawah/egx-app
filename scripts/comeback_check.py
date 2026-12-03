#!/usr/bin/env python3
"""comeback_check.py DATE [--root .] [--out comeback_report.json]: daily read-only check of the 45 codes removed from the app universe (277 to 252 to 232, 1 Dec 2026).
One public TradingView chart request per code (tv_gap6.tv_rows, paced 1 s, same call as tv_close_fetch). Stops at the FIRST error that is not a plain 'symbol error' (block, 429, captcha, timeout): nothing is retried or worked around, the rows read so far are written and the exit code is 3.
A code is a CANDIDATE when its bar for DATE has volume >= min_volume (comeback_config.json, one value). Candidates are only listed: re-adding needs the stock's data files (studies were deleted) and a universe change, so it stays a reviewed package step.
Output: {date, min_volume, candidates:[{code, date, close, volume}], below_threshold:{code:{...}}, no_bar_today:[codes with data but no bar for DATE], no_symbol:[codes], stopped, status 'complete' or 'partial', partial true when the run stopped early (exit 3: the codes after 'stopped' were NOT checked)}."""
import argparse, datetime, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REMOVED_V4 = 'ALXD ANCC CID DCCC EEP EFAC EGS65101C015 EGS65621C012 EGS65861C014 EGS72L31C011 EGS73M81C012 EGWA ELAB ENPI GEOS HDST KNGC PMSC SINA TOUR YAYT EPPK GROV OCAP MLIC'.split()   # 25, universe v4
REMOVED_V5 = 'ACFR BIDI DEIN EGOTH GPPL GTEX ICLE MISR MITR MMHC NBCC NDRL NFCI NMIN POCO RTVC SAIB SEIGA SIEG SPHT'.split()   # 20, universe v5 to v7
REMOVED = REMOVED_V4 + REMOVED_V5
def classify(rows_by_code, date, min_volume, no_symbol):
    cand, below, nobar = [], {}, []
    for c, rows in sorted(rows_by_code.items()):
        b = next((r for r in rows if r['date'] == date), None)
        if not rows: continue
        if not b: nobar.append(c); continue
        o = {'code': c, 'date': date, 'close': b['close'], 'volume': b['volume']}
        (cand.append(o) if b['volume'] >= min_volume else below.__setitem__(c, o))
    return {'candidates': cand, 'below_threshold': below, 'no_bar_today': nobar, 'no_symbol': sorted(no_symbol)}
def main(root, date, out):
    import tv_gap6 as t
    cfg = json.load(open(os.path.join(root, 'comeback_config.json'), encoding='utf8')); mv = cfg['min_volume']
    assert isinstance(mv, int) and mv > 0
    rows, nosym, stopped = {}, [], None
    for c in REMOVED:
        try: rows[c] = t.tv_rows(c, 6)
        except RuntimeError as e:
            if 'symbol error' in str(e): nosym.append(c)
            else: stopped = {'code': c, 'error': str(e)}; break
        except Exception as e: stopped = {'code': c, 'error': repr(e)}; break
        time.sleep(1.0)
    rep = {'status': 'partial' if stopped else 'complete', 'partial': bool(stopped), 'date': date, 'min_volume': mv, 'checked': len(rows) + len(nosym), 'of': len(REMOVED), 'stopped': stopped}
    rep.update(classify(rows, date, mv, [c for c in nosym] + [c for c, r in rows.items() if not r]))
    json.dump(rep, open(out, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in rep.items()}, ensure_ascii=False)); sys.exit(3 if stopped else 0)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.'); ap.add_argument('--out', default='comeback_report.json'); a = ap.parse_args()
    main(os.path.abspath(a.root), a.date, a.out)
