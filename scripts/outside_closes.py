#!/usr/bin/env python3
"""Read the fifth-session close for every signal from a program, and record where it came from.

The card's measure is that a signal MATURED when five sessions have closed since it fired AND its fifth-session close
was read from a source outside the app. Until now that close was a table typed into build_records.py by hand - 33 rows
of (close, 'stockanalysis.com'), the same fault as a typed price: a number that exists because a person put it there,
and one that nobody can re-run. This reads them instead.

Source: the Yahoo Finance chart API, the same free second vendor scripts/close_second_source.py already checks our own
closes against. Every row records the symbol, the URL that answered, the time it was fetched and the close the app's own
store holds for the same session, so a row can be checked later without trusting this file.

What it will not do: score a contested number. When the vendor's close and the store bar for the same session disagree
by more than TOLERANCE, the row is written as 'contested' with both numbers in its reason and stays out of the count -
a close two sources disagree about is evidence for a person, not a result. A code the vendor does not carry is written
as 'missing' with the vendor's own words. Neither case produces a typed number.

Usage: python3 scripts/outside_closes.py <repo> [--out fairvalue/outside_closes.json] [--refresh] [--pace 0.3]
Reads records.csv for the list of (code, session the signal exits at); writes the JSON. build_records.py reads it.
"""
import argparse, csv, datetime as dt, json, os, re, sys, time, urllib.error, urllib.request

UA = 'Mozilla/5.0'
URL = 'https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d'
TOLERANCE = 0.5
SOURCE = 'Yahoo Finance chart API'


def load_symbols(root):
    try:
        d = json.load(open(os.path.join(root, 'scripts/yahoo_symbols.json'), encoding='utf-8')) or {}
    except Exception:
        d = {}
    return d.get('symbols') or {}, d.get('unmappable') or {}


def store_bar(root, code, session):
    try:
        d = json.load(open(os.path.join(root, 'store/%s.json' % code), encoding='utf-8'))
    except Exception:
        return None
    for b in d.get('bars') or []:
        if str(b[0])[:10] == session:
            try:
                return float(b[4])
            except Exception:
                return None
    return None


def fetch(sym, session, pace=0.3):
    """The vendor's close for one session, the URL asked, and why it is not there when it is not."""
    d0 = dt.date.fromisoformat(session)
    p1 = int(dt.datetime.combine(d0 - dt.timedelta(days=12), dt.time()).timestamp())
    p2 = int(dt.datetime.combine(d0 + dt.timedelta(days=4), dt.time()).timestamp())
    url = URL % (sym, p1, p2)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        time.sleep(pace)
        return None, url, 'the vendor answered HTTP %d for %s' % (e.code, sym)
    except Exception as e:
        time.sleep(pace)
        return None, url, 'the request failed (%s) for %s' % (type(e).__name__, sym)
    time.sleep(pace)
    res = (d.get('chart') or {}).get('result') or []
    if not res:
        err = ((d.get('chart') or {}).get('error') or {}).get('description') or 'no result'
        return None, url, 'the vendor returned nothing for %s: %s' % (sym, err)
    res = res[0]
    ts = res.get('timestamp') or []
    q = ((res.get('indicators') or {}).get('quote') or [{}])[0]
    for i, t in enumerate(ts):
        c = (q.get('close') or [None] * (i + 1))[i]
        if c is None:
            continue
        if dt.datetime.utcfromtimestamp(t).date().isoformat() == session:
            return float(c), url, None
    return None, url, 'the vendor carries no bar on %s for %s' % (session, sym)


def pairs_from_records(root):
    """(code, session the signal exits at) for every row of the ledger, from the ledger itself."""
    out = []
    p = os.path.join(root, 'records.csv')
    for r in csv.DictReader(open(p, encoding='utf-8')):
        sess = (r.get('exit_session') or '').strip()
        if not sess:
            m = re.search(r'matures (\d{4}-\d{2}-\d{2})', r.get('source_h5') or '')
            sess = m.group(1) if m else ''
        if sess:
            out.append((r['symbol'], sess))
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--out', default='fairvalue/outside_closes.json')
    ap.add_argument('--refresh', action='store_true', help='re-fetch rows already recorded, instead of keeping them')
    ap.add_argument('--pace', type=float, default=0.3)
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    outp = os.path.join(root, a.out)
    syms, unmappable = load_symbols(root)
    try:
        doc = json.load(open(outp, encoding='utf-8'))
    except Exception:
        doc = {}
    rows = doc.get('rows') or {}
    pairs = pairs_from_records(root)
    added = kept = 0
    for code, session in pairs:
        key = '%s|%s' % (code, session)
        # ONLY A READ CLOSE IS KEPT. A row that is missing or contested is asked again on the next run, because both
        # are states of the vendor and of the store rather than verdicts: a bar the vendor has not published tonight is
        # usually there in the morning, and a contested pair is worth re-reading when the store is repaired.
        if key in rows and rows[key].get('status') == 'ok' and not a.refresh:
            kept += 1
            continue
        sym = syms.get(code) or (code + '.CA')
        if code in unmappable:
            rows[key] = {'code': code, 'session': session, 'status': 'missing', 'symbol': None,
                         'why': 'no symbol for this code: ' + unmappable[code]}
            added += 1
            continue
        close, url, why = fetch(sym, session, a.pace)
        sb = store_bar(root, code, session)
        rec = {'code': code, 'session': session, 'symbol': sym, 'source': SOURCE, 'url': url,
               'fetched_at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
               'store_close': sb}
        if close is None:
            rec.update(status='missing', why=why)
        else:
            rec['close'] = round(close, 4)
            if sb is None:
                rec.update(status='ok', delta_vs_store_pct=None,
                           why='the store holds no bar for this session, so the outside close is the only reading')
            else:
                d = round((close / sb - 1) * 100, 2)
                rec['delta_vs_store_pct'] = d
                if abs(d) > TOLERANCE:
                    rec.update(status='contested',
                               why='the outside close %.4f and the store bar %.4f disagree by %+.2f%% on %s'
                                   % (close, sb, d, session))
                else:
                    rec['status'] = 'ok'
        rows[key] = rec
        added += 1
    doc.update({'generated_at': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                'source': SOURCE, 'tolerance_pct': TOLERANCE, 'rows': dict(sorted(rows.items()))})
    os.makedirs(os.path.dirname(outp) or '.', exist_ok=True)
    open(outp, 'w', encoding='utf-8').write(json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    n = {s: sum(1 for r in rows.values() if r.get('status') == s) for s in ('ok', 'contested', 'missing')}
    print('outside closes: %d row(s) in the file, %d fetched this run, %d kept' % (len(rows), added, kept))
    print('  ok %d, contested %d, missing %d' % (n['ok'], n['contested'], n['missing']))
    for k, r in sorted(rows.items()):
        if r.get('status') != 'ok':
            print('  %-9s %s %s' % (r.get('status'), k, r.get('why') or ''))
    if n['ok'] == 0:
        print('::warning::not one outside close could be read, so nothing can be scored from this file')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
