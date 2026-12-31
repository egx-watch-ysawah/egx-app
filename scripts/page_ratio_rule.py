#!/usr/bin/env python3
"""page_ratio_rule.py ROOT [--check] [-v]

ONE rule for every study page, run after the build has moved the price: a multiple or a book percent printed in
a sentence is computed from the base that same sentence prints, at the price the card carries. A figure that
disagrees with its own sentence is rewritten to what its sentence now says. A figure whose sentence prints no
base is not guessed at: it is reported as underivable, so the page can be made to say why instead of printing a
number that was true at an earlier close.

Why a rule and not a list of pages (main, 27 December 2026): the close build of 27 December moved GMCI's price
in its own sentence from 1.56 to 1.50 and left the multiple at 4.3, which was 1.56 / 0.3592; the same page
printed 4.4 for the same pair one line later. Repairing those figures by hand means the next close recreates
them with a different count. The value has to be derived where it is printed.

The parser is pages_price_check's own (check_text), and the check is the proof: this script only replaces the
span the check measures, with the value the check computes, so the two cannot drift apart.

THREE PARSER FAULTS THIS FILE WAS BUILT ON, all invisible to a check that only reads (28 December 2026):
  1. the span of a figure was sentence-relative, so a writer that replaced it edited the field at that offset and
     CPME's «بالكامل» became «با3.27ل»;
  2. «X مرة القيمة الدفترية B» was dropped from the population on the reasoning that another pattern already had it -
     103 figures that nothing counted;
  3. a bare bracket after the noun was not read as the EPS - 39 figures that nothing counted.
A checker that only reads finds none of these. Every one was found by building the writer.

    python3 scripts/page_ratio_rule.py .            # rewrite
    python3 scripts/page_ratio_rule.py . --check    # report only, writes nothing
    python3 scripts/page_ratio_rule.py . -v         # name every figure

Idempotent; the page keeps the JSON style it already uses.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pages_price_check import check_text, num, fmt, same, card_price_date, item_book_value, stock_book_value
from price_only_sync import dump_like

SAL = '\u0627\u0644\u0633\u0639\u0631'                                   # السعر
PRICE_GATE = (SAL, '\u0633\u0639\u0631 \u0645\u0633\u062c\u0644', '\u0639\u0644\u0649 \u0633\u0639\u0631')
RATIO = ('book_x', 'pe_x', 'book_pct', 'book_x_price')
UNDERIVABLE = ('book_x_unread', 'pe_x_unread')
COMPUTED_AR = '\u0627\u0644\u0645\u0636\u0627\u0639\u0641 \u0645\u062d\u0633\u0648\u0628 \u0645\u0646 \u0627\u0644\u0633\u0639\u0631 %s \u0648\u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629 %s (\u0645\u0646 \u0633\u0637\u0631 %s)'
ABSENT_AR = '\u0645\u0641\u064a\u0634 \u0645\u0636\u0627\u0639\u0641 \u0645\u062d\u0633\u0648\u0628: %s'
NOBOOK_REASON = '\u0627\u0644\u0639\u0646\u0635\u0631 \u0645\u0634 \u0628\u064a\u0637\u0628\u0639 \u0642\u064a\u0645\u0629 \u062f\u0641\u062a\u0631\u064a\u0629'
SHAPE_REASON = '\u0627\u0644\u062c\u0645\u0644\u0629 \u0628\u062a\u062d\u0637 \u0627\u0644\u0633\u0639\u0631 \u0645\u0643\u0627\u0646 \u0627\u0644\u0645\u0636\u0627\u0639\u0641'
CURRENCY_REASON = '\u0627\u0644\u062d\u0642\u0648\u0642 \u0628\u0627\u0644\u062f\u0648\u0644\u0627\u0631 \u0648\u0627\u0644\u0633\u0639\u0631 \u0628\u0627\u0644\u062c\u0646\u064a\u0647\u060c \u0648\u0645\u0641\u064a\u0634 \u0633\u0639\u0631 \u0635\u0631\u0641 \u0645\u0637\u0628\u0648\u0639 \u0641\u064a \u0627\u0644\u0635\u0641\u062d\u0629\u060c \u0641\u0645\u0634 \u0647\u0646\u062d\u0633\u0628\u0647\u0627 \u0628\u0633\u0639\u0631 \u0645\u0641\u062a\u0631\u0636'
MARKER = '\u0623\u0631\u0642\u0627\u0645 \u0645\u0646 \u063a\u064a\u0631 \u0623\u0633\u0627\u0633 \u0645\u0630\u0643\u0648\u0631'   # أرقام من غير أساس مذكور


def rewrite_field(text, price, pdate, code, item_book=None):
    """returns (new_text, [(what, printed, new)], [(what, printed, context)])"""
    new = text
    done = []
    could_not = []
    # to a fixed point: the bracket shape prints the price the multiple was computed at, so repairing that price
    # changes the multiple that belongs beside it. Three passes is more than the shapes need; the loop stops as soon
    # as a pass changes nothing, which is also what makes the write idempotent by construction.
    for _ in range(3):
        new2, done2, cannot2 = _pass(new, price, pdate, code, item_book)
        could_not.extend(cannot2)
        done.extend(done2)
        if not done2:
            break
        new = new2
    return new, done, could_not


def _pass(text, price, pdate, code, item_book=None):
    """one rewrite of every ratio figure in the field"""
    claims = check_text(text, price, pdate, code, item_book)
    edits, could_not = [], []
    # check_text returns (what, printed, expected, status, start, end): `what` is the claim's shape, `status` is
    # value / date / unread. The rule is about the shapes that are ratios; a ratio shape with no base printed in
    # its sentence is the case it must not guess at.
    for what, printed, expected, status, a, b in claims:
        if what in UNDERIVABLE:
            could_not.append((what, printed, text[:140]))
            continue
        if what in RATIO and 0 <= a <= len(text) and text[:a].rstrip().endswith(SAL):
            # «السعر 224.1 مرة الدفاتر» prints the price where the multiple goes (GSSC, and the same shape on GMCI and
            # SPIN). The parser reads that number as a multiple because «مرة» follows it, and a computed multiple
            # written over it would land in a sentence that has no slot for one. Named, never rewritten.
            could_not.append(('price_in_multiple_slot', printed, text[:140]))
            continue
        if what not in RATIO or expected is None or status != 'value':
            continue
        if same(num(expected), printed):
            continue
        if not (0 <= a < b <= len(text)):
            could_not.append((what, printed, text[:140]))
            continue
        edits.append((a, b, fmt(expected, printed), what, printed))
    new = text
    done = []
    book_expected = None
    for a, b, lit, what, printed in sorted(edits, key=lambda e: -e[0]):
        new = new[:a] + lit + new[b:]
        done.append((what, printed, lit))
    # THE DISTANCE PRINTED IN BRACKETS BESIDE THE MULTIPLE IS DERIVED FROM IT (30 December 2026). GGCC reads «السعر حوالي
    # 1.46 مرة القيمة الدفترية (فوقها بحوالي 46%)» - the bracket is the multiple minus one, so moving the multiple and
    # leaving the bracket would make the sentence contradict itself in the same line, which is the fault this rule exists
    # to end. One page prints this shape today; the shape is rewritten wherever it appears.
    # from the claims, not from the edits: the bracket is wrong whenever the multiple does not produce it, including
    # the case where the multiple was corrected on an earlier pass and only the bracket is left behind (GGCC, first run)
    for what, printed, expected, status, a, b in claims:
        if what == 'book_x' and expected is not None:
            book_expected = float(expected)
            break
    if book_expected is not None:
        m = re.search(r'\(\s*(\u0641\u0648\u0642\u0647\u0627|\u062a\u062d\u062a\u0647\u0627)\s+\u0628\u062d\u0648\u0627\u0644\u064a\s+([\d]+(?:[.,]\d+)?)\s*%\)', new)
        if m:
            dec = len(m.group(2).split('.')[1]) if '.' in m.group(2) else 0
            want = abs(book_expected - 1) * 100
            lit = ('%.' + str(dec) + 'f') % want
            if lit != m.group(2):
                new = new[:m.start(2)] + lit + new[m.end(2):]
                done.append(('book_dist_pct', m.group(2), lit))
    return new, done, could_not


def item_basis(item, price, pdate, code, item_book):
    """what this item's record should say: computed, shape fault, no book printed, or nothing.

    Read from the item's own strings, not from this run's edits: an item whose figure was already right is still an
    item whose multiple is computed from a printed book, and a record that only appears on the run that changed a
    number is a field that goes missing on every quiet night.
    """
    state = None

    def walk(o):
        nonlocal state
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and any(g in o for g in PRICE_GATE):
            for what, printed, exp, kind, a, b in check_text(o, price, pdate, code, item_book):
                if what == 'book_x':
                    state = 'computed' if state != 'computed' else state
                elif what == 'book_x_unread':
                    if o[:a].rstrip().endswith(SAL):
                        state = state or 'shape'
                    else:
                        state = state or 'no_book'

    walk(item)
    return state


PE_COMPUTED_AR = '\u0645\u0636\u0627\u0639\u0641 \u0627\u0644\u0631\u0628\u062d \u0645\u062d\u0633\u0648\u0628 \u0645\u0646 \u0627\u0644\u0633\u0639\u0631 %s \u0648\u0627\u0644\u0631\u0628\u062d %s \u0627\u0644\u0645\u0637\u0628\u0648\u0639 \u0641\u064a \u0627\u0644\u062c\u0645\u0644\u0629'
PE_BAND_AR = '\u0645\u0636\u0627\u0639\u0641 \u0627\u0644\u0631\u0628\u062d \u0633\u064a\u0628\u0646\u0627\u0647 \u0632\u064a \u0645\u0627 \u0647\u0648: \u0627\u0644\u0631\u0628\u062d \u0627\u0644\u0645\u0637\u0628\u0648\u0639 %s \u062f\u0642\u062a\u0647 \u0623\u0648\u0633\u0639 \u0645\u0646 \u0627\u0644\u0641\u0631\u0642'
PE_UNREAD_AR = '\u0645\u0636\u0627\u0639\u0641 \u0627\u0644\u0631\u0628\u062d \u0645\u0634 \u0645\u062d\u0633\u0648\u0628: \u0627\u0644\u062c\u0645\u0644\u0629 \u0645\u0634 \u0628\u062a\u0637\u0628\u0639 \u0631\u0628\u062d \u0627\u0644\u0633\u0647\u0645 \u0627\u0644\u0644\u064a \u0627\u062a\u062d\u0633\u0628 \u0639\u0644\u064a\u0647'


def pe_record(item, price, pdate, code, item_book):
    """what the item's record should say about its earnings multiple: computed from which EPS, or too coarse to decide"""
    found = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and any(g in o for g in PRICE_GATE):
            for what, printed, exp, kind, a, b in check_text(o, price, pdate, code, item_book):
                if what == 'pe_x_unread':
                    found.append(('absent', None))
                elif what == 'pe_x' and exp:
                    found.append(('computed', price / exp))
                elif what == 'pe_x_band' and exp:
                    # A FIGURE THE RULE ITSELF JUST WROTE IS COMPUTED, NOT BANDED. Rewriting to the midpoint puts the
                    # number inside the band by construction, so a record that read the band alone called every
                    # corrected figure undecidable (CCRS, CRST, MENA, NARE on the first run). Banded means the printed
                    # figure differs from the midpoint by less than the band allows - the page cannot decide it.
                    found.append(('computed' if same(exp, printed) else 'band', price / exp))

    walk(item)
    if not found:
        return None
    # computed beats band beats absent: a page that computes one multiple and cannot compute another is a page whose
    # record should say what it DID compute (TAQA carries both shapes, and reading the first claim made it say absent)
    for _k in ('computed', 'band', 'absent'):
        _hit = [f for f in found if f[0] == _k]
        if _hit:
            kind, eps = _hit[0]
            break
    if kind == 'absent':
        # THE SENTENCE DOES NOT PRINT THE EPS IT WAS COMPUTED ON, so the multiple is neither corrected nor guessed at:
        # MTIE says «بتقديرنا», TAQA prints «(للمقارنة بس)» in the slot, UNIP prints one EPS and computes the multiple
        # from another. The record says that, which is a fact a reader can use, instead of a number computed from a
        # base the page does not name.
        return 'absent', PE_UNREAD_AR
    if kind == 'computed':
        return 'computed', PE_COMPUTED_AR % (('%g' % price), ('%g' % round(eps, 6)))
    return 'band', PE_BAND_AR % ('%g' % round(eps, 6))


