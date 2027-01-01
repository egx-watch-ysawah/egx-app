#!/usr/bin/env python3
"""test_ready_pages.py: the ready list and the page files must be the same set, and every page must be filed under its own code.

A page file that is not in studies_rest/studies_rest/pages/index.json "ready" does not error: it sits behind the review gate with nobody told why.
A ready entry with no page file shows a stock as live with nothing behind it. Both fail here, naming the codes.
Also fatal, each naming the page:
 - duplicate ready entries
 - "stocks" holds anything but exactly the file's own code
 - the inner "code" field is missing or differs from the file name (a page shipped under another stock's name must not pass)
 - the page body is empty or thin: no name_ar, or fewer than 10 keys (the thinnest page on main today has 19), because the app treats any non-empty object as a page
Also fatal, naming the code: a pb card in studies_rest/studies_rest/pb that has no range and no no_range_reason_ar, because that card renders a bare fallback with nothing telling the reader why.
Files are read as utf-8-sig, like a browser does, so a BOM does not fail the build.
Direction matters. A ready entry with no page file is a claim to the reader (a stock that says it has a study, a link to nothing): always fatal.
A page file with no ready entry is invisible, and it is also what the tree looks like between the two commits of a one-file-per-commit publish (page first, then the ready entry).
With --allow-unlisted (used on push runs) that direction is a GitHub warning, not a failure; on scheduled, manual and workflow_run deploys it stays fatal, so a forgotten entry fails the next deploy.
Publish order that stays green: page file first, ready entry second. The reverse order fails.
Stdlib only. Usage: python3 test_ready_pages.py [root] [--allow-unlisted]   (exit 0 pass, 1 fail)"""
import json, os, sys, collections

args = [a for a in sys.argv[1:] if not a.startswith('--')]
ALLOW_UNLISTED = '--allow-unlisted' in sys.argv
ROOT = args[0] if args else os.path.dirname(os.path.abspath(__file__))
P = os.path.join(ROOT, 'studies_rest/studies_rest/pages')
MIN_KEYS = 10
errs = []
warns = []
load = lambda f: json.load(open(f, encoding='utf-8-sig'))
try:
    ready_list = load(os.path.join(P, 'index.json'))['ready']
    assert isinstance(ready_list, list)
except Exception as e:
    print('FAIL index.json unreadable or has no "ready" list: %s' % type(e).__name__); sys.exit(1)

ready = set(ready_list)
files = {f[:-5] for f in os.listdir(P) if f.endswith('.json') and f != 'index.json'}
dups = sorted(c for c, n in collections.Counter(ready_list).items() if n > 1)
if dups: errs.append('duplicate ready entries: %s' % ' '.join(dups))
if files - ready:
    cs = ' '.join(sorted(files - ready))
    m = ('page file with no ready entry: %s. HIDDEN: the page stays behind the review gate until the ready entry for it lands in pages/index.json. Publish is HALF DONE, not done.' % cs) if ALLOW_UNLISTED \
        else ('page file with no ready entry: %s. The page is hidden behind the review gate. Add the code to "ready" in pages/index.json (or remove the page file).' % cs)
    (warns if ALLOW_UNLISTED else errs).append(m)
if ready - files: errs.append('REAL DEFECT, ready entry with no page file (the list claims a study that does not exist): %s' % ' '.join(sorted(ready - files)))
for c in sorted(files):
    try:
        s = load(os.path.join(P, c + '.json'))['stocks']
        if not isinstance(s, dict) or list(s) != [c]:
            errs.append('%s.json: "stocks" holds %s, expected only [%s]' % (c, list(s) if isinstance(s, dict) else type(s).__name__, c)); continue
        b = s[c]
        if not isinstance(b, dict): errs.append('%s.json: page body is %s, not an object' % (c, type(b).__name__)); continue
        if b.get('code') != c: errs.append('%s.json: inner code is %r, file name says %s' % (c, b.get('code'), c))
        if not (isinstance(b.get('name_ar'), str) and b['name_ar'].strip()) or len(b) < MIN_KEYS:
            errs.append('%s.json: page body is empty or thin (%d keys, name_ar %s)' % (c, len(b), 'set' if b.get('name_ar') else 'missing'))
    except Exception as e:
        errs.append('%s.json: unreadable or wrong shape (%s)' % (c, type(e).__name__))

PB = os.path.join(ROOT, 'studies_rest/studies_rest/pb')
if os.path.isdir(PB):
    cards = sorted(f for f in os.listdir(PB) if f.endswith('.json'))
    silent = []
    for f in cards:
        c = f[:-5]
        try:
            d = load(os.path.join(PB, f))
        except Exception as e:
            errs.append('pb/%s: unreadable (%s)' % (f, type(e).__name__)); continue
        if d.get('status') == 'range' or d.get('range'):
            continue
        r = d.get('no_range_reason_ar')
        if not (isinstance(r, str) and r.strip()):
            silent.append(c)
    if silent:
        errs.append('pb card with no range and no no_range_reason_ar, so the card would print a bare fallback with no reason: %s. Either give the card a range or write the reason in Arabic into no_range_reason_ar.' % ' '.join(silent))
    else:
        print('pb: %d cards, every card without a range carries its own no_range_reason_ar' % len(cards))

for w in warns:
    print('::warning::' + w)
if errs:
    print('FAIL ready list vs pages (%d problems):' % len(errs))
    for e in errs: print(' -', e)
    sys.exit(1)
# TWO MEASURES MUST NOT SHARE A NAME (main, 1 January 2027). This script and scripts/readiness_report.py both printed
# "ready": this one means "has a page file with a body", that one means "passes the eleven checks of the finish
# line". Read side by side they look like one number disagreeing with itself. The finish line keeps READY because
# that is the word the user is given; this measure is FILED.
print('ok: %d filed codes = %d page files, every page filed under its own code with a real body' % (len(ready), len(files)))
