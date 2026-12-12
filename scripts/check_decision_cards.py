#!/usr/bin/env python3
"""Every ready code must render a non-empty decision card, or the build fails.

The decision card on الخلاصة draws from two places: the page's own dec_ar, and the DEC literal in guide.tsx.
guide.tsx:37 is `pvDec`: for a ready code whose page carries dec_ar (PVN() && NEW(k)), the page wins and DEC is
never read. DEC is the fallback for a code that has no page dec_ar, which today means a code that is built but
not ready. So the reader-facing condition is not membership in DEC, it is that the card draws something. A code
that satisfies neither source renders a card with no up points, no down points and no flip line: the quiet
version of the crash that 4f64cd8 replaced.

What it reads, and why that is the right input: the artifacts the app itself loads. pages/index.json for the
ready list, pages/<CODE>.json for dec_ar, and the DEC literal parsed out of guide.tsx. It measures the rendered
condition, not a source-level invariant, so a page and the map disagreeing is not a finding while nobody reaches
it, and a ready code drawing nothing is.

A parse that finds no DEC entries is a hard failure, not an empty fallback: a check that cannot see the fallback
would pass every code it exists to catch.

Exit: 0 every ready code draws a card, 1 one does not or the check could not read its inputs.
Usage: python3 scripts/check_decision_cards.py [ROOT]
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join('studies_rest', 'studies_rest', 'pages')


def dec_block(root):
    """The DEC object literal from guide.tsx, by brace matching, plus the keys it declares."""
    path = os.path.join(root, 'guide.tsx')
    if not os.path.exists(path):
        raise SystemExit('check_decision_cards: no guide.tsx at %s, so the fallback cannot be read' % path)
    with open(path, encoding='utf-8') as fh:
        src = fh.read()
    m = re.search(r'const\s+DEC\b[^=]*=\s*\{', src)
    if not m:
        raise SystemExit('check_decision_cards: guide.tsx has no `const DEC = {...}` literal. The check cannot '
                         'see the fallback, so it cannot tell an empty card from a full one.')
    i = m.end() - 1
    depth = 0
    end = None
    for k in range(i, len(src)):
        if src[k] == '{':
            depth += 1
        elif src[k] == '}':
            depth -= 1
            if depth == 0:
                end = k + 1
                break
    if end is None:
        raise SystemExit('check_decision_cards: the DEC literal in guide.tsx does not close; cannot read it.')
    block = src[i:end]
    keys = set(re.findall(r'(?m)^\s*([A-Z][A-Z0-9]{2,6})\s*:', block))
    if not keys:
        raise SystemExit('check_decision_cards: the DEC literal parsed to zero entries. That is a broken read, '
                         'not an empty map, and passing on it would pass every code.')
    return keys, block


def dec_state(d):
    """(draws_something, up, down, flip) for one dec_ar object. Absent, empty and whitespace-only are all empty."""
    if not isinstance(d, dict):
        return False, 0, 0, False
    up = d.get('up') or []
    dn = d.get('down') or []
    fl = (d.get('flip') or '').strip() if isinstance(d.get('flip') or '', str) else ''
    up = [u for u in up if str(u).strip()]
    dn = [x for x in dn if str(x).strip()]
    return (bool(up) or bool(dn) or bool(fl)), len(up), len(dn), bool(fl)


def main(argv):
    root = argv[1] if len(argv) > 1 else ROOT
    keys, _ = dec_block(root)
    idx = os.path.join(root, PAGES, 'index.json')
    with open(idx, encoding='utf-8') as fh:
        ready = json.load(fh)['ready']
    built = sorted(f[:-5] for f in os.listdir(os.path.join(root, PAGES))
                   if f.endswith('.json') and f != 'index.json')

    from_page, from_dec, empty = [], [], []
    for code in ready:
        p = os.path.join(root, PAGES, code + '.json')
        dec = None
        if os.path.exists(p):
            with open(p, encoding='utf-8') as fh:
                page = json.load(fh)
            dec = (page.get('stocks') or {}).get(code, {}).get('dec_ar')
        ok, _, _, _ = dec_state(dec)
        if ok:
            from_page.append(code)
        elif code in keys:
            from_dec.append(code)
        else:
            empty.append(code)

    print('ready codes: %d | card from page: %d | card from DEC: %d | empty: %d | DEC entries: %d | pages built but not ready: %d'
          % (len(ready), len(from_page), len(from_dec), len(empty), len(keys),
             len([c for c in built if c not in ready])))
    if from_dec:
        print('  filled by DEC, page dec_ar empty or absent:', ' '.join(sorted(from_dec)))
    if empty:
        for code in sorted(empty):
            print('  EMPTY %-6s page dec_ar draws nothing and %s is not in DEC' % (code, code))
        print('EMPTY DECISION CARD: %d ready code(s) would render a card with no points and no flip line.' % len(empty))
        return 1
    print('every ready code draws a decision card')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
