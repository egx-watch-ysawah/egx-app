#!/usr/bin/env python3
"""type_name_check.py: run the type checker for the ONE error class the build cannot see, and fail on a new one.

WHY (1 January 2027, live outage). ui2026/CapitalReturns.tsx called `loadAll()` after its definition was deleted. esbuild
strips types without checking them, so the build was green; tsconfig.check.json has existed all along with strict + noEmit
and **/*.ts(x) included, and NOTHING EVER RAN IT - typescript was not even a dependency. So the pipeline has never
type-checked a single line, and a free call to an undeclared name is exactly the error it would have reported:
TS2304 "Cannot find name".

WHAT IT CHECKS: tsc over tsconfig.check.json, EVERY error, against a baseline. The first version of this file read only the
undefined-name class (TS2304/TS2552), because with no @types/react installed the tree reported 8,196 errors and 8,196 things
is a check nobody runs. @types/react and @types/react-dom are now dependencies, and the real number is 70 - so the filter is
gone and the whole checker is read. A new error of any kind fails the gate.

THE BASELINE IS DATED AND ITS ENTRIES ARE COUNTED. 70 errors exist in the tree today; they are recorded by file and message
so a NEW one fails while those wait. A baseline without a reason beside each entry is how a check stops checking, so the
file carries the date and the breakdown, and the count is the thing to watch come down.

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
LINE = re.compile(r'^(.+?)\((\d+),(\d+)\): error (TS\d+): (.+)$')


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
        json.dump({'note': 'type errors present when this check was added, 1 January 2027; the ceiling may not rise, a new '
                           'error fails the check, and the count comes down by class',
                   'ceiling': len(found), 'entries': found},
                  open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('type_name_check: baseline written with %d entr(ies)' % len(found))
        return 0
    try:
        known = json.load(open(BASELINE, encoding='utf-8'))['entries']
    except Exception:
        known = []
    # THE BASELINE MAY NOT RISE (main, 1 January 2027). A list of known errors that can grow is a debt being rolled over;
    # one that can only stay the same or shrink is a debt being paid. The ceiling is the count on the day the check was
    # written, and bringing it down by class is the work - a new error is refused even if the total would still fit under
    # the ceiling, because the ceiling is a floor under the standard, not a budget to spend.
    ceiling = None
    try:
        ceiling = json.load(open(BASELINE, encoding='utf-8')).get('ceiling')
    except Exception:
        pass
    key = lambda e: (e['file'], e['message'])
    known_keys = {key(e) for e in known}
    new = [e for e in found if key(e) not in known_keys]
    # THE BASELINE MAY NOT RISE (main, 1 January 2027): a count above the ceiling is refused even when the entries are all
    # known ones, because a baseline that can grow is a debt being rolled over rather than paid down.
    if ceiling is not None and len(found) > ceiling:
        print('type_name_check: %d error(s) against a ceiling of %d - the baseline may not rise' % (len(found), ceiling))
        for e in new:
            print('  NEW %s: %s' % (e['file'], e['message']))
        return 1
    print('type_name_check: %d error(s) from tsc (ceiling %s), %d in the baseline, %d new'
          % (len(found), ceiling, len(found) - len(new), len(new)))
    for e in new:
        print('  %s(%d): %s %s' % (e['file'], e['line'], e['code'], e['message']))
    if new:
        print('type_name_check: a new type error is a thing the build cannot see - esbuild strips types without checking '
              'them - and the undefined-name class among them took the stock pages down on 1 January 2027.')
        return 1
    print('type_name_check: no new type errors')
    return 0


if __name__ == '__main__':
    sys.exit(main())
