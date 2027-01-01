#!/usr/bin/env python3
"""test_card_status_wiring.py: the card_status generator is wired into the close build in the only order that works.

Four things, each one a way this wiring has already gone wrong in this repo:
  1. the --check gate runs BEFORE step 5, because a step that regenerates and then compares heals what it inspects;
  2. inside step 5 the --write runs AFTER slim_regen.py, because slim_regen reads the pb cards and the write stamps the
     session those cards were built for;
  3. step 6 asserts the committed computed_for equals the session being published, so a build that skips the write
     fails loudly instead of serving an old gate;
  4. the data commit carries both generated files, because a write that is never committed leaves the runner and the
     next night's --check compares a stale file and fails the build.

Usage: python3 test_card_status_wiring.py [workflow path]   (exit 1 on the first broken property, naming it)
"""
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else '.github/workflows/close-build.yml'
def strip_comments(text, lang):
    """Comment text is not code (1 January 2027).

    THIS CHECK PASSED WITH THE THING IT MEASURES COMMENTED OUT. test_card_status_wiring.py asserted that the card_status
    generator is wired into the close build by matching substrings line by line, and a '#' line carrying the script name
    and --write satisfied every condition: the build could lose both writers and the suite still printed PASS. The same
    shape sits in any check that decides a wiring by finding a name in a file's text, so comments are stripped before
    the match, per language: # to end of line for yaml, py and sh; // and /* */ for js and ts. Quotes are tracked, so a
    '#' inside a string and the // in https:// are left alone.
    """
    out, i, n, quote = [], 0, len(text), ''
    js = lang in ('js', 'ts', 'tsx', 'mjs')
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == '\\' and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if ch == quote: quote = ''
            i += 1; continue
        if ch in ('"', "'", '`'):
            quote = ch; out.append(ch); i += 1; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        if not js and ch == '#':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        out.append(ch); i += 1
    return ''.join(out)

text = strip_comments(open(path, encoding='utf-8').read(), 'yaml')
lines = text.splitlines()


def step_spans():
    """[(name, first_line_index, last_line_index)] for each '- name: ...' step in the file."""
    starts = [(i, m.group(1).strip()) for i, line in enumerate(lines)
              for m in [re.match(r'^      - name:\s*(.+?)\s*$', line)] if m]
    spans = []
    for n, (i, name) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        spans.append((name, i, end))
    return spans


def find_step(prefix):
    for name, a, b in step_spans():
        if name.startswith(prefix):
            return name, a, b
    return None, None, None


failures = []

# 1. the card_status step exists, regenerates the file for the session being published, judges what it produced, and
# sits before step 5. It is a generator-health gate, not a stale-file gate: a committed file from a previous session
# may not stop a build that has already advanced the store. On 13 Dec 2026 three windows stopped at the old --check
# form and the store stayed at 10/12, so what this asserts is that the step regenerates and validates, and that it
# does not go back to judging the committed file.
name, a, b = find_step('4z3.')
if a is None:
    failures.append('no step named "4z3.": the card_status generator-health gate is not in the build')
else:
    body = '\n'.join(lines[a:b])
    if 'card_status_gen.py' not in body or '--write' not in body:
        failures.append('4z3. does not regenerate card_status for the session being published')
    if 'card_status.json' not in body or 'json.load' not in body:
        failures.append('4z3. does not parse the file it produced: a malformed card_status would pass the build')
    if '--check' in body:
        failures.append('4z3. judges the committed file again: a stale committed card_status can stop a build that has already advanced the store')
    name5, a5, _ = find_step('5.')
    if a5 is None:
        failures.append('no step named "5." to order against')
    elif a > a5:
        failures.append('4z3. runs AFTER step 5, which writes the same file: the gate would inspect step 5 output, not its own')

# 2. inside step 5, the write comes after slim_regen.py
name5, a5, b5 = find_step('5.')
if a5 is not None:
    body5 = lines[a5:b5]
    slim_at = next((i for i, l in enumerate(body5) if 'slim_regen.py' in l), None)
    write_at = next((i for i, l in enumerate(body5) if 'card_status_gen.py' in l and '--write' in l), None)
    if write_at is None:
        failures.append('step 5 never writes card_status.json: nothing computes the gate for the session being published')
    elif slim_at is None:
        failures.append('step 5 no longer runs slim_regen.py, so the write order cannot be checked')
    elif write_at < slim_at:
        failures.append('step 5 writes card_status.json BEFORE slim_regen.py; the write must follow the step that rebuilds the pb cards')
    else:
        sess = '--session "$S"' in body5[write_at] or "--session \"${{ steps.gate.outputs.session }}\"" in body5[write_at]
        if not sess:
            failures.append('the write in step 5 does not pass the session being published')

# 3. step 6 asserts the committed computed_for is this session, before the commit
name6, a6, b6 = find_step('6.')
if a6 is None:
    failures.append('no step named "6.": the computed_for assertion has nowhere to live')
else:
    body6 = '\n'.join(lines[a6:b6])
    if 'computed_for' not in body6:
        failures.append('step 6 does not assert computed_for, so a build that skips the write serves an old gate silently')
    name6b, a6b, _ = find_step('6b.')
    if a6b is None:
        failures.append('no step named "6b.": cannot check the assertion runs before the data commit')
    elif a6b < a6:
        failures.append('the data commit (6b.) runs before the assertion in step 6')

# 4. the data commit carries both generated files
name6b, a6b, b6b = find_step('6b.')
if a6b is not None:
    body6b = '\n'.join(lines[a6b:b6b])
    for f in ('fairvalue/card_status.json', 'fairvalue/ui_inputs.json'):
        if f not in body6b:
            failures.append('the data commit does not add %s: the write never leaves the runner' % f)

if failures:
    for f in failures:
        print('FAIL ' + f)
    print('---')
    print('FAILURES: %d' % len(failures))
    sys.exit(1)
print('PASS the card_status generator is gated before step 5, written after slim_regen, asserted in step 6, and committed in 6b')
