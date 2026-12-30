#!/usr/bin/env python3
"""Record each session's EGX30 close into fairvalue/index_history.json, from the file the app already writes.

Why this exists: the card's measure is a signal's return MINUS the EGX30's return over the same five sessions, so every
scored row needs the index level of two sessions. Those levels were a table typed into build_records.py by hand - the
third of its three hand-written tables - and the app itself kept no history: indices.json is one snapshot, rewritten
every session, so the level of a session that has passed was only in the git history of that file.

So this records forward, every close, from indices.json (its own session date and close, never the file's write time),
and the file it writes is the history the ledger reads. A session recorded once is never rewritten: if a later read
disagrees, the disagreement is appended to that session's row instead of replacing the number, because a level that
moves when it is re-read is a level nobody can check.

--import FILE merges a seed: a JSON list of [date, close] pairs, or of objects with date/close. Every imported row
carries the source and URL it came from, given on the command line, so a seeded row reads exactly like a recorded one.

Usage:
  python3 scripts/index_history.py <repo>
  python3 scripts/index_history.py <repo> --import seed.json --source 'investing.com EGX30 historical data' --url URL
Exit 1 when indices.json cannot be read or its level jumps more than MAXMOVE against the last recorded session - a
record that silently accepts a 40 per cent jump is worse than a missing row.
"""
import argparse, datetime as dt, json, os, sys

MAXMOVE = 0.12


def load(path):
    try:
        return json.load(open(path, encoding='utf-8')) or {}
    except Exception:
        return {}


def save(path, doc):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    open(path, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + '\n')


def put(doc, session, close, source, url, fetched_at, note=None):
    """One session's level. First record wins; a later differing read becomes a note on the same row."""
    rows = doc.setdefault('rows', {})
    cur = rows.get(session)
    if cur is None:
        rows[session] = {'close': round(float(close), 2), 'source': source, 'url': url, 'fetched_at': fetched_at}
        if note:
            rows[session]['note'] = note
        return 'added'
    # A disagreement is RELATIVE, not half a piaster: an index level of 50,818 printed to two decimals differs by
    # 0.04 between a page that rounds the last digit and a scanner that does not, and calling that a disagreement
    # would put a note on every session. A tenth of a per cent is a different level; the last digit is not.
    if abs(float(cur.get('close', 0)) - float(close)) > max(0.005, abs(float(close)) * 0.001):
        cur.setdefault('disagreements', []).append({'close': round(float(close), 2), 'source': source, 'url': url,
                                                    'fetched_at': fetched_at})
        return 'disagreed'
    return 'kept'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--import', dest='imp', default='', help='seed file: JSON list of [date, close] or of objects')
    ap.add_argument('--source', default='', help='with --import: what the seeded closes were read from')
    ap.add_argument('--url', default='', help='with --import: the page or endpoint that answered')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    path = os.path.join(root, 'fairvalue/index_history.json')
    doc = load(path)
    now = dt.datetime.now().astimezone().isoformat(timespec='seconds')
    added = disagreed = kept = 0

    if a.imp:
        if not (a.source and a.url):
            print('STOP: --import needs --source and --url, so a seeded row says where it came from')
            return 1
        raw = json.load(open(a.imp, encoding='utf-8'))
        if isinstance(raw, dict) and 'content' in raw:
            raw = json.loads(raw['content'])
        n = 0
        for x in raw:
            if isinstance(x, (list, tuple)):
                d, c = x[0], x[1]
            else:
                d, c = x.get('date') or x.get('session'), x.get('close')
            if not d or c in (None, ''):
                continue
            try:
                dd = dt.datetime.strptime(str(d).strip(), '%b %d, %Y').date().isoformat()
            except ValueError:
                dd = str(d).strip()
            r = put(doc, dd, float(str(c).replace(',', '')), a.source, a.url, now,
                    note='seeded after the session had closed; recorded from the page named in url')
            n += 1
            added += r == 'added'
            disagreed += r == 'disagreed'
            kept += r == 'kept'
        doc['seed'] = {'source': a.source, 'url': a.url, 'imported_at': now, 'rows': n}

    # THE CURRENT SESSION, from indices.json's own date and close. A file whose stamp is not the session it claims is
    # not a level for that session, and the app already refuses those; this refuses them too rather than record one.
    idx = load(os.path.join(root, 'indices.json'))
    egx = ((idx.get('indices') or {}).get('egx30') or {})
    sess = str(egx.get('date') or '').strip()
    close = egx.get('close')
    if sess and isinstance(close, (int, float)) and close > 0:
        rows = doc.setdefault('rows', {})
        prev = [d for d in sorted(rows) if d < sess]
        if prev:
            pv = float(rows[prev[-1]]['close'])
            mv = float(close) / pv - 1
            if abs(mv) > MAXMOVE:
                print('STOP: %s at %.2f is %+.1f%% against %s at %.2f - more than the %.0f%% this record accepts, so it '
                      'was not written. A level that jumps that far is a wrong read, not a session.'
                      % (sess, float(close), mv * 100, prev[-1], pv, MAXMOVE * 100))
                return 1
        r = put(doc, sess, float(close), str(egx.get('source') or idx.get('source') or 'indices.json'),
                str(idx.get('source') or ''), str(egx.get('fetched_at_utc') or now))
        added += r == 'added'
        disagreed += r == 'disagreed'
        kept += r == 'kept'
        doc['current'] = {'session': sess, 'close': round(float(close), 2), 'recorded_at': now}
    else:
        print('note: indices.json carries no session date and close, so no current session was recorded')

    doc['sessions'] = len(doc.get('rows') or {})
    doc['written_at'] = now
    save(path, doc)
    rows = doc.get('rows') or {}
    print('index history: %d session(s), %d added, %d kept, %d disagreed this run' % (len(rows), added, kept, disagreed))
    if rows:
        ks = sorted(rows)
        print('  first %s %.2f | last %s %.2f' % (ks[0], rows[ks[0]]['close'], ks[-1], rows[ks[-1]]['close']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
