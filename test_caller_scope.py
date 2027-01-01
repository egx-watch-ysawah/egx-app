#!/usr/bin/env python3
"""Proves the caller check's scope is the repository, not the machine it runs on.

Two ways the old walk let the machine decide what was being checked, both of which a green run hid:

  * an untracked file invented an orphan. A scratch .tsx left in the tree by a render harness exported a
    symbol nothing used, and the check went red on a file that is not in the repository.
  * an untracked file stood in as a consumer. referenced() searched every file the walk found, so a scratch
    file that merely mentioned a symbol made a symbol with no real reader look consumed, and the check went
    green on an orphan.

The fix is that rel_files() asks git for the repository's own file list. These assertions are the proof: an
untracked file cannot add to the count, cannot invent an orphan, and cannot mask one.

Run: python3 test_caller_scope.py
"""
import os
import subprocess
import sys
import tempfile
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, 'scripts', 'caller_check.py')

CLEAN = {
    'a.tsx': "export function usedThing() { return 1; }\n",
    'b.tsx': "import { usedThing } from './a';\nconsole.log(usedThing());\n",
}
ORPHAN = {'c.tsx': "export const orphanSym = 1;\n"}
ALLOW = '{\n "baseline_entries": 0,\n "entries": []\n}\n'

fails = []


def check(cond, label, detail=''):
    print(('PASS ' if cond else 'FAIL ') + label + ((' | ' + detail) if detail and not cond else ''))
    if not cond:
        fails.append(label)


def make_tree(files):
    root = tempfile.mkdtemp(prefix='caller-scope-')
    for name, body in files.items():
        path = os.path.join(root, name)
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(body)
    os.makedirs(os.path.join(root, 'scripts'), exist_ok=True)
    with open(os.path.join(root, 'scripts', 'caller_allow.json'), 'w', encoding='utf-8') as fh:
        fh.write(ALLOW)
    subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    return root


def run(root):
    p = subprocess.run([sys.executable, CHECK, root], capture_output=True, text=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def count_of(out):
    for line in out.splitlines():
        if line.startswith('caller check:'):
            return int(line.split()[2])
    return None


def main():
    root = make_tree(CLEAN)
    rc, out = run(root)
    check(rc == 0, 'clean tree passes', out.strip()[-200:])
    n_tracked = count_of(out)
    check(n_tracked == 3, 'clean tree counts its three tracked files', 'got %r' % (n_tracked,))

    with open(os.path.join(root, 'scratch_export.tsx'), 'w', encoding='utf-8') as fh:
        fh.write('export const scratchUnusedThing = 1;\n')
    rc, out = run(root)
    check(rc == 0, 'untracked scratch file does not invent an orphan', out.strip()[-200:])
    check(count_of(out) == n_tracked, 'untracked scratch file does not change the count',
          'got %r want %r' % (count_of(out), n_tracked))
    check('scratchUnusedThing' not in out, 'the scratch symbol is never named', out.strip()[-200:])
    os.remove(os.path.join(root, 'scratch_export.tsx'))

    with open(os.path.join(root, 'c.tsx'), 'w', encoding='utf-8') as fh:
        fh.write(ORPHAN['c.tsx'])
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    rc, out = run(root)
    check(rc == 1 and 'orphanSym' in out, 'a tracked orphan is reported', out.strip()[-200:])
    with open(os.path.join(root, 'scratch_mention.tsx'), 'w', encoding='utf-8') as fh:
        fh.write('const consumer = orphanSym;\n')
    rc, out = run(root)
    check(rc == 1 and 'orphanSym' in out, 'an untracked mention does not mask a tracked orphan', out.strip()[-200:])

    # THE RULE APPLIED PER OBJECT TYPE (main, 1 January 2027). An export a suite imports is consumed; a script only a
    # suite runs is not. Both cases are here because the first was wrong for six hours tonight and the second is the
    # reason the rule exists at all.
    with open(os.path.join(root, 'c.tsx'), 'w', encoding='utf-8') as fh:
        fh.write("export const suiteOnlyExport = 1;\n")
    with open(os.path.join(root, 'test_c.tsx'), 'w', encoding='utf-8') as fh:
        fh.write("import { suiteOnlyExport } from './c';\nconsole.log(suiteOnlyExport);\n")
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    rc, out = run(root)
    check('suiteOnlyExport' not in out, 'an export imported only by a suite is consumed, not an orphan', out.strip()[-300:])

    with open(os.path.join(root, 'scripts', 'helper_only_tested.py'), 'w', encoding='utf-8') as fh:
        fh.write("print('helper')\n")
    with open(os.path.join(root, 'test_helper.py'), 'w', encoding='utf-8') as fh:
        fh.write("import subprocess\nsubprocess.run(['python3', 'scripts/helper_only_tested.py'])\n")
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    rc, out = run(root)
    check('helper_only_tested.py' in out, 'a script run only by its own test is still an orphan', out.strip()[-300:])

    shutil.rmtree(root, ignore_errors=True)
    if fails:
        print('FAILED %d' % len(fails))
        return 1
    print('ALL PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
