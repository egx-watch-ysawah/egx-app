#!/usr/bin/env python3
"""close_build_check.py DATE [--root .]: after-close build checks. Prints counts; exit 1 on any failure.
1. store/session_extend_report.json is for DATE; extended / (extended + not held and not a plain 'no row' exclusion) >= 90 percent and at least 100 codes.
2. Every store index row that has a price is dated DATE, or its code is in the report's excluded list (held codes, no row, move not reconciled), or it keeps an older date
   because it had no TradingView segment (Starta-only codes); no row is dated after DATE.
3. Every code extended today has a last TradingView segment with volume_final true when fetched at or after 15:30 Cairo (final_close_rule.py), and none is marked final earlier.
4. ranges.json has no price_provisional true on a final close; price_unconfirmed rows carry direction_withheld when computed and not withheld.
5. flow_signal.json either carries the session DATE, or carries a session and is PAUSED behind it (reported, not a failure -
   the same ruling as signals_gen's guard, 24 December 2026); a flow file with no session stamp at all fails.
   Slim rows agree with ranges.json on price_provisional / price_unconfirmed.
6. UTOP pb price equals the store close on its own price_date.
7. docs/GATE_SORT.md still matches the gates: gate_sort_gen.py --check exits 0 (23 December 2026).
Counts printed: official (Starta bar for DATE) / TradingView final / TradingView not final / held / no bars / total."""
import argparse, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final
from store_extend_session import HELD
def settle_failures(J, date):
    """The intraday files must not carry an in-session reading for the session being closed. Step 4a settles them; this
    is the same assertion the full check makes, in a form the settle step can run on its own straight after it writes."""
    b = []
    for fn, key, val in (('signals_prelim.json', 'settled', True), ('signals_votes_intraday.json', 'as_of_close', date)):   # no intraday reading left after the close
        o = J(fn)
        if o.get('session_date') == date and o.get(key) != val: b.append('%s is still the intraday file (%s is %s)' % (fn, key, o.get(key)))
    # The same file, the same rule as the loop above: only the session being closed is judged. Without the date condition
    # this line failed any late close of an older session once signals_prelim.json had moved on to the next one - the
    # entries it found were the NEW session's, not leftovers (21 Dec 2026, C1: a close of 2026-12-20 failed while the
    # file already carried 2026-12-21). Entries for the session being closed are still a failure; entries for a later
    # session are that session's business.
    _p = J('signals_prelim.json')
    if _p.get('session_date') == date and _p.get('entries'): b.append('signals_prelim.json still lists preliminary sparks after the close')
    return b


