#!/usr/bin/env python3
"""test_served_paths.py: the served-writers check must be able to fail, and must name what it found.

A check that cannot fail is a check nobody has to answer (22 December 2026). So this asserts three things, in the order
they can go wrong:

1. THE EXTRACTION PRODUCES PATHS. If the extractor stops recognising the shapes the app uses, it returns an empty set
   and every later pass is silent - the worst outcome, because a silent check reads as a passing one.
2. dist_ok() DISCRIMINATES. A path that exists in the built tree must pass, and the same path must fail against a tree
   that does not contain it. A stub that always returns True passes every real run and proves nothing.
3. THE CHECK RUNS AGAINST THIS TREE. With a built dist/ present, the whole check exits 0 on a clean tree - and when one
   required file is removed from a copy of that tree, it exits 1 and names that file. That is the assertion the guard
   exists for, exercised rather than assumed.

Exit 1 on any of the three. Nothing here writes outside a temporary directory.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'served_paths_check.py')


def load():
    spec = importlib.util.spec_from_file_location('served_paths_check', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    m = load()
    static, families, external, unextractable = m.collect()
    if not static:
        print('FAIL the extractor produced no paths at all: every pass after this one is silent')
        return 1
    print('ok extraction: %d path(s), %d family(ies), %d unextractable' % (len(static), len(families), len(unextractable)))

    # A tree built HERE, from the extractor's own output, so the test does not depend on a local build being complete:
    # every path it says the app asks for is created, then the check must pass; one is deleted, then it must fail and
    # name it. That is the assertion the guard exists for, exercised end to end against the real script.
    tmp = tempfile.mkdtemp(prefix='served-paths-')
    try:
        tree = os.path.join(tmp, 'dist')
        for path in sorted(static):
            full = os.path.join(tree, path)
            os.makedirs(os.path.dirname(full) or tree, exist_ok=True)
            with open(full, 'w', encoding='utf8') as fh:
                fh.write('{}')
        for base in sorted(families):
            full = os.path.join(tree, base + 'PROBE.json')
            os.makedirs(os.path.dirname(full) or tree, exist_ok=True)
            with open(full, 'w', encoding='utf8') as fh:
                fh.write('{}')

        clean = subprocess.run([sys.executable, SCRIPT, '--dist', tree], capture_output=True, text=True)
        if clean.returncode != 0:
            print('FAIL the check exits %d on a tree containing every path it extracted:\n%s'
                  % (clean.returncode, (clean.stdout or '')[-900:]))
            return 1
        print('ok whole check: exit 0 on a tree built from its own extraction (%d path(s), %d family(ies))'
              % (len(static), len(families)))

        probe = sorted(static)[0]
        os.remove(os.path.join(tree, probe))
        broken = subprocess.run([sys.executable, SCRIPT, '--dist', tree], capture_output=True, text=True)
        if broken.returncode == 0:
            print('FAIL the check passes after %r was deleted: it cannot fail on a missing file' % probe)
            return 1
        if probe not in (broken.stdout or ''):
            print('FAIL the check failed but did not name %r:\n%s' % (probe, (broken.stdout or '')[-900:]))
            return 1
        print('ok removal: exit %d and %r named' % (broken.returncode, probe))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('PASS the served-writers check extracts, discriminates, passes clean, and fails naming the file')
    return 0


if __name__ == '__main__':
    sys.exit(main())
