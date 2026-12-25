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

Usage:
  python3 scripts/backfill_behind.py 2026-12-24 [--root .] [--codes A,B] [--json OUT]
Exit: 0 always. This is a report; the append is the repair's job and it keeps its own guards.
"""
import argparse, json, os, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store_extend_session import sessions_between  # noqa: E402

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('session')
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
    only = {c.strip().upper() for c in a.codes.split(',') if c.strip()}
    out = []
    for r in man.get('rows', []):
        c = r.get('code'); as_of = r.get('as_of')
        if not c or not as_of or r.get('status') == 'none' or as_of >= a.session:
            continue
        if only and c not in only:
            continue
        gap = sessions_between(root, as_of, a.session)
        if not gap:
            continue
        rec = {'code': c, 'store_ends': as_of, 'gap_sessions': len(gap), 'gap_from': gap[0], 'gap_to': gap[-1],
               'verdict': 'walk', 'why': '', 'fetch_bars': min(200, len(gap) + 6)}
        row = ca.get(c)
        if row and str(row.get('ex_date') or '') in gap:
            rec.update(verdict='stop', why='adjustment_recorded_on_%s_factor_%s' % (row.get('ex_date'), row.get('factor')))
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
    print('behind %d code(s): %d can be walked, %d need a person first' % (len(out), len(walk), len(stop)))
    for r in out:
        print('  %-6s ends %s, %2d session(s) to %s: %s%s' % (r['code'], r['store_ends'], r['gap_sessions'], a.session,
              'WALK' if r['verdict'] == 'walk' else 'STOP', '' if not r['why'] else ' - ' + r['why']))
    if a.json:
        json.dump({'session': a.session, 'codes': out}, open(a.json, 'w'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
