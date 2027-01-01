#!/usr/bin/env python3
"""Caller check: nothing in this repo may exist with no consumer.

Three shapes, each of which shipped a real defect in December 2026:
  script - a script no workflow and no other script runs (headline_regions.py changed zero rows for days
           because nothing called it; the fix existed and had no caller)
  data   - a data file no code reads (root news.json went fourteen days stale because nothing wrote it
           and nobody owned it; deleted from the repo on 10 December 2026)
  export - an exported symbol nothing uses (a fix with no caller looks exactly like a working fix)

Two rules that this check learned the hard way, both worth keeping:
  * A dynamic name is a caller. 230 files named flow_combo_<CODE>.json are read by a path the code builds
    at runtime, so a literal search for the filename finds nothing. Treat a computed name as referenced,
    or the check cries wolf and gets switched off.
  * A grandfathered entry must name who removes it and by when. scripts/caller_allow.json carries a
    baseline count and an empty-by date, and growth fails the build, so the allowlist cannot become the
    thing it was meant to prevent.

Run: python3 scripts/caller_check.py .
Exit 0 when every item has a consumer or sits on the allowlist; exit 1 otherwise.
"""
import datetime, json, os, re, subprocess, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
ALLOW_PATH = os.path.join(ROOT, 'scripts', 'caller_allow.json')
SKIP_DIRS = {'.git', 'node_modules', 'dist', '__pycache__', 'studies_rest', 'idx', 'tv_stocks', 'store', 'flow_hist_seed'}
CODE_EXT = ('.tsx', '.ts', '.mjs', '.mts', '.js', '.py', '.yml', '.yaml')
ONE_OFF = ('one-off', 'one off', 'ran once')  # header marker for a script that is deliberately not wired

def rel_files():
    """The repository's own file list, not the working tree's.

    A gate's scope has to be a fact about the repository, not about the machine it happens to run on. Walking
    the tree counted untracked files, so the same commit reported 665 files on a fresh clone and 670 on a
    machine where a build had left data.ts behind, and a scratch file left in the tree could either invent an
    orphan (an unused export in a file nobody tracks) or hide one (a mention of a symbol that has no real
    reader counted as that reader). git ls-files answers what the repository holds; the walk stays as a
    fallback for a tree with no git, and test_caller_scope.py holds both directions.
    """
    try:
        raw = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        tracked = [p for p in raw.split('\0') if p]
        if tracked:
            # A skip dir can appear at any depth: scripts/__pycache__ is in the repository, and matching only the
            # leading segment would have counted two committed .pyc files as files the gate owns.
            return sorted(p for p in tracked if not any(seg in SKIP_DIRS for seg in p.split('/')[:-1]))
    except Exception:
        pass
    out = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            out.append(os.path.relpath(os.path.join(base, f), ROOT).replace(os.sep, '/'))
    return sorted(out)

FILES = rel_files()
_CACHE = {}
def text(p):
    if p not in _CACHE:
        try:
            _CACHE[p] = open(os.path.join(ROOT, p), encoding='utf-8', errors='replace').read()
        except Exception:
            _CACHE[p] = ''
    return _CACHE[p]

CODE = [p for p in FILES if p.endswith(CODE_EXT)]
# A MENTION BY ANOTHER CHECK IS NOT A WIRING (main, 29 December 2026). This function used to count a name found in any
# code file, so two checks that name each other in their headers were each other's caller: scripts/check_why_coverage.py
# and scripts/check_why_page.mjs cited one another, both counted as referenced, neither ran in any workflow, and this
# check reported "0 orphans" over a pair of unrun gates. The page-side half is the check that says PAGE MISSING for a
# stock that draws a number with no arrow. A workflow file, or a script that is not itself a check or a test, can be a
# caller; a check cannot certify another check.
# STILL OPEN, and the next person should know which shape escapes it: a check whose filename does not start with check_
# or test_ is still read as a caller. card_missing_marker_check.py is one, and it is why check_why_coverage.py stayed
# "covered" under this fix until it was wired into close-build. The root is reachability from the workflows, not a name
# prefix; that version flags 73 and its false positives have to be sorted before it can land.
# APPLIED PER OBJECT TYPE, NOT ACROSS THE WHOLE CHECK (main, 1 January 2027). The rule above is right about a SCRIPT
# and wrong about an EXPORT. A script run only by its own test runs nowhere in production, and its test proves that it
# works rather than that it is used. An export used only by a suite is consumed: the suite is how we know it still
# works, and deleting the export and the suite together is how a guard quietly disappears. Five exports were named as
# dead on 1 January 2027 and every one of them was imported by a suite (phaseAr, repriceRefusals, repriceRefusalTotal,
# clearBadTemplates, DelayNote). So: a script must be reached by a workflow or a non-test script; an export may be
# reached by anything in the tree; and a DATA file read only by a test is neither dead nor wired - it is an untyped
# dependency, and it is named as one below rather than counted as either.
NOT_A_CALLER = ('check_', 'test_')
def run_lines(p):
    """A workflow's own comments are not a wiring either: card-marker-check.yml names check_why_coverage in a paragraph
    explaining why it exists, and that mention must not count as a caller."""
    if not p.startswith('.github/'):
        return text(p)
    return '\n'.join(l for l in text(p).splitlines() if not l.lstrip().startswith('#'))
