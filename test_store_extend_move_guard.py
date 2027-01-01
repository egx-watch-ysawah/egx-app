"""The move guard must cover a series this run CREATES, not only one it appends to.

Found 30 December 2026: the created-series path wrote 'status': 'normal' with empty jumps, so a code whose first fetched
series ended on an unexplained move entered the store as a normal file and every reader - the continuity record
included - was told it was normal. The guard now applies on that path too (6952a632d). This test runs the script
against a throwaway copy of the tree and asserts the refusal, because a guard nobody has exercised is a note.
"""
import datetime, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from store_extend_session import sessions_between, store_as_of_max  # noqa: E402

CODE = 'BQDC'          # status 'none' in the manifest: no store file, so the run takes the created-series path
# THE SESSION IS COMPUTED FROM THE STORE, NOT PINNED (1 January 2027). It was pinned to 2026-12-31 as "the session after
# the store's as_of_max". The store then advanced to 2026-12-31, so the market-level adjacency guard refused the run
# before it reached the move guard, and this suite went red for a reason that had nothing to do with what it guards.
# A pinned date is red on the next close; the session is the first session after whatever the store holds.
SESSION = None


def bars(last_close, prev_close=10.0, n=61):
    out, d = [], 1
    for i in range(n):
        c = prev_close if i < n - 1 else last_close
        out.append({'date': '2026-09-%02d' % min(28, d) if i < n - 1 else SESSION,
                    'open': c, 'high': c, 'low': c, 'close': c, 'volume': 1000})
        d = 1 + (d % 27)
    return out


def run(root, fetch_doc):
    fp = os.path.join(root, 'fetch.json')
    json.dump(fetch_doc, open(fp, 'w'), ensure_ascii=False)
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts/store_extend_session.py'), SESSION,
                        '--root', root, '--fetch', fp], capture_output=True, text=True)
    return p


def main():
    tmp = tempfile.mkdtemp()
    try:
        for d in ('store', 'scripts', 'fairvalue'):
            src = os.path.join(ROOT, d)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(tmp, d))
        for f in ('tv_close_hist.json', 'stock_currency.json', 'company_names.json', 'egx_holidays.json',
                  'company_names.json'):
            src = os.path.join(ROOT, f)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(tmp, f))
        # the session this run appends: the first session after the store's own as_of_max, from the same calendar the
        # script uses, so the adjacency guard passes and the run reaches the guard this suite exists to exercise.
        global SESSION
        base = store_as_of_max(tmp)
        assert base, 'the fixture needs a store with an as_of_max'
        upto = (datetime.date.fromisoformat(base) + datetime.timedelta(days=20)).isoformat()
        ahead = sessions_between(tmp, base, upto)
        assert ahead, 'no session follows %s in the calendar' % base
        SESSION = ahead[0]
        print('fixture: store ends %s, this run appends %s' % (base, SESSION))
        # the settlement gate reads tv_close_hist.json for the session, so the fixture records a post-settlement scan
        hist_path = os.path.join(tmp, 'tv_close_hist.json')
        hist = json.load(open(hist_path, encoding='utf-8'))
        hist.setdefault('days', {})[SESSION] = {'built': SESSION + 'T15:41:34+02:00'}
        json.dump(hist, open(hist_path, 'w', encoding='utf-8'), ensure_ascii=False)
        store_file = os.path.join(tmp, 'store/%s.json' % CODE)
        assert not os.path.exists(store_file), 'the fixture needs a code with no store file'
        # a series whose last bar jumps 20% against the one before it: over MAXMOVE (12%), not reconciled
        doc = {'rows': {CODE: bars(last_close=12.0, prev_close=10.0)}}
        p = run(tmp, doc)
        out = (p.stdout or '') + (p.stderr or '')
        ok = True
        if os.path.exists(store_file):
            print('FAIL the created series was written despite an unreconciled 20% move')
            ok = False
        elif 'not reconciled' not in out:
            print('FAIL the run did not name the unreconciled move; it said: %s' % out.strip()[:300])
            ok = False
        else:
            print('PASS a created series that jumps 20% is refused by name and no store file is written')
        # and the control: a series inside the guard is created, so the test is not passing because nothing is written ever
        doc2 = {'rows': {CODE: bars(last_close=10.5, prev_close=10.0)}}
        store_file2 = store_file
        p2 = run(tmp, doc2)
        if not os.path.exists(store_file2):
            print('FAIL the control series (5% move) was not created: the test would pass on a path that never writes')
            ok = False
        else:
            print('PASS the control: a series inside MAXMOVE is created, so the refusal above is the guard and not silence')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
