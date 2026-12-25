#!/usr/bin/env python3
"""gate_sort_guard.py: the gate table is checked where it is edited, not at step 24 of a close build.

THE FAULT THIS EXISTS FOR, three times in two days (24-25 December 2026): an edit to .github/workflows/close-build.yml
shifts step line numbers, docs/GATE_SORT.md records them, and nothing regenerates the doc unless a person remembers.
Each time the drift surfaced as a red at close-build step 24 - after the gate had already let the run through, after
the store commit, with the analysis commit still ahead of it - so a documentation fact cost a run.

    A CHECK THAT EXISTS BUT DOES NOT RUN WHERE THE DECISION IS MADE IS NOT A CHECK.

That is the sentence to keep. The same shape has cost five separate incidents in one day across three projects: a
census parser that dropped rows and reconciled anyway, header counts replaced by a self-consistent summary, a band
rewriter that lost precision on a round trip, a trading rule that lived in prose with nothing running it, and this
generated table that only regenerates if someone remembers. In every one the mechanism was correct and was never
placed where the change happens. So: a generated file's check belongs on the edit that invalidates it, not at the end
of the pipeline that consumes it.

This wrapper is what gate-sort-guard.yml runs on the push or pull that touches a workflow file. It adds the fix to the
message, because a red that does not say how to go green is a red somebody works around.

Usage: python3 scripts/gate_sort_guard.py
"""
import subprocess
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'gate_sort_gen.py'), '--check'],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        print('gate_sort_guard: docs/GATE_SORT.md matches the workflows')
        return 0
    rows = [ln for ln in (r.stdout or r.stderr or '').splitlines() if ln.strip()]
    print('gate_sort_guard: docs/GATE_SORT.md is generated from the workflows and has drifted:')
    for ln in rows[:20]:
        print('  ' + ln)
    print('')
    print('FIX, IN THE SAME COMMIT AS THE WORKFLOW EDIT:')
    print('  python3 scripts/gate_sort_gen.py && git add docs/GATE_SORT.md')
    print('A drift caught here costs a minute. Caught at close-build step 24 it costs the run, and the run had already')
    print('passed the gate and committed the store before it failed.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
