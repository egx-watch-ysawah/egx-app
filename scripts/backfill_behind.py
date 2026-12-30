#!/usr/bin/env python3
"""backfill_behind.py SESSION: what each code behind the store needs, and which ones a person must look at first.

Every code whose store ends before SESSION is behind by a run of sessions, not by one. The repair walks a code one session
at a time and refuses to bridge a hole, so a code ten sessions back needs the sessions between to be fetched and each one
to reconcile against the one before it. This script answers, per code, three questions in order and writes nothing:

  1. HOW FAR BEHIND, and is it bounded. A gap longer than MAX_GAP sessions is named, never bridged: past that length the
     series is not a repair, it is a reconstruction.
  2. IS THERE A DISCLOSURE IN THE GAP. A bar written in pre-distribution units beside post-distribution ones is worse than
     a missing bar, because nothing downstream can see it (EASB, 25 December 2026: its gap begins exactly at a 1-for-4
     free-share ex-date, and the repair refused the first bar of it as a -23.6% move for six days). So a code whose gap
     begins at a recorded corporate action, or at a session where the exchange's own disclosure feed carries a
     distribution notice, STOPS here and is named. It is not walked past.
  3. WHAT WOULD BE APPENDED. The fetch depth each code needs, so the caller asks the source once per code for the right
     number of bars instead of guessing.

WHAT IT DOES NOT SEE, and it says so on every run (main, 26 December 2026): it measures how far a series ENDS behind
SESSION. A series that reaches SESSION but SKIPS sessions in the middle is reported as "behind 0" and looks healthy -
ADRI did exactly that on 26 December, with 9, 10, 13 and 14 December missing between an 8 December and a 15 December
bar, and this script called it up to date. A check that validates the end of a series and calls the middle clean is the
same fault as a guard that reads one field and calls the whole card clean. THE CONDITION THAT WOULD CHANGE IT: the walk
below already knows the session calendar, so a hole test is one comparison per code - consecutive bar dates against
`sessions_between` - and the day it is added this notice goes and the count includes holes.

Usage:
  python3 scripts/backfill_behind.py 2026-12-24 [--root .] [--codes A,B] [--json OUT]
Exit: 0 always. This is a report; the append is the repair's job and it keeps its own guards.
"""
import argparse, json, os, statistics, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store_extend_session import sessions_between, recorded_no_trade  # noqa: E402

MAX_GAP = 60
BFF = 'https://beta.egx.com.eg/api/bff/egx/news-search'
SEC_IDS = [3, 4, 5, 6, 7, 8, 16]
HEADERS = {'Content-Type': 'application/json', 'Accept': 'application/json', 'x-egx-bff-request': '1',
           'Origin': 'https://beta.egx.com.eg', 'Referer': 'https://beta.egx.com.eg/en/media-center?tab=disclosure',
           'User-Agent': 'Mozilla/5.0'}
DISTRIBUTION = ('توزيع', 'مجاني', 'كوبون', 'أسهم مجانية')


def disclosures(code, date_from, date_to, timeout=20):
    """The exchange's own disclosure headings for a code in a window. Raises; the caller turns it into a named stop."""
    body = {'marketSessionNews': False, 'secIds': SEC_IDS, 'interval': 50, 'pageNumber': 1, 'pageSize': 50,
            'searchText': code, 'dateFrom': date_from, 'dateTo': date_to, 'count': 50}
    rq = urllib.request.Request(BFF, data=json.dumps(body).encode(), headers=HEADERS, method='POST')
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        j = json.loads(r.read().decode('utf-8', 'replace'))
    return [it for it in (j.get('data') or []) if isinstance(it, dict)]


