#!/usr/bin/env python3
# one-off: run by hand when a template row's marker_at_template no longer matches the card, and only rewrites a label whose sentences reproduce at the current marker. Not wired to a workflow (marked 23 Dec 2026); direction_check reports the rows, this rebuilds the labels.
"""marker_rebuild.py ROOT [--check]

A TEMPLATE ROW BUILT AT A MARKER THE CARD NO LONGER CARRIES. A row's `marker_at_template` records the position the
card was in when its sentences were authored, and its sentences are wrapped in `{{if:marker=...}}` branches. When the
price moves the card to another position, the branch that prints changes - and the row's label does not. The label is
not cosmetic: it is the only record of which state the sentence was written for, and a row whose label is stale cannot
be told from a row whose sentence is.

The rebuild is not a rewrite. For every such row this renders each field at the card's CURRENT price and range and
compares it with the text the card actually carries:
  - reproduces  -> the sentence is right for the marker the card is in, so the label is corrected to that marker;
  - does not    -> the row has no branch for the marker the card is in, and the code and field are named instead of
                   being relabelled. A relabel there would claim the sentence was authored for this state when it was
                   not.

  python3 scripts/marker_rebuild.py .            # report and rewrite the labels that reproduce
  python3 scripts/marker_rebuild.py . --check    # report only, exit 1 when any row cannot be rebuilt
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import card_templates as ct


def marker_of(d):
    r = d.get('range') or {}
    try:
        lo, hi, p = float(r.get('low')), float(r.get('high')), float(d.get('price'))
    except (TypeError, ValueError):
        return None
    if not (lo and hi):
        return None
    return 'above' if p > hi else 'below' if p < lo else 'inside'


def reproduces(row, card, inp, code):
    """Every field of the row, rendered at the card's current price and range, against the text the card carries.
    Returns the list of fields that do not reproduce."""
    c = ct.ctx_of(card, inp.get(code))
    bad = []
    for k, tv in (row.get('fields') or {}).items():
        if k not in card:
            continue
        if isinstance(tv, list):
            idx = (row.get('index_map') or {}).get(k)
            if idx is None or len(idx) != len(tv):
                bad.append(k + ' (no index map)')
                continue
            got = {}
            for i, s in zip(idx, tv):
                try:
                    got[i] = ct.render_field(s, c, k)
                except Exception:
                    got[i] = None
            for i, s in got.items():
                cur = (card.get(k) or [])
                if i >= len(cur) or (s or '') != cur[i]:
                    bad.append('%s[%d]' % (k, i))
                    break
        else:
            try:
                s = ct.render_field(tv, c, k)
            except Exception:
                s = None
            if (s or '') != (card.get(k) or ''):
                bad.append(k)
    return bad


def relabel(raw, code, new):
    """Surgical text edit: only the row's own label changes, so the file's formatting and every other byte stay."""
    start = raw.find('"%s": {' % code)
    if start < 0:
        return raw, False
    nxt = raw.find('\n  "', start + 1)
    end = nxt if nxt > 0 else len(raw)
    block = raw[start:end]
    new_block, n = re.subn(r'"marker_at_template": "[a-z]+"', '"marker_at_template": "%s"' % new, block, count=1)
    if not n:
        return raw, False
    return raw[:start] + new_block + raw[end:], True


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    root = os.path.abspath(args[0] if args else '.')
    CHECK = '--check' in sys.argv
    T = json.load(open(os.path.join(root, 'fairvalue/card_templates.json'), encoding='utf-8'))
    inp = json.load(open(os.path.join(root, 'fairvalue/inputs.json'), encoding='utf-8'))['rows']
    raw = open(os.path.join(root, 'fairvalue/card_templates.json'), encoding='utf-8').read()
    rebuilt, cannot = [], []
    for code, row in sorted((T.get('rows') or {}).items()):
        try:
            card = json.load(open(os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json'), encoding='utf-8'))
        except Exception:
            continue
        cur = marker_of(card)
        was = row.get('marker_at_template')
        if cur is None or was in (None, cur):
            continue
        bad = reproduces(row, card, inp, code)
        if bad:
            cannot.append({'code': code, 'was': was, 'now': cur, 'fields': bad})
        else:
            rebuilt.append({'code': code, 'was': was, 'now': cur})
    if not CHECK:
        for x in rebuilt:
            raw, ok = relabel(raw, x['code'], x['now'])
            x['relabelled'] = ok
        open(os.path.join(root, 'fairvalue/card_templates.json'), 'w', encoding='utf-8').write(raw)
    print('marker rebuild: %d row(s) built at a marker the card no longer carries' % (len(rebuilt) + len(cannot)))
    print('  rebuilt at the marker they carry (the sentences reproduce): %d %s'
          % (len(rebuilt), ' '.join('%s(%s->%s)' % (x['code'], x['was'], x['now']) for x in rebuilt)))
    print('  cannot be rebuilt, no branch for the marker the card is in: %d' % len(cannot))
    for x in cannot:
        print('    %s built at %s, card is %s, does not reproduce: %s' % (x['code'], x['was'], x['now'], ', '.join(x['fields'])))
    if CHECK and cannot:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
