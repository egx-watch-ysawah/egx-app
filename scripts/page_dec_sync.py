#!/usr/bin/env python3
"""page_dec_sync.py ROOT [--check]

The card is not the page. A decision card (dec_ar) is written into the page file when the page is built, and it
keeps its own copy of the card's price sentence. When the plan withdraws a band the card says so and the three
range files say so, but the page keeps printing the band it was built with, and every file-level check still
reports the band as off. 11 Dec 2026: MPCI, where the card said «النطاق اتشال» and the page still printed
«جوه النطاق التقريبي (277.2 إلى 362.5)».

The rule is narrow on purpose. It only touches a page whose card carries NO band (range null) while the page's
dec_ar still states one in its price sentence, and it only replaces that one sentence with the card's own
headline_ar - the sentence that states the band as fact. It never touches a page whose card still carries a
band, it never invents text, and it reports every other dec_ar sentence that still mentions the band so the
remaining wording is a decision someone makes rather than a side effect of this pass.

Usage: python3 scripts/page_dec_sync.py <root> [--check]
"""
import glob, json, os, sys

BAND = 'نطاق'
PRICE_START = ('السعر', 'السهم عند')


def main():
    root = sys.argv[1]
    check = '--check' in sys.argv
    pages = f'{root}/studies_rest/studies_rest/pages'
    cards = f'{root}/studies_rest/studies_rest/pb'
    changed, reported = [], []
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
        hit = None
        for bucket, lines in dec.items():
            if not isinstance(lines, list):
                continue
            for i, s in enumerate(lines):
                if not isinstance(s, str):
                    continue
                t = s.strip()
                if t.startswith(PRICE_START) and BAND in t:
                    hit = (bucket, i, t)
                    break
            if hit:
                break
        if not hit:
            continue
        bucket, i, old = hit
        dec[bucket][i] = head
        left = [s for b, lines in dec.items() if isinstance(lines, list) for s in lines
                if isinstance(s, str) and BAND in s and s.strip() != head]
        changed.append(code)
        reported.append((code, old, head, left))
        if not check:
            open(f, 'w', encoding='utf-8').write(json.dumps(page, ensure_ascii=False, indent=1) + '\n')
    for code, old, head, left in reported:
        print(f'{code}: price sentence replaced')
        print(f'   was: {old[:110]}')
        print(f'   now: {head[:110]}')
        for s in left:
            print(f'   still mentions the band, left for a decision: {s[:110]}')
    print(f'pages whose price sentence was stale: {len(changed)} ({", ".join(changed)})')
    if check and changed:
        sys.exit(1)


if __name__ == '__main__':
    main()
