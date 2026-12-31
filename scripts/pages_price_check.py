"""Read-only check: every price-derived figure a study page prints must agree with the card's own price.

A study page (studies_rest/studies_rest/pages/CODE.json) carries prose that quotes a price and then
does arithmetic on it: distance to a scenario, percent of book, a multiple of book, distance to the
fair-value range, and the close date the figures belong to. When the card's price moves, those
figures go stale and the page reads as fabricated rather than out of date.

This script never writes. It walks every page, finds the sentences that carry a price, recomputes
each figure from the card's price, and reports what disagrees. Exit 1 when anything disagrees.

    python3 scripts/pages_price_check.py .            # report
    python3 scripts/pages_price_check.py . --quiet    # totals only
"""
import glob
import json
import os
import re
import sys

NUM = r'([\d][\d.,]*[\d]|[\d])'
# the same number, but as one capture of its own: NUM already contains a group, so embedding it inside another
# pattern shifts every index after it and a two-number bracket read the first number twice (ABUK, 25 December 2026).
NNC = r'([\d][\d.,]*[\d]|[\d])'
SAL = '\u0627\u0644\u0633\u0639\u0631'                      # السعر
# kept identical to pages_price_sync: the sync rewrites these two shapes and this check must be able to see them,
# or a figure the sync moves would never be verified.
LAST_PRICE = '\u0622\u062e\u0631\\s+\u0633\u0639\u0631\\s+\u0645\u0633\u062c\u0644\\s+'
MULT_AT_PRICE = ('\u0645\u0643\u0631\u0631\\s+\u0631\u0628\u062d\u064a\u0629\\s+' + NUM +
                 '\\s*\u0645\u0631\u0629\\s+\u0639\u0644\u0649\\s+\u0633\u0639\u0631\\s+' + NUM)
_MONTHS_AR = ['\u064a\u0646\u0627\u064a\u0631', '\u0641\u0628\u0631\u0627\u064a\u0631', '\u0645\u0627\u0631\u0633', '\u0623\u0628\u0631\u064a\u0644', '\u0627\u0628\u0631\u064a\u0644', '\u0645\u0627\u064a\u0648', '\u064a\u0648\u0646\u064a\u0648', '\u064a\u0648\u0644\u064a\u0648', '\u0623\u063a\u0633\u0637\u0633', '\u0627\u063a\u0633\u0637\u0633', '\u0633\u0628\u062a\u0645\u0628\u0631', '\u0623\u0643\u062a\u0648\u0628\u0631', '\u0627\u0643\u062a\u0648\u0628\u0631', '\u0646\u0648\u0641\u0645\u0628\u0631', '\u062f\u064a\u0633\u0645\u0628\u0631']
DATED_IN_SENTENCE = re.compile('|'.join(_MONTHS_AR))
EXEMPT_PRICE_CLAIM = {'ISMQ': 'a 0.01 move does not change the printed 5.2 percent beside it'}
BOOK = '\u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a'   # القيمة الدفترية
MONTHS = {
    '\u064a\u0646\u0627\u064a\u0631': 1, '\u0641\u0628\u0631\u0627\u064a\u0631': 2,
    '\u0645\u0627\u0631\u0633': 3, '\u0623\u0628\u0631\u064a\u0644': 4, '\u0627\u0628\u0631\u064a\u0644': 4,
    '\u0645\u0627\u064a\u0648': 5, '\u064a\u0648\u0646\u064a\u0648': 6, '\u064a\u0648\u0644\u064a\u0648': 7,
    '\u0623\u063a\u0633\u0637\u0633': 8, '\u0627\u063a\u0633\u0637\u0633': 8, '\u0633\u0628\u062a\u0645\u0628\u0631': 9,
    '\u0623\u0643\u062a\u0648\u0628\u0631': 10, '\u0627\u0643\u062a\u0648\u0628\u0631': 10,
    '\u0646\u0648\u0641\u0645\u0628\u0631': 11, '\u062f\u064a\u0633\u0645\u0628\u0631': 12,
}


def num(s):
    try:
        return float(str(s).replace(',', '').rstrip('.'))
    except (TypeError, ValueError):
        return None


def decs(lit):
    return len(lit.split('.')[1]) if '.' in lit else 0


def fmt(value, like):
    d = decs(like)
    return ('%.' + str(d) + 'f') % value


def tol(lit):
    """The page sync's own tolerance, unchanged: half the printed unit plus a hair. The 0.15% of the
    value that used to be added on top of it here was wider than the printed unit itself once the unit
    was a whole number, so a figure the sync had already moved off could still pass this check: UTOP's
    page printed "79.19" against a card price of 79.23 and the check said nothing, and it reported
    4 pages on 10 Dec 2026 where the true count was 5."""
    return 0.5 * (10 ** -decs(lit)) * 1.02 + 1e-9


def same(value, lit):
    v = num(lit)
    return value is not None and v is not None and abs(value - v) <= tol(lit)


def card_price_date(d):
    s = d.get('price_date') or d.get('as_of') or ''
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(s))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


BOOK_IN_ITEM = re.compile(r'(?:\u0627\u0644\u0642\u064a\u0645\u0629\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629|\u0642\u064a\u0645\u0629\s+\u062f\u0641\u062a\u0631\u064a\u0629)(?![\d])(?:\s+\u062d\u0648\u0627\u0644\u064a)?\s*(?:\(\s*)?([\d][\d.,]*)')
BOOK_LABEL = '\u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629'


