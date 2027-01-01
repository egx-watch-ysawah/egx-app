#!/usr/bin/env python3
"""statement_manifest.py: what the tree knows about each page's financial statement, in four states that sum to the pages.

WHY THIS EXISTS (main, 1 January 2027). Nothing in the tree recorded that a statement was ever read. fairvalue/
statement_texts.json did not exist, the 7a-stmt step was red by design until it did, and so every one of the 226 pages
sat in the state "no statement text on file" - which made "nobody opened this code" and "opened it and it yielded
nothing" the same state, recorded nowhere. 137 pages had no capital-returns record and there was no way to say whether
that was work outstanding or work invisible. That is the arrow problem one layer down.

THE FOUR STATES. Every page is in exactly one:
  read                   the text path, the filing or session date, the sha256 of the bytes the reader read, and what
                         the reader yielded (the figures, or its refusal with reasons)
  never_read             no text on file; carries the date it was last attempted, when there is one
  no_statement_published no statement exists to read, AND THE SOURCE THAT SAYS SO. A citation is not optional here:
                         "no statement published" asserted without one is a coverage claim from a literal
  UNRESOLVED             the tree cannot place the code at all - EGREF is the first, traded with 420 bars and absent
                         from company_names.json, so nobody has identified it. Not "never read", not "no statement
                         published": a code nobody has identified, counted rather than absorbed

THE RULE. The four counts must sum to the page population. A coverage line that quietly accounts for 220 of 226 is the
fault this file exists to close, so --check fails when they do not sum, when a state is not one of the four, when a
`read` entry carries no text or no sha256, and when `no_statement_published` carries no source.

Usage:
  python3 scripts/statement_manifest.py --write            # rewrite fairvalue/statement_texts.json from the tree
  python3 scripts/statement_manifest.py --check            # print the coverage line; exit 1 unless the four sum
  python3 scripts/statement_manifest.py --check --json /tmp/cov.json
  python3 scripts/statement_manifest.py --selftest         # the four ways it must fail, plus the way it passes
Exit: 0 the states sum and every entry carries its evidence; 1 a fault, named; 2 nothing to check.
"""
import argparse
import hashlib
import json
import os
import sys

STATES = ('read', 'never_read', 'no_statement_published', 'UNRESOLVED')
MANIFEST = os.path.join('fairvalue', 'statement_texts.json')


def pages(root):
    d = os.path.join(root, 'studies_rest', 'studies_rest', 'pages')
    if not os.path.isdir(d):
        return []
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith('.json') and f != 'index.json')


