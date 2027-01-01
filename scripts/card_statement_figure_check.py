#!/usr/bin/env python3
"""card_statement_figure_check.py: the ROCE and free-cash-flow figure a card prints, against the statement it came from.

WHY (main, 28 December 2026). Every gate on a card compares it to something inside the app: price to the store,
multiple to its own range, page price to the slim. None of them compares a card's ROCE or FCF to the statement the
figure was read from, so a wrong ROCE written onto a card has nothing standing between it and the reader. That is the
same shape as the PHAR misread, which an independent published summary caught and no gate would have.

WHAT IT DOES. For one code: run scripts/roce_fcf_from_statement.py on the statement text, read the figure the card
carries in fairvalue/capital_returns.json, and compare them at the precision the card prints.

A MISSING FIGURE IS A FINDING, NEVER A PASS. A card with no ROCE is reported as missing; a statement the reader refuses
is reported as refused with the reader's own reasons. Neither is silence.

Usage:
  python3 scripts/card_statement_figure_check.py ROOT --code ADCI --statement /tmp/adci.md
  python3 scripts/card_statement_figure_check.py ROOT --manifest fairvalue/statement_texts.json
  python3 scripts/card_statement_figure_check.py ROOT --code ADCI --reader-json /tmp/adci_reader.json
Options:
  --json      print the findings as JSON
  --report    findings do not fail the run (0), but a check that could not run still exits 2
Exit: 0 ran, nothing found; 1 a finding; 2 the check could not run (no manifest, no statement for a code, bad root,
      an unreadable record file, a reader that crashed rather than refusing).

THE SEVEN CASES. --selftest runs them in a temp root with a stub reader, so it needs nothing from the repo and writes
nothing into it. Cases 1-6 are the ones this check was built against on 28 December 2026; case 7 was added on
30 December 2026 because cases 1-6 all ran the default mode while the only caller in the workflow runs --report, so the
suite tested the branch and not the invocation:
  1. the card's figure matches the statement            -> 0 findings, exit 0
  2. the card prints 5.88 where the statement says 5.61 -> MISMATCH, exit 1
  3. the reader refuses the statement                   -> REFUSED (+ MISSING for the figure the card still carries), exit 1
  4. a code with no record in capital_returns.json      -> MISSING, exit 1
  5. no manifest at all, default mode                    -> COULD NOT RUN, exit 2
  6. --report with a finding                            -> prints it, exit 0
  7. the workflow's own argv (--manifest fairvalue/statement_texts.json --report) with no manifest present
                                                        -> COULD NOT RUN, exit 2. This is the case that stops the
                                                           two modes drifting apart: a check that could not run is
                                                           never green, and the workflow must not be able to say it is.
"""
import json
import os
import subprocess
import sys

RECORD = os.path.join('fairvalue', 'capital_returns.json')
READER = os.path.join('scripts', 'roce_fcf_from_statement.py')


def load_record(root, code):
    path = os.path.join(root, RECORD)
    if not os.path.isfile(path):
        raise SystemExit('card statement figure check: COULD NOT RUN - no %s' % RECORD)
    try:
        data = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        raise SystemExit('card statement figure check: COULD NOT RUN - %s is unreadable: %s' % (RECORD, e))
    return data.get(code)


def run_reader(root, code, statement):
    """The reader's own output. Exit 1 is a refusal with reasons (a finding); 2 is the reader failing to read the file
    (the check could not run for this code)."""
    path = os.path.join(root, READER)
    if not os.path.isfile(path):
        raise SystemExit('card statement figure check: COULD NOT RUN - no %s' % READER)
    p = subprocess.run([sys.executable, path, code, statement], capture_output=True, text=True)
    if p.returncode == 2:
        return None, 'the reader could not read the statement: %s' % (p.stdout or p.stderr).strip()[:200]
    try:
        return json.loads(p.stdout), None
    except Exception:
        return None, 'the reader printed no JSON (exit %d): %s' % (p.returncode, (p.stdout or p.stderr).strip()[:200])


def decimals(x):
    s = str(x)
    return len(s.split('.')[1]) if '.' in s else 0


