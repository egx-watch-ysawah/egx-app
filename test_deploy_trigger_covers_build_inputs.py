#!/usr/bin/env python3
"""The deploy trigger must follow build.mjs, not a list somebody remembers (1 January 2027).

daily-build's push trigger was an allowlist of served paths and it grew on every miss: .tsx/.css (28 December), two
opportunity files and three data directories (30 December), six fairvalue files (1 January). Each entry was added after a
reader-visible change had already sat on main, and on 1 January a .py/.json/.yml commit carrying the resolved ledger fired
nothing at all and needed a hand dispatch. It is now a paths-ignore list: name what CANNOT change a page, let everything
else deploy.

This suite holds that inversion in place. It fails when:
  1. the push trigger goes back to a `paths:` allowlist - the shape that has now missed four times;
  2. an ignored top-level name is something build.mjs reads (the site would stop following main for it);
  3. an ignored pattern is broad enough to swallow a served file type (*.json, *.tsx, *.ts, *.css, *.html, or a bare **);
  4. a directory build.mjs copies into dist is ignored.
Each check is proven against a synthetic workflow in the self-test, so a green here cannot mean the checks never ran.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
WF = os.path.join(ROOT, '.github/workflows/daily.yml')
BUILD = os.path.join(ROOT, 'build.mjs')
SERVED_EXT = ('.json', '.tsx', '.ts', '.css', '.html', '.webmanifest', '.png')
BUILD_DIRS = ('idx', 'store', 'studies_rest', 'gold', 'fairvalue', 'face', 'ui2026')

fails = 0


def t(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


def push_block(text):
    m = re.search(r'^  push:\n(.*?)(?=^  \w|\Z)', text, re.S | re.M)
    return m.group(1) if m else ''


def ignore_entries(block):
    out, on = [], False
    for line in block.splitlines():
        if re.match(r'\s+paths-ignore:\s*$', line):
            on = True; continue
        if on:
            m = re.match(r"\s+-\s+'([^']+)'", line)
            if m:
                out.append(m.group(1))
            elif line.strip() and not line.strip().startswith('#'):
                break
    return out


def check(text, build_src):
    """Returns the list of faults for a workflow body and a build.mjs body."""
    block = push_block(text)
    faults = []
    if not block:
        return ['the push trigger is missing entirely']
    if re.search(r'^\s+paths:\s*$', block, re.M):
        faults.append('the push trigger is an allowlist again (paths:), the shape that missed four times')
    entries = ignore_entries(block)
    if not entries:
        faults.append('the push trigger has no paths-ignore entries')
    for e in entries:
        if e in ('**', '**/*', '*'):
            faults.append('ignored %r is a catch-all: it would stop the site following main' % e)
        if any(e.endswith(ext) for ext in SERVED_EXT) and not e.startswith('test'):
            faults.append('ignored %r swallows a served file type' % e)
        top = e.split('/')[0].strip('*')
        if top in BUILD_DIRS:
            faults.append('ignored %r but build.mjs copies %s into dist' % (e, top))
        if top and re.search(r"['\"/]%s[/'\"]" % re.escape(top), build_src):
            faults.append('ignored %r but build.mjs reads %s' % (e, top))
    return faults


def selftest(build_src):
    good = '  push:\n    branches: [main]\n    paths-ignore:\n      - \'**.md\'\n      - \'docs/**\'\n  schedule:\n    - cron: "0 0 * * *"\n'
    f = check(good, build_src)
    print(('PASS ' if not f else 'FAIL ') + 'selftest clean workflow: ' + (', '.join(f) or 'no faults'))
    cases = {
        'allowlist returns': ('  push:\n    branches: [main]\n    paths:\n      - \'**.tsx\'\n  schedule:\n', 'allowlist'),
        'catch-all ignore': ('  push:\n    branches: [main]\n    paths-ignore:\n      - \'**\'\n  schedule:\n', 'catch-all'),
        'served type ignored': ('  push:\n    branches: [main]\n    paths-ignore:\n      - \'**.json\'\n  schedule:\n', 'served file type'),
        'build input ignored': ('  push:\n    branches: [main]\n    paths-ignore:\n      - \'store/**\'\n  schedule:\n', 'build.mjs copies'),
        'build-read name ignored': ('  push:\n    branches: [main]\n    paths-ignore:\n      - \'gold/**\'\n  schedule:\n', 'build.mjs'),
    }
    ok = not f
    for name, (body, needle) in cases.items():
        fs = check(body, build_src)
        hit = any(needle in x for x in fs)
        print(('PASS ' if hit else 'FAIL ') + 'selftest %s: %s' % (name, fs or 'nothing caught'))
        ok = ok and hit
    return ok


def main():
    build_src = open(BUILD, encoding='utf-8').read()
    if not selftest(build_src):
        print('FAIL the self-test could not show every check firing, so its verdict below means nothing')
        return 1
    text = open(WF, encoding='utf-8').read()
    faults = check(text, build_src)
    for f in faults:
        print('FAIL ' + f)
    if not faults:
        entries = ignore_entries(push_block(text))
        print('PASS the push trigger is an ignore list of %d entries and every one is outside build.mjs: %s'
              % (len(entries), ' '.join(entries)))
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