YEAR_PROFIT = re.compile(r'\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629')          # ربح السنة
EX_FX = re.compile(r'\u0645\u0646\s+\u063a\u064a\u0631\s+\u0641\u0631\u0648\u0642\s+\u0627\u0644\u0639\u0645\u0644\u0629')   # من غير فروق العملة
EPS_IN_SENTENCE = re.compile(r'[(]?([\d.]+)\s*\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645[)]?')
NINE_MONTH_PROFIT = re.compile(r'9\s*\u0634\u0647\u0648\u0631[^\d]{0,60}?([\d,.]+)\s*\u0645\u0644\u064a\u0648\u0646')
SHARE_COUNT = re.compile(r'\u0639\u062f\u062f\s+\u0627\u0644\u0623\u0633\u0647\u0645\s+([\d,]+)')


def period_findings(page, code):
    """A multiple whose base is a different PERIOD from the card's must name its period, or not print.

    THE SENTENCE WAS THE ONLY OBJECT THAT KNEW ITS OWN PERIOD AND THE ONLY ONE THAT DID NOT SAY IT (main, 31 December
    2026). TAQA printed «ربح السنة ... من غير فروق العملة (0.0492 جنيه للسهم) ... حوالي 279 مرة ربح السنة المحسوب» beside
    a card printing 12.1x. Neither number is wrong: 0.0492 x 1,352,353,800 = 66.5m is the NINE-MONTH profit the page
    itself reports as 65.4m, and the card's 1.115 is twelve months attributable. The sentence called nine months a year,
    and a reader can divide 13.75 by 1.5011 and see the page arguing with itself.

    This function does not rewrite anything. It reports, per sentence:
      relabel - the base reproduces from the page's own nine-month profit (within 10%), so the period is known and the
                sentence must say nine months; `proposed` is the sentence with the word changed;
      drop    - the base does not reproduce from any figure the page prints, so neither the base nor its period is
                derivable and the multiple must not print unlabelled.
    The population was measured at two sentences across the pages the ready list carried when this was written,
    which is why this is a rule and not an edit.
    """
    out = []
    shares, stated = page_basis(page)

    def walk(o, path=''):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, path + '.' + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, path + '[%d]' % i)
        elif isinstance(o, str):
            for sent in re.split(r'(?<=[.!؟])\s+', o):
                if not YEAR_PROFIT.search(sent) or not EX_FX.search(sent):
                    continue
                eps = EPS_IN_SENTENCE.search(sent)
                implied = float(eps.group(1)) * shares / 1e6 if (eps and shares) else None
                if implied is not None and stated:
                    if abs(implied - stated) / stated <= 0.10:
                        out.append({'code': code, 'path': path, 'kind': 'relabel', 'implied_m': round(implied, 1),
                                    'page_nine_month_m': stated,
                                    'sentence': sent, 'proposed': sent.replace('\u0631\u0628\u062d \u0627\u0644\u0633\u0646\u0629', '\u0631\u0628\u062d 9 \u0634\u0647\u0648\u0631')})
                        continue
                out.append({'code': code, 'path': path, 'kind': 'drop', 'implied_m': round(implied, 1) if implied else None,
                            'page_nine_month_m': stated, 'sentence': sent, 'proposed': None})
    walk(page)
    return out


