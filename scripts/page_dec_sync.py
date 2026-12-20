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

# THE PILOT, 20 December 2026, one code. A page whose card carries NO band is the case this script was written for.
# The other case is the mirror image and it was never covered: the card prints its own band, and the page prints a
# second one from the day the page was built, so the reader sees one stock inside two ranges on one screen. EASB on
# الخلاصة: the card said «(1.76 إلى 6.74)، والوسط 4.52» and the page printed «(1.89 إلى 7.34)، والوسط 4.28» above it.
# The stored sentence is NOT deleted: it moves to dec_ar_suppressed, out of the lists the page draws from, with the
# reason and the card's own band. Reverting the pilot is emptying this set - nothing else in the rule changes.
CARD_BAND_PILOT = {'EASB'}
# The card's own band, however its sentence writes the pair: «(1.76 إلى 6.74)» or «(1.057 لـ3.255)».
BAND_EDGES = re.compile(r'[\d.]+\s*(?:إلى|لـ|-|–)\s*[\d.]+')


def suppress_page_band(st, dec, card):
    """Take a page sentence that prints a band out of the printed lists when the card prints its own band.

    Returns the moved entries. The sentence keeps its text and says which list it came from, so putting it back is a
    data edit, not a rewrite. A band pair followed by «مرة» is a multiple, not a band, and is left alone."""
    band = card.get('range') or {}
    low, high = band.get('low'), band.get('high')
    moved = []
    for bucket, i, sent in list(sentences(dec)):
        if not (BAND_PAIR.search(sent) or POS.search(sent)):
            continue
        moved.append({'from': ('%s[%d]' % (bucket, i)) if i is not None else bucket,
                      'text': sent,
                      'reason': 'the card prints its own band (%s to %s); a page sentence printing a second one gives the reader two ranges for one stock' % (low, high)})
        if i is None:
            dec.pop(bucket, None)
        else:
            dec[bucket][i] = None
    for bucket in list(dec):
        if isinstance(dec[bucket], list):
            kept = [x for x in dec[bucket] if x is not None]
            if kept:
                dec[bucket] = kept
            else:
                dec.pop(bucket)
    if moved:
        prev = st.get('dec_ar_suppressed')
        st['dec_ar_suppressed'] = (prev if isinstance(prev, list) else []) + moved
    return moved


def selftest():
    """The state is constructed, never waited for: a card that prints a band beside a page that prints a different one.
    A test that needs the live world to reproduce the fault is not a test (main, 20 December 2026)."""
    card = {'range': {'low': 1.76, 'base': 4.52, 'high': 6.74},
            'headline_ar': 'السعر 5.47 (16 ديسمبر 2026) جوه النطاق التقريبي (1.76 إلى 6.74)، والوسط 4.52.'}
    st = {'dec_ar': {'up': ['ربح 9 شهور 2026 زاد 77.4%', 'السعر 5.47 (إقفال 16 ديسمبر 2026) جوه النطاق (1.89 إلى 7.34)، والوسط 4.28'],
                     'down': ['السعر 5.47 على 2.97 مرة الدفاتر'], 'flip': 'لو الربح كبر.'}}
    dec = st['dec_ar']
    moved = suppress_page_band(st, dec, card)
    ok = []
    ok.append(('the second band sentence leaves the printed list',
               moved and len(moved) == 1 and all('1.89' not in x for x in dec['up'])))
    ok.append(('the fact beside it stays printed', dec['up'] == ['ربح 9 شهور 2026 زاد 77.4%']))
    ok.append(('a multiple sentence is not a band and is kept', dec['down'] == ['السعر 5.47 على 2.97 مرة الدفاتر']))
    ok.append(('the text is kept, not deleted', st['dec_ar_suppressed'][0]['text'].startswith('السعر 5.47 (إقفال 16 ديسمبر 2026) جوه النطاق (1.89')))
    ok.append(('it says where it came from', st['dec_ar_suppressed'][0]['from'] == 'up[1]'))
    card2 = {'range': {'low': 1.76, 'base': 4.52, 'high': 6.74}, 'headline_ar': 'السعر 5.47 جوه النطاق.'}
    st2 = {'dec_ar': {'up': ['السعر 5.47 جوه النطاق (1.76 إلى 6.74)، والوسط 4.52']}}
    moved2 = suppress_page_band(st2, st2['dec_ar'], card2)
    ok.append(('a page sentence printing the card\'s own band is moved too, so the card is the only copy', len(moved2) == 1))
    bad = [n for n, v in ok if not v]
    for n, v in ok:
        print(('PASS ' if v else 'FAIL ') + n)
    print('selftest: %d cases, %d failed' % (len(ok), len(bad)))
    return 1 if bad else 0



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
    if '--selftest' in sys.argv:
        sys.exit(selftest())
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
    band_moved = []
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
            # The pilot: the card prints its own band, so a page sentence printing a second one comes out of the
            # printed lists. Only the codes in CARD_BAND_PILOT are touched; every other page is untouched.
            if code.upper() in CARD_BAND_PILOT and BAND_EDGES.search(str(card.get('headline_ar') or '')):
                moved = suppress_page_band(st, dec, card)
                if moved:
                    band_moved.append((code, moved))
                    if not check:
                        open(f, 'w', encoding='utf-8').write(json.dumps(page, ensure_ascii=False, indent=1) + '\n')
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
    for code, moved in band_moved:
        print(f'{code}: the card prints its own band; {len(moved)} page sentence(s) moved out of the printed lists')
        for m in moved:
            print(f'   from {m["from"]}: {m["text"][:110]}')
    for code, s in stale:
        print(f'{code}: a no-band card whose page still places the price against a band (reported, not gating) -> {s[:110]}')
    for code, why in elsewhere:
        print(f'{code}: skipped, the card declares its band elsewhere -> {why}')
    print(f'pages with band clauses removed: {len(clause_dropped)}; price sentences replaced: {len(replaced)}; positional band claims reported: {len(stale)}; cards declaring a band elsewhere: {len(elsewhere)}; guarded pages with a band removed: {len(guarded_dropped)}; pilot pages with a second band moved: {len(band_moved)}')
    if check and (replaced or guarded_dropped or clause_dropped or band_moved):
        sys.exit(1)


if __name__ == '__main__':
    main()
