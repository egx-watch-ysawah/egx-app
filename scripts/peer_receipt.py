#!/usr/bin/env python3
"""peer_receipt.py - the peer step's receipt, written by the run it certifies.

THE FAULT THIS CLOSES: fairvalue/peer_pull_status.json said `pulled_at 2026-12-17`, `ok: true`, `session 2026-12-17`
for thirteen days while the pull ran every day. A green receipt about a December afternoon is worse than no receipt,
because it is the one artifact a reader would consult to learn whether the peer step ran, and it answered yes about
the wrong day.

WHAT IT DOES NOW: it reads the tree it is part of - every pb card's peer rows - and writes what it finds: the session
those rows carry, the session the published store is on, how many cards have a peer row that can be drawn, how many
rows carry a value, how many carry a metric field, and the codes it covered. It is run from build.mjs, so the receipt
and the tree that ships are written by the same run and cannot describe different days.

ok is true only when the peer rows are as new as the published session AND at least one row carries a value. When they
are not, it writes ok:false with the reasons and exits 3: red and loud, never silently green. When it cannot compute at
all (no cards, unreadable store) it raises, which stops the build rather than leaving yesterday's receipt in place.

Usage: python3 scripts/peer_receipt.py [--quiet]
"""
import glob, json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PB = os.path.join(ROOT, 'studies_rest/studies_rest/pb')
OUT = os.path.join(ROOT, 'fairvalue/peer_pull_status.json')


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def store_session():
    """The session the published data is on. The store's own record, not a guess from file times."""
    for p, keys in ((os.path.join(ROOT, 'store/index.json'), ('as_of_max', 'as_of')),):
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        for k in keys:
            if isinstance(d.get(k), str) and d[k]:
                return d[k]
        rows = d.get('rows')
        if isinstance(rows, dict) and rows:
            dates = [r.get('as_of') for r in rows.values() if isinstance(r, dict) and isinstance(r.get('as_of'), str)]
            if dates:
                return max(dates)
    raise RuntimeError('peer_receipt: cannot read the store session from store/index.json')


def main():
    quiet = '--quiet' in sys.argv
    files = sorted(glob.glob(os.path.join(PB, '*.json')))
    if not files:
        raise RuntimeError('peer_receipt: no pb cards found, refusing to write a receipt about nothing')
    rows = total = valued = labelled = 0
    dates = []
    covered = []
    for f in files:
        code = os.path.basename(f)[:-5]
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        peers = d.get('peers') if isinstance(d, dict) else None
        if not isinstance(peers, list):
            continue
        ok_card = False
        for p in peers:
            if not isinstance(p, dict):
                continue
            total += 1
            if num(p.get('pe')) or num(p.get('pb')):
                valued += 1
                ok_card = True
            if num(p.get('pe')) and num(p.get('pb')):
                labelled += 1
            if isinstance(p.get('date'), str) and len(p['date']) == 10:
                dates.append(p['date'])
        if ok_card:
            covered.append(code)
    if not total:
        raise RuntimeError('peer_receipt: the cards carry no peer rows at all')
    session = max(dates) if dates else ''
    store = store_session()
    reasons = []
    if not session:
        reasons.append('no peer row carries a date, so the session cannot be named')
    elif session < store:
        reasons.append('peer rows are dated %s and the published session is %s' % (session, store))
    if valued == 0:
        reasons.append('no peer row carries a value, so no card can draw a peer table')
    doc = {
        'schema': 2,
        'contract': 'Receipt of the peer rows in the tree this build is publishing, written by the build itself. '
                    'ok=false means the peer rows are not as new as the published session, or carry no values; the '
                    'reasons are named. Written by scripts/peer_receipt.py from build.mjs.',
        'written_by': 'scripts/peer_receipt.py (build.mjs)',
        'written_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'source': 'pb cards: studies_rest/studies_rest/pb/*.json peers[]',
        'session': session,
        'store_session': store,
        'ok': not reasons,
        'cards': len(files),
        'cards_with_a_drawable_row': len(covered),
        'rows': {'total': total, 'valued': valued, 'with_both_metrics': labelled, 'without_a_value': total - valued},
        'codes_covered': covered,
        'fail_reasons': reasons,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=1))
    if not quiet:
        print('peer receipt: %s · session %s · store %s · %d/%d rows valued · %d cards drawable%s'
              % ('ok' if doc['ok'] else 'RED', session or '?', store, valued, total, len(covered),
                 '' if doc['ok'] else ' · ' + '; '.join(reasons)))
    return 0 if doc['ok'] else 3


if __name__ == '__main__':
    sys.exit(main())