NINE_MONTH_LABEL = '\u0631\u0628\u062d 9 \u0634\u0647\u0648\u0631'
MULTIPLE_AR = re.compile(r'[\d.,]+\s*\u0645\u0631\u0629')
DROP_MEANS = re.compile(r'\u060c?\s*\u064a\u0639\u0646\u064a\s+\u0627\u0644\u0633\u0639\u0631\s+\u062d\u0648\u0627\u0644\u064a\s+[\d.,]+\s*\u0645\u0631\u0629\s+\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629\s+\u0627\u0644\u0645\u062d\u0633\u0648\u0628')
DROP_YEAR_CLAUSE = re.compile(r'\s*\u0648?\s*\u062d\u0648\u0627\u0644\u064a\s+[\d.,]+\s*\u0645\u0631\u0629\s+\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629\s+\u0627\u0644\u0645\u062d\u0633\u0648\u0628\s*(\([^)]*\))?')
YEAR_MULTIPLE = re.compile(r'[\d.,]+\s*\u0645\u0631\u0629\s+\u0631\u0628\u062d\s+\u0627\u0644\u0633\u0646\u0629')
BOOK_MULT_AR = re.compile(r'([\d.,]+)\s*\u0645\u0631\u0629+\s+\u0627\u0644\u0642\u064a\u0645\u0629+\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629')
STANDALONE = re.compile('\u0645\u0633\u062a\u0642\u0644\u0629')
CONSOLIDATED = re.compile('\u0645\u062c\u0645\u0639\u0629')
ON_STANDALONE = ' \u0639\u0644\u0649 \u0627\u0644\u0642\u0648\u0627\u0626\u0645 \u0627\u0644\u0645\u0633\u062a\u0642\u0644\u0629'
BOOK_PRINTED = re.compile(r'\u0627\u0644\u0642\u064a\u0645\u0629+\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629+\s*:?\s*[\d]')
BOOK_CLAUSE = re.compile(r'\s*\u060c?\s*\u0648?\s*\u062d\u0648\u0627\u0644\u064a?\s*[\d.,]+\s*\u0645\u0631\u0629+\s+\u0627\u0644\u0642\u064a\u0645\u0629+\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629+\s*[.]?')
BASE_AFTER_MHSB = re.compile('\u0627\u0644\u0645\u062d\u0633\u0648\u0628' + r'\s*:?\s*[\d.,]+')
PAREN_NUM = re.compile(r'\(\s*[\d]')
PRICE_AR = re.compile('\u0627\u0644\u0633\u0639\u0631' + r'\s*[\d.,]+\s*' + '\u062c\u0646\u064a\u0647')
JINEH_NUM = re.compile(r'[\d][\d.,]*\s*\u062c\u0646\u064a\u0647')


