#!/usr/bin/env python3
"""test_gate_six_controls.py: each of the six suites wired into the card gate on 31 December 2026 can go red.

THE FAULT THIS CLOSES. Six suites existed that no workflow ran, and patch 10 wired them into scripts/card_test_gate.py.
A suite that runs but cannot fail is the same fault one step later: it reads as coverage and proves nothing, and it is
how four suites looked green for nine days in December 2026. So each of the six is run against a COPY of the file it
guards with one relationship deliberately broken, and the suite must fail: a non-zero exit, at least one FAIL line, and
no traceback (a crash proves the copy is broken, not that the assertion guards the branch).

The tree is never touched. Every mutation is applied to a copy written beside the original - beside, not in /tmp, because
the two suites that run a workflow's heredoc resolve paths relative to the workflow - passed through the suite's own
--script/--workflow flag, and removed in a finally block whatever happens.

Usage: python3 test_gate_six_controls.py [-v]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# (suite, flag, file it guards, text to replace, replacement, what the replacement removes)
CONTROLS = [
    ('test_decline_verdict.py', '--script', 'scripts/close_build_gate.py',
     'and timeok is False:', 'and timeok is True:',
     'the pre-window honesty rule: with the window flipped, the n22 decline is called a defect again'),
    ('test_declined_issue.py', '--workflow', '.github/workflows/close-build.yml',
     'LABEL_ARGS="--label close-build-declined"', 'LABEL_ARGS=""',
     'the label that makes a declined night findable: the issue no longer says it was a decline'),
    ('test_page_ratio_period.py', '--script', 'scripts/page_ratio_rule.py',
     "            new = DROP_MEANS.sub('', text)\n            new = DROP_YEAR_CLAUSE.sub('', new)",
     "            new = text",
     'the drop itself: a sentence whose base has no period is left printing the multiple it cannot support'),
    ('test_pages_price_sync_book.py', '--script', 'scripts/pages_price_sync.py',
     "want = price / base * 100 if kind == 'book_pct' else price / base\n                        if not same(want, lit2):",
     "want = price / base * 100 if kind == 'book_pct' else price / base\n                        if False:",
     'the recompute: the book multiple stays where the author put it while the price moves beside it'),
    ('test_publish_claim.py', '--workflow', '.github/workflows/close-build.yml',
     'ok = computed == session', 'ok = True',
     'the publish claim: a run that published another session passes as published'),
    ('test_release_gate_scope.py', '--workflow', '.github/workflows/close-build.yml',
     "cs['release_gate_scope'] = {'session': rg['session'], 'entered': rg['entered'], 'counts': rg['counts']}",
     "cs['release_gate_scope'] = {}",
     'the scope: the committed key says who was held and nothing about what was examined'),
]


def run_control(suite, flag, target, old, new, removes):
    path = os.path.join(HERE, target)
    with open(path, encoding='utf-8') as fh:
        src = fh.read()
    if old not in src:
        return False, 'the anchor this control breaks is not in %s any more, so the control proves nothing: %r' % (target, old[:80])
    copy = (path[:-3] + '.control.py') if path.endswith('.py') else (path + '.control')
    with open(copy, 'w', encoding='utf-8') as fh:
        fh.write(src.replace(old, new, 1))
    try:
        proc = subprocess.run([sys.executable, suite, flag, copy], cwd=HERE,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    finally:
        os.remove(copy)
    out = proc.stdout or ''
    fails = [l for l in out.splitlines() if l.strip().startswith('FAIL')]
    if proc.returncode == 0:
        return False, 'the suite stayed GREEN with %s broken - it cannot fail, so it is not a guard' % removes
    if 'Traceback' in out:
        return False, 'the suite crashed instead of asserting: a traceback proves the copy broke, not that the assertion guards the branch'
    if not fails:
        return False, 'the suite exited %s but printed no FAIL line' % proc.returncode
    return True, 'RED as it should be: %s' % fails[0][:150]


def main():
    verbose = '-v' in sys.argv
    bad = 0
    for suite, flag, target, old, new, removes in CONTROLS:
        ok, why = run_control(suite, flag, target, old, new, removes)
        if ok:
            print('PASS %s can go red: %s' % (suite, why))
        else:
            bad += 1
            print('FAIL %s: %s' % (suite, why))
        if verbose:
            print('     mutation: %s -> %s in %s' % (old.strip()[:60], new.strip()[:40], target))
    print('\n%d control(s), %d failure(s)' % (len(CONTROLS), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
