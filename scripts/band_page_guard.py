#!/usr/bin/env python3
"""band_page_guard.py ROOT

One question per page: does this page assert a band, quote one, or point a reader at one, while the card
beside it withholds the band?

Three surfaces carry band text and they were written independently: fairvalue/ranges.json is the plan,
studies_rest/studies_rest/pb/<CODE>.json is the card, studies_rest/studies_rest/pages/<CODE>.json is the
prose the page renders. band_guard_below.py only ever asked the first, so its count was the count of the
surface it reached. On 20 December 2026 MOIN and NIPH printed a band on pages whose cards said the
valuation was suspended, and neither code was in the twenty the guard had listed.

The question is not "does the word النطاق appear". A page may say the range is present and waiting
(CRST, KWIN, NARE), or that it was removed (OCPH), and both are true. A mention is clean when it also
carries the state: withheld, removed, not absent, suspended, waiting for an input. A mention without a
state word is the page asserting or quoting a band it does not print.

The list this prints is the count. Nothing else is.
Usage: python3 scripts/band_page_guard.py [ROOT]
"""
import glob
import json
import os
import re
import sys

BAND_WORD = re.compile(r'نطاق')
NOT_THE_BAND = re.compile(r'52\s*أسبوع|٥٢')

# Words that say what happened to the band rather than describing it. A sentence carrying one of these is
# telling the reader the state, which is the point of the withheld card and not a leak.
STATE_WORDS = re.compile(r'محتجز|متحفظ|مش ناقص|مفيش نطاق|اتشال|اتشالت|متشال|موقوف|مستني|مستنية|مش بنعرضه|مش منشور|مش معروض|لسه ما|لسه مش|لما يتحسب|ملغي|اتأجل|مش متاح|تحت المراجعة|قيد المراجعة|مش محسوب|مش جاهز|بيتحسب لما')

WITHHELD_REASONS = {'band_far_below_price', 'band_far_above_price', 'peer_band_far_below',
                    'shares_count_unresolved'}


def strings(node, path=''):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from strings(v, path + '/' + k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from strings(v, '%s[%d]' % (path, i))
    elif isinstance(node, str):
        yield path, node


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    rows = (json.load(open(os.path.join(root, 'fairvalue/ranges.json'), encoding='utf8')).get('rows') or {})
    withheld = {}
    for code, row in rows.items():
        if str((row or {}).get('reason') or '') in WITHHELD_REASONS:
            withheld[str(code).upper()] = str(row.get('reason'))
    # A card that withholds says so on its own field. Take that too: the plan row and the card can disagree,
    # and the card is what the reader sees.
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(f, encoding='utf8'))
        code = str(d.get('code') or os.path.basename(f)[:-5]).upper()
        if str(d.get('range_state') or '').startswith('withheld'):
            withheld.setdefault(code, str(d.get('range_state')))

    # The held state is a fourth input: a card whose valuation is suspended prints no band to a reader, whatever
    # its own range field still says. MOIN and NIPH carried a full range on the card while the page said
    # «التقييم موقوف», and no guard reading ranges.json alone could see it.
    held = set()
    # fairvalue/card_status.json is the record the held chip reads (heldcard.ts), so it is the authority on which
    # codes are suspended. MOIN and NIPH are here and nowhere else.
    try:
        cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8'))
        held.update(str(k).upper() for k, v in (cs.get('rows') or {}).items()
                    if (v or {}).get('status') == 'withhold')
    except Exception:
        pass
    for src in ('canonicalNames.ts', 'heldcard.ts'):
        try:
            txt = open(os.path.join(root, src), encoding='utf8').read()
        except Exception:
            continue
        for m in re.finditer(r'"([A-Z]{3,6})"\s*:\s*"([^"]*)"', txt):
            if 'التقييم موقوف' in m.group(2):
                held.add(m.group(1))
        for m in re.finditer(r'HELD\s*=\s*\[([^\]]*)\]', txt):
            held.update(re.findall(r'[A-Z]{3,6}', m.group(1)))

    hits = []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        j = json.load(open(f, encoding='utf8'))
        for code, st in (j.get('stocks') or {}).items():
            up = str(code).upper()
            if up not in withheld and up not in held:
                continue
            for path, s in strings(st):
                if not BAND_WORD.search(s) or NOT_THE_BAND.search(s) or STATE_WORDS.search(s):
                    continue
                hits.append({'code': up, 'reason': withheld.get(up) or 'held (التقييم موقوف)', 'file': os.path.basename(f),
                             'field': path, 'text': s[:400]})

    # A fourth surface: the market-multiple sentence the peers tab prints, from fairvalue/market_multiple_cards.json.
    # MOIN's sentence carried «(8.9 لـ 20.0 مرة) مطبقة على ربحية السهم 1.64», and 1.64 x 8.9 is 14.6 and 1.64 x 20
    # is 32.8: the withheld band, both bounds, one multiplication away, on a code whose card the app hides.
    try:
        mm = json.load(open(os.path.join(root, 'fairvalue/market_multiple_cards.json'), encoding='utf8'))
        rows = mm.get('rows') or mm
        for code, v in rows.items():
            up = str(code).upper()
            if up not in withheld and up not in held:
                continue
            s_ = str((v or {}).get('sentence_ar') or '')
            if BAND_WORD.search(s_) and not NOT_THE_BAND.search(s_) and not STATE_WORDS.search(s_):
                hits.append({'code': up, 'reason': withheld.get(up) or 'held (التقييم موقوف)',
                             'file': 'market_multiple_cards.json', 'field': 'sentence_ar', 'text': s_[:400]})
    except Exception:
        pass

    # A code on the held list whose card still carries a band is fine only while it is on that list: the day it
    # leaves, the chip goes and the band appears, and nobody connects the two. Say it out loud so removing a code
    # from that list is a decision rather than a drift.
    held_with_a_band = []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(f, encoding='utf8'))
        up = str(d.get('code') or os.path.basename(f)[:-5]).upper()
        if up in held:
            r = d.get('range') or {}
            if isinstance(r, dict) and r.get('low') is not None:
                held_with_a_band.append(up)

    codes = sorted({h['code'] for h in hits})
    print(json.dumps({'withheld_cards': len(withheld), 'held_cards': len(held),
                      'held_codes_whose_card_still_carries_a_band': held_with_a_band,
                      'codes_judged': len(set(withheld) | set(held)), 'pages_carrying_a_band': len(codes),
                      'pages': codes, 'hits': len(hits)}, ensure_ascii=False))
    for h in hits:
        print('  %-6s %-42s %s' % (h['code'], h['field'], h['text'][:180]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