def compare(code, record, reader):
    """Returns a list of (kind, message). kind is one of MISMATCH, MISSING, REFUSED."""
    out = []
    if not record:
        return [('MISSING', '%s carries no record in %s, so no ROCE or FCF is printed at all' % (code, RECORD))]
    roce = record.get('roce') or {}
    fcf = record.get('fcf') or {}
    if reader is None:
        return out
    if reader.get('roce_pct') is None:
        why = '; '.join(reader.get('absent') or []) or 'no reason given'
        out.append(('REFUSED', '%s the reader refuses this statement: %s' % (code, why[:220])))
    elif roce.get('value') is None:
        out.append(('MISSING', '%s the card carries no ROCE while the statement gives %.2f%%' % (code, reader['roce_pct'])))
    else:
        d = decimals(roce['value'])
        want = round(float(reader['roce_pct']), d)
        if abs(float(roce['value']) - want) > 10 ** -d / 2:
            out.append(('MISMATCH', '%s ROCE: the card prints %s, the statement gives %s (%.4f%% before rounding)'
                        % (code, roce['value'], want, float(reader['roce_pct']))))
    if reader.get('fcf') is None:
        if fcf.get('value') is not None:
            out.append(('MISSING', '%s the card carries an FCF of %s while the reader gives none' % (code, fcf['value'])))
    elif fcf.get('value') is None:
        out.append(('MISSING', '%s the card carries no FCF while the statement gives %s' % (code, reader['fcf'])))
    elif abs(float(fcf['value']) - float(reader['fcf'])) > 0.5:
        out.append(('MISMATCH', '%s FCF: the card prints %s, the statement gives %s' % (code, fcf['value'], reader['fcf'])))
    return out


def selftest():
    """The six cases this check was built against. Temp root, stub reader: nothing in the repo is read or written."""
    import contextlib
    import io
    import tempfile
    STUB = (
        'import json, sys\n'
        'mode = open(sys.argv[2], encoding="utf-8").read().strip()\n'
        'if mode == "refuse":\n'
        '    print(json.dumps({"roce_pct": None, "fcf": None,\n'
        '                      "absent": ["total_assets row only readable from the comparative"]}))\n'
        '    sys.exit(1)\n'
        'print(json.dumps({"roce_pct": 5.88 if mode == "match" else 5.61, "fcf": -91813822}))\n'
    )
    cases = []
    with tempfile.TemporaryDirectory() as tmp:
        root = os.path.join(tmp, 'root')
        os.makedirs(os.path.join(root, 'fairvalue'))
        os.makedirs(os.path.join(root, 'scripts'))
        with open(os.path.join(root, RECORD), 'w', encoding='utf-8') as f:
            json.dump({'ADCI': {'roce': {'value': 5.88}, 'fcf': {'value': -91813822}}}, f)
        with open(os.path.join(root, READER), 'w', encoding='utf-8') as f:
            f.write(STUB)
        for mode in ('match', 'diff', 'refuse'):
            with open(os.path.join(tmp, mode + '.txt'), 'w', encoding='utf-8') as f:
                f.write(mode)

        def run(argv):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(['prog'] + argv)
            return rc, buf.getvalue()

        def case(name, argv, want_rc, want_in):
            rc, out = run(argv)
            ok = rc == want_rc and all(w in out for w in want_in)
            cases.append((ok, name, rc, want_rc, out.strip().splitlines()[:3]))

        case('1 a matching figure is silence',
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'match.txt')], 0, ['0 finding(s)'])
        case('2 a different figure is a MISMATCH',
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'diff.txt')], 1, ['MISMATCH ADCI ROCE'])
        case('3 a refusing reader is REFUSED, not a pass',
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'refuse.txt')], 1, ['REFUSED ADCI', 'MISSING ADCI'])
        case('4 a code with no record is MISSING',
             [root, '--code', 'ZZZZ', '--statement', os.path.join(tmp, 'match.txt')], 1, ['MISSING ZZZZ'])
        # 8. A manifest that exists and names nothing must not read as a pass: it is the same empty run in a file.
        _empty = os.path.join(tmp, 'empty_manifest.json')
        with open(_empty, 'w', encoding='utf-8') as fh:
            fh.write('{}')
        case('8 an empty manifest is COULD NOT RUN, not zero checked',
             [root, '--manifest', _empty, '--report'], 2, ['COULD NOT RUN', 'names no code'])

        case('5 no manifest cannot run (default mode)',
             [root, '--manifest', os.path.join(tmp, 'none.json')], 2, ['COULD NOT RUN'])
        case('6 --report prints the finding and stays green',
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'diff.txt'), '--report'], 0,
             ['MISMATCH ADCI ROCE'])
        # 7. The workflow's own argv, character for character, with no manifest present: root '.', the manifest named
        # relatively, and --report. Run from a temp cwd so the manifest cannot exist and the argv is still the real one.
        here = os.getcwd()
        try:
            os.chdir(tmp)
            case('7 the workflow argv with no manifest is RED, not green',
                 ['.', '--manifest', 'fairvalue/statement_texts.json', '--report'], 2, ['COULD NOT RUN'])
        finally:
            os.chdir(here)

    for ok, name, rc, want_rc, first in cases:
        print('%s %s (rc=%d, wanted %d)' % ('ok  ' if ok else 'FAIL', name, rc, want_rc))
        if not ok:
            for line in first:
                print('     %s' % line)
    bad = [c for c in cases if not c[0]]
    print('statement figure check selftest: %d of %d cases pass' % (len(cases) - len(bad), len(cases)))
    return 0 if not bad else 1


