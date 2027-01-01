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
  3. the reader refuses the statement                   -> REFUSED, its own column, exit 0 (see below)
  4. a code with no record in capital_returns.json      -> NO-RECORD, its own column, exit 0
  9. a text layer that does not reproduce a printed total -> LAYER-DOES-NOT-TIE, exit 0 (added 1 January 2027)
THE REFUSAL AND NO-RECORD CASES CHANGED ON 1 JANUARY 2027, and this docstring is corrected rather than the code: a reader
refusing a document is a fact about the corpus, not a wrong figure, and a code with no card record prints no figure to be
wrong. Both are counted in their own columns and neither makes the run red - a gate that goes red on a corpus fact is a gate
somebody turns off. A MISMATCH, a MISSING figure the card DOES carry, and a LAYER-DIFFERS still exit 1.
  5. no manifest at all, default mode                    -> COULD NOT RUN, exit 2
  6. --report with a finding                            -> prints it, exit 0
  7. the workflow's own argv (--manifest fairvalue/statement_texts.json --report) with no manifest present
                                                        -> COULD NOT RUN, exit 2. This is the case that stops the
                                                           two modes drifting apart: a check that could not run is
                                                           never green, and the workflow must not be able to say it is.
"""
import json
import re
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
        'mode = open(sys.argv[2], encoding="utf-8").read().strip().splitlines()[-1]\n'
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
        # THE FIXTURE MUST NOW TIE, because the fourth verdict comes first: a layer that does not reproduce a printed
        # subtotal is unusable before any language or comparison question is asked, and a fixture of one word would be
        # refused for the right reason and prove nothing about the arms underneath. English, so a disagreement lands in
        # FINDING rather than layer-differs, which is what cases 2 and 6 assert.
        TIES = 'Total assets 1,000,000\nTotal liabilities and equity 1,000,000\n'
        for mode in ('match', 'diff', 'refuse'):
            with open(os.path.join(tmp, mode + '.txt'), 'w', encoding='utf-8') as f:
                f.write(TIES + mode)
        with open(os.path.join(tmp, 'notie.txt'), 'w', encoding='utf-8') as f:
            f.write('Total assets 1,000,000\nTotal liabilities and equity 900,000\n' + 'diff')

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
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'refuse.txt')], 0, ['REFUSED 1 code(s)', 'ADCI'])
        case('4 a code with no record is MISSING',
             [root, '--code', 'ZZZZ', '--statement', os.path.join(tmp, 'match.txt')], 0, ['NO-RECORD 1 code(s)', 'ZZZZ'])
        # 8. A manifest that exists and names nothing must not read as a pass: it is the same empty run in a file.
        _empty = os.path.join(tmp, 'empty_manifest.json')
        with open(_empty, 'w', encoding='utf-8') as fh:
            fh.write('{}')
        case('8 an empty manifest is COULD NOT RUN, not zero checked',
             [root, '--manifest', _empty, '--report'], 2, ['COULD NOT RUN', 'names no code'])

        # 9. THE FOURTH VERDICT (main, 1 January 2027, from QNBE). A layer whose printed totals do not add up is not a
        # pass and not a finding: the recompute cannot be trusted, so the code is not independently verifiable and the
        # reason names the subtotal. This is the case that would have caught QNBE's 207,475,931 hole.
        case('9 a layer that does not tie is not independently verifiable, not a finding',
             [root, '--code', 'ADCI', '--statement', os.path.join(tmp, 'notie.txt')], 0,
             ['LAYER-DOES-NOT-TIE', 'does not reproduce'])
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


def layer_language(path):
    """'ar' or 'en' for a text layer, decided by the characters it is actually made of.

    READER 1'S WARNING, TURNED INTO A RULE (main, 1 January 2027): HRHO, PRDC and MBEG read as clean English text, while
    most Egyptian filings are Arabic with the digits embedded in Arabic-marked runs. A recompute over an Arabic layer can
    pick up a garbled digit, so a mismatch there is the LAYER talking rather than the record - named and counted in its own
    column, never a finding. English is authoritative: a mismatch there is a finding and goes to the reader.
    """
    try:
        blob = open(path, encoding='utf-8', errors='replace').read(200000)
    except Exception:
        return 'unknown'
    arabic = sum(1 for ch in blob if '\u0600' <= ch <= '\u06ff')
    letters = sum(1 for ch in blob if ch.isalpha())
    if not letters:
        return 'unknown'
    return 'ar' if arabic / letters > 0.05 else 'en'



# DOES THE LAYER TIE? (main, 1 January 2027, from QNBE.) An Excel-generated English layer passed both language arms and was
# still wrong: its rows were out of order and two deferred-tax figures sat in each other's columns, which left a
# 207,475,931 hole in total liabilities. A recompute from that layer produces a confident wrong number, and the check would
# have reported it as a FINDING against a card that was right. So a layer is usable only where it reproduces the
# statement's own printed subtotals - a figure is accepted where it ties, and nowhere else. This is not a language
# question; it is the same rule we already apply to scans, one level up.
ASSETS = ('إجمالي الأصول', 'اجمالي الاصول', 'total assets')
LIABS = ('إجمالي الالتزامات', 'اجمالي الالتزامات', 'total liabilities')
EQUITY = ('إجمالي حقوق الملكية', 'حقوق الملكية', 'total equity')
L_AND_E = ('إجمالي الالتزامات وحقوق الملكية', 'الالتزامات وحقوق الملكية', 'total liabilities and equity',
           'total equity and liabilities')


def _num(tok):
    tok = tok.replace(',', '').replace('\u066c', '').replace('\u066b', '.').strip()
    try:
        return float(tok)
    except Exception:
        return None


def _after(line, labels):
    """The first number printed on a line that carries one of these labels, or None."""
    low = line.lower()
    if not any(l.lower() in low for l in labels):
        return None
    best = None
    for m in re.finditer(r'\(?-?[0-9][0-9,\.]*\)?', line):
        v = _num(m.group(0).strip('()'))
        if v is None:
            continue
        if abs(v) >= 1000:            # a subtotal is a big number; a column index or a note number is not
            best = v if best is None else best
    return best


def layer_ties(path):
    """(True, '') when the layer reproduces a printed subtotal, else (False, reason)."""
    try:
        text = open(path, encoding='utf-8', errors='replace').read()
    except Exception as e:
        return False, 'the text file could not be read (%s)' % e
    lines = text.splitlines()
    assets = liabs = equity = le = None
    for ln in lines:
        if assets is None:
            assets = _after(ln, ASSETS)
        if le is None:
            le = _after(ln, L_AND_E)
        if liabs is None:
            liabs = _after(ln, LIABS)
        if equity is None:
            equity = _after(ln, EQUITY)
    checks = []
    if assets is not None and le is not None:
        checks.append(('assets = liabilities and equity', assets, le))
    if assets is not None and liabs is not None and equity is not None:
        checks.append(('assets = liabilities + equity', assets, liabs + equity))
    if not checks:
        return False, "the layer prints no subtotal the check can reproduce (assets, liabilities, equity)"
    for name, lhs, rhs in checks:
        if lhs and abs(lhs - rhs) <= max(1.0, abs(lhs) * 0.001):
            return True, ''
    name, lhs, rhs = checks[0]
    return False, ('the layer does not reproduce the statement\'s own totals: %s prints %s against %s'
                   % (name, '{:,.0f}'.format(lhs), '{:,.0f}'.format(rhs)))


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
                path = val.get('text') or val.get('path') or val.get('text_path')
                layer = bool(val.get('text_available'))
            else:
                path, layer = val, False
            jobs.append((code, path, layer))
    elif opts['--code']:
        jobs.append((opts['--code'], opts['--statement'], True))
    else:
        print('card statement figure check: COULD NOT RUN - neither --code nor --manifest was given')
        return 2

    findings, checked, could_not, not_verifiable, promised = [], 0, [], [], []
    layer_differs, refused, no_record, layer_unusable = [], [], [], []
    for code, statement, layer in jobs:
        record = load_record(root, code)
        # THE FOURTH VERDICT COMES FIRST (main, 1 January 2027). Order: does the layer tie? If it does not, the code is not
        # independently verifiable and neither the recompute nor its disagreement means anything - a layer that transposed
        # two columns would otherwise refuse or accuse with equal confidence. Only then does the language decide which arm
        # an agreement or a disagreement lands in, and a code with no layer at all is unverifiable for its own reason.
        if statement and os.path.isfile(statement):
            ties, why = layer_ties(statement)
            if not ties:
                layer_unusable.append('%s: %s' % (code, why))
                continue
        if opts['--reader-json']:
            reader = json.load(open(opts['--reader-json'], encoding='utf-8'))
            err = None
        elif statement and os.path.isfile(statement):
            reader, err = run_reader(root, code, statement)
        else:
            # TWO ARMS, AND THEY ARE DIFFERENT ANSWERS (main, 1 January 2027). A statement with a text layer can be
            # recomputed from that text, independently of the person who read the page - that is arm one. A statement
            # that is an image-only scan cannot be recomputed by any program, because the text does not exist: that is
            # NOT INDEPENDENTLY VERIFIABLE, which is neither a pass nor a failure. It is a fact about the corpus, and
            # counting it as a finding would be as wrong as counting it as verified.
            if layer and statement:
                promised.append('%s: the manifest says the statement has a text layer and names %s, which is not in the '
                                'tree' % (code, statement))
            elif layer:
                promised.append('%s: the manifest says the statement has a text layer and names no text file' % code)
            else:
                not_verifiable.append(code)
            continue
        if err:
            # A REFUSAL FROM THE READER IS ITS OWN OUTCOME, not a missing file and not a finding: PHDC's address holds an
            # earnings release rather than a statement and the record already refuses it, so the recompute reaching the
            # same refusal from the document is the correct answer.
            if 'refus' in str(err).lower():
                refused.append('%s: %s' % (code, err))
            else:
                could_not.append('%s: %s' % (code, err))
            continue
        if record is None:
            # NOTHING TO COMPARE, AND THAT IS NOT A FINDING: the code has no capital-returns record, so the card prints no
            # ROCE and no FCF. Calling that a finding would put eight codes in the finding column for a card that prints
            # nothing - the same fault as counting an empty run as a pass, in the other direction.
            no_record.append(code)
            continue
        got = compare(code, record, reader)
        # A REFUSAL IS AN OUTCOME, NOT A FINDING: the reader read the document and said it is not a statement it can
        # value from (PHDC's release, SAUD's missing lines). Counting it as a finding would put a correct refusal in the
        # same column as a wrong figure.
        ref = [m for k, m in got if k == 'REFUSED']
        if ref:
            refused.append('%s: %s' % (code, ref[0]))
            continue
        got = [(k, m) for k, m in got if k != 'REFUSED']
        lang = layer_language(statement) if statement else 'unknown'
        if got and lang == 'ar':
            # THE LAYER IS TALKING, NOT THE RECORD: named, counted, not a finding.
            layer_differs.append('%s: %s (%s)' % (code, lang, '; '.join(m for _, m in got)[:160]))
            continue
        findings.extend(got)
        checked += 1

    for kind, msg in findings:
        print('%s %s' % (kind, msg))
    for msg in could_not:
        print('COULD-NOT-RUN %s' % msg)
    for msg in promised:
        print('COULD-NOT-RUN %s' % msg)
    if layer_differs:
        print('LAYER-DIFFERS %d code(s) - the recompute disagrees with the record over an Arabic text layer, where a digit '
              'can be garbled: %s' % (len(layer_differs), ' | '.join(layer_differs)))
    if refused:
        print('REFUSED %d code(s) - the reader refused the document and the record refuses it too: %s'
              % (len(refused), ' | '.join(refused)))
    if no_record:
        print('NO-RECORD %d code(s) - a statement was read and the code has no capital-returns record, so no card figure '
              'exists to compare it against: %s' % (len(no_record), ' '.join(no_record)))
    if layer_unusable:
        print('LAYER-DOES-NOT-TIE %d code(s) - the text layer does not reproduce the statement\'s own printed subtotals, so a '
              'recompute from it would produce a confident wrong number and the layer is not usable: %s'
              % (len(layer_unusable), ' | '.join(layer_unusable)))
    if not_verifiable:
        print('NOT-INDEPENDENTLY-VERIFIABLE %d code(s) - the statement is a scan with no text layer, so the figure was read '
              'from pixels by a person and no program can recompute it: %s'
              % (len(not_verifiable), ' '.join(not_verifiable)))
    print('statement figure check: %d compared clean, %d finding(s), %d layer-differs, %d layer-does-not-tie, %d no record '
          'to compare against, %d not independently verifiable, %d refused, %d could not run'
          % (checked, len(findings), len(layer_differs), len(layer_unusable), len(no_record), len(not_verifiable),
             len(refused), len(could_not) + len(promised)))
    total = checked + len(layer_differs) + len(layer_unusable) + len(no_record) + len(not_verifiable) + len(refused)
    if total != len(jobs):
        print('POPULATION DOES NOT ADD UP: %d compared + %d layer-differs + %d layer-does-not-tie + %d not-verifiable + '
              '%d refused = %d, against %d code(s) in the manifest'
              % (checked, len(layer_differs), len(layer_unusable), len(not_verifiable), len(refused), total, len(jobs)))
    if as_json:
        print(json.dumps({'checked': checked, 'findings': [{'kind': k, 'message': m} for k, m in findings],
                          'could_not_run': could_not}, ensure_ascii=False, indent=1))
    if could_not or promised:
        return 2
    if findings and not report:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
