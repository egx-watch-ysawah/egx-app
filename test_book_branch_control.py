#!/usr/bin/env python3
"""test_book_branch_control.py: the book branch of the rule is only guarded if a broken one makes the test fail.

THE GAP THIS CLOSES (31 December 2026). test_page_ratio_period.py asserts two things about book multiples: EGSA's
0.52x comes out of both sentences because its page prints no book value, and MOSC's 10.8x stays because its page
does. Those assertions are worth exactly as much as the control behind them, and until now there was none that could
be taken: the book path does not go through book_base_absent(), it computes `has_book` inline from
item_book_value()/stock_book_value() and a BOOK_PRINTED regex, and stubbing either reader to None crashes guard_page
on a '%g' format rather than failing an assertion. A crash is not a control - it says the rule stopped running, not
that the test noticed the branch was wrong.

So the control is a mutation, in both directions, of the one line the branch turns on:

  has_book = bool(_pb) or bool(BOOK_PRINTED.search(json.dumps(page, ensure_ascii=False)))

  ALWAYS TRUE   every page treated as printing a book -> nothing is ever dropped -> EGSA must fail.
  ALWAYS FALSE  no page treated as printing a book     -> everything is dropped   -> MOSC must fail.

Each mutant is written to a temporary file and the period test is run against it with --script, which is what that
flag exists for. What is checked is not only that the run goes red: it must go red on the right assertion and as an
assertion, with no traceback. A mutant that crashes proves the copy is broken; a mutant that fails on the expected
line proves the assertion guards the branch.

Usage: python3 test_book_branch_control.py
Stdlib only.
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
RULE = os.path.join(ROOT, 'scripts', 'page_ratio_rule.py')
PERIOD_TEST = os.path.join(ROOT, 'test_page_ratio_period.py')
LINE = 'has_book = bool(_pb) or bool(BOOK_PRINTED.search(json.dumps(page, ensure_ascii=False)))'
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def run(script):
    env = dict(os.environ)
    env['PYTHONPATH'] = os.path.join(ROOT, 'scripts') + (os.pathsep + env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
    p = subprocess.run([sys.executable, PERIOD_TEST, '--script', script],
                       cwd=ROOT, env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def mutant(src, replacement, path):
    open(path, 'w', encoding='utf-8').write(src.replace(LINE, replacement))
    return path


def main():
    src = open(RULE, encoding='utf-8').read()
    # The control is only meaningful while the line it mutates exists exactly once. A second copy would be mutated
    # nowhere, and every check below would pass against an untouched rule.
    hits = src.count(LINE)
    check('the branch line the control mutates exists exactly once', hits == 1, '%d occurrences' % hits)
    if hits != 1:
        print('\n%d failure(s)' % len(FAILS))
        return 1

    tmp = tempfile.mkdtemp(prefix='bookctl_')
    rc, out = run(RULE)
    check('the unmutated rule passes the period test', rc == 0 and '0 failure(s)' in out, 'exit %d' % rc)

    always_true = mutant(src, 'has_book = True', os.path.join(tmp, 'rule_book_true.py'))
    rc, out = run(always_true)
    check('a rule that never drops a book multiple fails the test', rc != 0, 'exit %d' % rc)
    check('and it fails on the EGSA assertion, not somewhere else',
          'FAIL EGSA: the book multiple comes out of both sentences' in out, '')
    check('and it fails as an assertion, not a crash', 'Traceback' not in out, '')

    always_false = mutant(src, 'has_book = False', os.path.join(tmp, 'rule_book_false.py'))
    rc, out = run(always_false)
    check('a rule that drops every book multiple fails the test', rc != 0, 'exit %d' % rc)
    check('and it fails on the MOSC assertion, not somewhere else',
          'FAIL MOSC: its 10.8x stays' in out, '')
    check('and it fails as an assertion, not a crash', 'Traceback' not in out, '')

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