def referenced(name, self_path=None, include_tests=False):
    for p in CODE:
        if p == self_path:
            continue
        base = os.path.basename(p)
        if not include_tests and base.startswith(NOT_A_CALLER) and not p.startswith('.github/'):
            continue
        if name in run_lines(p):
            return True
    return False


def test_readers(base):
    """Who among the files this check refuses to count as callers names this file. Used to tell a data file that is
    dead apart from one that only a suite reads by filename, which is an untyped dependency rather than an orphan."""
    out = []
    for p in CODE:
        if os.path.basename(p).startswith(NOT_A_CALLER) and not p.startswith('.github/'):
            if base in run_lines(p):
                out.append(p)
    return out

GATE = None
def gate_suites():
    """The suites scripts/card_test_gate.py actually runs, by name, read from the gate itself.

    A SCRIPT REACHED FROM THE GATE IS REACHED FROM THREE WORKFLOWS (1 January 2027). NOT_A_CALLER refuses to count a
    test_ file as a caller, and that rule is right: a script run only by its own test runs nowhere in production. But
    card_test_gate.py is run by analysis-only.yml, card-tests.yml and close-build.yml, and a suite listed in its SUITES
    is a production path, not a private test. Without this, the type-name checker - the one that would have caught the
    1 January outage, run by its own suite inside the gate - read as an orphan, which is exactly the shape that lets a
    live gate be deleted. The gate's own list is the authority, so removing a suite from it puts the script back on the
    orphan list; both directions were run on 1 January 2027 and the commands are in the patch message rather than in a
    new suite, because a suite that nothing runs is the shape this check exists to catch.

    THIS FUNCTION NAMES NO SCRIPT IN PROSE. A comment counts as a reference in this file's own search, so writing the
    checker's filename here made the check certify the very script it was reporting - the self-certification the header
    warns about, found by running the patched check instead of reading it.
    """
    try:
        t = text('scripts/card_test_gate.py')
    except Exception:
        return set()
    return set(re.findall(r"'((?:test|check)_[A-Za-z0-9_]+)'", t))

def reached_from_gate(base):
    """The gate suite that names this script, or None."""
    global GATE
    if GATE is None:
        GATE = gate_suites()
    if not GATE:
        return None
    for p in CODE:
        b = os.path.basename(p)
        if not b.startswith('test_') or b[:-3] not in GATE:
            continue
        if base in run_lines(p):
            return p
    return None

ISO_IN_NAME = re.compile(r'((?:19|20)\d{2})[-_](0[1-9]|1[0-2])[-_](0[1-9]|[12]\d|3[01])')
ARCHIVES = []
def is_dated_archive(p, base):
    """A DATED SNAPSHOT IS AN ARCHIVE, NOT AN ORPHAN (main, 1 January 2027).

    A dated snapshot of a file the build reads is byte-identical to the undated one by design: the undated file is the
    one the build reads and the dated copies are its history, kept on purpose. A check that calls the history unread
    adds a FAIL every day a snapshot is written, and a gate that adds a FAIL every day is a gate that gets ignored -
    the same failure as judging any file before knowing what kind of file it is.
    So the rule, not two exceptions: a name carrying an ISO date, in a directory that also holds the same name
    without the date, is an archive - read by a person, not by a program. Anything else no code reads is still an
    orphan and stays red.
    """
    stem, dot, ext = base.rpartition('.')
    if not dot: return False
    if not ISO_IN_NAME.search(stem): return False
    current = ISO_IN_NAME.sub('', stem).strip('_-') + '.' + ext
    return os.path.exists(os.path.join(ROOT, os.path.dirname(p), current))

def dynamic_name_read(base):
    """flow_combo_MASR.json is read as 'flow_combo_' + code: a computed prefix counts as a reader."""
    toks = re.split(r'[_-]', base.rsplit('.', 1)[0])
    for i in range(2, len(toks) + 1):
        prefix = '_'.join(toks[:i]) + '_'
        if len(prefix) >= 6 and referenced(prefix):
            return True
    return False

