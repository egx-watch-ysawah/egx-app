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
    'build-step suites (card status wiring, jump events, source chunks)': 'Build-step shape suites (report:',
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


# A MARKED GATE WITH NO ROW IS THE GAP THIS TABLE EXISTS TO CLOSE (main, 28 December 2026). The generator validated the line
# numbers of the rows it was given and never asked whether a step existed with no row at all, so close-build.yml ran 45
# steps against 23 rows and every check said the table matched. Steps now carry an explicit "# GATE: <class>." marker, and
# this refuses when a marked step has no row - the flip promised in fc7cbc4, landed once every marked step was tabled.
MARKED = re.compile(r'#\s*GATE:\s*(numbers|reports|crash|precondition)\b')
STEP_TOKEN = re.compile(r'^(\d+[a-z0-9]*)\.')


def marked_steps(path):
    """(line, step name, class) for every step carrying a # GATE: marker above its - name: line."""
    lines = workflow_lines(path)
    out = []
    for i, line in enumerate(lines):
        m = MARKED.search(line)
        if not m:
            continue
        for j in range(i + 1, min(i + 40, len(lines))):
            head = lines[j].strip()
            if head.startswith('- name:'):
                out.append((j + 1, head[len('- name:'):].strip().strip('"').strip("'"), m.group(1)))
                break
    return out


def row_matches_step(gate_cell, step_name):
    """A row names a step by its token ("5c3.") or by its full title, and the case differs between the two."""
    tok = STEP_TOKEN.match(step_name.strip())
    if tok:
        return gate_cell.strip().lower().startswith(tok.group(1).lower() + '.')
    return gate_cell.strip().lower() == step_name.strip().lower()


def regenerate_headline(text, rows):
    """The count line above the table is a fact about the table, so it is derived like the line column is."""
    counts = {'numbers': 0, 'reports': 0, 'crash': 0, 'precondition': 0}
    for _rel, _old, _gate, klass, _why in rows:
        if klass in counts:
            counts[klass] += 1
    total = sum(counts.values())
    head = '%d gates: %d numbers, %d reports, %d preconditions.' % (total, counts['numbers'], counts['reports'],
                                                                   counts['precondition'])
    new, n = re.subn(r'^\d+ gates: \d+ numbers, \d+ reports, \d+ preconditions\.', head, text, count=1, flags=re.M)
    return new, n, head



def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    with open(TABLE, encoding='utf8') as fh:
        text = fh.read()
    # A CONFLICT LEFT IN THE TABLE IS NOT A DRIFT, AND THE GUARD COULD NOT SEE IT (28 December 2026). a485977a0
    # committed docs/GATE_SORT.md with `<<<<<<< HEAD`, `=======` and `>>>>>>>` around nine rows that both sides carried
    # identically, so the table held 39 rows where its own header says 30 and gate-sort-guard still printed "matches the
    # workflows": it compares line numbers, and a marker is not a row. Two checks now refuse the file instead of
    # regenerating around the damage - a marker, and a row that appears twice.
    markers = [(i, ln[:7]) for i, ln in enumerate(text.splitlines(), 1)
               if ln.startswith('<<<<<<<') or ln.startswith('>>>>>>>') or ln.rstrip() == '=======']
    if markers:
        for i, tag in markers:
            print('conflict marker at line %d: %s' % (i, tag), file=sys.stderr)
        print('gate_sort_gen: docs/GATE_SORT.md carries %d merge-conflict marker(s); resolve the file and keep one '
              'copy of each row, then run python3 scripts/gate_sort_gen.py' % len(markers), file=sys.stderr)
        return 1
    seen, dupes = {}, []
    for i, line in enumerate(text.splitlines(), 1):
        dm = ROW.match(line)
        if not dm:
            continue
        key = (dm.group(1), dm.group(3))
        if key in seen:
            dupes.append((i, key, seen[key]))
        else:
            seen[key] = i
    if dupes:
        for i, (rel, gate), first in dupes:
            print('duplicate row at line %d (first at line %d): %s :: %s' % (i, first, rel, gate), file=sys.stderr)
        print('gate_sort_gen: docs/GATE_SORT.md lists %d gate(s) more than once; the table is one line per gate, so the '
              'file was not written' % len(dupes), file=sys.stderr)
        return 1
    out, moved, unlocated, cache = [], [], [], {}
    parsed = []
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            out.append(line)
            continue
        rel, old, gate, klass, why = m.groups()
        parsed.append((rel, old, gate, klass, why))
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
    # the headline is regenerated from the rows, so a table that grew cannot keep announcing the old count
    body, head_n, head = regenerate_headline(body, parsed)
    if head_n:
        print('gate_sort_gen: headline regenerated: %s' % head)
    # the flip: a marked gate with no row is refused, in --check and in generate mode alike
    missing = []
    for rel in sorted({r[0] for r in parsed}):
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        for line_no, name, klass in marked_steps(path):
            if not any(row_matches_step(r[2], name) for r in parsed if r[0] == rel):
                missing.append((rel, line_no, name, klass))
    if missing:
        for rel, line_no, name, klass in missing:
            print('marked gate with no row: %s:%d %s (%s)' % (rel, line_no, name, klass), file=sys.stderr)
        print('gate_sort_gen: %d marked gate(s) have no row in docs/GATE_SORT.md; a step that says it is a gate and is '
              'not in the table is the gap the table exists to close' % len(missing), file=sys.stderr)
        return 1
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
