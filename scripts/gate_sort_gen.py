#!/usr/bin/env python3
"""gate_sort_gen.py: rewrite the line numbers in docs/GATE_SORT.md from the workflows themselves.

The table named a file and a line for every gate, and by 23 December 2026 the line column had drifted in both files:
inserting step 2c moved every row below it, and the daily.yml rows were already 9 to 15 lines off. A reader following
the table landed on the wrong step, which is the quiet version of the fault the table exists to prevent: right
document, wrong run.

The class and the why are judgements and stay written by hand in the table. The line is a fact about a file, so it is
derived here: for a row that names a step ("2b.", "4z3.") the line is that step's `- name:` line; for a row that names a
script the line is the first line in the workflow that runs it, and a "(second check)" cell takes the second
occurrence. Nothing else in the table is touched, and the generator refuses rather than guessing: a row it cannot
locate is reported and the file is left alone.

Usage: python3 scripts/gate_sort_gen.py [--check]
  --check  exit 1 when the table is out of date, and print the rows that moved
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(ROOT, 'docs', 'GATE_SORT.md')
ROW = re.compile(r'^\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*$')
STEP = re.compile(r'^(\d+[a-z0-9]*)\.')


def workflow_lines(path):
    with open(path, encoding='utf8') as fh:
        return fh.read().splitlines()


# A few table cells name a step without naming a script, or name a step whose title carries a quote. Both are written
# here once rather than guessed at: a locator that guesses is how the line column drifted in the first place.
ALIASES = {
    'build-step suites (card status wiring, jump events, source chunks)': 'Build-step suites (fail the build)',
}


def locate(gate, cache):
    """The line the row should point at, or None."""
    alias = ALIASES.get(gate.strip().lower())
    if alias:
        for i, line in enumerate(cache, 1):
            if alias in line:
                return i
        return None
    m = STEP.match(gate)
    if m:
        want = '- name: ' + m.group(1) + '.'
        quoted = '- name: "' + m.group(1) + '.'
        for i, line in enumerate(cache, 1):
            head = line.strip()
            if head.startswith(want) or head.startswith(quoted):
                return i
        return None
    scripts = re.findall(r'([A-Za-z0-9_]+\.py)', gate)
    if not scripts:
        return None
    hits = [i for i, line in enumerate(cache, 1) if scripts[0] in line and not line.strip().startswith('#')]
    if not hits:
        return None
    if 'second check' in gate:
        return hits[1] if len(hits) > 1 else None
    return hits[0]


def step_header_of(cache, line_no):
    """The `- name:` line of the step a given line belongs to."""
    for i in range(line_no - 1, 0, -1):
        if cache[i - 1].strip().startswith('- name:'):
            return i
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    with open(TABLE, encoding='utf8') as fh:
        text = fh.read()
    out, moved, unlocated, cache = [], [], [], {}
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            out.append(line)
            continue
        rel, old, gate, klass, why = m.groups()
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            unlocated.append((rel, gate, 'no such workflow file'))
            out.append(line)
            continue
        if rel not in cache:
            cache[rel] = workflow_lines(path)
        new = locate(gate, cache[rel])
        # A precondition is a step, not a data check: it decides whether the run may start, so the line a reader wants is
        # the step's own header, not the first branch inside it that happens to name the script (--backfill).
        if new is not None and klass == 'precondition':
            new = step_header_of(cache[rel], new) or new
        if new is None:
            unlocated.append((rel, gate, 'no line matches'))
            out.append(line)
            continue
        if int(old) != new:
            moved.append((rel, gate, old, new))
        out.append('| `%s` | %d | %s | %s | %s |' % (rel, new, gate, klass, why))
    body = '\n'.join(out) + ('\n' if text.endswith('\n') else '')
    for rel, gate, why in unlocated:
        print('cannot locate: %s :: %s (%s)' % (rel, gate, why), file=sys.stderr)
    if unlocated:
        print('gate_sort_gen: %d row(s) could not be located; the table was not written' % len(unlocated), file=sys.stderr)
        return 1
    for rel, gate, old, new in moved:
        print('%s :: %s  %s -> %d' % (rel, gate, old, new))
    if args.check:
        return 1 if moved else 0
    if body != text:
        with open(TABLE, 'w', encoding='utf8') as fh:
            fh.write(body)
        print('gate_sort_gen: %d line(s) rewritten in docs/GATE_SORT.md' % len(moved))
    else:
        print('gate_sort_gen: the table is already current')
    return 0


if __name__ == '__main__':
    sys.exit(main())