def used_anywhere(sym, self_path):
    n = len(re.findall(r'\b' + re.escape(sym) + r'\b', text(self_path)))
    if n > 1:
        return True
    return referenced(sym, self_path, include_tests=True)

GATE_REACHED = []
def find_violations():
    bad = []
    for p in FILES:
        if p.startswith('scripts/') and p.endswith('.py') and not p.endswith('__init__.py'):
            base = os.path.basename(p)
            if referenced(base, p):
                continue
            head = '\n'.join(text(p).splitlines()[:8]).lower()
            if any(m in head for m in ONE_OFF):
                continue
            via = reached_from_gate(base)
            if via:
                GATE_REACHED.append((p, via))
                continue
            bad.append(('script', p, 'no workflow and no other script runs ' + base))
    for p in FILES:
        if not p.endswith('.json'):
            continue
        if '/' in p and not p.startswith(('gold/', 'fairvalue/')):
            continue
        if p in ('package.json', 'tsconfig.json', 'tsconfig.check.json', 'package-lock.json'):
            continue
        base = os.path.basename(p)
        if referenced(base) or dynamic_name_read(base):
            continue
        readers = test_readers(base)
        if readers:
            bad.append(('data-untyped', p, 'read only by %s, by filename: an untyped dependency, not a dead file'
                        % ', '.join(readers)))
            continue
        if is_dated_archive(p, base):
            ARCHIVES.append(p)
            continue
        bad.append(('data', p, 'no code reads ' + base))
    for p in FILES:
        if not (p.endswith('.tsx') or p.endswith('.ts')):
            continue
        if '/' in p and not p.startswith('ui2026/'):
            continue
        for m in re.finditer(r'^export\s+(?:async\s+)?(?:function|const|let|class)\s+([A-Za-z_$][\w$]*)', text(p), re.M):
            sym = m.group(1)
            if not used_anywhere(sym, p):
                bad.append(('export', p, 'nothing uses ' + sym))
    return bad

def load_allow():
    try:
        return json.load(open(ALLOW_PATH, encoding='utf-8'))
    except Exception:
        return {'entries': [], 'baseline_entries': 0, 'landed': '', 'empty_by': ''}

def main():
    allow = load_allow()
    entries = allow.get('entries', [])
    problems = []
    allowed = set()
    for e in entries:
        items = e.get('items') or ([e['item']] if e.get('item') else [])
        if not items:
            problems.append('allowlist entry names no item')
        for k in ('reason', 'removed_by'):
            if not e.get(k):
                problems.append('allowlist entry missing %s: %s' % (k, items[:1]))
        allowed.update(items)
    if len(entries) > int(allow.get('baseline_entries', 0)):
        problems.append('allowlist grew to %d entries, baseline is %s: it may only shrink' % (len(entries), allow.get('baseline_entries')))
    empty_by = allow.get('empty_by') or ''
    if empty_by and entries and datetime.date.today() > datetime.date.fromisoformat(empty_by):
        problems.append('allowlist should have been empty by %s and still holds %d entries: the gate is hard from today' % (empty_by, len(entries)))
    bad = [b for b in find_violations() if b[1] not in allowed]
    for kind, path, why in bad:
        problems.append('%s: %s (%s)' % (kind, path, why))
    for p in ARCHIVES:
        print('ARCHIVE %s (a dated snapshot of the same name without the date: history, read by a person)' % p)
    for p, via in GATE_REACHED:
        print('GATE-REACHED %s <- %s (a suite card_test_gate.py runs, and three workflows run the gate)' % (p, via))
    if problems:
        print('CALLER CHECK FAILED (%d)' % len(problems))
        for p in problems:
            print('FAIL ' + p)
        return 1
    # THE DEADLINE PRINTS EVERY RUN, NOT ONLY ON THE DAY IT BREAKS (main, 28 December 2026). band_page_guard and
    # card_number_basis_check both state their empty_by and the days remaining; this one was enforced but silent about its
    # own state, so a reader had to open the json to see whether the promise was close. All three now read the same way.
    _eb = empty_by or 'no date'
    _days = None
    if empty_by:
        try:
            _days = (datetime.date.fromisoformat(empty_by) - datetime.date.today()).days
        except Exception:
            _days = None
    if not entries:
        state = 'met on %s' % _eb if empty_by else 'nothing allowlisted'
    else:
        state = ('empty by %s%s' % (_eb, (' (%d day(s) remaining)' % _days) if _days is not None
                                    else ' (the date is unreadable, so it is not a deadline)'))
    print('caller check: %d files, %d allowlisted entries, %d gate-reached, 0 orphans, allowlist %s'
          % (len(FILES), len(entries), len(GATE_REACHED), state))
    return 0

if __name__ == '__main__':
    sys.exit(main())