def main(root, date, store_only=False, settle_only=False):
    J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8')); bad = []
    if settle_only:
        # STEP 4a RUNS THIS IMMEDIATELY AFTER IT SETTLES (24 December 2026, main). A settle that is called and does not
        # take is the failure the 23 December close hid for seventeen hours: the step never ran, and the files still
        # carried in-session readings the next morning. So the settle reports what it wrote, not that it was asked to.
        b = settle_failures(J, date)
        for fn in ('signals_prelim.json', 'signals_votes_intraday.json'):
            sd = J(fn).get('session_date')
            if sd != date: print('NOTE %s is on session %s, not %s: nothing of this session was there to settle' % (fn, sd, date))
        if b: print('FAIL', len(b), b); sys.exit(1)
        print('settle-only ok: the intraday files carry no in-session reading for %s' % date)
        return
    rep = J('store/session_extend_report.json'); I = J('store/index.json')['rows']; man = J('store/manifest.json')['rows']; R = J('fairvalue/ranges.json')
    if rep.get('date') != date: bad.append('session_extend_report is for %s, not %s' % (rep.get('date'), date))
    ext, exc = rep.get('extended', {}), rep.get('excluded', {})
    held = sorted(set(c for c, why in exc.items() if why in ('old_close_hold', 'close_unconfirmed')) | {c for c in HELD if c in I and (I[c].get('date') or '') < date})
    pool = len(ext) + len([c for c, why in exc.items() if c not in held and not why.startswith('no row') and not why.startswith('no TradingView row') and not why.startswith('already has')])
    if len(ext) < 100 or (pool and len(ext) / pool < 0.9): bad.append('only %d of %d codes extended' % (len(ext), pool))
    nofin = nonfin = starta = 0
    for r in man:
        c = r['code']
        if r['status'] == 'none': continue
        d = (I.get(c) or {}).get('date')
        if d and d > date: bad.append('%s dated %s after %s' % (c, d, date))
        if c in ext:
            f = J('store/%s.json' % c); s = f['segments'][-1]
            if s['source'] != 'TradingView' or s.get('to') != date or s.get('volume_final') is not is_final(s.get('fetched_at'), date): bad.append('%s last segment not as the final-close rule says' % c)
            elif s['volume_final']: nofin += 1
            else: nonfin += 1
        elif d == date and r['segments'][-1]['source'] != 'TradingView': starta += 1
        elif d != date and c not in exc and r['segments'][-1]['source'] == 'TradingView': bad.append('%s is on %s with a TradingView segment and no exclusion reason' % (c, d))
    prov = [c for c, r in R['rows'].items() if r.get('price_provisional') is True and (I.get(c) or {}).get('date') == date and c in ext and (J('store/%s.json' % c)['segments'][-1].get('volume_final') is True)]
    if prov: bad.append('price_provisional true on a final close: %s' % prov[:8])
    for c, r in R['rows'].items():
        if r.get('price_unconfirmed') is True and r.get('computed') and not r.get('withheld') and r.get('direction_withheld') is not True: bad.append('%s unconfirmed without direction_withheld' % c)
    fs = J('flow_signal.json')
    _fs_sess = str(fs.get('session') or '')
    if not store_only:
        # A PAUSED FLOW IS NOT A FAILED CHECK (24 December 2026). signals_gen's guard learned this the same morning: a flow
        # file that names its session and sits behind is a pause whose date the page prints («موقوفة»), because the source
        # behind it stopped answering. A check that keeps failing on a state we have declared correct is the fault this
        # file exists to catch, not to repeat - and it would hold a green run and a red check on the same fact at once.
        # What is still a failure: a flow file with no session at all, which cannot even say what it holds.
        if not _fs_sess:
            bad.append('flow_signal.json carries no session at all, so the flow part cannot be reported as paused: it says nothing')
        elif _fs_sess != date:
            print('flow paused: flow_signal.json session %s is behind %s; the signals tab reports the pause and its date, '
                  'and this is not a failure. A flow file with no session stamp is.' % (_fs_sess, date))
    S = J('fairvalue/ranges_slim.json')['rows'] if not store_only else {}
    for c, s in S.items():
        for k in ('price_provisional', 'price_unconfirmed'):
            if (c in R['rows']) and (s.get(k) or False) != (R['rows'][c].get(k) or False): bad.append('slim %s %s differs from ranges.json' % (c, k)); break
    try:
        u = J('studies_rest/studies_rest/pb/UTOP.json'); f = J('store/UTOP.json'); bar = [b for b in f['bars'] if b[0] == u['price_date']]
        if not bar or abs(bar[0][4] - u['price']) > 1e-9: bad.append('UTOP pb price %s is not the store close on %s' % (u.get('price'), u.get('price_date')))
    except FileNotFoundError: pass
    # STORE-ONLY: the closes commit on their own gate. What this mode did NOT look at is printed rather than dropped,
    # and step 6 runs the whole file after the store is committed, so nothing is unchecked - it is only ordered after
    # the closes. A derived artifact being a session behind must not hold the closes a reader can already see
    # (main, 21 Dec 2026: the store commits on its own gate and is not held by a derived artifact).
    if store_only:
        if bad: print('FAIL', len(bad), bad[:12]); sys.exit(1)
        print('store-only checks ok: the store rows, the session report, the volume_final rule and the UTOP pb price. '
              'NOT checked here: the flow session, the slim agreement, the signals block and the card files - step 6 runs them.')
        return
    sg = J('signals_tab.json'); lg = J('signals_live_ledger.json')   # 7. the spark (شرارة) tab and ledger are built on the same session, with no partial or held-back session left over
    if (sg.get('build') or {}).get('as_of_close') != date: bad.append('signals_tab as_of_close %s != %s' % ((sg.get('build') or {}).get('as_of_close'), date))
    if lg.get('processed_through') != date or lg.get('official_through') != date: bad.append('signals ledger processed_through %s / official_through %s != %s' % (lg.get('processed_through'), lg.get('official_through'), date))
    if lg.get('held_back') or lg.get('partial_sessions'): bad.append('signals ledger still has a held-back or partial session')
    bad.extend(settle_failures(J, date))
    if J('signals_tab.json').get('build', {}).get('flow', {}).get('source', '').find('volume not final') >= 0 and not any(((J('flow_signal.json').get('stocks') or {}).get(c) or {}).get('volumeFinal') is False for c in (J('flow_signal.json').get('stocks') or {})): bad.append('signals_tab says flow volume is not final but flow_signal marks it final')
    try:   # 8. the index level was read after 15:30 Cairo on DATE (a warning only: one failed read of the index must not stop the whole close build)
        e = J('egx30_level.json'); from final_close_rule import is_final as _f
        if e.get('session_date') != date or not _f(e.get('fetched_at_utc'), date): print('WARN egx30_level.json was not read after 15:30 on %s (session %s, fetched %s): the home page keeps showing a pre-close index' % (date, e.get('session_date'), e.get('fetched_at_utc')))
    except FileNotFoundError: print('WARN egx30_level.json missing')
    try:   # 9. stocks enabled for the peer reprice (fairvalue/peer_reprice_codes.json): peer multiples should be dated on the session (a warning only: a card skips itself when its rules are not met)
        _P = J('fairvalue/peer_reprice_codes.json')['codes']
        _r = J('fairvalue/ranges.json')['rows']
        for _c in _P:
            if (_r.get(_c) or {}).get('mult_date') != date: print('WARN peer reprice %s: peer multiples are dated %s, not %s (the step was skipped or failed)' % (_c, (_r.get(_c) or {}).get('mult_date'), date))
    except Exception as _e: print('WARN peer reprice check could not run: %s' % _e)
    counts = {'date': date, 'official_starta': starta, 'tradingview_final': nofin, 'tradingview_not_final': nonfin, 'held': len(held), 'excluded_other': len([c for c in exc if c not in held]), 'no_bars': len([r for r in man if r['status'] == 'none']), 'total': len(man)}
    print(json.dumps(counts, ensure_ascii=False)); print('excluded:', json.dumps(exc, ensure_ascii=False)[:1500])

    # No no_range card may carry lines_ar or confidence_ar with an empty headline_ar: that combination
    # skips the full card and lands on the one-line branch, which prints the reason and silently drops
    # both (ROTO, 8 Dec 2026). Data fault, so it fails the build rather than warning.
    pbd = os.path.join(root, 'studies_rest/studies_rest/pb')
    if os.path.isdir(pbd):
        for fn in sorted(os.listdir(pbd)):
            if not fn.endswith('.json'):
                continue
            try:
                c = json.load(open(os.path.join(pbd, fn), encoding='utf8'))
            except Exception:
                continue
            if c.get('status') != 'no_range' or (c.get('headline_ar') or '').strip():
                continue
            has_lines = isinstance(c.get('lines_ar'), list) and len(c['lines_ar']) > 0
            has_conf = bool((c.get('confidence_ar') or '').strip())
            if has_lines or has_conf:
                bad.append('%s is no_range with an empty headline but lines/confidence the card drops' % fn[:-5])

    # 7. The gate table is generated from the gates, and --check fails on drift. The doc is what a person reads to
    # decide whether a gate blocks the build, so a table that has drifted is a wrong instruction rather than a stale
    # note: it would say "blocks" about a gate that only reports, which is the shape that cost us three faults today.
    gs = subprocess.run([sys.executable, os.path.join(root, 'scripts/gate_sort_gen.py'), '--check'],
                        cwd=root, capture_output=True, text=True)
    if gs.returncode != 0:
        tail = (gs.stdout or gs.stderr or '').strip().splitlines()
        bad.append('docs/GATE_SORT.md has drifted from the gates: %s' %
                   (tail[-1][:200] if tail else 'gate_sort_gen --check exited %d' % gs.returncode))

    if bad: print('FAIL', len(bad), bad[:12]); sys.exit(1)
    print('close-build checks ok')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.')
    ap.add_argument('--store-only', action='store_true', help='the store gate only: the analysis checks run after the store commit')
    ap.add_argument('--settle-only', action='store_true', help='the intraday settle assertions only: step 4a runs this straight after it settles')
    a = ap.parse_args(); main(os.path.abspath(a.root), a.date, a.store_only, a.settle_only)