STOCK_BOOK = re.compile(r'(?:=|\u0627\u0644\u0646\u0627\u062a\u062c)\s*([\d][\d.,]*)\s*\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645')   # «= 23.99 جنيه للسهم» / «الناتج 29.0019 جنيه للسهم»


def stock_book_value(stock):
    """the book per share the page prints in its own book_value block, or (None, None).

    EFIC, GGCC and LCSW print a multiple in a page-level sentence whose book sits in .book_value.tap_ar - «إجمالي حقوق
    الملكية 2,398.7 مليون جنيه على 100,000,000 سهم = 23.99 جنيه للسهم» - and nowhere in the sentence itself. The stock
    is the unit for those, the way the item is for the ones inside a fin_item: the page prints the book once, in the
    block that exists to print it.
    """
    bv = stock.get('book_value') if isinstance(stock, dict) else None
    if isinstance(bv, dict):
        for k, v in bv.items():
            if not isinstance(v, str):
                continue
            m = STOCK_BOOK.search(v)
            if m and num(m.group(1)):
                return num(m.group(1)), 'book_value.' + k
    return None, None


def item_book_value(item):
    """(book, the field that prints it) for one fin_item, or (None, None).

    THE ITEM IS THE UNIT (main, 30 December 2026). A multiple sentence inside a fin_item usually prints no base of
    its own: the item prints the book once, in its `value` line, and the sentences repeat only the multiple. The
    sentence-only reading called those multiples unread and left them stored, which is how ODIN printed 3.01
    against its own 0.6967 and RKAZ printed 4.03 in one field beside 3.74 in another of the same item. The book is
    read from the item, and the field it was read from is returned with it so the record can name its source.

    Two shapes, both printed: «قيمة دفترية 0.6967 جنيه للسهم» inside a string, and a bare leading number in the
    `value` of an item whose label is the book («0.956 جنيه · ...»). Nothing is inferred: an item that prints
    neither has no book here, and its multiples are reported rather than derived.
    """
    for k, v in item.items():
        if not isinstance(v, str):
            continue
        if k in ('ratio_basis', 'ratio_basis_ar'):
            # the record this rule writes names the book too, and reading it back made the record its own source
            # (FTNS, first run: 'value' became 'ratio_basis_ar'). The record is not a printing of the book.
            continue
        for m in BOOK_IN_ITEM.finditer(v):
            # «مكرر قيمة دفترية حوالي 1.6» is the multiple, not the book (IFAP). A match whose own words say it is
            # a multiple is skipped, or the pass computes a multiple from a multiple.
            if '\u0645\u0643\u0631\u0631' in v[max(0, m.start() - 12):m.start()]:
                continue
            if re.match(r'\s*\u0645\u0631\u0629', v[m.end():m.end() + 12]):
                continue
            if num(m.group(1)):
                return num(m.group(1)), k
    # THE EQUITY LINE THAT STATES A PER-SHARE AMOUNT IS A BOOK PER SHARE (30 December 2026). IFAP prints «حقوق الملكية
    # للأم 4,207 مليون في 31 مارس 2026 = حوالي 10.04 للسهم» and then a multiple in a separate sentence: 17.10 / 10.04 =
    # 1.703, so 1.7, against a printed 1.6. The «= حوالي X للسهم» after an equity line is the book, and it is read only
    # when the same string names equity, so a per-share figure for anything else is not taken as the book.
    for k, v in item.items():
        if not isinstance(v, str) or '\u062d\u0642\u0648\u0642' not in v:
            continue
        em = re.search(r'=\s*\u062d\u0648\u0627\u0644\u064a\s+([\d][\d.,]*)\s+\u0644\u0644\u0633\u0647\u0645', v)
        if em and num(em.group(1)):
            return num(em.group(1)), k
    lab = str(item.get('label') or '')
    val = item.get('value')
    if BOOK_LABEL in lab and isinstance(val, str):
        m = re.match(r'\s*([\d][\d.,]*)', val)
        if m and num(m.group(1)):
            return num(m.group(1)), 'value'
    return None, None


def sentences(text):
    return [s for s in re.split(r'(?<=[.!؟])\s+|\n', text) if s.strip()]


def sentence_spans(text):
    """[(sentence, offset)] - the sentences check_text reads, each with its start inside the field.

    check_text reads sentence by sentence (a multiple and its base must be in one sentence), so the span of a
    literal is sentence-relative unless the offset is added back. A writer that replaced the span without it
    edited whatever sat at that offset in the whole field: CPME's «بالمقابل» became «با3.27ل» on 28 December
    2026 because 3.27's span inside its sentence landed mid-word in the field."""
    out = []
    cur = 0
    for part in re.split(r'(?<=\.)\s+', text):
        i = text.find(part, cur)
        if i < 0:
            i = cur
        out.append((part, i))
        cur = i + len(part)
    return out


