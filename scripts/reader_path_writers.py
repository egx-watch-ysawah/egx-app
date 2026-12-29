#!/usr/bin/env python3
"""reader_path_writers.py [ROOT] [--check]

Which workflows can put something in front of a reader, and does each of them promise not to publish a session that
was never blessed?

WHY (main, 29 December 2026). The release gate exists in ONE workflow (close-build: 4z3b/4z3c) and sixteen others can
commit to main, which is what GitHub Pages serves. A gate that is correct in the one place it is called is the shape
of every failure this app has had this month, so the interim is a shared guard called from every writer - and this is
the check that the call sites exist. Without it, sixteen call sites is sixteen chances to be absent, and a control that
only measures the calls it knows about is measuring itself.

THE ENUMERATION IS FROM THE WORKFLOWS THEMSELVES, not from a list in this file. It reads every `git add` line in every
workflow and asks whether what is staged can be seen by a reader. A path this script cannot resolve - `git add "$p"`,
`git add $FILES` - is treated as a WRITER, because the safe direction is to demand the promise from a workflow that
might need it rather than to clear one that does. The two categories are printed separately so a reader can see which
workflows were judged from a literal and which were judged conservatively.

READER-VISIBLE is deliberately narrow: the paths the served app reads. A file that only feeds the pipeline later is
not here.

Usage: python3 scripts/reader_path_writers.py [ROOT] [--check]
Exit: 0 report (or --check with every writer calling the guard), 1 --check with a writer that does not.
"""
import glob
import os
import re
import sys

GUARD = 'scripts/blessed_session_guard.py'

READER_PATHS = (
    'store/',
    'studies_rest/studies_rest/pages',
    'studies_rest/studies_rest/pb',
    'fairvalue/card_status.json',
    'data.json',
    'idx/',
)

ADD = re.compile(r'git\s+add\s+(.*)$')


def staged(line):
    """The paths a `git add` line names, or None when the line names something this script cannot resolve."""
    m = ADD.search(line)
    if not m:
        return []
    rest = m.group(1).split('#')[0].strip()
    if not rest:
        return None
    out = []
    for tok in rest.split():
        tok = tok.strip('"\'')
        if not tok or tok.startswith('-'):
            continue
        if '$' in tok or '`' in tok or '*' in tok or '?' in tok:
            return None
        out.append(tok)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    check = '--check' in sys.argv[1:]
    root = args[0] if args else '.'
    files = sorted(glob.glob(os.path.join(root, '.github', 'workflows', '*.yml')))
    if not files:
        print('reader_path_writers: no workflows found under %s - that is a failure, not an empty population'
              % os.path.join(root, '.github', 'workflows'))
        return 1
    literal, conservative, silent, outside = [], [], [], []
    for f in files:
        name = os.path.basename(f)
        text = open(f, encoding='utf8').read()
        calls = GUARD in text
        why = None
        for line in text.splitlines():
            paths = staged(line)
            if paths is None:
                why = why or 'a git add this script cannot resolve'
                continue
            for p in paths:
                if any(p == rp or p.startswith(rp) for rp in READER_PATHS):
                    why = why or p
        if not why:
            other = [p for line in text.splitlines() for p in (staged(line) or []) if p]
            if other:
                outside.append((name, sorted(set(other))[:3]))
            continue
        (conservative if why.startswith('a git add') else literal).append((name, why))
        if not calls:
            silent.append((name, why))
    writers = literal + conservative
    print('reader_path_writers: %d workflow(s) can put a reader-visible path on main' % len(writers))
    print('  judged from a literal path: %d' % len(literal))
    for n, w in literal:
        print('    %-28s %s' % (n, w))
    print('  judged conservatively, because the add is not resolvable here: %d' % len(conservative))
    for n, w in conservative:
        print('    %-28s %s' % (n, w))
    print('  calling %s: %d of %d' % (GUARD, len(writers) - len(silent), len(writers)))
    if outside:
        print('  OUTSIDE THIS CHECK, and named so the count is not mistaken for the whole population: %d workflow(s)'
              ' commit data the app reads that is not a session path (gold, fundamentals, opportunities, peers,'
              ' card templates). THEY ARE NOT OUTSIDE EVERY CHECK: they are the population of the datability item -'
              ' every state file a reader sees declares its own date, and a row date that differs from the file date'
              ' wins. That check is about datability, not blessing, and it is the right promise for a file that'
              ' carries content rather than a session. IT IS NOT BUILT YET (main, 29 December 2026).' % len(outside))
        for n, ps in outside:
            print('    %-28s %s' % (n, ', '.join(ps)))
    if silent:
        print('')
        print('READER_PATH_WRITERS FAILED: %d workflow(s) can publish and do not call the guard:' % len(silent))
        for n, w in silent:
            print('  %-28s %s' % (n, w))
        if check:
            return 1
        print('  (report only; pass --check to make this a gate)')
        return 0
    print('reader_path_writers: every writer calls the guard')
    return 0


if __name__ == '__main__':
    sys.exit(main())
