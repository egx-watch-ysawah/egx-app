#!/usr/bin/env python3
"""price_sync.py ROOT [--check] [--only=CODE,CODE] [-v]

ONE pass that recomputes every number in a pb card that is derived from that card's own price, from the price the
card carries. It runs inside pb_reprice.py right after the price move, so a repricing cannot update the price and
leave a percentage, a multiple or a ratio computed at the old one. It knows no card by name.

The catalogue (every shape, no per-card list):
  price claim        السعر X / السهم عند X / الإقفال X             -> the card's price
  distance outside   بحوالي N% against the high, the low or the middle of the card's own range
  book multiple      N مرة القيمة الدفترية / الدفاتر               -> price / book value per share
  book multiple      N على القيمة الدفترية / N على الربح المحوّل لسنة (the same ratios, the wording COSG, MEPA and DTPP use)
  book percent       N% من القيمة الدفترية [بعد الخصم]             -> 100 x price / book value per share
  price vs book      السعر أعلى/أقل من القيمة الدفترية (B) بحوالي N%
  earnings multiple  N مرة الأرباح / الربح / الربح المحوّل لسنة    -> price / earnings per share
  market cap         القيمة السوقية N مليار/مليون جنيه             -> price x the share count the card prints

Two ways a number is accepted as price-derived, and nothing else is touched:
  anchored  the sentence carries the base it is measured against (the price, the range, a book value or an EPS it
            prints) and the sentence is about this card's own price  -> recomputed at the card's price
  authored  the number equals the same formula computed at the price the card's text was written at (T, read from
            the card's own price claims)  -> recomputed at the card's price
Anything else is left exactly as it is and reported, never guessed at. Peer comparison multiples, sensitivity bands,
scenario ranges, growth percentages and range-building multiples are not price-derived and are excluded by shape.
A dated price claim (السعر 59.22 (30 نوفمبر 2026)) is a study figure, not a live claim. --check lists without writing.
Idempotent; the file's byte format is kept.
"""
import json, os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_templates as ct

# Arabic-Indic digits ٠-٩ are \d in Python, but the decimal separator «٫» (U+066B) and the thousands «٬»
# (U+066C) are not in [\d,.], so a run like «٢٫٨٦» matched as «٢» alone: the pass read a 2.86 price as 2.0
# and rewrote it as «السعر 2.87٫٨٦ جنيه», half converted (28 December 2026). A run is one number now, read
# and replaced whole, and every other run in the sentence is left exactly as it was.
NUMBODY = r'\d[\d,٬]*(?:[.٫]\d+)?'
NUMRE = r'(' + NUMBODY + r')'
MONTHS = r'يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر'
DATE_TAIL = re.compile(r'^\s*\(\s*(?:' + MONTHS + r'|\d{1,2}\s+' + MONTHS + r'|\d{4}-\d{2}-\d{2}|إقفال|آخر إقفال)')
# not this card's own price figure: peer tables, sensitivity bands, scenario ranges, growth rates, bounds
PEER = re.compile(r'بتتداول|المقارنة|قارنّا|قارنا|وسيطها|الشركات\s+اللي|الشركات\s+المشابهة|جدول\s+البنوك|جدول\s+الشركات|أقران|الشركات\s+القابضة\s+اللي|مكررات\s+الشركات')
SCEN = re.compile(r'يبقى|لو\s+احتسبنا|لو\s+حسبنا|مجموعة\s+التغطية|حساسية|بيطلع\s+من|سيناريو|لو\s+اتطبق|لو\s+الزيادة|حسب\s+مكرر|بمكرر')
BOUND = re.compile(r'(?:فوق|أكثر\s+من|أكبر\s+من|أقل\s+من|تحت)\s*$')

AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩٫٬', '0123456789.,')
def norm(s):
    """the same figure in ASCII digits: «٢٫٨٦» -> '2.86'. Nothing else about the run changes."""
    return str(s).translate(AR_DIGITS)
def num(s):
    return float(norm(s).replace(',', ''))
def dp(lit):
    s = norm(lit)
    return len(s.split('.')[1]) if '.' in s else 0
def tol(lit):
    return 0.5 * 10 ** (-dp(lit)) * 1.02 + 1e-9
def same(x, lit, rel=0.0):
    try:
        return x is not None and abs(float(x) - num(lit)) <= tol(lit) + rel * abs(num(lit))
    except (TypeError, ValueError):
        return False
def same_m(x, lit):
    """a multiple or a ratio: the printed rounding, plus a hair for the base's own rounding"""
    return same(x, lit, rel=0.002)
