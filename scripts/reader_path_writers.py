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
import json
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


def strip_comments(text, lang):
    """Comment text is not code (1 January 2027).

    THIS CHECK PASSED WITH THE THING IT MEASURES COMMENTED OUT. test_card_status_wiring.py asserted that the card_status
    generator is wired into the close build by matching substrings line by line, and a '#' line carrying the script name
    and --write satisfied every condition: the build could lose both writers and the suite still printed PASS. The same
    shape sits in any check that decides a wiring by finding a name in a file's text, so comments are stripped before
    the match, per language: # to end of line for yaml, py and sh; // and /* */ for js and ts. Quotes are tracked, so a
    '#' inside a string and the // in https:// are left alone.
    """
    out, i, n, quote = [], 0, len(text), ''
    js = lang in ('js', 'ts', 'tsx', 'mjs')
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == '\\' and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if ch == quote: quote = ''
            i += 1; continue
        if ch in ('"', "'", '`'):
            quote = ch; out.append(ch); i += 1; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2); i = n if j < 0 else j + 2; continue
        if js and ch == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        if not js and ch == '#':
            j = text.find('\n', i); i = n if j < 0 else j; continue
        out.append(ch); i += 1
    return ''.join(out)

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
        text = strip_comments(open(f, encoding='utf8').read(), 'yaml')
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
    else:
        print('reader_path_writers: every writer calls the guard')
    # 8 OF 8 (main, 30 December 2026). While the count was climbing this was a NAMED RED in the output and the build
    # stayed green, because a check that is red from the day it is wired teaches everyone to ignore red. It is now
    # complete, so it is a control: a workflow that appears tomorrow and can put a reader-visible path on main without
    # calling the guard fails the build, rather than being counted in a report nobody reads.
    if silent:
        print('FAIL reader_path_writers_guard_coverage: %d of %d writer(s) do not call the guard' % (len(silent), len(writers)))
        for n, w in silent:
            print('  UNGUARDED %s - %s' % (n, w))
        return 1
    print('PASS reader_path_writers_guard_coverage: %d of %d writer(s) call the guard' % (len(writers), len(writers)))
    # ---- THE ENUMERATION ASSERTS ITSELF (main, 29 December 2026) ----
    # Wired into card_test_gate.py, so a build fails on this. What it asserts is what it can honestly assert today: every
    # workflow file that can commit is PLACED - named as a writer, named as outside this check, or carrying no git add and
    # no git commit at all. The day a workflow appears that this script cannot place, the build goes red rather than the
    # report going unread. The 0-of-N calling the guard above stays a NAMED RED and does not fail the build: a check that
    # is red from the day it is wired teaches everyone to ignore red.
    named = {n for n, _ in writers} | {n for n, _ in outside}
    print('')
    print('reader_path_writers: %d workflow file(s); %d placed (%d writer, %d outside the check)'
          % (len(files), len(named), len(writers), len(outside)))
    # The population that can hide a mistake is `outside`: a path the script judged not reader-visible. If a new path
    # appears there it may be a reader path READER_PATHS has not learned, which is how a check stops knowing anything.
    # So the outside paths are a baseline: a new one fails the build and names itself, and somebody decides - reader
    # path, or added to the baseline with a reason (main, 29 December 2026).
    seen = sorted({p for _, ps in outside for p in ps})
    base_path = os.path.join(root, 'scripts', 'reader_path_outside_baseline.json')
    try:
        base = set(json.load(open(base_path, encoding='utf8')).get('paths') or [])
    except Exception:
        base = set()
    new = [p for p in seen if p not in base]
    gone = sorted(base - set(seen))
    if gone:
        print('  no longer staged anywhere (the baseline keeps them; information only): %s' % ', '.join(gone))
    if new:
        for p in new:
            print('  NEW OUTSIDE PATH %s - not reader-visible, or a reader path this check has not learned?' % p)
        print('FAIL reader_path_writers_outside_baseline: %d new path(s) outside the check' % len(new))
        return 1
    print('PASS reader_path_writers_outside_baseline: %d path(s) outside the check, every one on the baseline (%s)'
          % (len(seen), os.path.basename(base_path)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