def main(argv):
    args = argv[1:]
    if '--selftest' in args:
        return selftest()
    if not args:
        print(__doc__)
        return 0
    root = args[0]
    opts = {'--code': None, '--statement': None, '--manifest': None, '--reader-json': None}
    flags = set()
    i = 1
    while i < len(args):
        a = args[i]
        if a in opts:
            opts[a] = args[i + 1] if i + 1 < len(args) else None
            i += 2
        else:
            flags.add(a)
            i += 1
    report = '--report' in flags
    as_json = '--json' in flags

    jobs = []
    if opts['--manifest']:
        mpath = opts['--manifest']
        if not os.path.isfile(mpath):
            print('card statement figure check: COULD NOT RUN - no manifest at %s, so nothing was compared' % mpath)
            return 2
        man = json.load(open(mpath, encoding='utf-8'))
        # The manifest is written by the readers, so it accepts both shapes: a bare code -> path map, and the richer
        # record that carries the statement's date and the sha256 of the bytes the reader actually read. A dict value
        # must name its text, or the entry is a record of a statement nobody can point at.
        # A MANIFEST THAT NAMES NOTHING IS A CHECK THAT CHECKED NOTHING (1 January 2027). A bare {} ran over zero
        # codes and printed "0 code(s) checked, 0 finding(s), 0 could not run" with exit 0 under --report: the exact
        # shape this repo keeps finding, an empty run reading as a pass. And {"codes": {}} fell back to the whole
        # document, so "codes" itself became a code with no text. The codes block is now read as a block, and a
        # manifest that names no code stops the run instead of passing it.
        block = man.get('codes') if isinstance(man, dict) and isinstance(man.get('codes'), dict) else man
        if not isinstance(block, dict) or not block:
            print('card statement figure check: COULD NOT RUN - the manifest at %s names no code, so nothing was '
                  'compared' % mpath)
            return 2
        for code, val in sorted(block.items()):
            if isinstance(val, dict):
                path = val.get('text') or val.get('path')
            else:
                path = val
            jobs.append((code, path))
    elif opts['--code']:
        jobs.append((opts['--code'], opts['--statement']))
    else:
        print('card statement figure check: COULD NOT RUN - neither --code nor --manifest was given')
        return 2

    findings, checked, could_not = [], 0, []
    for code, statement in jobs:
        record = load_record(root, code)
        if opts['--reader-json']:
            reader = json.load(open(opts['--reader-json'], encoding='utf-8'))
            err = None
        elif statement and os.path.isfile(statement):
            reader, err = run_reader(root, code, statement)
        else:
            reader, err = None, 'no statement text for %s (%s)' % (code, statement or 'none given')
        if err:
            could_not.append('%s: %s' % (code, err))
            continue
        got = compare(code, record, reader)
        findings.extend(got)
        checked += 1

    for kind, msg in findings:
        print('%s %s' % (kind, msg))
    for msg in could_not:
        print('COULD-NOT-RUN %s' % msg)
    print('statement figure check: %d code(s) checked, %d finding(s), %d could not run' % (checked, len(findings), len(could_not)))
    if as_json:
        print(json.dumps({'checked': checked, 'findings': [{'kind': k, 'message': m} for k, m in findings],
                          'could_not_run': could_not}, ensure_ascii=False, indent=1))
    if could_not:
        return 2
    if findings and not report:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