def page_basis(page):
    """the page's own share count and the nine-month profit it prints, or (None, None)"""
    raw = json.dumps(page, ensure_ascii=False)
    sm = SHARE_COUNT.search(raw)
    nm = NINE_MONTH_PROFIT.search(raw)
    return (float(sm.group(1).replace(',', '')) if sm else None,
            float(nm.group(1).replace(',', '')) if nm else None)


def period_rewrite(text, shares, stated):
    """Rewrite the period label, or remove the multiple, where period_findings says the period is wrong or unknown.

    THE REWRITE IS AUTHORISED AND BOUNDED (main, 31 December 2026): a period the page itself carries is NAMED, a
    multiple whose base reproduces from nothing is DROPPED, and the reason for a drop lives in the build log and the
    register, never on the card - a reader is owed the figure's meaning, not our housekeeping.

    returns (new_text, action) with action None when the sentence is not one of these shapes.
    """
    eps = EPS_IN_SENTENCE.search(text)
    if eps and shares and YEAR_PROFIT.search(text) and EX_FX.search(text):
        try:
            implied = float(eps.group(1)) * shares / 1e6
        except ValueError:
            implied = None
        if implied is not None and stated and abs(implied - stated) / stated <= 0.10:
            # the base reproduces the page's own nine-month profit: the period is known, so the sentence says it
            return YEAR_PROFIT.sub(NINE_MONTH_LABEL, text), ('relabel', implied)
        if implied is not None and YEAR_MULTIPLE.search(text):
            new = DROP_MEANS.sub('', text)
            new = DROP_YEAR_CLAUSE.sub('', new)
            if new != text and not YEAR_MULTIPLE.search(new):
                return new, ('drop', implied)
        return text, None
    if not YEAR_MULTIPLE.search(text):
        return text, None
    # A MULTIPLE WHOSE BASE IS NOT IN ITS OWN SENTENCE CANNOT HAVE ITS PERIOD VERIFIED, SO IT DOES NOT PRINT
    # (main, 31 December 2026). TAQA's summary line prints «حوالي 274 مرة ربح السنة المحسوب (للمقارنة بس)» beside a
    # price, a book multiple and a book value, and no earnings base at all - the number that started this thread.
    # Cut only where the clause lifts out cleanly, only when the sentence prints no base anywhere (after «المحسوب» or
    # as a parenthesised number), and only when no year-profit multiple is left behind.
    # a base the sentence already prints, in any of the three shapes it takes: after «المحسوب», as a parenthesised
    # number, or as a per-share figure before «جنيه» (the price line is not a base, so it comes out first)
    no_price = PRICE_AR.sub('', text)
    if BASE_AFTER_MHSB.search(text) or PAREN_NUM.search(text) or JINEH_NUM.search(no_price):
        return text, None
    new = DROP_MEANS.sub('', text)
    new = DROP_YEAR_CLAUSE.sub('', new)
    if new == text or YEAR_MULTIPLE.search(new):
        return text, None
    return new, ('drop', None)



