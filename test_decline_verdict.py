#!/usr/bin/env python3
"""test_decline_verdict.py: a decline is judged honest or a defect, and the two sides are pinned.

THE RUN THIS EXISTS FOR. On 30 December 2026 close-build run n22 (52703814103) was dispatched by hand at 09:32 Cairo.
The gate declined - "the post-close scan for 2026-12-30 is not in tv_close_hist.json yet (0 rows)", which was correct:
the session had not opened. The classifier then called that decline a defect and the run went red for doing exactly what
it was asked to do. The fix landed at 09:33:55 that morning (7a520a0): no scan for today is honest BEFORE the window and
a defect inside it. Nothing tested it, so nothing stopped the next edit from removing it.

WHAT IS PINNED, and both directions matter - a test that only proves honesty cannot tell a fix from a classifier that
says honest to everything:
  1. the post-close scan missing before the window (timeok false) -> honest, the n22 case;
  2. the same reason inside the window (timeok true) -> NOT honest, because there the scan should exist;
  3. a decline for a reason the classifier cannot place -> NOT honest;
  4. "not a trading day" and "before 16:40 Cairo" -> honest, the window's own two;
  5. "store already has X and the analysis is at X" -> honest only when the settle files name X settled.

Usage: python3 test_decline_verdict.py [--script scripts/close_build_gate.py]
       --script runs the same cases against another copy, which is how the control is taken: pointed at the tree before
       7a520a0, case 1 fails.
"""
import argparse
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def load(path):
    spec = importlib.util.spec_from_file_location('gate_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--script', default=os.path.join(HERE, 'scripts', 'close_build_gate.py'))
    a = ap.parse_args()
    m = load(a.script)

    with tempfile.TemporaryDirectory() as root:
        scan = 'the post-close scan for 2026-12-30 is not in tv_close_hist.json yet (0 rows)'
        honest, text = m.decline_verdict(root, scan, '2026-12-30', False)
        check('case 1: a missing scan before the window is an honest decline (n22)', honest, text)
        honest2, text2 = m.decline_verdict(root, scan, '2026-12-30', True)
        check('case 2: the same reason inside the window is NOT honest', not honest2, text2)
        honest3, text3 = m.decline_verdict(root, 'the runner is on fire', '2026-12-30', False)
        check('case 3: a reason the classifier cannot place is NOT honest', not honest3, text3)
        for reason in ('not a trading day', 'before 16:40 Cairo', 'after 21:00 Cairo'):
            h, t = m.decline_verdict(root, reason, '2026-12-30', None)
            check('case 4: "%s" is honest' % reason, h, t)
        both = 'store already has 2026-12-30 and the analysis is at 2026-12-30'
        h4, t4 = m.decline_verdict(root, both, '2026-12-30', None)
        check('case 5: an already-built session with no settle record is NOT honest', not h4, t4)
        with open(os.path.join(root, 'signals_prelim.json'), 'w', encoding='utf-8') as f:
            json.dump({'session_date': '2026-12-30', 'settled': True}, f)
        h5, t5 = m.decline_verdict(root, both, '2026-12-30', None)
        check('case 5: the same with the settle files naming it settled is honest', h5, t5)

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