# How far the price a printed multiple implies (the multiple x its base) may sit from the card's price when no price
# the card carries explains the multiple exactly. This is the guard, not the rule. It accepts a multiple written at
# the previous session's price (COSG: 1.86 x 0.7026 = 1.307 against 1.34, 2.5% away) and refuses a historical claim
# about a different price (MEPA: 3.46 x 0.3497 = 1.21 against 1.28, 5.5% away), so the historical number keeps its own
# value instead of being rewritten to today's. pb_reprice passes the previous price, which settles the base exactly;
# this window is what is left for a run that has no previous price (price_sync.py on its own).
IMPLIED_WINDOW = 0.05
# One-stock pilot window, 15 December 2026, OPENED OUT ON 25 DECEMBER 2026. What was behind it: the "على" wordings and
# the previous price as an anchor. Both are exact - the wording is the same sentence shape as "مرة" and the previous
# price is a figure the card carried - so they are now the catalogue for every card, and the pilot list no longer
# gates them. What stays behind PILOT_CODES is the one guess in the pass: when no price the card carries reproduces a
# figure, take the base whose implied price is closest inside IMPLIED_WINDOW. That one can rewrite a historical claim
# to today's price, so it is still the two cards a person has read on the live page, and it is the only thing left in
# this set. Emptying it entirely is the follow-up, after the window rule is read rather than widened.
PILOT_CODES = {'MEPA', 'COSG'}

def implied_price(lit, base, kind):
    """the price a printed figure implies at that base: the multiple x the base, or a book percent of it."""
    try:
        v = num(lit)
    except (TypeError, ValueError):
        return None
    if not base or base <= 0:
        return None
    return v / 100.0 * base if kind == 'book_pct' else v * base
def fmt_price(p):
    """the card's price as stored: 2 decimals from 1 up, the real tick decimals (2 to 4) below 1"""
    s = repr(round(float(p), 4)); real = len(s.split('.')[1]) if '.' in s else 0
    return ('%.' + str(2 if float(p) >= 1 else max(2, min(real, 4))) + 'f') % float(p)
def fmt_like(x, lit, min_dec=None):
    d = dp(lit)
    if min_dec is not None: d = max(d, min_dec)
    return ('%.' + str(d) + 'f') % (x + 1e-12)

# ---------- bases, taken from the card itself wherever it prints them ----------
def find_after_discount(text):
    m = re.search(r'و\s*' + NUMRE + r'\s*بعد\s+الخصم', text) or re.search(r'بعد\s+الخصم\s*(?:حوالي\s*)?' + NUMRE, text)
    return num(m.group(1)) if m else None
def find_bvps_printed(text):
    for pat in (r'القيمة\s+الدفتري(?:ة|ه)\s+للسهم\s*\(?\s*(?:حوالي\s*)?' + NUMRE,
                r'القيمة\s+الدفتري(?:ة|ه)\s+(?:جنيه\s+)?(?:حوالي\s*)?' + NUMRE,
                r'قيمة\s+دفترية\s*(?:حوالي\s*)?' + NUMRE):
        m = re.search(pat, text)
        if m and num(m.group(1)) > 0: return num(m.group(1))
    return None
def find_eps_printed(text):
    for pat in (r'ربح\s+السهم(?:\s+المطبوع)?(?:\s+لآخر\s+12\s+شهر|\s+آخر\s+12\s+شهر)?\s*(?:حوالي\s*)?' + NUMRE,
                r'ربح\s+السهم\s+الـ12\s+شهر\s*' + NUMRE,
                r'ربح\s+السهم[^.\d]{0,60}?' + NUMRE,
                r'ربح\s+سهم\s+سنوي\s+تقريبي\s*' + NUMRE):
        for m in re.finditer(pat, text):
            v = num(m.group(1))
            if v and not re.match(r'^\s*(?:شهر|سنة)', text[m.end():]): return v
    return None
def find_annual_eps(text):
    """the annualised EPS where a sentence prints it as its own figure: "ربح السهم 0.093 في 9 شهور، والمحوّل لسنة
    0.124 والسعر عليه 17.4 مرة" (BTFH, 25 December 2026). It is a second base on the same sentence, not a replacement
    for the printed nine-month one: the multiple in that sentence was computed on this figure, and a pass that only
    knew the nine-month base called a stale multiple unexplainable. find_eps_printed returns its first match and so
    never reaches a second shape; this is the shape that needed its own reader."""
    m = re.search(r'المحوّل\s+لسنة\s*(?:حوالي\s*)?' + NUMRE, text)
    return num(m.group(1)) if m and num(m.group(1)) > 0 else None
def shares_millions(d):
    for s in [str(d.get('headline_ar') or '')] + [str(x) for x in (d.get('lines_ar') or [])]:
        m = re.search(r'عدد\s+الأسهم\s*' + NUMRE + r'\s*مليون', s)
        if m and num(m.group(1)) > 0: return num(m.group(1))
        m = re.search(NUMRE + r'\s*مليون\s+سهم', s) or re.search(NUMRE + r'\s*مليار\s+سهم', s)
        if m:
            v = num(m.group(1))
            if 'مليار' in m.group(0): v *= 1000
            if v > 0: return v
    e = d.get('eps') or {}
    if isinstance(e, dict) and isinstance(e.get('shares'), (int, float)) and e['shares'] > 0: return e['shares'] / 1e6
    return None
def card_bases(d, inp):
    b = ct.bases(d, inp)
    return b['bvps_base'], b['eps_base']