def book_base_absent(text):
    """A book multiple on a page that prints no book value anywhere does not print either.

    EGSA carries 0.52x twice and the page never states a book value: its equity is in dollars, the page prints no
    rate, and the multiple's base exists nowhere a reader can look. Same fault as the base-less earnings multiple,
    on the other side of the card (main, 31 December 2026). The clause comes out only when the string keeps a
    number of its own; a string that was nothing but the multiple is emptied and the caller drops it from its list.
    """
    m = BOOK_MULT_AR.search(text)
    if not m:
        return text, None
    # a sentence that prints its own base keeps it: a figure straight after the phrase, or one in brackets beside it
    if re.match(r'\s*:?\s*[(\d]', text[m.end():m.end() + 20]):
        return text, None
    if PAREN_NUM.search(text[max(0, m.start() - 14):m.end() + 20]):
        return text, None
    new = BOOK_CLAUSE.sub('', text).strip()
    new = new.replace(' .', '.').replace('  ', ' ')
    if text.rstrip().endswith('.') and new and not new.endswith(('.', '؟', '!', ')')):
        new = new + '.'
    if not re.search(r'[' + chr(92) + 'd]', new):
        return '', ('drop_book', None)
    if new == text:
        return text, None
    return new, ('drop_book', None)


def basis_word(text, standalone_page):
    """A book multiple on a page whose statements are STANDALONE says so, when the card beside it is consolidated.

    LCSW and OFH are the two codes where the page and the card name different bases: the page computes from the
    standalone accounts, the card's ratio from the consolidated ones, and the sentence printed the multiple as
    though there were only one basis. The number is right against its own base - LCSW's 28.97 / 29.00 = 1.00 - and
    a reader cannot tell which company it describes (main, 31 December 2026). Nothing else moves: the multiple, the
    base and the price are the ones already there.
    """
    if not standalone_page or ON_STANDALONE.strip() in text or STANDALONE.search(text):
        return text, None
    m = BOOK_MULT_AR.search(text)
    if not m:
        return text, None
    end = m.end()
    # the insertion point sits after whatever the phrase carries: «للسهم», or a printed base and its unit
    tail = re.match(r'\s*(?:' + '\u0644\u0644\u0633\u0647\u0645' + r'|[\d.,]+\s*' + '\u062c\u0646\u064a\u0647' + r')?', text[end:])
    if tail:
        end += tail.end()
    # a bracketed base beside the multiple belongs to the same claim, so the words go after it, not between them
    br = re.match(r'\s*\([^)]*\)', text[end:])
    if br:
        end += br.end()
    return text[:end] + ON_STANDALONE + text[end:], ('basis', None)