def units_change(root, code, fetch_rows, min_shared=5, flat=0.005):
    """The factor between the store's series and the source's, when the two are the SAME series in different units.

    A constant ratio across every shared date is not a move: a price that moves cannot keep one ratio to another series on
    every session. It is a re-basing - a split or a free-share distribution the source has applied to its whole history
    and the store has not - and no move detector should ever be asked to explain it. RUBX (1.5723) and MPRC (1.1866) on
    25 December 2026 were found this way after a backfill refused both as -35.0% and -15.3% moves. Returns the factor when
    the ratio is flat to `flat` and away from 1, else None. (main, 25 December 2026)"""
    try:
        store = json.load(open(os.path.join(root, 'store', '%s.json' % code), encoding='utf8')).get('bars') or []
    except Exception:
        return None
    sb = {b[0]: b[4] for b in store[-60:] if isinstance(b, list) and len(b) > 4 and b[4]}
    fb = {x['date']: x['close'] for x in (fetch_rows or []) if isinstance(x, dict) and x.get('close')}
    shared = [d for d in sb if d in fb]
    if len(shared) < min_shared:
        return None
    ratios = [fb[d] / sb[d] for d in shared]
    med = statistics.median(ratios)
    if abs(med - 1) <= flat:
        return None
    # A SINGLE OUTLIER DOES NOT BREAK THE TEST: MPRC holds 39 of its 40 shared dates on one ratio and one at a different
    # one, which is a bad print inside a re-based series, not a series that moves. The rule is that at least 90 per cent
    # of the shared dates sit on the same ratio, so one bar cannot hide a units change and a real move still cannot pass.
    if sum(1 for r in ratios if abs(r / med - 1) <= flat) < 0.9 * len(ratios):
        return None
    return med


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('session')
    ap.add_argument('--fetch', default='', help='a fetch document ({"rows": {CODE: [{date, close, ...}]}}): when given, each behind code is also tested for a units change against its own series')
    ap.add_argument('--root', default='.')
    ap.add_argument('--codes', default='')
    ap.add_argument('--json', default='')
    ap.add_argument('--no-network', action='store_true', help='skip the disclosure probe (the corporate-action record is still checked)')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    man = json.load(open(os.path.join(root, 'store/manifest.json'), encoding='utf8'))
    try:
        ca = (json.load(open(os.path.join(root, 'fairvalue/corporate_actions.json'), encoding='utf8')).get('rows') or {})
    except Exception:
        ca = {}
    holes = set()
    try:
        for h in (json.load(open(os.path.join(root, 'fairvalue/source_holes.json'), encoding='utf8')).get('rows') or []):
            if h.get('code') and h.get('session'):
                holes.add((h['code'], h['session']))
    except Exception:
        holes = set()
    fetch = {}
    if a.fetch and os.path.exists(a.fetch):
        try:
            fetch = (json.load(open(a.fetch, encoding='utf8')) or {}).get('rows') or {}
        except Exception:
            holes = set()
    only = {c.strip().upper() for c in a.codes.split(',') if c.strip()}
    out = []
    for r in man.get('rows', []):
        c = r.get('code'); as_of = r.get('as_of')
        if not c or not as_of or r.get('status') == 'none' or as_of >= a.session:
            continue
        if only and c not in only:
            continue
        gap = sessions_between(root, as_of, a.session)
        # A SESSION IN WHICH NOTHING TRADED IS NOT A GAP (30 December 2026): the code's own record names it, with the
        # source and the read stamp, so the feed was never ahead of us. Removing it here is what makes the continuity
        # gate's question ("does every store reach the session?") answerable for a stock that simply did not trade.
        _nt = set(recorded_no_trade(root, c))
        if _nt:
            gap = [d for d in gap if d not in _nt]
            if not gap:
                continue
        if not gap:
            continue
        rec = {'code': c, 'store_ends': as_of, 'gap_sessions': len(gap), 'gap_from': gap[0], 'gap_to': gap[-1],
               'verdict': 'walk', 'why': '', 'fetch_bars': min(200, len(gap) + 6)}
        row = ca.get(c)
        if (c, gap[0]) in holes:
            # A NAMED HOLE IS NOT WALKED TOWARD (main, 25 December 2026). Both sources were asked for this session and
            # neither holds a bar, so retrying it every run is a loop that cannot terminate. The count of these lives in
            # fairvalue/source_holes.json, where it is a number rather than a silence.
            rec.update(verdict='stop', why='no_source_holds_%s' % gap[0])
        elif row and str(row.get('ex_date') or '') in gap:
            rec.update(verdict='stop', why='adjustment_recorded_on_%s_factor_%s' % (row.get('ex_date'), row.get('factor')))
        elif c in fetch and units_change(root, c, fetch[c]) is not None:
            # BEFORE the disclosure probe and before the walk: a code whose series is in different units from the source
            # cannot be appended to at all, and calling it a move sends a person to look at the wrong thing.
            rec.update(verdict='stop', why='units_change_x%.4f_vs_the_source' % units_change(root, c, fetch[c]))
        elif len(gap) > MAX_GAP:
            rec.update(verdict='stop', why='gap_longer_than_%d_sessions' % MAX_GAP)
        elif not a.no_network:
            try:
                items = disclosures(c, gap[0], a.session)
                hits = [it for it in items if any(w in ((it.get('headingArabic') or '') + (it.get('contentArabic') or '')) for w in DISTRIBUTION)]
                if hits:
                    rec.update(verdict='stop', why='disclosure_in_gap_on_%s_needs_a_person' % str(hits[0].get('dateStamp') or '')[:10])
            except Exception as e:
                rec.update(verdict='stop', why='disclosure_probe_failed:%s' % type(e).__name__)
        out.append(rec)
    walk = [r for r in out if r['verdict'] == 'walk']
    stop = [r for r in out if r['verdict'] != 'walk']
    # THE PROPERTY THIS PROTECTS, IN WORDS, BEFORE ANY NUMBER (main, 28 December 2026). The number below is the output;
    # this line is what the check is for, so the next person cannot wire it to a count of something else and call it the
    # same thing: a series that stops early is never silent.
    print('PROPERTY: no code\'s store stops before %s without being named here, with how far behind it is and what stops it.'
          % a.session)
    print('behind %d code(s): %d can be walked, %d need a person first' % (len(out), len(walk), len(stop)))
    print('  what this does not see: a series that reaches the session but SKIPS sessions inside it is counted as up to date.\n'
          '  A mid-series hole is invisible here - ADRI, 26 December 2026, four sessions missing and reported behind 0.')
    for r in out:
        print('  %-6s ends %s, %2d session(s) to %s: %s%s' % (r['code'], r['store_ends'], r['gap_sessions'], a.session,
              'WALK' if r['verdict'] == 'walk' else 'STOP', '' if not r['why'] else ' - ' + r['why']))
    if a.json:
        json.dump({'session': a.session, 'codes': out}, open(a.json, 'w'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