def names(root):
    try:
        with open(os.path.join(root, 'fairvalue', 'company_names.json'), encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return {}


def build(root):
    """Every page, placed in one state from what the tree can actually show. Nothing is inferred: a code with no name
    is UNRESOLVED, and no code is called no_statement_published without a source, so today that state is empty."""
    nm = names(root)
    old = {}
    try:
        with open(os.path.join(root, MANIFEST), encoding='utf-8') as fh:
            old = (json.load(fh).get('codes') or {})
    except Exception:
        old = {}
    out = {}
    for c in pages(root):
        prev = old.get(c) if isinstance(old.get(c), dict) else None
        if prev and prev.get('state') in STATES:
            out[c] = prev
            continue
        name = nm.get(c)
        if not name or str(name).strip() == c:
            out[c] = {'state': 'UNRESOLVED',
                      'why': 'no name in fairvalue/company_names.json, so the tree cannot place this code'}
        else:
            out[c] = {'state': 'never_read',
                      'why': 'no statement text on file; nothing in the tree records an attempt'}
    return {'version': 1, 'written_by': 'scripts/statement_manifest.py', 'codes': out}


def check(root, manifest_path=None):
    """Return (counts, faults). faults is empty only when the four states sum to the pages and carry their evidence."""
    path = manifest_path or os.path.join(root, MANIFEST)
    faults = []
    if not os.path.isfile(path):
        return {}, ['no manifest at %s, so nothing is covered' % path]
    try:
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
    except Exception as exc:
        return {}, ['the manifest does not parse: %s' % exc]
    codes = doc.get('codes') if isinstance(doc, dict) else None
    if not isinstance(codes, dict) or not codes:
        return {}, ['the manifest names no code, so nothing is covered']
    pop = pages(root)
    if not pop:
        return {}, ['no card page found, so there is no population for the coverage to sum to']
    counts = {s: 0 for s in STATES}
    for code in pop:
        e = codes.get(code)
        if not isinstance(e, dict):
            faults.append('%s is in the page population and not in the manifest' % code)
            continue
        st = e.get('state')
        if st not in STATES:
            faults.append('%s carries state %r, which is not one of the four' % (code, st))
            continue
        counts[st] += 1
        if st == 'read':
            if not (e.get('text') or e.get('path')):
                faults.append('%s is read and names no text' % code)
            elif not e.get('sha256'):
                faults.append('%s is read and carries no sha256 of the bytes read' % code)
        if st == 'no_statement_published' and not str(e.get('source') or '').strip():
            faults.append('%s says no statement was published and cites no source' % code)
    extra = sorted(set(codes) - set(pop))
    if extra:
        faults.append('the manifest names %d code(s) that are not in the page population: %s'
                      % (len(extra), ', '.join(extra[:8])))
    total = sum(counts.values())
    if total != len(pop):
        faults.append('the four states sum to %d and the page population is %d' % (total, len(pop)))
    return counts, faults


def selftest():
    """The ways it must fail, and the way it passes. A coverage check that has only ever passed is the fault itself."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix='stmtman-')
    os.makedirs(os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages'))
    for c in ('AAAA', 'BBBB', 'CCCC', 'DDDD'):
        with open(os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages', c + '.json'), 'w') as fh:
            fh.write('{}')
    os.makedirs(os.path.join(tmp, 'fairvalue'))
    with open(os.path.join(tmp, 'fairvalue', 'company_names.json'), 'w', encoding='utf-8') as fh:
        json.dump({'AAAA': 'شركة أ', 'BBBB': 'شركة ب', 'CCCC': 'شركة ج'}, fh, ensure_ascii=False)
    built = build(tmp)
    states = {c: built['codes'][c]['state'] for c in built['codes']}
    fails = []
    ok = states.get('DDDD') == 'UNRESOLVED' and states.get('AAAA') == 'never_read'
    print(('PASS ' if ok else 'FAIL ') + 'a code with no name is UNRESOLVED and a named code is never_read')
    if not ok:
        fails.append('states')

    with open(os.path.join(tmp, MANIFEST), 'w', encoding='utf-8') as fh:
        json.dump(built, fh, ensure_ascii=False)
    counts, faults = check(tmp)
    ok = not faults and sum(counts.values()) == 4
    print(('PASS ' if ok else 'FAIL ') + 'four pages in four states pass, and the counts sum to the population')
    if not ok:
        fails.append(('sum', faults))

    short = json.loads(json.dumps(built))
    short['codes'].pop('CCCC')
    with open(os.path.join(tmp, MANIFEST), 'w', encoding='utf-8') as fh:
        json.dump(short, fh, ensure_ascii=False)
    _c, faults = check(tmp)
    ok = any('not in the manifest' in f for f in faults) and any('sum to' in f for f in faults)
    print(('PASS ' if ok else 'FAIL ') + 'a page missing from the manifest fails, naming the page and the sum')
    if not ok:
        fails.append(('missing', faults))

    bad = json.loads(json.dumps(built))
    bad['codes']['AAAA'] = {'state': 'read'}
    with open(os.path.join(tmp, MANIFEST), 'w', encoding='utf-8') as fh:
        json.dump(bad, fh, ensure_ascii=False)
    _c, faults = check(tmp)
    ok = any('names no text' in f for f in faults)
    print(('PASS ' if ok else 'FAIL ') + 'a read entry with no text fails')
    if not ok:
        fails.append(('notext', faults))

    bad2 = json.loads(json.dumps(built))
    bad2['codes']['BBBB'] = {'state': 'no_statement_published'}
    with open(os.path.join(tmp, MANIFEST), 'w', encoding='utf-8') as fh:
        json.dump(bad2, fh, ensure_ascii=False)
    _c, faults = check(tmp)
    ok = any('cites no source' in f for f in faults)
    print(('PASS ' if ok else 'FAIL ') + 'no_statement_published without a source fails')
    if not ok:
        fails.append(('nosource', faults))

    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    print('\nstatement manifest selftest: %d of 5 cases pass' % (5 - len(fails)))
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if a.selftest:
        return selftest()
    if a.write:
        doc = build(root)
        path = os.path.join(root, MANIFEST)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1, sort_keys=True)
            fh.write('\n')
        print('statement manifest: wrote %d code(s) to %s' % (len(doc['codes']), MANIFEST))
    if a.check or not a.write:
        counts, faults = check(root)
        pop = len(pages(root))
        if counts:
            print('statement coverage: %d page(s) - ' % pop
                  + ', '.join('%s %d' % (s, counts[s]) for s in STATES)
                  + ' (the four sum to %d)' % sum(counts.values()))
        for f in faults[:12]:
            print('  FAIL ' + f)
        if a.json:
            with open(a.json, 'w', encoding='utf-8') as fh:
                json.dump({'pages': pop, 'states': counts, 'faults': faults}, fh, ensure_ascii=False)
        if faults:
            print('FAILED: the coverage does not account for the population, so it cannot be quoted')
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
