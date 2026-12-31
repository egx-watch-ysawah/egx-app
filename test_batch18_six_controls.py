#!/usr/bin/env python3
"""test_batch18_six_controls.py: each of batch 18's six suites goes red when the relationship it guards is broken.

A SUITE IS NOT WRITTEN UNTIL IT IS WIRED, AND NOT WIRED UNTIL IT HAS A CONTROL (main, 1 January 2027). Batch 18 wrote
six suites and wired none of them: every one green, every one running nowhere, which is the same fault wearing the fix's
clothes. They are wired now, and this is their control.

Each of the six reads a fixed path under the repo root, so a control cannot pass it a copy. The file it guards is
mutated in place, the suite is run, and the file is restored in a finally block; at the end every file is checked byte
for byte against the content read at the start, and a file that did not come back is a failure of this suite rather than
a quiet edit to the tree.

The shape required of each control: non-zero exit, at least one FAIL line, and no traceback. A crash proves the copy
broke, not that the assertion guards the branch.

Usage: python3 test_batch18_six_controls.py [-v]
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# (suite, file it guards, text to replace, replacement, what the replacement removes)
CONTROLS = [
    ('test_book_branch_control.py', 'scripts/page_ratio_rule.py',
     'has_book = bool(_pb) or bool(BOOK_PRINTED.search(json.dumps(page, ensure_ascii=False)))',
     'has_book = bool(_pb)',
     'the book-printed branch: a page that prints its book value no longer counts as having one, so the control the '
     'suite takes on that branch cannot be taken'),
    ('test_fcf_bar_labels.py', 'ui2026/CapitalReturns.tsx',
     "'التشغيل'", "'Xالتشغيل'",
     'the operating segment label: the bar draws a limb with nothing naming it'),
    ('test_legacy_signal_off_card.py', 'ui2026/Signals.tsx',
     'export function Signals', 'const _legacy = "data-legacy-signal";\nexport function Signals',
     'the removal itself: the legacy line comes back onto the card'),
    ('test_page_population_assert.py', 'scripts/pages_price_check.py',
     "sys.exit(main(root, quiet='--quiet' in sys.argv))", 'sys.exit(0)',
     'the population check: with the pages directory deleted the check now exits 0, which is the silent pass the suite '
     'exists to catch'),
    ('test_signals_basis_order.py', 'ui2026/Signals.tsx',
     'السعر والتغيّر في القايمتين دول', 'X',
     'the basis sentence: the numbers are left with nothing naming the two bases'),
    ('test_v7_field_fallback.py', 'v7.tsx',
     'Promise.all([load().then(pick), loadPage(k)])', 'load().then(pick)',
     'the second source: the card takes the bundle and never asks the page for the fields the bundle lacks'),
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
        proc = subprocess.run([sys.executable, suite], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=600)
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
    touched = {}
    bad = 0
    for suite, target, old, new, removes in CONTROLS:
        path = os.path.join(ROOT, target)
        if target not in touched:
            with open(path, encoding='utf-8') as fh:
                touched[target] = fh.read()
        ok, why = run_control(suite, target, old, new, removes)
        print(('PASS ' if ok else 'FAIL ') + suite + ': ' + why)
        if verbose:
            print('     mutation: %r -> %r in %s' % (old[:50], new[:30], target))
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