def check_text(text, price, pdate, code=None, item_book=None):
    """Every price-derived claim in one string. Returns [(what, printed, expected_or_None, kind, start, end)].

    start/end are the span of the printed literal inside this string, so a writer can replace exactly the figure
    this check measures instead of re-finding it by shape (page_ratio_rule.py does that; one parser serving both the
    writer and the check is the point, because two vocabularies confirming each other confirm nothing).

    `expected` is the VALUE, not the value pre-formatted to the printed precision. It used to be the formatted
    string, and main compared the printed figure with it: EDFM's card price is 358.5, the page prints 359 (half up),
    '%.0f' % 358.5 is '358' (half to even), and the gate failed a page that was right - on every run, which blocked
    price-sync's commit step. A comparison belongs against the number, with the printed precision deciding the
    tolerance; only the display formats it."""
    out = []
    for dm in re.finditer(r'(?:\u0625\u063a\u0644\u0627\u0642|\u0625\u0642\u0641\u0627\u0644)\s+(\d{1,2})\s+(\S+)\s+(\d{4})', text):
        mon = MONTHS.get(dm.group(2).strip('\u060c).'))
        if mon and pdate and (int(dm.group(3)), mon, int(dm.group(1))) != pdate:
            out.append(('close_date', dm.group(0), '%04d-%02d-%02d' % pdate, 'date', dm.start(), dm.end()))
    for s, off in sentence_spans(text):
        # The first «السعر <n>» is the price claim, unless the number is followed by «مرة»: «السعر 4.4 مرة
        # الدفاتر» says the price is 4.4 times book, and the number is a multiple, not a price. Two pages
        # (GMCI, GSSC, 11 Dec 2026) were failed by that pattern on sentences that were right.
        m = None
        for cand in re.finditer(SAL + r'\s+' + NUM, s):
            if re.match(r'\s*\u0645\u0631\u0629', s[cand.end():cand.end() + 12]):
                continue
            m = cand
            break
        # NO PRICE CLAIM DOES NOT MEAN NO CLAIM (main, 25 December 2026). This used to `continue`, so a sentence whose
        # price phrase the pattern could not read left the population entirely - including the book multiple inside it.
        # GMCI's «القيمة الدفترية 0.09 جنيه والسعر حوالي 16 مرة الدفاتر» printed a ratio 1.3 turns out and the check
        # never saw it, because «السعر حوالي» is not «السعر <n>». The price claim is now conditional; the rest of the
        # sentence is read either way, and what cannot be read is reported rather than dropped.
        if m:
            lit = m.group(1)
            out.append(('price', lit, price, 'value', m.start(1) + off, m.end(1) + off))
        # percent of book value, when the sentence prints the base
        for bm in re.finditer(r'\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%\s*\u0645\u0646\s+' + BOOK + r'(?:\s+' + NUM + r')?', s):
            base = num(bm.group(2)) if bm.lastindex and bm.group(2) else None
            if base:
                out.append(('book_pct', bm.group(1), price / base * 100, 'value', bm.start(1) + off, bm.end(1) + off))
        # a multiple of book value
        for bm in re.finditer(r'\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'\s*\u0645\u0631\u0629\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629(?:\s+' + NUM + r')?', s):
            base = num(bm.group(2)) if bm.lastindex and bm.group(2) else None
            if base:
                out.append(('book_x', bm.group(1), price / base, 'value', bm.start(1) + off, bm.end(1) + off))
        # A MULTIPLE OF BOOK THE CHECK CANNOT COMPUTE IS UNREAD, NOT ABSENT (main, 25 December 2026). The pattern above
        # only fires when the base is a numeral after the book word. EASB's «والسعر 4.38 يعني حوالي 2.97 مرة الدفاتر»
        # names its base earlier in the sentence, so it matched nothing, left the population, and the check called the
        # page clean while the page printed a ratio computed at a close the price had left. Whatever this check cannot
        # read it now reports: the population is the page, and a sentence that leaves the population is unchecked.
        for bm in re.finditer(NUM + r'\s*\u0645\u0631\u0629\s+(?:\u0627\u0644\u062f\u0641\u0627\u062a\u0631|\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629|\u0627\u0644\u0642\u064a\u0645\u0629\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629)', s):
            # A BASE IN PARENTHESES AFTER THE BOOK WORD IS STILL A BASE (25 December 2026), and so is the price the
            # sentence says it computed at. These sentences print «(73.49 \u0639\u0644\u0649 21.24)»: the first number is the
            # price the multiple was computed at, the second is the base. The check read neither, called them
            # unreadable, and 100+ sentences left the population. Two claims come out of one bracket, and both are
            # printed in the sentence itself: the multiple must equal that price over that base, and that price must
            # be the price the card carries now, because a sentence that computes at a price the stock has left is
            # stale however tidy its arithmetic is.
            par = re.match(r'\s*\(\s*' + NNC + r'\s*\u0639\u0644\u0649\s*' + NNC + r'\s*\)', s[bm.end():bm.end() + 40])
            if par:
                pv, bv = num(par.group(1)), num(par.group(2))
                if pv and bv:
                    out.append(('book_x', bm.group(1), pv / bv, 'value', bm.start(1) + off, bm.end(1) + off))
                    if not DATED_IN_SENTENCE.search(s):
                        out.append(('book_x_price', par.group(1), price, 'value', bm.end() + par.start(1) + off, bm.end() + par.end(1) + off))
                    continue
            par = re.match(r'\s*\(\s*(?:\u0639\u0644\u0649\s+)?' + NNC + r'\s*\)', s[bm.end():bm.end() + 30])
            if par and not DATED_IN_SENTENCE.search(s[bm.end():bm.end() + 40]):
                bv = num(par.group(1))
                if bv:
                    out.append(('book_x', bm.group(1), price / bv, 'value', bm.start(1) + off, bm.end(1) + off))
                    continue
            nxt = re.match(r'\s+' + NUM, s[bm.end():bm.end() + 24])
            if nxt:
                # THE BASE THAT FOLLOWS THE BOOK WORD IS THE BASE (28 December 2026). This used to `continue` on the
                # reasoning that the loop above had this shape, but that loop reads «مرة الدفترية» and this one also
                # reads «مرة القيمة الدفترية»: GOUR prints «السعر حوالي 13.75 مرة القيمة الدفترية 0.9762» and the
                # claim left the population here, so 13.75 against 12.78 / 0.9762 = 13.09 was never checked while
                # the page said it. The span is the same one the loop above emits for its wording, so the dedupe
                # below keeps one claim per printed figure.
                _b = num(nxt.group(1))
                _head = s[:bm.start()]
                if _b and not re.search(r'(?:\u0641\u0648\u0642|\u0623\u0643\u062b\u0631\s+\u0645\u0646|\u0623\u0643\u0628\u0631\s+\u0645\u0646|\u0623\u0642\u0644\s+\u0645\u0646|\u062a\u062d\u062a)\s*$', _head) \
                        and not re.search(r'(?:\u064a\u0628\u0642\u0649|\u0644\u0648\s+\u0627\u062d\u062a\u0633\u0628\u0646\u0627|\u0644\u0648\s+\u062d\u0633\u0628\u0646\u0627|\u062d\u0633\u0627\u0633\u064a\u0629|\u0633\u064a\u0646\u0627\u0631\u064a\u0648)', s):
                    # a bound («ما تداولش تحت 3.46 مرة») and a scenario («لو ... يبقى») are claims about another
                    # price, not this card's: they keep their own number, exactly as price_sync.py excludes them.
                    out.append(('book_x', bm.group(1), price / _b, 'value', bm.start(1) + off, bm.end(1) + off))
                continue
            # THE BASE NAMED EARLIER IN THE SAME SENTENCE IS STILL THE BASE (EASB, 25 December 2026). Its sentence reads
            # «يعني قيمة دفترية 1.8523 جنيه، والسعر 4.38 يعني حوالي 2.97 مرة الدفاتر» - the base is there, one clause
            # earlier, and the check could not see it, so 2.97 at a close the price had left was reported clean. Read the
            # book value from anywhere in the sentence before calling the claim unread.
            # A VALUATION MULTIPLE IS NOT A PRICE MULTIPLE. «\u062d\u0633\u0627\u0628\u0646\u0627 \u0627\u0644\u0623\u0633\u0627\u0633\u064a \u062d\u0648\u0627\u0644\u064a 4.0 \u0645\u0631\u0629 \u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629» says what our own
            # number is worth in books, not what the market charges for one, so it has no card price to agree with.
            if re.search(r'(?:\u062d\u0633\u0627\u0628\u0646\u0627(?:\s+\u0627\u0644\u0623\u0633\u0627\u0633\u064a)?|\u0627\u0644\u062d\u0633\u0627\u0628\s+\u0627\u0644\u0623\u0633\u0627\u0633\u064a)\s+(?:\u062d\u0648\u0627\u0644\u064a\s+)?$', s[:bm.start()]):
                continue
            # The base may sit a few words from the book word and inside a bracket: «\u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629 \u0644\u0644\u0633\u0647\u0645 0.0788»,
            # «\u0633\u0639\u0631 \u0627\u0644\u0633\u0647\u0645 \u0639\u0644\u0649 \u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629 (6.49)». Requiring the number to follow the book word with nothing but a
            # space between them left 20+ sentences unread with their base printed in front of them.
            # ...but a number near the book word is not automatically the base: the gap may hold a date («(26 \u0646\u0648\u0641\u0645\u0628\u0631 2026»),
            # a percentage, or the next multiple in the same sentence («\u0648\u062d\u0648\u0627\u0644\u064a 29.5 \u0645\u0631\u0629 \u0631\u0628\u062d»). Those are the numbers that made
            # ELEC read 1.55/26 and TANM 6.0/26, so the gap excludes a month name and the number must not be a
            # multiple, a percentage or a date itself.
            base_m = None
            for _bm in re.finditer(r'(?:\u0642\u064a\u0645\u0629\s+\u062f\u0641\u062a\u0631\u064a\u0629|\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629)(?![\d])(?:\s*\(\s*|\s*\u0644\u0640\s*|\s+\u0644\u0644\u0633\u0647\u0645\s+|\s+)' + NNC, s):
                if re.match(r'\s*(?:\u0645\u0631\u0629|%)', s[_bm.end():_bm.end() + 12]):
                    continue
                if DATED_IN_SENTENCE.search(s[_bm.end():_bm.end() + 14]):
                    continue          # «(26 \u0646\u0648\u0641\u0645\u0628\u0631 2026» is a date, not a base
                base_m = _bm
                break
            if base_m and num(base_m.group(1)):
                out.append(('book_x', bm.group(1), price / num(base_m.group(1)), 'value', bm.start(1) + off, bm.end(1) + off))
            elif item_book:
                # the item prints the book one line away: the claim is derivable and the check reads it
                out.append(('book_x', bm.group(1), price / item_book, 'value', bm.start(1) + off, bm.end(1) + off))
            else:
                # THE BASE IN THE SENTENCE BEFORE IS STILL THIS FIELD'S BASE (main, 30 December 2026). ELEC prints
                # «القيمة الدفترية 1.08 جنيه للسهم (حقوق مساهمي الأم 3,577.7 مليون على 3,313.5 مليون سهم). السعر 1.56
                # حوالي 1.4 مرة الدفترية (26 نوفمبر 2026...)» - the book is in the first sentence and the multiple in
                # the second, so a sentence-by-sentence reading called it unread while 1.56 / 1.08 = 1.44 was right.
                # The field is the unit when the sentence prints no base, and the nearest book printed before the
                # multiple is the one it was computed from.
                prior = None
                for _bm in re.finditer(r'(?:\u0642\u064a\u0645\u0629\s+\u062f\u0641\u062a\u0631\u064a\u0629|\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629)(?![\d])(?:\s*\(\s*|\s*\u0644\u0640\s*|\s+\u0644\u0644\u0633\u0647\u0645\s+|\s+)' + NNC, text[:off + bm.start()]):
                    if re.match(r'\s*(?:\u0645\u0631\u0629|%)', text[_bm.end():_bm.end() + 12]):
                        continue
                    if DATED_IN_SENTENCE.search(text[_bm.end():_bm.end() + 14]):
                        continue
                    if num(_bm.group(1)):
                        prior = _bm
                if prior:
                    out.append(('book_x', bm.group(1), price / num(prior.group(1)), 'value', bm.start(1) + off, bm.end(1) + off))
                else:
                    out.append(('book_x_unread', bm.group(1), None, 'unread', bm.start(1) + off, bm.end(1) + off))
        # «مكرر قيمة دفترية حوالي 1.6» IS THE SAME CLAIM IN THE HOUSE'S OTHER WORDING (30 December 2026). IFAP prints
        # its book multiple twice, once as «حوالي 1.6 مرة الدفاتر» and once as «مكرر قيمة دفترية حوالي 1.6»; the first
        # was read and corrected to 1.7 and the second was not, which would have left the item contradicting itself.
        # The base comes from the item, the way every other book multiple in an item does.
        for bm in re.finditer('\u0645\u0643\u0631\u0631\\s+\u0642\u064a\u0645\u0629\\s+\u062f\u0641\u062a\u0631\u064a\u0629\\s+\u062d\u0648\u0627\u0644\u064a\\s+' + NUM, s):
            if item_book:
                out.append(('book_x', bm.group(1), price / item_book, 'value', bm.start(1) + off, bm.end(1) + off))
            else:
                out.append(('book_x_unread', bm.group(1), None, 'unread', bm.start(1) + off, bm.end(1) + off))
        # A MULTIPLE OF EARNINGS IS A CLAIM TOO (main, 25 December 2026). Every page prints «حوالي 24.7 مرة ربح السنة
        # المحسوب» and nothing checked one of them: the book multiple had a pattern and the earnings multiple had
        # none, so the figure a reader divides by the company's profit was the least guarded number on the page. The
        # base is the EPS the sentence states - «(ربح السنة 3.29 جنيه للسهم)» or a bare «(0.050 جنيه للسهم)» - and a
        # sentence that names no EPS is reported unread rather than skipped, which is why this pattern raises the
        # unread count: it is reading a population nobody was counting.
        for pm in re.finditer(NUM + r'\s*\u0645\u0631(?:\u0629|\u0627\u062a)\s+(?:\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629|\u0631\u0628\u062d\s+\u0627\u0644\u0640?12|\u0627\u0644\u0631\u0628\u062d\u064a\u0629\s+\u0627\u0644\u0633\u0646\u0648\u064a\u0629|\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0647\u0645)', s):
            if re.search(r'(?:\u062d\u0633\u0627\u0628\u0646\u0627|\u0627\u0644\u062d\u0633\u0627\u0628\s+\u0627\u0644\u0623\u0633\u0627\u0633\u064a)\s*$', s[:pm.start()]):
                continue
            eps_vals = {}
            for em in re.finditer(r'(?:\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629|\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0647\u0645)[^\d]{0,28}' + NNC + r'\s*\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645', s):
                v = num(em.group(1))
                if v: eps_vals[round(v, 8)] = decs(em.group(1))
            for em in re.finditer(r'\(\s*' + NNC + r'\s*\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645\s*\)', s):
                v = num(em.group(1))
                if v: eps_vals[round(v, 8)] = decs(em.group(1))
            if not eps_vals:
                # THE EPS A FEW WORDS AFTER THE NOUN IS STILL THE EPS (30 December 2026). The shapes the pages print
                # are «ربح الـ12 شهر (16.9928)», «ربح السنة المحسوب 0.26», «الربحية السنوية 5.17 (للمقارنة بس)»,
                # «ربح السنة الأساسي (0.094)» and «ربح السنة في حسابنا (19.0446)»: up to three words between the
                # noun and the number, the number bare or in brackets. Twenty sentences across nineteen codes were
                # reported unread with their EPS printed in one of these and nothing read it. The gap may not contain
                # another multiple («مرة») or the book («القيمة الدفترية»), and the number may not be a multiple or a
                # percentage itself - those are the numbers that made ELEC read 1.55/26.
                wm = re.match(r'((?:\s+[\u0600-\u06FF0-9]+){0,3}?)\s*(?:\(\s*)?([\d][\d.,]*)\s*\)?',
                              s[pm.end():pm.end() + 46])
                if wm and '\u0645\u0631\u0629' not in wm.group(1) and '\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629' not in wm.group(1) \
                        and not re.match(r'\s*(?:\u0645\u0631\u0629|%)', s[pm.end() + wm.end():pm.end() + wm.end() + 8]):
                    v = num(wm.group(2))
                    if v:
                        eps_vals[round(v, 8)] = decs(wm.group(2))
            if not eps_vals:
                # A BARE BRACKET RIGHT AFTER THE NOUN IS THE EPS (main, 28 December 2026). The house prints «السعر
                # حوالي 7.6 مرة ربح السنة (9.35)» and the parser only accepted an EPS labelled «جنيه للسهم», so the
                # figure left the population and 39 of the 52 sentences that print this shape disagree with their own
                # card: ABUK's 7.6 is 70.15 / 9.35 = 7.5, and 7.6 is 71.06 / 9.35, the close before. The bracket has
                # to follow the noun directly, so a bracket about something else is not read as the base.
                bm2 = re.match(r'\s*\(\s*' + NNC + r'\s*\)', s[pm.end():pm.end() + 18])
                if bm2 and num(bm2.group(1)):
                    eps_vals[round(num(bm2.group(1)), 8)] = decs(bm2.group(1))
            if len(eps_vals) == 1:
                eps, eps_dec = list(eps_vals.items())[0]
                # THE BASE'S OWN BAND (main, 30 December 2026). A multiple is printed from an EPS that the page prints
                # at its own precision, so the figure it can support is a range, not a point: FNAR prints 169.8 from an
                # EPS of 0.06, and 0.06 at two decimals allows anything from 144 to 170 at a card price of 9.37. A
                # printed multiple inside that range is not a disagreement and must not be rewritten - rewriting it to
                # the midpoint would print a number the page cannot support. Outside it, the multiple belongs to a
                # price the stock has left, which is the fault this file exists for.
                band = printed_mult = num(pm.group(1))
                half = 0.5 * 10 ** -eps_dec
                implied = printed_mult * eps
                if band is not None and abs(price - implied) <= printed_mult * half + 1e-9:
                    # the expected midpoint travels with the claim so the record can name the EPS it was computed from
                    out.append(('pe_x_band', pm.group(1), price / eps, 'band', pm.start(1) + off, pm.end(1) + off))
                else:
                    out.append(('pe_x', pm.group(1), price / eps, 'value', pm.start(1) + off, pm.end(1) + off))
            else:
                out.append(('pe_x_unread', pm.group(1), None, 'unread', pm.start(1) + off, pm.end(1) + off))
        # distance above a scenario the sentence prints as the base
        for sm in re.finditer(r'\u0645\u0646\s+\u0627\u0644\u062d\u0627\u0644\u0629\s+\u0627\u0644\u0623\u0633\u0627\u0633\u064a\u0629\s*\(' + NUM + r'[^)]*\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%', s):
            base = num(sm.group(1))
            if base:
                out.append(('scenario_pct', sm.group(2), (price - base) / base * 100, 'value', sm.start(2) + off, sm.end(2) + off))
        # The two claims the "السعر <n>" pattern cannot see, checked here with the same shape and the same
        # exemptions the sync uses (AFMC's last recorded price, ATLC's multiple beside its own price).
        if code not in EXEMPT_PRICE_CLAIM and not DATED_IN_SENTENCE.search(s):
            for pm in re.finditer(LAST_PRICE + NUM, s):
                out.append(('last_price', pm.group(1), price, 'value', pm.start(1) + off, pm.end(1) + off))
            for mm in re.finditer(MULT_AT_PRICE, s):
                mv, pv = num(mm.group(1)), num(mm.group(2))
                if mv and pv:
                    out.append(('mult_at_price', mm.group(1), mv * price / pv, 'value', mm.start(1) + off, mm.end(1) + off))
                    out.append(('price_at_mult', mm.group(2), price, 'value', mm.start(2) + off, mm.end(2) + off))
        # distance above the top of a fair-value range the sentence prints
        for rm in re.finditer(r'\(' + NUM + r'\s*\u0625\u0644\u0649\s+' + NUM + r'\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%', s):
            high = num(rm.group(2))
            if high:
                out.append(('range_pct', rm.group(3), (price - high) / high * 100, 'value', rm.start(3) + off, rm.end(3) + off))
    # one claim per printed figure: two patterns that both read «حوالي 4.3 مرة الدفترية 0.3592» must not count, or
    # rewrite, the same number twice
    seen = set()
    uniq = []
    for c in out:
        key = (c[0], c[4], c[5])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    return uniq


# Exit-code switch, temporary by the owner's instruction (25 December 2026). See the condition beside the return at
# the end of main(): flip this to True once a full pass reports unread 0.
UNREAD_IS_FAILURE = False


def expected_codes(root):
    """the app's own statement of which pages exist: pages/index.json's ready list

    A POPULATION CHECK HAS TO KNOW ITS DENOMINATOR (main, 31 December 2026). This check printed a clean pass with
    the whole pages directory deleted, because it graded whatever it found and nothing told it what it should have
    found. index.json is where the app itself says which codes are published, so the count comes from there and not
    from a literal in this file.
    """
    try:
        d = json.load(open(os.path.join(root, 'studies_rest/studies_rest/pages/index.json'), encoding='utf-8'))
    except Exception:
        return None
    ready = d.get('ready') if isinstance(d, dict) else None
    if not isinstance(ready, list):
        return None
    return {str(c).upper() for c in ready}


def population_failure(root, found):
    """None when the pages on disk are the pages the app says exist, else a sentence naming the difference"""
    want = expected_codes(root)
    if want is None:
        return 'PAGES PRICE CHECK FAILED: pages/index.json is unreadable or carries no ready list, so this check cannot say what it should have graded'
    missing, extra = sorted(want - found), sorted(found - want)
    if missing or extra:
        return ('PAGES PRICE CHECK FAILED: graded %d page(s) against %d in the ready list - missing %s, not in the ready list %s'
                % (len(found), len(want), ' '.join(missing[:12]) or '-', ' '.join(extra[:12]) or '-'))
    return None


def main(root, quiet=False):
    # index.json is the ready list, not a page: counting it as one made the denominator wrong by exactly one and put a
    # non-page in the "no price sentence" bucket.
    pages = [p for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json')))
             if os.path.basename(p) != 'index.json']
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    ok, bad, noprice, unchecked, unreadp = [], [], [], 0, []
    # HOW MANY FIGURES WERE ACTUALLY COMPARED (main, 29 December 2026). This line used to print
    # 'disagreeing figures 0' with no denominator, and a zero from a comparison that never ran on a shape is
    # indistinguishable from a zero from a comparison that passed - which is how COMI shipped a sentence whose
    # own two halves disagree. A zero has to say what it counted.
    tot_seen = 0
    for p in pages:
        code = os.path.basename(p)[:-5]
        d = json.load(open(p))
        card = cards.get(code)
        price = num(card.get('price')) if card else None
        if not price:
            noprice.append(code)
            continue
        pdate = card_price_date(card)
        problems = []
        unread = []
        banded = []
        seen = 0

        def structured(o, path):
            """a labelled block: the figure it carries and the close date it says that figure belongs to"""
            nonlocal seen
            lab = str(o.get('label_ar') or '')
            val = o.get('value')
            if not isinstance(val, (int, float)):
                return
            live = '\u0633\u0639\u0631' in lab and '\u0627\u0644\u0633\u0648\u0642' in lab
            aso = str(o.get('as_of_ar') or '')
            dm = re.search(r'(\d{1,2})\s+(\S+)\s+(\d{4})', aso)
            mon = MONTHS.get(dm.group(2).strip('\u060c).')) if dm else None
            names = (int(dm.group(3)), mon, int(dm.group(1))) if (dm and mon) else None
            if live:
                seen += 1
                if abs(float(val) - price) > 0.5 * 10 ** -2 + 1e-9:
                    problems.append((path + '.value', 'market_price', ('%.2f' % float(val)), '%.2f' % price))
                if names and pdate and names != pdate:
                    problems.append((path + '.as_of_ar', 'close_date', dm.group(0), '%04d-%02d-%02d' % pdate))
            elif names and pdate and names == pdate and abs(float(val) - price) > 0.5 * 10 ** -2 + 1e-9:
                # A block that is not the live market price cannot stamp its number with the card's own close
                # date either. Nine pages did: pages_price_sync walked that date forward on every build while
                # the value stayed, and this check only ever looked at the live market price block, so a page
                # saying "close of today" over a number from 26 November passed every gate.
                seen += 1
                problems.append((path + '.value', 'close_date_price', ('%.2f' % float(val)), '%.2f' % price))

        def walk(o, path='', item_book=None):
            nonlocal seen
            if isinstance(o, dict):
                if 'label_ar' in o and 'value' in o:
                    structured(o, path)
                if ('effect' in o or 'tap_ar' in o) and isinstance(o.get('label'), str):
                    item_book = item_book_value(o)[0] or item_book
                elif isinstance(o.get('book_value'), dict) and isinstance(o.get('fin_items_ar'), list):
                    _sb, _ssrc = stock_book_value(o)
                    if _sb:
                        item_book = _sb
                elif isinstance(o.get('fin_items_ar'), list):
                    # THE PAGE-LEVEL LINES RESTATE THE ITEM'S MULTIPLE (30 December 2026). ODIN's item computed 2.89
                    # from its own book while .fin_summary_ar still said 3.01 - the item boundary would have left the
                    # page contradicting itself in the same file. The stock's book is the first one its items print.
                    for _it in o['fin_items_ar']:
                        _b, _src = item_book_value(_it)
                        if _b:
                            item_book = _b
                            break
                for k, v in o.items():
                    walk(v, path + '.' + k, item_book)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, path + '[%d]' % i, item_book)
            elif isinstance(o, str) and (SAL in o or '\u0633\u0639\u0631 \u0645\u0633\u062c\u0644' in o or '\u0639\u0644\u0649 \u0633\u0639\u0631' in o):   # the two shapes below do not say السعر
                for what, printed, expected, kind, a0, b0 in check_text(o, price, pdate, code, item_book):
                    seen += 1
                    if kind == 'band':
                        banded.append((path, what, printed, o[:160]))
                    elif kind == 'unread':
                        unread.append((path, what, printed, o[:160]))
                    elif kind == 'date':
                        problems.append((path, what, printed, expected))
                    elif not same(num(expected), printed):
                        problems.append((path, what, printed, expected))
        walk(d)
        tot_seen += seen
        if not seen:
            noprice.append(code)
            continue
        if problems:
            bad.append((code, price, problems))
        elif unread:
            unreadp.append((code, price, unread))
        else:
            ok.append(code)
    if not quiet:
        for code, price, problems in bad:
            print('FAIL %s (card price %s)' % (code, price))
            for path, what, printed, expected in problems[:6]:
                print('   %-34s %-13s printed %-12s expected %s' % (path.replace('.stocks.' + code, ''), what, printed,
                      ('%.6f' % expected).rstrip('0').rstrip('.') if isinstance(expected, float) else expected))
        for code, price, unread in unreadp:
            print('UNREAD %s (card price %s): %d sentence(s) the check could not read, so it cannot vouch for them' % (code, price, len(unread)))
            for path, what, printed, text in unread[:3]:
                print('   %-34s %-13s printed %-12s  %s' % (path.replace('.stocks.' + code, ''), what, printed, text[:90]))
        for code in noprice:
            print('INFO %s: no price sentence in the page' % code)
    n_bad_fig = sum(len(p[2]) for p in bad)
    pop = population_failure(root, {os.path.basename(p)[:-5].upper() for p in pages})
    if pop:
        print(pop)
    print('pages %d, with a price sentence %d, consistent with the base the sentence prints %d, fail %d, unread %d, no price sentence %d, disagreeing figures %d of %d examined'
          % (len(pages), len(pages) - len(noprice), len(ok), len(bad), len(unreadp), len(noprice), n_bad_fig, tot_seen))
    if bad:
        worst = sorted(bad, key=lambda x: -len(x[2]))[:3]
        for code, price, problems in worst:
            print('WORST %s: %d disagreeing figures, card price %s' % (code, len(problems), price))
    # A page whose sentence this check could not read is not clean: the population is the page, and a sentence that
    # leaves the population is a sentence nobody checked. It fails beside the disagreeing figures rather than instead
    # of them, and it is counted separately so the two cannot be confused for each other.
    # 1 = a figure disagrees with its card and the page is wrong. 2 = nothing disagrees but some sentence could not be
    # read, so the check cannot vouch for it. Two codes, because they call for different actions: a disagreement is a
    # repair, an unread sentence is a parser to widen, and collapsing them into one exit code makes the second look like
    # the first and blocks a data path over a limitation of this file.
    # THE EXIT-2 BRANCH IS TEMPORARY. Condition for ending it, written here on 25 December 2026 at the owner's
    # instruction so the trigger lives in the code and not in a message: on the first full pass over every page that
    # reports unread 0, set UNREAD_IS_FAILURE = True (or delete the branch). After that an unread sentence exits 1
    # exactly like a disagreement. The trigger is the unread count reaching zero on a full pass, nothing else, and
    # there is no date at which it lapses on its own. Until then exit 2 stands, because a parser that cannot read a
    # sentence must not stop the price writer.
    if not unreadp and not UNREAD_IS_FAILURE and pages:
        print('UNREAD 0 on a full pass: the exit-2 branch is now dead. Set UNREAD_IS_FAILURE = True in this file and '
              'delete this notice (condition written 2026-12-25).')
    if UNREAD_IS_FAILURE and unreadp:
        return 1
    if '--baseline-check' in sys.argv[1:]:
        # A BASELINE THAT CAN ONLY SHRINK (main, 29 December 2026). The unread population used to be a warning, so a
        # sentence the check could not read reached a reader while the build stayed green. It cannot block on day one -
        # 42 codes - so it is a list with three ways to fail: a code that is not on it, a sentence count that grows, and
        # a listed code that stopped being unread without being removed. The third is what stops the list becoming a
        # permanent permission.
        bp = os.path.join(root, 'scripts', 'pages_price_baseline.json')
        try:
            base = json.load(open(bp, encoding='utf8'))
        except Exception as e:
            print('PAGES PRICE CHECK FAILED: no baseline at scripts/pages_price_baseline.json (%s)' % e)
            return 1
        known = set(base.get('unread_codes') or [])
        now = {c for c, _, _ in unreadp}
        n_now = sum(len(u[2]) for u in unreadp)
        new_codes = sorted(now - known)
        stale = sorted(known - now)
        if new_codes:
            print('PAGES PRICE CHECK FAILED: %d code(s) the check cannot read that are not on the baseline: %s'
                  % (len(new_codes), ' '.join(new_codes)))
            return 1
        if n_now > int(base.get('unread_sentences') or 0):
            print('PAGES PRICE CHECK FAILED: %d unread sentence(s) against a baseline of %d - the list grew'
                  % (n_now, int(base.get('unread_sentences') or 0)))
            return 1
        if stale:
            print('PAGES PRICE CHECK FAILED: %d code(s) on the baseline are no longer unread and must come off it: %s'
                  % (len(stale), ' '.join(stale)))
            return 1
        print('pages price check: %d unread code(s), %d sentence(s), every one on the baseline of %d (%s)'
              % (len(now), n_now, len(known), base.get('date')))
        # WHAT THE UNREAD SENTENCES ARE, WHERE A READER OF THE BASELINE SEES IT (main, 30 December 2026): a list of
        # codes is a permission slip unless it says what it is made of. Each shape prints its codes and its reason, so
        # the next person knows whether the list is waiting on a parser or on a decision.
        for what, info in sorted((base.get('unread_shapes') or {}).items()):
            codes = info.get('codes') or []
            print('  %-13s %d sentence(s) on %d code(s): %s' % (what, info.get('sentences', 0), len(codes), ' '.join(codes)))
            if info.get('why'):
                print('  %-13s why: %s' % ('', info['why']))
        return 1 if bad else 0
    if pop:
        return 1
    return 1 if bad else (2 if unreadp else 0)


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, quiet='--quiet' in sys.argv))
