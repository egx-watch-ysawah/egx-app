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
    ('test_fcf_object_shape.mts', 'ui2026/CapitalReturns.tsx',
     "if (v && typeof v === 'object' && typeof v.value === 'number' && Number.isFinite(v.value)) return v.value;",
     'if (false) return v.value;',
     'the object-shape read: fcf.value as an object is treated as no figure, so the row prints a unit with nothing '
     'beside it again'),
]


def suite_path(suite):
    """Where the suite actually is. The first version joined the suite name to the repo root only, so a suite under
    scripts/ (scripts/test_settlement_rule.py) would have been looked for in the wrong place and reported as a crash."""
    for d in (ROOT, os.path.join(ROOT, 'scripts')):
        p = os.path.join(d, suite)
        if os.path.exists(p):
            return p
    return None


def run_suite(suite):
    """The runner follows the suite's own suffix. The first version ran everything through tsx, so a python suite
    "exited 1 with no FAIL line" and the control reported a crash it had caused itself."""
    p = suite_path(suite)
    if p is None:
        return subprocess.CompletedProcess([], 127, 'the suite is not at the root or under scripts/: ' + suite)
    cmd = [sys.executable, p] if suite.endswith('.py') else ['node', os.path.join(ROOT, 'node_modules', '.bin', 'tsx'), p]
    return subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)


def run_control(suite, target, old, new, removes):
    path = os.path.join(ROOT, target)
    with open(path, encoding='utf-8') as fh:
        original = fh.read()
    if old not in original:
        return False, 'the anchor this control breaks is gone from %s, so the control proves nothing: %r' % (target, old[:70])
    # A CONTROL THAT CAN FAIL FOR ITS OWN REASON IS WORSE THAN NO CONTROL (main, 1 January 2027). So the suite is run
    # UNMUTATED first and must be green: without that baseline, a suite that was already red passes this control for a
    # reason that has nothing to do with the mutation, and the red teaches you to distrust the control.
    base = run_suite(suite)
    if base.returncode != 0:
        return False, ('the suite is red before the mutation (exit %s), so this control cannot tell the mutation from '
                       'whatever else is wrong: %s' % (base.returncode, (base.stdout or '').strip().splitlines()[-1][:120]))
    try:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(original.replace(old, new))
        proc = run_suite(suite)
    finally:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(original)
    out = proc.stdout or ''
    fails = [l for l in out.splitlines() if l.strip().startswith('FAIL')]
    if proc.returncode == 0:
        return False, 'the suite stayed GREEN with %s broken - it cannot fail, so it is not a guard' % removes
    # a crash is named by the runtime that crashed: python prints Traceback, node prints an Error block and a version
    # line. Reading only Traceback classified a crashing .mts suite as "printed no FAIL line", which is a different fault.
    crashed = ('Traceback' in out) if suite.endswith('.py') else (('\nError' in out or out.startswith('Error')) and 'FAIL' not in out)
    if crashed:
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
