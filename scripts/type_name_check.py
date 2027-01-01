#!/usr/bin/env python3
"""type_name_check.py: run the type checker for the ONE error class the build cannot see, and fail on a new one.

WHY (1 January 2027, live outage). ui2026/CapitalReturns.tsx called `loadAll()` after its definition was deleted. esbuild
strips types without checking them, so the build was green; tsconfig.check.json has existed all along with strict + noEmit
and **/*.ts(x) included, and NOTHING EVER RAN IT - typescript was not even a dependency. So the pipeline has never
type-checked a single line, and a free call to an undeclared name is exactly the error it would have reported:
TS2304 "Cannot find name".

WHAT IT CHECKS: tsc over tsconfig.check.json, filtered to the undefined-name class (TS2304 cannot find name, TS2552 cannot
find name did you mean). That is no-undef, and it is the class the outage belongs to. The rest of tsc's output is not read
here: with no @types/react installed the tree reports 8,196 errors, almost all of them missing-declaration noise, and a
check that reports 8,196 things is a check nobody runs.

THE BASELINE IS DATED AND SMALL. Two TS2304 errors exist in the tree today, both in ui2026/DecisionCard.tsx, both older than
this check; they are recorded with their file and name so a NEW one fails while those two wait for a decision. A baseline
without a reason beside each entry is how a check stops checking.

Run: python3 scripts/type_name_check.py            exit 1 on any name error not in the baseline
     python3 scripts/type_name_check.py --update   rewrite the baseline from the current tree (use deliberately)
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSC = os.path.join(ROOT, 'node_modules', 'typescript', 'bin', 'tsc')
BASELINE = os.path.join(ROOT, 'type_name_baseline.json')
LINE = re.compile(r'^(.+?)\((\d+),(\d+)\): error (TS2304|TS2552): (.+)$')


def run_tsc():
    if not os.path.exists(TSC):
        return None
    p = subprocess.run(['node', TSC, '-p', 'tsconfig.check.json', '--noEmit'],
                       capture_output=True, text=True, timeout=600, cwd=ROOT)
    return p.stdout + p.stderr


def main():
    out = run_tsc()
    if out is None:
        print('type_name_check: typescript is not installed (node_modules/typescript/bin/tsc is missing), so nothing was '
              'checked. That is a failure, not a pass: the pipeline shipped an undefined name on 1 January 2027 because '
              'no type check ran at all. Install typescript (npm i --no-save typescript) or restore the dependency.')
        return 1
    found = []
    for line in out.splitlines():
        m = LINE.match(line.strip())
        if m:
            found.append({'file': m.group(1), 'line': int(m.group(2)), 'code': m.group(4), 'message': m.group(5)})
    if '--update' in sys.argv:
        json.dump({'note': 'undefined-name errors present when this check was added, 1 January 2027; each one waits for a '
                           'decision, and any name not listed here fails the check',
                   'entries': found}, open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('type_name_check: baseline written with %d entr(ies)' % len(found))
        return 0
    try:
        known = json.load(open(BASELINE, encoding='utf-8'))['entries']
    except Exception:
        known = []
    key = lambda e: (e['file'], e['message'])
    known_keys = {key(e) for e in known}
    new = [e for e in found if key(e) not in known_keys]
    print('type_name_check: %d undefined-name error(s), %d known, %d new' % (len(found), len(found) - len(new), len(new)))
    for e in new:
        print('  %s(%d): %s %s' % (e['file'], e['line'], e['code'], e['message']))
    if new:
        print('type_name_check: a name the file never defines is a page that renders blank at runtime, and esbuild will '
              'happily bundle it. This is the class that took the stock pages down on 1 January 2027.')
        return 1
    print('type_name_check: no new undefined names')
    return 0


if __name__ == '__main__':
    sys.exit(main())