SEP = re.compile(r'[،؛]|\.(?=\s|$)')
def _clause(sent, pos):
    """the clause around pos. A decimal point is not a separator: only a comma, a semicolon, or a full stop
    followed by a space or the end of the sentence."""
    a = 0
    for m in SEP.finditer(sent, 0, pos): a = m.end()
    m = SEP.search(sent, pos)
    return sent[a:(m.start() if m else len(sent))]

def _ref(cl):
    """which side of the card's range a clause is measuring against. The low side is checked first, so
    "أعلى من الحد الأدنى" (above the low) is never read as above the high."""
    if re.search(r'الحد\s+الأدنى|الطرف\s+الأدنى|أقل\s+نطاق|أقل\s+من\s+النطاق|تحت\s+النطاق|أقل\s+من\s+الطرف|تحت\s+الطرف|تحت\s+أقل', cl): return 'low'
    if re.search(r'الحد\s+الأعلى|الطرف\s+الأعلى|أعلى\s+النطاق|فوق\s+النطاق|فوق\s+أعلى|فوق\s+الطرف|أعلى\s+من\s+الطرف|أعلى\s+من\s+النطاق|فوق\s+الحد', cl): return 'high'
    if re.search(r'الوسط|الوسيط', cl): return 'base'
    return None

def text_price(d, claims_price):
    """T: the price the card's text was written at, read from the card's own price claims (headline first)"""
    h = re.search(r'(?:السعر|السهم\s+عند|الإقفال)\s+' + NUMRE, str(d.get('headline_ar') or ''))
    if h and not DATE_TAIL.match(str(d.get('headline_ar'))[h.end():]): return num(h.group(1))
    if claims_price:
        from collections import Counter
        c = Counter(round(x, 6) for x in claims_price)
        return c.most_common(1)[0][0]
    P = d.get('price')
    return float(P) if isinstance(P, (int, float)) else None

BAND_PATTERNS = (
    # «النطاق يبقى 27.23 إلى 62.36» - the shape this function was written against
    r'النطاق\s*(?:يبقى\s*)?' + NUMRE + r'\s*(?:/|لـ|إلى|-)\s*' + NUMRE,
    # «جوه النطاق التقريبي (27.75 إلى 62.36)» - THE SHAPE MOST CARDS ACTUALLY PRINT, and the parse did not match it, so a band
    # in parentheses was invisible here: the skip branch treated such a sentence as carrying no band of its own at all. Found by
    # the band-sentence report, which was written to reuse this parse and could not see its own population because of it
    # (main, 1 January 2027).
    r'\(\s*' + NUMRE + r'\s*(?:/|لـ|إلى|-)\s*' + NUMRE + r'\s*\)',
)


def bands_printed(sent):
    """Every band the sentence prints, in any of the shapes the cards use: [(low, high, position)]."""
    out = []
    for pat in BAND_PATTERNS:
        for m in re.finditer(pat, sent):
            a, b = num(m.group(1)), num(m.group(2))
            if a is not None and b is not None:
                out.append((a, b, m.start()))
    return out


def _foreign_range(sent, L, H):
    """True when the sentence prints a band of its own that is not this card's range (a sensitivity or scenario band),
    so a percent against it is not a percent against the card's range."""
    for a, b, _pos in bands_printed(sent):
        if L and H and not (abs(a - L) <= 0.02 * abs(L) and abs(b - H) <= 0.02 * abs(H)): return True
    return False

def _price_in(cl):
    m = re.search(r'(?:السعر|السهم\s+عند|الإقفال)\s+' + NUMRE, cl)
    return num(m.group(1)) if m else None

def _dir_pct(P, ref, L, B, H):
    """distance between the price and that reference, always positive, whichever side it sits on"""
    if ref == 'low' and L: return (1 - P / L) * 100 if P < L else (P / L - 1) * 100
    if ref == 'high' and H: return (P / H - 1) * 100 if P > H else (1 - P / H) * 100
    if ref == 'base' and B: return (P / B - 1) * 100 if P > B else (1 - P / B) * 100
    return None

