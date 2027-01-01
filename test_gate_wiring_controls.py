#!/usr/bin/env python3
"""test_gate_wiring_controls.py: suites wired after batch 18 go red when the relationship they guard is broken.

Same rule as test_batch18_six_controls, and the same shape: the guarded file is mutated in place, the suite is run,
the file is restored in a finally block, and every touched file is checked byte for byte afterwards. Each control must
give a non-zero exit, a FAIL line and no traceback.

Usage: python3 test_gate_wiring_controls.py [-v]
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

CONTROLS = [
    ('test_v65_visual.mts', 'guide.tsx',
     '!nop && !s.noind && !CHART_BLOCKED.has(k) && tab === \'t\' && <TrendVerdict',
     '!nop && !CHART_BLOCKED.has(k) && tab === \'t\' && <TrendVerdict',
     'the noind guard: the derived technical verdict renders for a code whose indicators are off'),
    ('test_v74_noref_live.mts', 'ui2026/LivePrice.tsx',
     'noRefRow = lv.r.has_ref === false',
     'noRefRow = false',
     'the no-reference rule: a row the writer marked has_ref false is treated as one that has a reference, so its change '
     'is printed from nothing'),
    ('test_verdict_gen.py', 'scripts/verdict_gen.py',
     "    if not isinstance(r, dict):\n        return False, 'the record carries no ROCE at all (the key is absent or null)'",
     "    if False:\n        return False, 'the record carries no ROCE at all (the key is absent or null)'",
     'the guard on a null roce: the check is skipped and the next line dereferences None, which is the crash that read as '
     'a clean no-op'),
]


def run_control(suite, target, old, new, removes):
    path = os.path.join(ROOT, target)
    with open(path, encoding='utf-8') as fh:
        original = fh.read()
    if old not in original:
        return False, 'the anchor this control breaks is gone from %s, so the control proves nothing: %r' % (target, old[:70])
    try:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(original.replace(old, new))
        # the runner follows the suite's own suffix: a .py suite through python3, an .mts one through tsx. The first
        # version of this file ran everything through tsx, so a python suite "exited 1 with no FAIL line" and the
        # control reported a crash it had caused itself.
        cmd = [sys.executable, suite] if suite.endswith('.py') else ['node', os.path.join(ROOT, 'node_modules', '.bin', 'tsx'), suite]
        proc = subprocess.run(cmd, cwd=ROOT,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    finally:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(original)
    out = proc.stdout or ''
    fails = [l for l in out.splitlines() if l.strip().startswith('FAIL')]
    if proc.returncode == 0:
        return False, 'the suite stayed GREEN with %s broken - it cannot fail, so it is not a guard' % removes
    if 'Traceback' in out:
        return False, 'the suite crashed instead of asserting, so the copy broke rather than the assertion guarding the branch'
    if not fails:
        return False, 'the suite exited %s but printed no FAIL line' % proc.returncode
    return True, 'RED as it should be: %s' % fails[0][:150]


def main():
    verbose = '-v' in sys.argv
    touched, bad = {}, 0
    for suite, target, old, new, removes in CONTROLS:
        path = os.path.join(ROOT, target)
        if target not in touched:
            with open(path, encoding='utf-8') as fh:
                touched[target] = fh.read()
        ok, why = run_control(suite, target, old, new, removes)
        print(('PASS ' if ok else 'FAIL ') + suite + ': ' + why)
        if verbose:
            print('     mutation: %r -> %r in %s' % (old[:60], new[:40], target))
        if not ok:
            bad += 1
    for target, before in touched.items():
        with open(os.path.join(ROOT, target), encoding='utf-8') as fh:
            after = fh.read()
        if after != before:
            bad += 1
            print('FAIL %s did not come back byte for byte - the control left an edit in the tree' % target)
        else:
            print('PASS %s is byte-identical to how the control found it' % target)
    print('\n%d control(s), %d failure(s)' % (len(CONTROLS), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