def guard_page(page, price, pdate, code, card_basis=''):
    """Rewrite every derivable figure, and record on each item which book its multiple came from.

    THE ITEM IS THE UNIT (main, 30 December 2026). A fin_item prints its book once, in the value line, and its
    sentences repeat only the multiple. So the book is read from the item and handed to the parser, and the item's
    own record says which book the multiple was computed from and which field printed it - because the boundary that
    makes the figure derivable also moves the base out of the sentence, and a reader must still be able to check the
    multiple without opening the file. An item that prints no book keeps its multiple and records that instead.
    """
    changed, could_not = [], []
    shares, stated = page_basis(page)
    # does this page print a book value anywhere a reader can look? If it never does, a book multiple on it has no
    # base to be checked against, and the clause comes out. The test is the page's own prose, not a structured
    # block: MOSC has no book_value block and still prints the figure in an item, so a block test would cut it.
    # either a book value printed in the page's prose, or one in a structured block: the two populations are
    # different sets (most pages print it only in prose, a few only in an item), and a rule that reads one of them
    # alone cuts the other's multiples.
    _node = page.get('stocks', {}).get(code) if isinstance(page, dict) else None
    _pb = None
    if isinstance(_node, dict):
        _pb, _ = stock_book_value(_node)
        if not _pb:
            for _it in (_node.get('fin_items_ar') or []):
                _pb, _ = item_book_value(_it)
                if _pb:
                    break
    has_book = bool(_pb) or bool(BOOK_PRINTED.search(json.dumps(page, ensure_ascii=False)))
    # the page's accounts are standalone and the card's ratio is consolidated: the sentence has to say which basis
    _per = ''
    if isinstance(_node, dict):
        _per = str(_node.get('statements_period_ar') or '')
    standalone_page = bool(STANDALONE.search(_per)) and bool(CONSOLIDATED.search(card_basis or ''))

    def walk(o, path='', item_book=None):
        if isinstance(o, list):
            out = [walk(v, path + '[%d]' % i, item_book) for i, v in enumerate(o)]
            # a string the book rule emptied is a clause with nothing left to say: drop it from its list
            return [v for v, orig in zip(out, o) if not (isinstance(v, str) and v == '' and isinstance(orig, str) and orig != '')]
        if not isinstance(o, dict):
            if isinstance(o, str):
                t, act = period_rewrite(o, shares, stated)
                if act:
                    changed.append((path, 'period_' + act[0], o[:90], t[:90]))
                if standalone_page:
                    t3, act3 = basis_word(t, standalone_page)
                    if act3:
                        changed.append((path, 'basis_standalone', t[:90], t3[:90]))
                        t = t3
                if not has_book:
                    t2, act2 = book_base_absent(t)
                    if act2:
                        changed.append((path, 'book_' + act2[0], t[:90], t2[:90]))
                        t = t2
            else:
                t = o
            if isinstance(t, str) and any(g in t for g in PRICE_GATE):
                t, done, cn = rewrite_field(t, price, pdate, code, item_book)
                for what, printed, lit in done:
                    changed.append((path, what, printed, lit))
                for what, printed, ctx in cn:
                    could_not.append((path, what, printed, ctx))
            # t, not o: a string the period rule rewrote has to leave this branch rewritten, or the change is counted
            # and dropped (the relabel was recorded on every run and never written on the first one)
            return t
        is_stock = isinstance(o.get('fin_items_ar'), list)
        is_item = isinstance(o.get('label'), str) and ('effect' in o or 'tap_ar' in o)
        ib, src = item_book_value(o) if is_item else (None, None)
        if not is_item and isinstance(o.get('fin_items_ar'), list):
            # the page's own book_value block first: EFIC, GGCC and LCSW print the book there and the multiple in a
            # page-level sentence, and a rule that only looked at the items called those multiples underivable
            _b, _src = stock_book_value(o)
            if not _b:
                for _it in o['fin_items_ar']:
                    _b, _src = item_book_value(_it)
                    if _b:
                        break
            if _b:
                ib, src = _b, _src
        here = ib or item_book
        mine_from = len(changed), len(could_not)
        new = {k: walk(v, path + '.' + k, here) for k, v in o.items()}
        if is_stock:
            # new, not o: the record describes the multiple the page now prints, so a sentence the period rule
            # rewrote or emptied must not leave a basis record behind for a figure that is no longer there
            pe = pe_record(new, price, pdate, code, here)
            for k, want in (('pe_basis', pe[0] if pe else ''), ('pe_basis_ar', pe[1] if pe else '')):
                if want and new.get(k) != want:
                    changed.append((path + '.' + k, 'record', new.get(k, ''), want))
                    new[k] = want
                elif not want and k in new:
                    changed.append((path + '.' + k, 'record', new[k], ''))
                    new.pop(k)
        if is_item:
            state = item_basis(o, price, pdate, code, ib)
            if state == 'computed':
                basis, basis_ar = 'computed', COMPUTED_AR % (('%g' % price), ('%g' % ib), src)
            elif state == 'shape':
                basis, basis_ar = 'absent', ABSENT_AR % SHAPE_REASON
            elif state == 'no_book':
                # A REASON A READER CAN USE (main, 30 December 2026). EGSA prints equity in dollars and its price in
                # pounds with no rate on the page: 9.00 / 0.52 implies 17.3 pounds of book and nothing says where that
                # came from, so the honest answer is that it cannot be computed rather than a number from a rate
                # assumed to make it work. The record says which of the reasons applies instead of the generic one.
                _dollar = any(isinstance(v, str) and '\u062f\u0648\u0644\u0627\u0631' in v for v in o.values())
                basis, basis_ar = 'absent', ABSENT_AR % (CURRENCY_REASON if _dollar else NOBOOK_REASON)
            else:
                basis = None
            if basis:
                for k, want in (('ratio_basis', basis), ('ratio_basis_ar', basis_ar)):
                    if new.get(k) != want:
                        changed.append((path + '.' + k, 'record', new.get(k, ''), want))
                        new[k] = want
            else:
                for k in ('ratio_basis', 'ratio_basis_ar'):
                    if k in new:
                        changed.append((path + '.' + k, 'record', new[k], ''))
                        new.pop(k)
        return new

    return walk(page), changed, could_not


