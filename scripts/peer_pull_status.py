#!/usr/bin/env python3
"""peer_pull_status.py: the daily post-close peer step, and its receipt.

Runs the TradingView scan pull (peer_compare.py) after the close, then the peer reprice plan
(scripts/pilot_peer_reprice.py --dry, no writes), and writes fairvalue/peer_pull_status.json:
which session the multiples belong to, whether the pull was fresh, how many cards the reprice
would move, and every card it would skip with its reason.

Exit 0 when the pull is fresh for the expected session, 1 otherwise, so the close build fails
loudly instead of leaving yesterday's multiples in place without saying so.

Usage: python3 scripts/peer_pull_status.py [root] [--session YYYY-MM-DD] [--no-pull] [--no-reprice]

ok needs all of: the pull exited 0 (a crash never passes), the file says up_to_date and is not stale,
and its expected_session equals --session (the session being built).
"""
import datetime
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith('--') \
    else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NO_PULL = '--no-pull' in sys.argv
NO_REPRICE = '--no-reprice' in sys.argv
SESSION = sys.argv[sys.argv.index('--session') + 1] if '--session' in sys.argv else None   # the build's session (steps.gate.outputs.session)
OUT = os.path.join(ROOT, 'fairvalue/peer_pull_status.json')
PEER = os.path.join(ROOT, 'peer_compare.json')


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=900)
    return p.returncode, p.stdout, (p.stderr or '')[-400:]


def main():
    status = {'schema': 1,
              'contract': 'Receipt of the daily post-close peer step: the TradingView scan pull and the peer reprice plan. '
                          'ok=false means the multiples behind the ranges are NOT from the expected session.',
              'pulled_at': now_utc(),
              'source': 'TradingView scan (post-close)',
              'ok': False}
    pull = {'ran': not NO_PULL}
    if not NO_PULL:
        rc, out, err = run([sys.executable, 'peer_compare.py', 'peer_compare.json'])
        pull['exit'] = rc
        pull['stderr_tail'] = err if rc else ''
        if rc != 0:
            pull['note'] = 'peer_compare exited %d; it keeps the old file and marks it stale' % rc
    try:
        pc = json.load(open(PEER, encoding='utf-8'))
    except Exception as e:
        pc = {}
        pull['read_error'] = type(e).__name__
    pull.update({'status': pc.get('status'),
                 'up_to_date': pc.get('up_to_date'),
                 'expected_session': pc.get('expected_session'),
                 'generated_utc': pc.get('generated_utc'),
                 'stale_reason': pc.get('stale_reason')})
    status['peer_compare'] = pull
    status['session'] = pc.get('expected_session')
    fresh = pull.get('up_to_date') is True and pull.get('status') != 'stale'
    why = []
    if not fresh: why.append('peer_compare.json is stale or not up to date')
    if not NO_PULL and pull.get('exit') != 0: why.append('the pull exited %s' % pull.get('exit'))
    if status['session'] is None: why.append('no expected_session in peer_compare.json')
    if SESSION is None: why.append('no --session given')
    elif status['session'] != SESSION: why.append('pull session %s is not the build session %s' % (status['session'], SESSION))
    status['build_session'] = SESSION
    status['fail_reasons'] = why
    status['ok'] = not why

    rep = {'ran': not NO_REPRICE}
    if not NO_REPRICE:
        rc, out, err = run([sys.executable, 'scripts/pilot_peer_reprice.py', ROOT, '--dry'])
        rep['exit'] = rc
        rep['stderr_tail'] = err if rc else ''
        plan = {}
        try:
            plan = json.loads(out)
        except Exception:
            rep['parse_error'] = True
        moved, skipped, failed = [], [], []
        for code, v in sorted(plan.items()):
            after = v.get('after') if isinstance(v, dict) else None
            if isinstance(v, dict) and isinstance(v.get('skipped'), str):
                skipped.append({'code': code, 'reason': v['skipped']})
            elif isinstance(after, str):
                skipped.append({'code': code, 'reason': after})
            elif isinstance(after, dict):
                b, a = v.get('before') or {}, after
                if b.get('mult') != a.get('mult') or b.get('range') != a.get('range'):
                    moved.append(code)
            else:
                failed.append(code)
        rep.update({'enabled': len(plan), 'would_move': moved, 'would_move_count': len(moved),
                    'skipped': skipped, 'skipped_count': len(skipped), 'unplanned': failed})
    status['reprice'] = rep

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write(json.dumps(status, ensure_ascii=False, indent=1) + '\n')
    print(json.dumps({'ok': status['ok'], 'session': status['session'],
                      'build_session': SESSION, 'fail_reasons': why, 'peer_compare_status': pull.get('status'), 'up_to_date': pull.get('up_to_date'),
                      'reprice_enabled': rep.get('enabled'), 'would_move': rep.get('would_move_count'),
                      'skipped': rep.get('skipped_count')}, ensure_ascii=False))
    return 0 if status['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
