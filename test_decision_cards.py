#!/usr/bin/env python3
"""scripts/check_decision_cards.py has to fail on the defect it exists for, not just pass on the tree.

The suites here build small trees and run the real check against them, so the assertion is about the check's
behaviour and not about a copy of its logic. The case that matters is the third one: a ready code whose page draws
nothing and which the DEC fallback does not cover. A check that only ever ran against a clean repo would pass that
case by never seeing it.

Run: python3 test_decision_cards.py [ROOT]
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, 'scripts', 'check_decision_cards.py')
PAGES = os.path.join('studies_rest', 'studies_rest', 'pages')
FILLED = {'up': ['إيراد +32%'], 'down': ['هامش 4.7%'], 'flip': 'استمرار الربح الربعي.'}
BLANK = {'up': [], 'down': [], 'flip': ''}

passed = 0
failed = 0


def ok(name):
    global passed
    passed += 1
    print('PASS', name)


def bad(name, why):
    global failed
    failed += 1
    print('FAIL', name, '-', why)


def tree(ready, pages, dec_body='AAA: { up: ["x"], down: ["y"], flip: "z" },\n'):
    """A minimal repo: guide.tsx with a DEC literal (or none), pages/index.json, pages/<CODE>.json."""
    root = tempfile.mkdtemp(prefix='deccards-')
    if dec_body is not None:
        with open(os.path.join(root, 'guide.tsx'), 'w', encoding='utf-8') as fh:
            fh.write('const EMPTY_DEC = { up: [], down: [], flip: "" };\nconst DEC: any = {\n' + dec_body + '};\n')
    else:
        with open(os.path.join(root, 'guide.tsx'), 'w', encoding='utf-8') as fh:
            fh.write('const EMPTY_DEC = { up: [], down: [], flip: "" };\n')
    d = os.path.join(root, PAGES)
    os.makedirs(d)
    with open(os.path.join(d, 'index.json'), 'w', encoding='utf-8') as fh:
        json.dump({'ready': ready}, fh)
    for code, dec in pages.items():
        with open(os.path.join(d, code + '.json'), 'w', encoding='utf-8') as fh:
            json.dump({'stocks': {code: {'dec_ar': dec}}}, fh)
    return root


def run(root):
    r = subprocess.run([sys.executable, CHECK, root], capture_output=True, text=True)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def main(argv):
    real = argv[1] if len(argv) > 1 else HERE

    rc, out = run(tree(['AAA'], {'AAA': FILLED}))
    if rc == 0 and 'card from page: 1' in out:
        ok('a page that draws a card passes and is counted as drawn from the page')
    else:
        bad('a page that draws a card passes', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(tree(['AAA'], {'AAA': BLANK}))
    if rc == 0 and 'card from DEC: 1' in out:
        ok('a page that draws nothing is filled by DEC and passes')
    else:
        bad('a page that draws nothing is filled by DEC', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(tree(['AAA', 'BBB'], {'AAA': FILLED, 'BBB': BLANK}))
    if rc == 1 and 'EMPTY BBB' in out and 'EMPTY DECISION CARD: 1' in out:
        ok('a ready code with an empty page dec and no DEC entry fails the build and is named')
    else:
        bad('an empty card fails the build', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(tree(['AAA'], {'AAA': {'up': [], 'down': [], 'flip': '   '}},
                        dec_body='BBB: { up: ["x"], down: ["y"], flip: "z" },\n'))
    if rc == 1 and 'EMPTY AAA' in out:
        ok('a whitespace-only flip line is an empty card, not a drawn one')
    else:
        bad('a whitespace-only flip is empty', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(tree(['AAA'], {'AAA': FILLED}, dec_body=None))
    if rc == 1 and 'no `const DEC = {...}` literal' in out:
        ok('a guide.tsx without the DEC literal fails loudly instead of passing on an empty fallback')
    else:
        bad('a missing DEC literal fails loudly', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(tree(['AAA'], {'AAA': FILLED}, dec_body='\n'))
    if rc == 1 and 'parsed to zero entries' in out:
        ok('a DEC literal that parses to zero entries is a hard failure')
    else:
        bad('a zero-entry DEC literal is a hard failure', 'rc=%d out=%r' % (rc, out[-300:]))

    rc, out = run(real)
    with open(os.path.join(real, PAGES, 'index.json'), encoding='utf-8') as fh:
        n = len(json.load(fh)['ready'])
    if rc == 0 and ('ready codes: %d ' % n) in out and ('card from page: %d ' % n) in out:
        ok('the real tree passes and the count it prints matches pages/index.json (%d ready codes)' % n)
    else:
        bad('the real tree passes', 'rc=%d out=%r' % (rc, out[-300:]))

    print('%d passed, %d failed' % (passed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