def scan(d, inp, prev_price=None):
    """every price-derived claim with what it must print at the card's price, and why it can be trusted.
    A claim lives in a clause that names the price. Its base is the one that reproduces the printed figure at the
    price that clause prints (or at the card's text price); a base the clause itself names is trusted outright."""
    P = d.get('price')
    if isinstance(P, str):
        try: P = float(P.replace(',', ''))
        except ValueError: P = None
    if not isinstance(P, (int, float)): return [], ['no numeric price'], None
    prev = prev_price if isinstance(prev_price, (int, float)) and prev_price > 0 else None
    pilot = not PILOT_CODES or str(d.get('code') or '').upper() in PILOT_CODES
    rg = d.get('range') or {}
    L, B, H = rg.get('low'), rg.get('base'), rg.get('high')
    bvps, eps = card_bases(d, inp)
    all_text = '\n'.join([str(d.get('headline_ar') or '')] + [str(x) for x in (d.get('lines_ar') or [])])
    after_bvps = find_after_discount(all_text)
    plain_bvps = find_bvps_printed(all_text)
    printed_eps = find_eps_printed(all_text)
    shm = shares_millions(d)
    # T: the price the card's text was written at (headline price claim first, else the most common body price claim).
    # A clause that says "السعر" without printing a figure is still about this card's price and is judged at T.
    _pc = [num(m.group(1)) for f in [str(d.get('headline_ar') or '')] + [str(x) for x in (d.get('lines_ar') or [])]
           for m in re.finditer(r'(?:^|[\s،:؛])(?:و)?(?:السعر|السهم\s+عند|الإقفال)\s+' + NUMRE, f)]
    T = text_price(d, _pc)
    raw = []
    fields = [('headline_ar', d.get('headline_ar'))] + [('lines_ar[%d]' % i, x) for i, x in enumerate(d.get('lines_ar') or [])]
    for fname, txt in fields:
        if not isinstance(txt, str) or not txt.strip(): continue
        base_off = 0
        for sent in re.split(r'(?<=[.!؟])\s+|\n', txt):
            if not sent.strip():
                base_off = max(base_off, txt.find(sent, base_off) + len(sent)); continue
            off = txt.find(sent, base_off)
            if off < 0: off = base_off
            base_off = off + len(sent)
            # 1. price claims: السعر X / السهم عند X / الإقفال X, but not "السعر 0.97 مرة" (a multiple, not a price)
            for m in re.finditer(r'(?:^|[\s،:؛])(?:و)?(السعر|السهم\s+عند|الإقفال)\s+' + NUMRE, sent):
                tail = sent[m.end():]
                if DATE_TAIL.match(tail): continue
                if re.match(r'^\s*(?:مرة|مرات|%)', tail): continue
                if ct.allowed_price_sentence(d.get('code', ''), sent): continue
                raw.append(dict(field=fname, lit=m.group(2), kind='price', expected=float(fmt_price(P)),
                                start=off + m.start(2), end=off + m.end(2), sent=sent, anchored=True, base=None))
            # 2. distance from the card's own range (the headline's percent is defined as this distance)
            foreign = _foreign_range(sent, L, H)
            for m in re.finditer(r'بحوالي\s+' + NUMRE + r'%', sent):
                if foreign: break
                cl = _clause(sent, m.start())
                ref = _ref(cl)
                if ref is None or PEER.search(cl) or SCEN.search(cl): continue
                if BOUND.search(sent[max(0, m.start() - 12):m.start()]): continue
                exp = _dir_pct(P, ref, L, B, H)
                if exp is None: continue
                anchored = fname == 'headline_ar' or _price_in(cl) is not None
                if not anchored: continue
                raw.append(dict(field=fname, lit=m.group(1), kind='range_pct:' + ref, expected=exp,
                                start=off + m.start(1), end=off + m.end(1), sent=sent, anchored=True, base=None))
            # 3-6. a claim must sit in a clause that names this card's price
            # "مرة قيمته الدفترية" - the possessive shape, which GRCA prints: «السعر 30.43 بيساوي حوالي 3.97 مرة قيمته
            # الدفترية» (25 December 2026). The catalogue knew "مرة القيمة الدفترية" and not this, so the sentence
            # produced no claim at all and every check that counts claims called the card clean. A shape the reader
            # sees and the catalogue does not know is worse than a wrong number, because nothing reports it.
            for m in re.finditer(NUMRE + r'\s*مرة\s+(?:القيمة\s+|قيمته\s+|قيمتها\s+|قيمتهم\s+)?(?:الدفترية|الدفاتر)', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                if ps is None or PEER.search(cl) or SCEN.search(cl): continue
                if BOUND.search(sent[max(0, m.start() - 12):m.start()]): continue
                cands = []
                if 'بعد الخصم' in cl and after_bvps: cands.append(('after', after_bvps))
                for b in [num(x) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent)] + [find_bvps_printed(sent), plain_bvps, bvps]:
                    if b and b > 0: cands.append(('printed', b))
                raw.append(dict(field=fname, lit=m.group(1), kind='book_x', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_bvps_printed(sent) or ('بعد الخصم' in cl and after_bvps)),
                                f=lambda p, b: p / b))
            # 3b. the reversed shape: "والسعر عليها حوالي X مرة" (the base is named earlier in the sentence)
            for m in re.finditer(r'(?:السعر|السهم)\s+(?:عليها|عليه)\s+(?:حوالي\s+)?' + NUMRE + r'\s*مرة', sent):
                cl = _clause(sent, m.start())
                if PEER.search(cl) or SCEN.search(cl): continue
                ps = _price_in(cl) or _price_in(sent) or T
                if ps is None: continue
                cands = []
                if 'الدفترية' not in sent and 'ربح' in sent:
                    kind = 'pe_x'
                    cands += [('printed', num(x)) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*(?:جنيه|للسهم)', sent) if num(x) > 0]
                    cands += [(k, b) for k, b in (('printed', find_annual_eps(sent)), ('printed', find_eps_printed(sent)), ('printed', printed_eps), ('struct', eps)) if b and b > 0]
                else:
                    kind = 'book_x'
                    for b in [num(x) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*(?:جنيه|للسهم)', sent)] + [find_bvps_printed(sent), plain_bvps, bvps]:
                        if b and b > 0: cands.append(('printed', b))
                raw.append(dict(field=fname, lit=m.group(1), kind=kind, expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_bvps_printed(sent)), f=lambda p, b: p / b))
            # 3c. the "على" wording: "N على القيمة الدفترية" and "N على الربح المحوّل لسنة". The catalogue covered
            # "N مرة القيمة الدفترية" and "N مرة الأرباح" but not this wording, so these sentences kept the multiple
            # computed at an earlier price while the price claim in the same sentence moved: on 14 December COSG
            # printed "السعر 1.34 يعني حوالي 1.86 على القيمة الدفترية" with 1.34 / 0.7026 = 1.91. Same base rule as
            # the "مرة" shapes, and a bound ("ما تداولش تحت 3.46") is not this card's multiple, so it is skipped.
            for m in re.finditer(NUMRE + r'\s*على\s+القيمة\s+الدفتري(?:ة|ه)', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                # the sentence, not only the clause: a peer table prints other companies' multiples in its own clauses
                if PEER.search(sent) or SCEN.search(sent): continue
                if BOUND.search(sent[max(0, m.start() - 12):m.start()]): continue
                cands = []
                if 'بعد الخصم' in cl and after_bvps: cands.append(('after', after_bvps))
                for b in [num(x) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent)] + [find_bvps_printed(sent), plain_bvps, bvps]:
                    if b and b > 0: cands.append(('printed', b))
                raw.append(dict(field=fname, lit=m.group(1), kind='book_x', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_bvps_printed(sent) or ('بعد الخصم' in cl and after_bvps)),
                                f=lambda p, b: p / b))
            for m in re.finditer(NUMRE + r'\s*على\s+الربح\s+المحوّل\s+لسنة', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                if PEER.search(sent) or SCEN.search(sent): continue
                if BOUND.search(sent[max(0, m.start() - 12):m.start()]): continue
                cands = [('printed', num(x)) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent) if num(x) > 0]
                cands += [(k, b) for k, b in (('printed', find_eps_printed(sent)), ('printed', printed_eps), ('struct', eps)) if b and b > 0]
                raw.append(dict(field=fname, lit=m.group(1), kind='pe_x', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_eps_printed(sent)), f=lambda p, b: p / b))
            for m in re.finditer(NUMRE + r'%\s*من\s+القيمة\s+الدفتري(?:ة|ه)', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                if ps is None or PEER.search(cl) or SCEN.search(cl): continue
                cands = []
                if 'بعد الخصم' in cl and after_bvps: cands.append(('after', after_bvps))
                for b in [num(x) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent)] + [find_bvps_printed(sent), plain_bvps, bvps]:
                    if b and b > 0: cands.append(('printed', b))
                raw.append(dict(field=fname, lit=m.group(1), kind='book_pct', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_bvps_printed(sent) or ('بعد الخصم' in cl and after_bvps)),
                                f=lambda p, b: 100 * p / b))
            for m in re.finditer(r'السعر\s+(أعلى|أقل)\s+من\s+القيمة\s+الدفتري(?:ة|ه)\s+للسهم[^()]{0,25}\(?\s*(?:حوالي\s+)?' + NUMRE + r'\s*\)?\s*بحوالي\s+' + NUMRE + r'%', sent):
                b0 = num(m.group(2))
                if b0 <= 0: continue
                raw.append(dict(field=fname, lit=m.group(3), kind='book_vs_price',
                                expected=(P / b0 - 1) * 100 if m.group(1) == 'أعلى' else (1 - P / b0) * 100,
                                start=off + m.start(3), end=off + m.end(3), sent=sent, anchored=True, base=b0,
                                ps=None, cands=[('printed', b0)], f=lambda p, b: (p / b - 1) * 100 if m.group(1) == 'أعلى' else (1 - p / b) * 100))
            for m in re.finditer(NUMRE + r'\s*مرة\s+(?:الأرباح|الربح(?:\s+المحوّل\s+لسنة|\s+المعدل|\s+ده|\s+على\s+أساس\s+سنوي)?|ربح\s+السهم)', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                if ps is None or PEER.search(cl) or SCEN.search(cl): continue
                if BOUND.search(sent[max(0, m.start() - 12):m.start()]): continue
                cands = [('printed', num(x)) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent) if num(x) > 0]
                cands += [(k, b) for k, b in (('printed', find_annual_eps(sent)), ('printed', find_eps_printed(sent)), ('printed', printed_eps), ('struct', eps)) if b and b > 0]
                raw.append(dict(field=fname, lit=m.group(1), kind='pe_x', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_eps_printed(sent)), f=lambda p, b: p / b))
            for m in re.finditer(r'مكرر\s+الربحية[^.\d]{0,60}?(?:حوالي\s+)' + NUMRE + r'\s*مرة', sent):
                cl = _clause(sent, m.start()); ps = _price_in(cl) or _price_in(sent) or (T if re.search(r'السعر|السهم\s+عند', cl) else None)
                if ps is None or PEER.search(cl) or SCEN.search(cl): continue
                cands = [('printed', num(x)) for x in re.findall(r'(\d[\d,٬]*(?:[.٫]\d+)?)\s*جنيه', sent) if num(x) > 0]
                cands += [(k, b) for k, b in (('printed', find_eps_printed(sent)), ('printed', printed_eps), ('struct', eps)) if b and b > 0]
                raw.append(dict(field=fname, lit=m.group(1), kind='pe_x', expected=None, start=off + m.start(1),
                                end=off + m.end(1), sent=sent, anchored=False, base=None, ps=ps, cands=cands,
                                explicit=bool(find_eps_printed(sent)), f=lambda p, b: p / b))
            for m in re.finditer(r'القيمة\s+السوقية\s+(?:حوالي\s+)?' + NUMRE + r'\s*(مليار|مليون)\s+جنيه', sent):
                cl = _clause(sent, m.start())
                if _price_in(cl) is None or PEER.search(cl) or SCEN.search(cl): continue
                if not shm: continue
                bn = m.group(2) == 'مليار'
                raw.append(dict(field=fname, lit=m.group(1), kind='mcap',
                                expected=P * shm / 1000.0 if bn else P * shm,
                                start=off + m.start(1), end=off + m.end(1), sent=sent, anchored=False, base=None,
                                ps=_price_in(cl), cands=[('printed', shm / 1000.0 if bn else shm)],
                                f=lambda p, b: p * b))
    problems = []
    for c in raw:
        if c['kind'] == 'price' or c['kind'].startswith('range_pct') or c['kind'] == 'book_vs_price':
            if same(c['expected'], c['lit']): c['status'] = 'ok'
            else:
                # a price claim or a headline percent is defined by the card's own price; a body percent must also
                # reproduce at the price its clause prints, so an unrelated growth figure is never mistaken for it
                # a price claim and a percent against the card's own range are both defined by this card's price:
                # the clause has already been checked to name the range side and to carry the price
                c['status'] = 'fix'
            if c['status'] == 'unresolved': problems.append('%s: %s prints %s, this price gives %s' % (c['field'], c['kind'], c['lit'], '%.4g' % c['expected']))
            continue
        # base families: pick the base that reproduces the printed figure at the price its clause prints
        chosen = None
        for kind, b in c['cands']:
            # ps: the price this clause prints. prev: the price the card carried before this session's move, which is
            # the price the printed multiple was computed at when the pass missed it last time. T: the price the
            # card's text was written at. The first one that reproduces the figure exactly settles the base.
            for anchor in (c.get('ps'), prev, T):
                if anchor and same_m(c['f'](anchor, b), c['lit']):
                    chosen = (kind, b); break
            if chosen: break
        if chosen is None and c['cands'] and c['cands'][0][0] == 'after':
            chosen = c['cands'][0]      # the clause names the after-discount base itself
        if chosen is None and c.get('explicit') and c['cands']:
            chosen = c['cands'][0]      # the sentence prints the base itself, so the figure is that price over that base
        if chosen is None and not pilot and c['kind'] in ('book_pct', 'book_x') and plain_bvps and 'بعد الخصم' not in c['sent']:
            # the rule as it stood before the pilot: the card's one plain book value per share is its base
            chosen = ('printed', plain_bvps)
        if chosen is None and pilot:
            # the guard: no price the card carries reproduces it, so take the base whose implied price is closest to
            # the card's price, and only inside IMPLIED_WINDOW. A figure that implies a price far from this one is
            # about a different price (a historical claim), and it is left alone rather than rewritten to today's.
            best = None
            for kind, b in c['cands']:
                imp = implied_price(c['lit'], b, c['kind'])
                if not imp or imp <= 0: continue
                dist = abs(imp - P) / P
                if dist <= IMPLIED_WINDOW and (best is None or dist < best[0]): best = (dist, kind, b)
            if best: chosen = (best[1], best[2])
        if chosen is None:
            # nothing reproduces it: the card's own basis still decides the figure when the card has one
            if c['cands'] and same_m(c['f'](P, c['cands'][-1][1]), c['lit']):
                c['status'] = 'ok'; continue
            # no base the card carries at all: the figure cannot be recomputed here, so it is reported, never guessed
            c['status'] = 'unverified'
            continue
        c['base'] = chosen[1]
        c['expected'] = c['f'](P, chosen[1])
        c['status'] = 'ok' if same(c['expected'], c['lit']) else 'fix'
    h = str(d.get('headline_ar') or '')
    if L and H:
        mk = 'above' if P > H else 'below' if P < L else 'inside'
        w = 'inside' if re.search(r'جوه|داخل', h) else 'below' if re.search(r'تحت|أقل', h) else 'above' if re.search(r'فوق|أعلى', h) else None
        if w and w != mk: problems.append('headline word %s but price %s is %s the range %s..%s' % (w, P, mk, L, H))
    return raw, problems, T

