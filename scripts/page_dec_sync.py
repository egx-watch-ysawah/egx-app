#!/usr/bin/env python3
"""page_dec_sync.py ROOT [--check]

The card is not the page. A decision card (dec_ar) is written into the page file when the page is built, and it
keeps its own copy of the card's sentences. When the plan withdraws a band the card says so and the three range
files say so, but the page keeps printing the band it was built with, and every file-level check still reports the
band as off. 11 Dec 2026: MPCI, where the card said «النطاق اتشال» and the page still printed «جوه النطاق التقريبي
(277.2 إلى 362.5)».

WHAT IT DOES, and only this. For a page whose card carries NO band:
  - the price sentence (a dec_ar sentence that starts with السعر or السهم عند and states a band) is replaced with
    the card's own headline_ar, which is the card's account of why there is no band;
  - any other dec_ar sentence that places the price against a band (جوه/فوق/تحت/داخل/خارج النطاق) is REPORTED and
    does not fail the build: on 11 Dec 2026 that found CIEB, whose page prints a value band its card does not hold,
    and stopping a build over a page whose right answer is a content decision is not what this check is for. The
    build fails only on the price sentence.
A page whose card still carries a band is never touched: its price sentence may be worded more recently on the card
than on the page, and that is drift, not a defect, and it must not stop a build.

Usage: python3 scripts/page_dec_sync.py <root> [--check]
"""
import glob, json, os, re, sys

BAND = 'نطاق'
PRICE_START = ('السعر', 'السهم عند')
POS = re.compile(r'(جوه|فوق|تحت|داخل|خارج)\s*النطاق')


def sentences(dec):
    for bucket, lines in dec.items():
        if isinstance(lines, list):
            for i, s in enumerate(lines):
                if isinstance(s, str):
                    yield bucket, i, s
        elif isinstance(lines, str):
            yield bucket, None, lines


def main():
    root = sys.argv[1]
    check = '--check' in sys.argv
    pages = f'{root}/studies_rest/studies_rest/pages'
    cards = f'{root}/studies_rest/studies_rest/pb'
    replaced, stale, written, elsewhere = [], [], [], []
    for f in sorted(glob.glob(pages + '/*.json')):
        if f.endswith('index.json'):
            continue
        code = os.path.basename(f)[:-5]
        page = json.load(open(f, encoding='utf-8'))
        st = (page.get('stocks') or {}).get(code) or {}
        dec = st.get('dec_ar')
        cp = os.path.join(cards, code + '.json')
        if not isinstance(dec, dict) or not os.path.exists(cp):
            continue
        card = json.load(open(cp, encoding='utf-8'))
        band = card.get('range')
        if isinstance(band, dict) and band.get('low') is not None:
            continue
        head = (card.get('headline_ar') or '').strip()
        if not head:
            continue
        # A card can say, in its own words, that its band is computed somewhere else - CIEB is the one case today:
        # range null with range_elsewhere_ar naming the residual-income band on the summary tab (14.6 to 19.5). The
        # page printing that band is the card's own instruction, not a stale copy, so it is skipped and named.
        if (card.get('range_elsewhere_ar') or '').strip():
            elsewhere.append((code, card['range_elsewhere_ar'].strip()[:100]))
            continue
        for bucket, i, s in list(sentences(dec)):
            t = s.strip()
            if t.startswith(PRICE_START) and BAND in t and t != head:
                if i is None:
                    dec[bucket] = head
                else:
                    dec[bucket][i] = head
                replaced.append((code, t))
                written.append(code)
                break
        for bucket, i, s in sentences(dec):
            if POS.search(s) and s.strip() != head:
                stale.append((code, s.strip()[:120]))
        if code in written and not check:
            open(f, 'w', encoding='utf-8').write(json.dumps(page, ensure_ascii=False, indent=1) + '\n')
    for code, was in replaced:
        print(f'{code}: price sentence replaced with the card headline')
        print(f'   was: {was[:110]}')
    for code, s in stale:
        print(f'{code}: a no-band card whose page still places the price against a band (reported, not gating) -> {s[:110]}')
    for code, why in elsewhere:
        print(f'{code}: skipped, the card declares its band elsewhere -> {why}')
    print(f'price sentences replaced: {len(replaced)}; positional band claims reported: {len(stale)}; cards declaring a band elsewhere: {len(elsewhere)}')
    if check and replaced:
        sys.exit(1)


if __name__ == '__main__':
    main()
