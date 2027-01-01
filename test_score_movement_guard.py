"""The card's movement must be explained by the rows the rebuild promoted - and nothing else may pass.

Two directions, on the repo's own ledger rather than on a made-up one (main, 31 December 2026):
  GREEN: three rows whose outside close arrived late (COSG, KABO, NCCW - fired 2026-12-22, maturing at the 2026-12-29
         close, pending on 30 December because the vendor carried no bar, scored on 31 December) explain a movement
         from 34/7 to 37/10, and the run goes through naming each one.
  RED:   the same ledger with the same movement, but the rebuild's diff does not promote one of them, or promotes a row
         with no outside read on it, or demotes a row - each of those stops the run.
The old rule counted rows exiting at the card's own session date, which is why the GREEN case stopped it: those three
exit at 2026-12-29, a session older than the card.
"""
import json, os, shutil, subprocess, sys, tempfile, csv

ROOT = os.path.dirname(os.path.abspath(__file__))
CODES = ['COSG', 'KABO', 'NCCW']


def fixture(tmp, diff_mode):
    """A root score.py can run in: the published card, the ledger it is about to be rebuilt from, and a diff."""
    shutil.copy(os.path.join(ROOT, 'flow_signal.json'), os.path.join(tmp, 'flow_signal.json'))
    os.makedirs(os.path.join(tmp, 'fairvalue'), exist_ok=True)
    prev = json.loads(subprocess.run(['git', '-C', ROOT, 'show', 'HEAD:result_card.json'],
                                     capture_output=True, text=True, check=True).stdout)
    rows = list(csv.DictReader(open(os.path.join(ROOT, 'records.csv'), encoding='utf-8')))
    promoted = []
    for r in rows:
        if r['symbol'] in CODES and r['status'] == 'scored':
            promoted.append({'session': r['session'], 'symbol': r['symbol'], 'exit_session': r['exit_session'],
                             'hit': r['hit'], 'prev_status': 'pending',
                             'prev_reason': 'matures 2026-12-29 close (missing: the vendor carries no bar)',
                             'source': r['source_h5'], 'status': 'scored'})
    with open(os.path.join(tmp, 'records.csv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    # THE PREVIOUS CARD IS COMPUTED FROM THE LEDGER (1 January 2027). It used to be HEAD's card, which is the card AFTER
    # these three were scored, so the fixture described a movement that had already happened and the GREEN case stopped.
    # The card before the movement is this ledger minus the rows the rebuild promoted: derived, never typed.
    prev = json.loads(json.dumps(prev))
    prev['total_matured'] = sum(1 for r in rows if r['status'].startswith('scored')) - len(promoted)
    prev['total_hits'] = sum(1 for r in rows if r['status'].startswith('scored') and r['hit'] == '1') \
        - sum(1 for r in promoted if r['hit'] == '1')
    json.dump(prev, open(os.path.join(tmp, 'result_card.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    diff = {'rows_before': len(rows) - 3, 'rows_after': len(rows), 'promoted': promoted, 'demoted': [],
            'added': [], 'removed': []}
    if diff_mode == 'drop_one':
        diff['promoted'] = promoted[:-1]
    elif diff_mode == 'bad_source':
        diff['promoted'][0]['source'] = 'missing: no outside close read yet'
    elif diff_mode == 'demoted':
        diff['demoted'] = [{'session': '2026-12-22', 'symbol': 'COSG', 'prev_status': 'scored', 'status': 'pending'}]
    json.dump(diff, open(os.path.join(tmp, 'fairvalue/records_diff.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    return prev


def run(tmp):
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'score.py'), tmp], capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def main():
    ok = True
    tmp = tempfile.mkdtemp()
    try:
        prev = fixture(tmp, 'ok')
        rc, out = run(tmp)
        if rc != 0 or 'EXPLAINED MOVEMENT' not in out or 'COSG' not in out:
            print('FAIL the late-arriving close did not explain the movement (rc=%d): %s' % (rc, out.strip()[-400:]))
            ok = False
        else:
            print('PASS three late closes (COSG, KABO, NCCW exiting 2026-12-29) explain %d/%d -> the computed set'
                  % (prev['total_matured'], prev['total_hits']))
        for mode, why in (('drop_one', 'a promoted row left out of the diff'),
                          ('bad_source', 'a promoted row with no outside read on it'),
                          ('demoted', 'a demoted row, which rule 15 does not allow')):
            shutil.rmtree(tmp); tmp = tempfile.mkdtemp()
            fixture(tmp, mode)
            rc, out = run(tmp)
            if rc == 0 or 'STOP' not in out:
                print('FAIL %s did not stop the run (rc=%d)' % (why, rc))
                ok = False
            else:
                print('PASS %s stops the run' % why)
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