def unverified(claims):
    return [c for c in claims if c.get('status') == 'unverified']


STALE_CLOSE_CLAUSE = re.compile(r'\s*إقفال\s+\d{1,2}\s+(?:' + MONTHS + r')(?:\s+\d{4})?\s+كان\s+[\d.,]+\.?\s*$')

def drop_stale_close_clause(d, changed):
    """A headline or line that ends with «إقفال <date> كان <n>.» states a close that is not the card's own and
    has no role in a sentence about today's price. DTPP printed «إقفال 26 نوفمبر كان 57.32.» beside 31 December's
    53.53 for three weeks: a literal inside the template, outside every {{if:}} block, which card_templates.py re-blessed
    on every rebuild because _same_claim read it as the same claim. One card in 228 carries the shape (31 December 2026).
    """
    def strip(text):
        m = STALE_CLOSE_CLAUSE.search(text)
        if not m:
            return text
        changed.append([m.group(0), m.group(0), '', 'stale_close'])
        return text[:m.start()].rstrip()
    for k in ('headline_ar', 'confidence_ar', 'no_range_reason_ar'):
        if isinstance(d.get(k), str):
            d[k] = strip(d[k])
    if isinstance(d.get('lines_ar'), list):
        d['lines_ar'] = [strip(x) if isinstance(x, str) else x for x in d['lines_ar']]

