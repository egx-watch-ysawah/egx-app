#!/usr/bin/env python3
"""Reports-only: how much of the card page is prose the five rules say should be a shape, and how many numbers carry an arrow.

The rules are docs/CONVERSION_RULES.md. This reads the two files a card page is built from -
studies_rest/studies_rest/pb/CODE.json and fairvalue/capital_returns.json - and applies the four rules that can be
decided mechanically. Rule 2 (an arrow beside every number) cannot be decided from data at all: the arrow is <Ex> in
explain.tsx, used six times in screen_stock.tsx, so it is the same six blocks on every page and nothing beside any
other number. That is reported as a fixed fact, not as a per-page count.

It never fails a build: exit 0 whether or not it finds anything.

    python3 scripts/card_page_prose_check.py .            # per page and totals
    python3 scripts/card_page_prose_check.py . --quiet    # totals only
"""
import glob
import json
import os
import re
import sys

AR = re.compile('[\u0600-\u06FF]')
ABSENCE = re.compile('^(لسه مش موجود|مفيش|مش متاح|مش موجود|ما لقيناش|لم نجد|غير متاح)')
APOLOGY = re.compile('(للأسف|بنعتذر|نعتذر|معلش|بيتأسف)')
COMPARE = re.compile('(مقابل|مقارنة|بمقارنة)')
PERIOD = re.compile('(شهر|شهور|سنة|سنين|يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر|20\\d\\d)')
# the word on its own: «الأقلية» is minority interests and «الأقل للحساسية» is a ranking, and neither is a claim
# about a value with no reference. 28 December 2026, after both turned up as false positives in the first run.
REL = re.compile('(?:^|[\\s«\"(])(أعلى|اقل|أقل)(?=[\\s»\"،.)]|$)')


def strings(o, path=''):
    """Every Arabic string in a card, with the block path it sits in."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield from strings(v, path + '.' + k if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from strings(v, path + '[%d]' % i)
    elif isinstance(o, str) and AR.search(o):
        yield path, o


def numbers(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from numbers(v, path + '.' + k if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from numbers(v, path + '[%d]' % i)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        yield path, float(o)


def block_of(path):
    return path.split('.')[0] if path else ''


def check_card(card):
    v = {'r1': [], 'r3': [], 'r4': [], 'r5': []}
    ss = list(strings(card))
    # 1. a number appears once: a numeric field and a sentence in the same block carrying the same figure
    byblock = {}
    for p, val in numbers(card):
        byblock.setdefault(block_of(p), set()).add(val)
    for p, s in ss:
        for val in byblock.get(block_of(p), ()):
            if abs(val) < 0.01:
                continue
            for lit in ('%.2f' % val, '%.1f' % val, ('%g' % val)):
                if len(lit.replace('.', '').lstrip('0')) >= 2 and lit in s:
                    v['r1'].append((p, lit))
                    break
    # 3. absence is a cut chip with one line
    for p, s in ss:
        if ABSENCE.match(s.strip()) and (len(s) > 90 or APOLOGY.search(s)):
            v['r3'].append((p, s[:60]))
    # 4. a comparison names its period: a comparison phrase followed by a number, with no period anywhere in it.
    # Names are not claims: a peer's name that happens to hold «مقارنة» is not a comparison the page makes.
    for p, s in ss:
        if p.endswith('.name') or p.endswith('name_ar') or p.endswith('.labels'):
            continue
        m = COMPARE.search(s)
        if m and re.search('\\d', s[m.end():m.end() + 80]) and not PERIOD.search(s):
            v['r4'].append((p, s[:60]))
    # 5. never أعلى or أقل on their own
    for p, s in ss:
        for m in REL.finditer(s):
            tail = s[m.end():m.end() + 30]
            if not re.search('(من|\\d)', tail):
                v['r5'].append((p, s[max(0, m.start() - 20):m.end() + 20]))
                break
    return {k: x for k, x in v.items() if x}


def main(root, quiet=False):
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p, encoding='utf-8'))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    try:
        cr = json.load(open(os.path.join(root, 'fairvalue/capital_returns.json'), encoding='utf-8'))
        cr = cr.get('records') or cr
    except Exception:
        cr = {}
    per = {}
    for code, card in cards.items():
        body = dict(card)
        if isinstance(cr.get(code), dict):
            body['capital_returns'] = cr[code]
        hits = check_card(body)
        if hits:
            per[code] = hits
    tot = {k: sum(len(v.get(k, [])) for v in per.values()) for k in ('r1', 'r3', 'r4', 'r5')}
    pages = len(cards)
    print('card pages: %d' % pages)
    print('pages carrying prose the rules say should be a shape: %d (%d number repeated in a sentence, %d absence as a paragraph, %d comparison with no period, %d أعلى/أقل with no reference)'
          % (len(per), tot['r1'], tot['r3'], tot['r4'], tot['r5']))
    print('numbers with an arrow beside them: 0 per number - the arrow is <Ex> at six fixed blocks in screen_stock.tsx, so every page has the same six and no other number has one')
    if not quiet:
        for code in sorted(per, key=lambda c: -sum(len(v) for v in per[c].values())):
            h = per[code]
            print('  %-6s r1=%d r3=%d r4=%d r5=%d  %s' % (code, len(h.get('r1', [])), len(h.get('r3', [])), len(h.get('r4', [])), len(h.get('r5', [])),
                                                          (h.get('r1') or h.get('r5') or h.get('r4') or [('', '')])[0][0]))
    return 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, quiet='--quiet' in sys.argv))
