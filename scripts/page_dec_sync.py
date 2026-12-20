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

ONE EXCEPTION, and it is not about the card: a code in GUARDED_CODES has no valuation at all. The app draws its closed
card and says so in words, and a page that still prints a band beside that sentence gives the reader a number and a
denial of the number in the same breath. 14 Dec 2026: AMII, DOMT, VERT, CPME, MMAT and MOED each printed «السعر ... فوق
النطاق (1.057 لـ3.255) بحوالي 170%» on a page that also said the valuation is not shown. For a guarded code every
sentence that prints a band's two edges is removed, from dec_ar and from fin_items_ar, and the reason the app already
prints stands alone. MPCI is the shape that was already right: «النطاق اتشال: ...» names the band without printing its
edges, so it is kept. The edges are what must not be printed, not the word.

Usage: python3 scripts/page_dec_sync.py <root> [--check]
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# One implementation of the band rule, shared with the by-hand pass: a clause that names the band goes, and an
# element that cannot stand without it goes whole. Two copies of this test in two files is how a page ends up
# with two answers (main, 20 December 2026).
from range_withdraw import strip_band_refs

BAND = 'نطاق'
# The two edges of a band, as the pages print them: «(1.057 لـ3.255)» or «النطاق 1.057 لـ3.255».
# The two edges of a band, wherever the word sits in the sentence: «النطاق (1.057 لـ3.255)», «والنطاق 8.30 لـ11.10».
# A pair followed by «مرة» is a multiple, not a band.
BAND_PAIR = re.compile(r'نطاق[^\d]{0,25}[\d.]+\s*لـ\s*[\d.]+(?!\s*مرة)')


def guarded_codes(root):
    """The closed-pilot list, read from the file the app itself reads. A second copy of the list here is how the two
    drift apart, so there is none."""
    try:
        src = open(os.path.join(root, 'valuationGuard.ts'), encoding='utf-8').read()
    except OSError:
        return set()
    m = re.search(r"GUARDED_CODES\s*=\s*new Set\('([^']+)'", src)
    return set(m.group(1).split()) if m else set()
PRICE_START = ('السعر', 'السهم عند')
POS = re.compile(r'(جوه|فوق|تحت|داخل|خارج)\s*النطاق')


def strip_page_band(st, dec, dropped):
    """Apply the clause-and-referent rule to one page's prose. Returns the number of clauses dropped.

    This replaces the older sentence-level strip, which deleted every sentence that printed a band's two edges.
    That rule could only remove a clause that named the band by word; it could not remove one whose subject was
    the band, so «فوقه» survived with nothing above it. The clause rule removes the band wherever it sits, and
    drops the whole element when what remains cannot stand alone."""
    n = 0
    for bucket, i, sent in list(sentences(dec)):
        kept, k = strip_band_refs(sent)
        if not k:
            continue
        n += k
        dropped.append(sent.strip())
        if not kept.strip():
            if i is None:
                dec.pop(bucket, None)
            else:
                dec[bucket][i] = None
        else:
            if i is None:
                dec[bucket] = kept
            else:
                dec[bucket][i] = kept
    for bucket in list(dec):
        if isinstance(dec[bucket], list):
            kept = [x for x in dec[bucket] if x is not None]
            if kept:
                dec[bucket] = kept
            else:
                dec.pop(bucket)
    summ = st.get('fin_summary_ar')
    if isinstance(summ, str):
        kept, k = strip_band_refs(summ)
        if k:
            n += k
            dropped.append(summ.strip())
            st['fin_summary_ar'] = kept
    for item in st.get('fin_items_ar') or []:
        if not isinstance(item, dict):
            continue
        for field in ('value', 'effect'):
            txt = item.get(field)
            if isinstance(txt, str):
                kept, k = strip_band_refs(txt)
                if k:
                    n += k
                    dropped.append(txt.strip())
                    item[field] = kept
    return n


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
    GUARDED = guarded_codes(root)
    # A held code is stopped for a reason of its own (card_status.json: the close is unconfirmed, the valuation is on
    # hold), and its page must not print a band either. KWIN printed «والنطاق 6.94 لـ26.40» on a page whose card said
    # «التقييم موقوف» and it is on neither list the app keeps for that (main, 20 December 2026).
    try:
        _cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8'))
        HELD = {str(k).upper() for k, v in (_cs.get('rows') or {}).items() if (v or {}).get('status') == 'withhold'}
    except Exception:
        HELD = set()
    pages = f'{root}/studies_rest/studies_rest/pages'
    cards = f'{root}/studies_rest/studies_rest/pb'
    replaced, stale, written, elsewhere, guarded_dropped = [], [], [], [], []
    clause_dropped = []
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
        if code in GUARDED or code.upper() in HELD:
            dropped = []
            if strip_page_band(st, dec, dropped):
                guarded_dropped.append((code, dropped))
                if not check:
                    open(f, 'w', encoding='utf-8').write(json.dumps(page, ensure_ascii=False, indent=1) + '\n')
            continue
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
        # The band rule runs first, on every page whose card carries no band, before the price sentence is
        # replaced: the clause rule takes the band out of the line it sits in and leaves the facts beside it, and
        # only what it cannot fix (a price sentence that states the band as its subject) falls through to the
        # replacement below. One order of operations, so the two rules cannot both act on the same sentence.
        dropped = []
        if strip_page_band(st, dec, dropped):
            clause_dropped.append((code, dropped))
            written.append(code)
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
    for code, lines in clause_dropped:
        print(f'{code}: {len(lines)} band clause(s) removed from a page whose card has no band')
        for ln in lines[:4]:
            print(f'   was: {ln[:110]}')
    for code, lines in guarded_dropped:
        print(f'{code}: a guarded code prints no band; {len(lines)} band sentence(s) removed from its page')
        for ln in lines[:4]:
            print(f'   was: {ln[:110]}')
    for code, s in stale:
        print(f'{code}: a no-band card whose page still places the price against a band (reported, not gating) -> {s[:110]}')
    for code, why in elsewhere:
        print(f'{code}: skipped, the card declares its band elsewhere -> {why}')
    print(f'pages with band clauses removed: {len(clause_dropped)}; price sentences replaced: {len(replaced)}; positional band claims reported: {len(stale)}; cards declaring a band elsewhere: {len(elsewhere)}; guarded pages with a band removed: {len(guarded_dropped)}')
    if check and (replaced or guarded_dropped or clause_dropped):
        sys.exit(1)


if __name__ == '__main__':
    main()