DATED_CLAIM = re.compile(r'((?:السعر|السهم\s+عند|الإقفال)\s+)'
                       + NUMRE +
                       r'(\s*\(\s*)(\d{1,2}\s+(?:' + MONTHS + r')\s+\d{4})(\s*\))')

def dated_claim_follows_the_price(d, changed):
    """A price the card prints as its own, with a date in brackets, is the card's own claim: when the figure is the
    card's price and the date is NOT the card's price_date, the date is stale and follows the price. A study figure -
    a dated price that is not the card's own - is left exactly as it is, which is the rule the scan already keeps.

    31 December 2026: DTPP, FIRE, MEPA and RAKT each printed TODAY's close beside a 10 December date. The template
    renders {price_date:0} from the card at render time, the render runs before the price move, and the move rewrote
    only the figure - so the sentence was half re-rendered and half frozen, and no pass owned the date.
    """
    pd, pr = d.get('price_date'), d.get('price')
    if not pd or not isinstance(pr, (int, float)):
        return
    want = ct.date_ar(pd)
    def sub(m):
        try:
            v = float(m.group(2).replace(',', '').replace('٬', '').replace('٫', '.'))
        except Exception:
            return m.group(0)
        if abs(v - float(pr)) > 1e-9:
            return m.group(0)
        if m.group(4).strip() == want:
            return m.group(0)
        changed.append([m.group(0), m.group(4), want, 'price_date'])
        return m.group(1) + m.group(2) + m.group(3) + want + m.group(5)
    for k in ('headline_ar', 'method_ar', 'confidence_ar', 'no_range_reason_ar'):
        if isinstance(d.get(k), str):
            d[k] = DATED_CLAIM.sub(sub, d[k])
    if isinstance(d.get('lines_ar'), list):
        d['lines_ar'] = [DATED_CLAIM.sub(sub, x) if isinstance(x, str) else x for x in d['lines_ar']]

