#!/usr/bin/env python3
"""continuity_excuse.py: which codes a continuity gate may excuse, and on what evidence.

A store that ends before the session is a fact about the data, and the gate that refuses on it must keep refusing -
unless the code carries a recorded reason AND a reader can see that reason on the page. Two conditions, both
required, so an excuse can never be a silence:

  1. store/<CODE>.json carries a continuity block with a kind and a reason. The extend and the repair write it; a code
     with no record, or a record with no reason, has nothing to be excused on.
  2. the code's row in fairvalue/ranges_slim.json carries feed_status_ar, the sentence feed_status_gen renders from
     that same continuity block onto the card and the list. The reader is told, in the reader's own file.

The second condition is the one that keeps this honest: the record is the store's opinion of itself, and the page is
what a person actually sees. A gate that excused a code on the store's word alone would let the store explain itself
to nobody.

NO RECORD, NO EXCUSE. A code behind the store with nothing recorded is refused exactly as it is today. That half is
the reason this file exists: a gate that can only be satisfied is not a gate, and every check today that could only
pass has been the defect.

Both gates read this file, so 6c and the price-freshness report cannot drift apart and leave one of them switched off
later. Excused codes are named with their reasons on every run.
"""
import json, os

def _continuity(root, code):
    try:
        with open(os.path.join(root, 'store/%s.json' % code), encoding='utf8') as fh:
            return json.load(fh).get('continuity') or {}
    except Exception:
        return {}

def _printed(root, code, slim=None):
    if slim is None:
        try:
            with open(os.path.join(root, 'fairvalue/ranges_slim.json'), encoding='utf8') as fh:
                slim = (json.load(fh) or {}).get('rows') or {}
        except Exception:
            return ''
    s = (slim.get(code) or {}).get('feed_status_ar')
    return s.strip() if isinstance(s, str) else ''

def split(root, codes, slim=None):
    """(excused, refused) for codes that are behind the session.
    excused: {code: {kind, reason, printed}}.  refused: [(code, why)]."""
    excused, refused = {}, []
    for code in codes:
        cont = _continuity(root, code)
        kind = str(cont.get('kind') or '').strip()
        reason = str(cont.get('reason') or '').strip()
        printed = _printed(root, code, slim)
        if kind and reason and printed:
            excused[code] = {'kind': kind, 'reason': reason, 'printed': printed,
                             'as_of': str(cont.get('as_of') or ''), 'missing': len(cont.get('missing') or [])}
            continue
        why = []
        if not kind or not reason:
            why.append('no reason recorded in store/%s.json continuity' % code)
        if not printed:
            why.append('no sentence printed for it in ranges_slim.json')
        refused.append((code, '; '.join(why)))
    return excused, refused

def report(excused, refused, out=print):
    # STALE, NOT EXCUSED (main, 1 January 2027). 'EXCUSED' read as 'nothing to see here', and a run of eight of them
    # became the reason the delay stopped being counted: the line said the code was dealt with when all it said was
    # that the reader had been told. The label is now the fact - the series is stale, this many sessions behind - and
    # the two things that make it acceptable follow it: the reason recorded in the store and the sentence printed for
    # the reader. The exit code is unchanged on purpose: eight known, explained codes stopping every session's build
    # would be a build nobody reads.
    for code in sorted(excused):
        e = excused[code]
        behind = (' (%d sessions behind, store ends %s)' % (e['missing'], e['as_of'])) if e.get('missing') else ''
        out('  STALE %-6s%s %s - printed: %s' % (code, behind, e['reason'], e['printed']))
    for code, why in refused:
        out('  UNEXPLAINED %-6s %s' % (code, why))

if __name__ == '__main__':
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    codes = sys.argv[2:]
    if not codes:
        print('usage: continuity_excuse.py ROOT CODE [CODE ...]')
        sys.exit(2)
    exc, ref = split(root, codes)
    report(exc, ref)
    print('%d stale with a printed reason (not a build failure), %d unexplained' % (len(exc), len(ref)))
    sys.exit(1 if ref else 0)
