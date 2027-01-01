#!/usr/bin/env python3
"""test_close_build_gate_outcome.py: a red release gate must stop the commits it gates.

THE FAULT THIS EXISTS FOR (29 December 2026, measured from the tree). Step 4z3b runs the release gate and 4z3c writes
its verdict into fairvalue/card_status.json. On the 28 December build 4z3c exited 1 - fairvalue/release_gate.json was
missing, so it printed ::error:: and stopped - and the session published anyway: the card_status.json committed at
16:23 that day (66bf7bc) carries computed_for 2026-12-28 and NO release_gate key, and GSSC sits in it as
status "release" while the gate on the same tree says NOPRICE. The commits downstream were gated on the gate's RUN
flag (`steps.gate.outputs.run == 'true'`), not on the gate step having SUCCEEDED, so a gate that failed could not stop
the thing it gates. That is the same object as an alarm that cannot file: it reports rather than controls, and its red
is worth exactly as much as its green.

WHAT IT CHECKS IS THE CHAIN, NOT THE SPELLING. A committing step passes if its condition names the gate's outcome, or if
it names the outcome of a step that does - because a step gated on a gated step cannot run when the gate failed. The
literal version of this test went red on 1 January 2027 on a tree where the property held, which is the same fault one
level up: a check reporting on its own narrowness.

THE TEST IS STATIC ON PURPOSE. There is no way to run close-build here, and the property is a property of the workflow:
every step that commits must name the release gate step's outcome in its own condition, and the gate step must have an
id so its outcome can be named. A step added tomorrow that commits without that clause fails this suite, which is the
only version of this check that survives the next edit.

Usage: python3 test_close_build_gate_outcome.py
"""
import os
import re
import sys

WF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.github', 'workflows', 'close-build.yml')
GATE_STEP = '4z3b.'
GATE_ID = 'release_gate'
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def steps(lines):
    """(name, if-line, run-body) for every step in the job."""
    out = []
    i = 0
    while i < len(lines):
        m = re.match(r'^      - name:\s*(.*)$', lines[i])
        if not m:
            i += 1
            continue
        name = m.group(1)
        cond = ''
        body = []
        j = i + 1
        while j < len(lines) and not re.match(r'^      - name:', lines[j]):
            s = lines[j]
            if s.strip().startswith('if:') and not cond:
                cond = s.strip()
            body.append(s)
            j += 1
        out.append((name, cond, '\n'.join(body)))
        i = j
    return out


def main():
    lines = open(WF, encoding='utf8').read().splitlines()
    all_steps = steps(lines)
    gate = [s for s in all_steps if GATE_STEP in s[0]]
    check('the release gate step is present', bool(gate), GATE_STEP)
    if not gate:
        return 1
    gate_body = gate[0][2]
    check('the release gate step has an id its outcome can be named by',
          re.search(r'^\s+id:\s*%s\s*$' % GATE_ID, gate_body, re.M) is not None,
          'id: %s' % GATE_ID)

    gate_at = next(i for i, (n, c, b) in enumerate(all_steps) if GATE_STEP in n)
    committers = [(n, c) for i, (n, c, b) in enumerate(all_steps)
                  if re.search(r'git\s+commit', b) and i > gate_at]
    check('the workflow has steps that commit after the gate (the population is not empty by accident)',
          len(committers) > 0, '%d step(s)' % len(committers))

    # THE CHAIN, NOT THE STRING (main, 1 January 2027). 6b1's condition names commit_data's outcome, and commit_data's own
    # condition requires the release gate - so 6b1 cannot commit when the gate failed, and the property holds. A literal
    # string test called that a failure: it was testing the file's spelling rather than the pipeline's behaviour, which is
    # how a suite ends up red on a tree that is correct. So a committing step passes if it names the gate, OR if it names
    # the outcome of a step that itself passes this same test. The recursion is bounded by the step list, and a cycle can
    # only make it stricter (a step that names only itself never reaches the gate).
    by_id = {}
    for name, cond, body in all_steps:
        m = re.search(r'^\s+id:\s*(\S+)\s*$', body, re.M)
        if m:
            by_id[m.group(1)] = cond

    def gated(cond, seen=()):
        if 'steps.%s.outcome' % GATE_ID in cond:
            return True, 'names the gate'
        for ref in re.findall(r'steps\.([A-Za-z0-9_-]+)\.outcome', cond):
            if ref in seen or ref not in by_id:
                continue
            ok, why = gated(by_id[ref], seen + (ref,))
            if ok:
                return True, 'through steps.%s (%s)' % (ref, why)
        return False, ''

    for name, cond in committers:
        ok, why = gated(cond)
        check('commit step "%s" requires the release gate to have SUCCEEDED' % name[:60], ok,
              (cond + (' - ' + why if why else '')) if not ok else why)
    # THE RULE MUST STILL REFUSE, or "chain-aware" would mean "accepts anything". Two mutations of the condition text:
    check('a committing step gated on nothing is still refused', not gated("if: ${{ !cancelled() }}")[0],
          'the chain rule accepted a condition that names no gate')
    check('a committing step gated on a step that is not gated is still refused',
          not gated("if: ${{ steps.some_other_step.outcome == 'success' }}")[0],
          'the chain rule followed a reference that never reaches the gate')

    print('')
    if FAILS:
        print('FAILED: %d check(s): a red release gate can still let a commit through' % len(FAILS))
        return 1
    print('close build gate outcome: every committing step requires %s to have succeeded' % GATE_ID)
    return 0


if __name__ == '__main__':
    sys.exit(main())