def sync_card(d, inp, code='', prev_price=None):
    """Apply the pass to a card dict in place. Returns (changes, problems). Every price-derived number in the text
    and every price-derived flag is recomputed from this card's own price."""
    claims, problems, T = scan(d, inp, prev_price)
    if problems:
        return [], problems, T
    changed = []
    for c in sorted([x for x in claims if x.get('status') == 'fix'], key=lambda x: -x['start']):
        new = fmt_price(c['expected']) if c['kind'] == 'price' else fmt_like(c['expected'], c['lit'], 1 if ('pct' in c['kind']) else None)
        if c['field'] == 'headline_ar':
            d['headline_ar'] = d['headline_ar'][:c['start']] + new + d['headline_ar'][c['end']:]
            changed.append([c['field'], c['lit'], new, c['kind']])
        else:
            i = int(re.search(r'\[(\d+)\]', c['field']).group(1))
            line = d['lines_ar'][i]
            a = c['start']
            if 0 <= a and line[a:a + len(c['lit'])] == c['lit']:
                d['lines_ar'][i] = line[:a] + new + line[a + len(c['lit']):]
                changed.append([c['field'], c['lit'], new, c['kind']])
            else:
                problems.append('%s: could not place %s' % (c['field'], c['lit']))
    # the stored flags are price-derived too: they are written here, in the same pass, so no reader can see a
    # marker or a percent that belongs to a price this card no longer carries
    P = d.get('price')
    rg = d.get('range') or {}
    L, B, H = rg.get('low'), rg.get('base'), rg.get('high')
    if isinstance(P, (int, float)) and L and H:
        mk = 'above' if P > H else 'below' if P < L else 'inside'
        if d.get('price_marker') != mk: changed.append(['price_marker', d.get('price_marker'), mk, 'marker']); d['price_marker'] = mk
        if d.get('above_range_flag') != (mk == 'above'):
            changed.append(['above_range_flag', d.get('above_range_flag'), mk == 'above', 'flag']); d['above_range_flag'] = (mk == 'above')
        ab = round((P / H - 1) * 100, 1) if mk == 'above' else None
        be = -round((1 - P / L) * 100, 1) if mk == 'below' else None
        if d.get('above_range_pct') != ab:
            changed.append(['above_range_pct', d.get('above_range_pct'), ab, 'flag']); d['above_range_pct'] = ab
        if d.get('below_range_pct') != be:
            changed.append(['below_range_pct', d.get('below_range_pct'), be, 'flag']); d['below_range_pct'] = be
        if mk != 'below' and d.get('below_range_flag'):
            changed.append(['below_range_flag', d.get('below_range_flag'), None, 'flag']); d['below_range_flag'] = None
        elif mk == 'below' and 'below_range_flag' in d and d['below_range_flag'] is not True:
            changed.append(['below_range_flag', d.get('below_range_flag'), True, 'flag']); d['below_range_flag'] = True
        # confidence_ar states the same distance in prose and is stored too: recompute it here, in the same pass.
        # The word carries the direction, so the printed number is the absolute distance.
        ca = d.get('confidence_ar')
        if isinstance(ca, str) and mk in ('above', 'below'):
            want = abs(round((P / H - 1) * 100, 1)) if mk == 'above' else abs(round((1 - P / L) * 100, 1))
            word = 'فوق' if mk == 'above' else 'تحت'
            m = re.search(r'(فوق|تحت)\s+النطاق\s+بحوالي\s+([0-9.]+)\s*%', ca)
            if m:
                lit_ca = word + ' النطاق بحوالي ' + fmt_like(want, m.group(2), 1) + '%'
                if lit_ca != m.group(0):
                    changed.append(['confidence_ar', m.group(0), lit_ca, 'pct'])
                    d['confidence_ar'] = ca[:m.start()] + lit_ca + ca[m.end():]
    dated_claim_follows_the_price(d, changed)
    drop_stale_close_clause(d, changed)
    return changed, [], T