def expected_codes(root):
    """the app's own statement of which pages exist: pages/index.json's ready list"""
    try:
        d = json.load(open(os.path.join(root, 'studies_rest/studies_rest/pages/index.json'), encoding='utf-8'))
    except Exception:
        return None
    ready = d.get('ready') if isinstance(d, dict) else None
    return {str(c).upper() for c in ready} if isinstance(ready, list) else None


def population_failure(root, found):
    """A CHECK OF A POPULATION HAS TO KNOW ITS POPULATION (main, 31 December 2026).

    This rule printed pages_changed 0 with the whole pages directory deleted - a clean pass over nothing. The count
    now comes from index.json's ready list, which is where the app says which codes exist, so an absent artifact is
    a failure rather than a smaller denominator.
    """
    want = expected_codes(root)
    if want is None:
        return 'PAGES RATIO RULE FAILED: pages/index.json is unreadable or carries no ready list'
    missing, extra = sorted(want - found), sorted(found - want)
    if missing or extra:
        return ('PAGES RATIO RULE FAILED: read %d page(s) against %d in the ready list - missing %s, not in the ready list %s'
                % (len(found), len(want), ' '.join(missing[:12]) or '-', ' '.join(extra[:12]) or '-'))
    return None


def main():
    root = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '.'
    CHECK = '--check' in sys.argv
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    pages_changed, figures, cannot_pages, details, cannot = 0, 0, [], {}, {}
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        card = cards.get(code)
        price = num(card.get('price')) if card else None
        if not price:
            continue
        d = json.load(open(p))
        new, changed, could_not = guard_page(d, price, card_price_date(card), code, str((card.get('eps') or {}).get('basis', '')) if isinstance(card.get('eps'), dict) else '')
        if could_not:
            cannot_pages.append(code)
            cannot[code] = could_not
        # THE PAGE SAYS WHAT IS TRUE OF IT (main, 28 December 2026): a figure whose sentence prints no basis keeps its
        # number and the page carries a marker saying the basis is not stated. A shape, not a sentence, and it sits at
        # the top of the valuation block on every page that has such a figure and nowhere else. Written here, in the
        # same pass that decides which figures those are, so the marker and the figures cannot disagree.
        node = new.get('stocks', {}).get(code) if isinstance(new, dict) else None
        if isinstance(node, dict):
            if could_not:
                if node.get('basis_unstated_ar') != MARKER:
                    node['basis_unstated_ar'] = MARKER
                    changed = list(changed) + [('basis_unstated_ar', '', MARKER)]
            elif 'basis_unstated_ar' in node:
                node.pop('basis_unstated_ar')
                changed = list(changed) + [('basis_unstated_ar', MARKER, '')]
        if changed:
            pages_changed += 1
            figures += len(changed)
            details[code] = changed
            if not CHECK:
                raw = open(p, 'rb').read()
                open(p, 'wb').write(dump_like(new, raw, raw))
    _found = {os.path.basename(p)[:-5].upper() for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))
              if os.path.basename(p) != 'index.json'}
    _pop = population_failure(root, _found)
    if _pop:
        print(_pop)
    print(json.dumps({'pages_changed': pages_changed, 'figures_changed': figures,
                      'pages_with_underivable_multiple': len(cannot_pages)}, ensure_ascii=False))

    # THE PERIOD REPORT (31 December 2026): a multiple whose base is a different period from the card's either names
    # its period or does not print. Reported, not rewritten - the rewrite waits until the two sentences it names have
    # been read by a person, because the replacement text is Arabic prose and a wrong word on a served page is worse
    # than a defect that is named.
    period = []
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        try:
            period.extend(period_findings(json.load(open(p, encoding='utf-8')), code))
        except Exception as exc:
            period.append({'code': code, 'kind': 'error', 'sentence': str(exc)[:120], 'proposed': None})
    relabel = [x for x in period if x['kind'] == 'relabel']
    drop = [x for x in period if x['kind'] == 'drop']
    print('PERIOD relabel=%d drop=%d codes_relabel=%s codes_drop=%s' % (
        len(relabel), len(drop), ' '.join(sorted({x['code'] for x in relabel})) or '-',
        ' '.join(sorted({x['code'] for x in drop})) or '-'))
    for x in relabel + drop:
        print('  PERIOD %s %s %s' % (x['kind'], x['code'], (x.get('proposed') or x.get('sentence') or '')[:160]))
    if _pop:
        sys.exit(1)
    if '-v' in sys.argv:
        for c, v in details.items():
            print('FIX', c, v[:10])
        for c, v in cannot.items():
            print('CANNOT', c, v[:3])
    else:
        for c, v in list(details.items())[:20]:
            print('FIX', c, v[:4])
    return 0


if __name__ == '__main__':
    sys.exit(main())
