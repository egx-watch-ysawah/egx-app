"""analysis_only_guard.py: is the store ahead of the analysis, and by which session?

The after-close build publishes a session in two halves: the store (steps 1-4, committed by 2b) and the analysis rendered
from it (4z3 onwards, committed by 6b/7b/7c). When the first half lands and the second does not, the store carries a
session whose cards, ranges and card_status were never rendered from it: 21-22 December 2026 is that state, the store on
2026-12-22 with card_status computed_for 2026-12-20. Running the whole build again does not repair it - the gate declines
because the store already has the session - so the repair needs a path that runs ONLY the analysis, and it needs to know
which session to run it for without being told by whoever dispatched it.

That session is not an input. It is the difference between two files the build already writes:
  store/index.json            as_of_max          the newest session the store holds
  fairvalue/card_status.json  computed_for       the session the analysis was last rendered for
Analysis-only is due exactly when the first is ahead of the second, and this script is the only thing that decides it.

Refusals, both of them loud (main, 22 December 2026):
  store top AHEAD of computed_for   -> analysis_only, run for the store top.
  store top BEHIND computed_for     -> refuse. An analysis rendered for a session the store does not hold is the same
                                       fault from the other end: every card would be rendered against a band whose
                                       closes are not in the store.
  the two EQUAL                     -> nothing to do; the build has already run for this session.

Prints both dates on one line every time it runs, so a run that does the analysis says which session it did and which
store it read, in the run log and in the step summary, not only in an output variable.

Usage: python3 scripts/analysis_only_guard.py [--root .]
Exit: 0 analysis-only is due (prints session=DATE on the last line) OR there is nothing to do (prints why), 2 refuse.

A correct "nothing to do" used to exit 1, so a dispatch on a session the build had already rendered went red and
filed a red-run issue for a run that had done exactly the right thing - the same shape as a paused flow keeping
signals-gen permanently red (24 December 2026). Red is for a break and for a refusal that means something is wrong;
the downstream steps gate on the `analysis_only` output, not on this exit code, so nothing skips differently.
"""
import json
import os
import sys


def _load(root, rel):
    path = os.path.join(root, rel)
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def main(argv):
    root = '.'
    for i, a in enumerate(argv):
        if a == '--root' and i + 1 < len(argv):
            root = argv[i + 1]
    try:
        idx = _load(root, 'store/index.json')
        cs = _load(root, 'fairvalue/card_status.json')
    except (OSError, ValueError) as exc:
        print('analysis-only guard: cannot read the two files it decides on (%s)' % exc)
        _emit('analysis_only=false')
        return 2
    store_top = idx.get('as_of_max') or ''
    computed_for = cs.get('computed_for') or ''
    if not store_top or not computed_for:
        print('analysis-only guard: store top %r, card_status computed_for %r - one of them is missing, so nothing is decided'
              % (store_top, computed_for))
        _emit('analysis_only=false')
        return 2
    line = 'analysis-only guard: store top %s, card_status computed_for %s' % (store_top, computed_for)
    print(line)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        try:
            with open(summary, 'a', encoding='utf-8') as fh:
                fh.write('- %s\n' % line)
        except OSError:
            pass
    if store_top > computed_for:
        print('analysis-only is due: the store holds %s and the analysis was last rendered for %s' % (store_top, computed_for))
        _emit('analysis_only=true', 'session=%s' % store_top)
        print('session=%s' % store_top)
        return 0
    if store_top < computed_for:
        print('REFUSED: card_status computed_for %s is AHEAD of the store top %s - the analysis would be rendered for a '
              'session the store does not hold' % (computed_for, store_top))
        _emit('analysis_only=false')
        return 2
    print('nothing to do: the store and the analysis are both on %s' % store_top)
    _emit('analysis_only=false')
    return 0


def _emit(*pairs):
    out = os.environ.get('GITHUB_OUTPUT')
    if not out:
        return
    try:
        with open(out, 'a', encoding='utf-8') as fh:
            fh.write('\n'.join(pairs) + '\n')
    except OSError:
        pass


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