def apply_to_file(path, inp, apply=True, code='', prev_price=None):
    raw = open(path, 'rb').read()
    d = json.loads(raw.decode('utf8'))
    changed, problems, T = sync_card(d, inp, code, prev_price)
    if apply and changed:
        out = None
        for kw, nl in (({'indent': 2}, b'\n'), ({'indent': 1}, b''), ({'indent': 1}, b'\n')):
            if json.dumps(json.loads(raw.decode('utf8')), ensure_ascii=False, **kw).encode('utf8') + nl == raw: out = (kw, nl); break
        if out is None: out = ({'indent': 2}, b'\n')
        open(path, 'wb').write(json.dumps(d, ensure_ascii=False, **out[0]).encode('utf8') + out[1])
    return {'code': code, 'text_price': T, 'problems': problems, 'changed': changed, 'held': bool(problems)}

def main():
    root = sys.argv[1]
    CHECK = '--check' in sys.argv
    only = set()
    prev = {}
    for a in sys.argv:
        if a.startswith('--only='): only = set(x.strip().upper() for x in a.split('=', 1)[1].split(','))
        # --prev=CODE:PRICE states the price a card's text was written at, for a card a writer already moved without
        # re-rendering it. A repair needs it because the swap overwrote the old figure, so the card no longer carries
        # the only number that explains its own stale sentence; the price is a fact from the card's history, and it is
        # given here rather than inferred. --check lists what it would do.
        if a.startswith('--prev='):
            for part in a.split('=', 1)[1].split(','):
                if ':' in part:
                    c, v = part.split(':', 1)
                    prev[c.strip().upper()] = float(v)
    inp_all = (json.load(open(os.path.join(root, 'fairvalue/inputs.json')))['rows'] or {})
    res = {'changed': {}, 'hold': {}}
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        code = os.path.basename(p)[:-5]
        if only and code not in only: continue
        r = apply_to_file(p, inp_all.get(code), apply=not CHECK, code=code, prev_price=prev.get(code))
        if r['problems']: res['hold'][code] = {'text_price': r['text_price'], 'problems': r['problems']}
        if r['changed']: res['changed'][code] = r['changed']
    print(json.dumps({'cards_changed': len(res['changed']), 'numbers_changed': sum(len(v) for v in res['changed'].values()),
                      'cards_held': len(res['hold'])}, ensure_ascii=False))
    if '-v' in sys.argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        for c, v in res['changed'].items(): print('FIX', c, v[:8])
        for c, v in res['hold'].items(): print('HOLD', c, 'T=', v['text_price'], v['problems'][:3])

if __name__ == '__main__':
    main()
