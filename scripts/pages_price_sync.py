"""Bring every study page's price-derived figures to the card's own price.

A page (studies_rest/studies_rest/pages/CODE.json) carries two layers:

  1. a structured market_price block: value, unit, and an as_of_ar string that names the close date
     the figure belongs to;
  2. prose that does arithmetic on that price: percent of book value, a multiple of book value, the
     distance above a scenario the sentence prints as its base, and the distance above the top of a
     range the sentence prints.

This pass moves the price, the close date and every prose figure that has a base printed in its own
sentence. A sentence whose base is only named in words ("من حسابنا") cannot be recomputed here: it is
reported, never guessed at, because a number changed under a sentence that still reads the old way is
the same fault in a new place.

    python3 scripts/pages_price_sync.py .            # rewrite
    python3 scripts/pages_price_sync.py . --check    # report only, writes nothing
    python3 scripts/pages_price_sync.py . -v         # name every change
"""
import glob
import json
import os
import re
import sys

NUM = r'([\d][\d.,]*[\d]|[\d])'
SAL = '\u0627\u0644\u0633\u0639\u0631'                                  # السعر
SAL_SOUQ = '\u0633\u0639\u0631'                                          # سعر
BOOK = '\u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a'  # القيمة الدفترية
BOOK_SHORT = '\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629'          # الدفترية
IGHLAAQ = '\u0625\u063a\u0644\u0627\u0642'
IQFAAL = '\u0625\u0642\u0641\u0627\u0644'                                # إقفال, same meaning, other spelling                               # إغلاق
MONTH_NAMES = {
    1: '\u064a\u0646\u0627\u064a\u0631', 2: '\u0641\u0628\u0631\u0627\u064a\u0631', 3: '\u0645\u0627\u0631\u0633',
    4: '\u0623\u0628\u0631\u064a\u0644', 5: '\u0645\u0627\u064a\u0648', 6: '\u064a\u0648\u0646\u064a\u0648',
    7: '\u064a\u0648\u0644\u064a\u0648', 8: '\u0623\u063a\u0633\u0637\u0633', 9: '\u0633\u0628\u062a\u0645\u0628\u0631',
    10: '\u0623\u0643\u062a\u0648\u0628\u0631', 11: '\u0646\u0648\u0641\u0645\u0628\u0631', 12: '\u062f\u064a\u0633\u0645\u0628\u0631',
}
MONTHS = {}
for _n, _s in MONTH_NAMES.items():
    MONTHS[_s] = _n
MONTHS['\u0627\u0628\u0631\u064a\u0644'] = 4
MONTHS['\u0627\u063a\u0633\u0637\u0633'] = 8
MONTHS['\u0627\u0643\u062a\u0648\u0628\u0631'] = 10


from price_only_sync import dump_like  # keep each page in the JSON style it already uses, so a figure change stays a small diff

def num(s):
    try:
        return float(str(s).replace(',', '').rstrip('.'))
    except (TypeError, ValueError):
        return None


def decs(lit):
    return len(lit.split('.')[1]) if '.' in lit else 0


def fmt(value, like):
    s = ('%.' + str(decs(like)) + 'f') % value
    if ',' in like:   # the house prints 1,265% and 2,160%: keep the separator the figure it replaces used
        neg = s.startswith('-')
        if neg:
            s = s[1:]
        ip, _, fp = s.partition('.')
        s = ('-' if neg else '') + format(int(ip), ',') + (('.' + fp) if fp else '')
    return s


def tol(lit):
    return 0.5 * (10 ** -decs(lit)) * 1.02 + 1e-9


def same(value, lit):
    """One rounding rule for the page and the card: price_sync's (half the printed unit plus a hair). The
    0.15% of the value that used to be added here on top of that half unit was wider than the printed unit
    itself once the unit was a whole number: 14.49 passed as "15%", 320.3 passed as "321" and 60.4% passed
    as "61%", so the page kept a figure the card had already moved off."""
    v = num(lit)
    return value is not None and v is not None and abs(value - v) <= tol(lit)


def card_date(d):
    s = str(d.get('price_date') or d.get('as_of') or '')
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def date_ar(pdate):
    y, mo, day = pdate
    return '%d %s %d' % (day, MONTH_NAMES[mo], y)


# Two price claims the "السعر <n>" pattern cannot see, found by sweeping every page on 11 Dec 2026 for a number
# that equalled an old card price in a sentence with a price word: the last recorded price (AFMC "آخر سعر مسجل
# 127.00" kept 127.00 while the store was at 127.82) and a multiple printed beside the price it was computed on
# (ATLC "مكرر ربحية 9.2 مرة على سعر 5.32"). Both are only claimed when the sentence prints no date: a sentence
# that dates its figure says which session the number belongs to and is honest at any later close (EGREF, TYCN).
# The multiple is recomputed from the ratio the sentence itself prints, never from an outside EPS, so the two
# numbers move together and a reader cannot see a multiple that contradicts the price beside it.
LAST_PRICE = '\u0622\u062e\u0631\\s+\u0633\u0639\u0631\\s+\u0645\u0633\u062c\u0644\\s+'          # آخر سعر مسجل
MULT_AT_PRICE = ('\u0645\u0643\u0631\u0631\\s+\u0631\u0628\u062d\u064a\u0629\\s+' + NUM +
                 '\\s*\u0645\u0631\u0629\\s+\u0639\u0644\u0649\\s+\u0633\u0639\u0631\\s+' + NUM)      # مكرر ربحية N مرة على سعر P
DATED_IN_SENTENCE = re.compile(MONTH_NAMES[1] + '|' + MONTH_NAMES[2] + '|' + MONTH_NAMES[3] + '|' + MONTH_NAMES[4] +
                               '|' + MONTH_NAMES[5] + '|' + MONTH_NAMES[6] + '|' + MONTH_NAMES[7] + '|' + MONTH_NAMES[8] +
                               '|' + MONTH_NAMES[9] + '|' + MONTH_NAMES[10] + '|' + MONTH_NAMES[11] + '|' + MONTH_NAMES[12] +
                               '|\u0627\u0628\u0631\u064a\u0644|\u0627\u063a\u0633\u0637\u0633|\u0627\u0643\u062a\u0648\u0628\u0631')
# Exempt by name, with the reason, never by pattern: a pattern that exempts is the same trap as a pattern that
# over-catches. ISMQ prints 5.2 percent of 6.72 and a 0.01 move does not change a printed 5.2 percent.
# A multiple printed against the price it was computed on, with its base in another sentence (ATLC).
PRICE_ON_IT = '\u0627\u0644\u0633\u0639\u0631\\s+'                                     # السعر 
MULT_TIMES = '\\s+\u0639\u0644\u064a\u0647\u0627\\s+'                                  #  عليها
EXEMPT_PRICE_CLAIM = {
    'ISMQ': 'a 0.01 move does not change the printed 5.2 percent beside it',
}


def rewrite_text(text, price, pdate, code=None):
    """Rewrite every price-derived figure in one string. Returns (new_text, changes, unresolved)."""
    changes, unresolved = [], []
    # the close date the page says its figures belong to, wherever it appears.
    # Except inside a labelled block (label_ar + value), which owns its own as_of_ar: a block that is not the
    # live market price quotes a study's price on the day the study was priced, and this pass has no way to
    # know that day. It used to rewrite the date anyway, so the block's date walked forward to the card's
    # close on every build while its value stayed: nine pages read "إغلاق 10 ديسمبر" over a number that was
    # the close of 26 November. walk/walk_apply hand this function every string but as_of_ar of those blocks.
    # A SENTENCE THAT NAMES A MULTIPLE BUT NOT ITS BASE IS REFUSED, NOT HALF-UPDATED (31 December 2026). TAQA printed
    # «السعر 13.67 جنيه (إغلاق 29 ديسمبر 2026) حوالي 9.1 مرة القيمة الدفترية 1.5011 وحوالي 274 مرة ربح السنة المحسوب»,
    # and this pass moved the price and the date to the 30 December close while leaving 9.1 and 274 where the author put
    # them: a reader can divide 13.75 by 1.5011 and get 9.16, and the sentence contradicted itself in the one place it
    # shows its arithmetic. The book multiple is recomputable - its base, 1.5011, is printed in the same sentence - and
    # now moves with the price (the pattern below accepts «مرة القيمة الدفترية», which it did not before, which is why
    # these sentences were half-updated rather than not touched). A multiple whose base is only named in words («ربح
    # السنة المحسوب») cannot be recomputed here, so the sentence is left exactly as its author wrote it: a sentence
    # consistent with the last author is a smaller lie than a new price beside an old ratio. The refusal covers the
    # close date too, which is why the date pass below runs per sentence rather than over the whole string.
    sents = re.split(r'(?<=[.!؟])\s+', text)
    refused = {}
    for i, sent in enumerate(sents):
        unb = [u.group(0) for u in re.finditer(
            r'\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'\s*\u0645\u0631\u0629\s+(?!' + BOOK + r'|' + BOOK_SHORT + r')', sent)]
        pm0 = re.search(SAL + r'\s+' + NUM, sent)
        if unb and pm0 and not same(price, pm0.group(1)):
            refused[i] = unb[0]
    for i, sent in enumerate(sents):
        if i in refused:
            continue
        for dm in list(re.finditer(r'(' + IGHLAAQ + '|' + IQFAAL + r')\s+(\d{1,2})\s+(\S+)\s+(\d{4})', sent)):
            mon = MONTHS.get(dm.group(3).strip('\u060c).'))
            if mon and (int(dm.group(4)), mon, int(dm.group(2))) != pdate:
                new_date = dm.group(1) + ' ' + date_ar(pdate)
                changes.append(('close_date', dm.group(0), new_date))
                sent = sent[:dm.start()] + new_date + sent[dm.end():]
        sents[i] = sent
    text = ' '.join(sents)
    # the price claims and the close date, sentence by sentence
    out = []
    for i, sent in enumerate(sents):
        if i in refused:
            unresolved.append(('multiple_without_base', refused[i], sent[:120]))
            out.append(sent)
            continue
        new = sent
        if code not in EXEMPT_PRICE_CLAIM and not DATED_IN_SENTENCE.search(sent):
            for pm in reversed(list(re.finditer(LAST_PRICE + NUM, new))):
                lit = pm.group(1)
                if not same(price, lit):
                    changes.append(('last_price', lit, fmt(price, lit)))
                    new = new[:pm.start(1)] + fmt(price, lit) + new[pm.end(1):]
            for mm in reversed(list(re.finditer(MULT_AT_PRICE, new))):
                mlit, plit = mm.group(1), mm.group(2)
                mv, pv = num(mlit), num(plit)
                if not (mv and pv):
                    continue
                want_p = price
                want_m = mv * want_p / pv      # the sentence's own ratio: mult = price / EPS, so it moves as price does
                if same(want_p, plit) and same(want_m, mlit):
                    continue
                # THE REWRITE MUST RECORD ITSELF (main, 26 December 2026). This block changed the sentence and appended
                # nothing to `changes`, and sync_page returns the page untouched when the list is empty - so a page in
                # this shape was rewritten in memory and then dropped, a repair that reported success and did nothing.
                # ATLC is the only page that carries the shape today and it is currently in sync, which is exactly why
                # it went unnoticed: the no-op has nothing to do until the page drifts. Record both halves the block can
                # move, so the change list and the text never disagree.
                if not same(want_p, plit):
                    changes.append(('price_at_multiple', plit, fmt(want_p, plit)))
                if not same(want_m, mlit):
                    changes.append(('multiple_at_price', mlit, fmt(want_m, mlit)))
                new = new[:mm.start(2)] + fmt(want_p, plit) + new[mm.end(2):]
                if not same(want_m, mlit):
                    new = new[:mm.start(1)] + fmt(want_m, mlit) + new[mm.end(1):]
            # A multiple the sentence prints against the price it was computed on, with its base in ANOTHER
            # sentence: ATLC "السعر 5.32 عليها 1.59 مرة" (1.59 is 5.32 / 3.3492, the book value per share the
            # block prints two lines above). The pair implies the base, so the multiple moves with the price
            # without reading any outside figure. This runs on the sentence as it stands, before the price pass
            # below, which would otherwise rewrite the price first and leave the ratio computed on the new one.
            for pm in reversed(list(re.finditer(PRICE_ON_IT + NUM + MULT_TIMES + NUM + r'\s*\u0645\u0631\u0629', new))):
                plit, mlit = pm.group(1), pm.group(2)
                pv, mv = num(plit), num(mlit)
                if not (pv and mv) or same(price, plit):
                    continue
                want_m = mv * price / pv
                if same(want_m, mlit):
                    continue
                new = new[:pm.start(2)] + fmt(want_m, mlit) + new[pm.end(2):]
                new = new[:pm.start(1)] + fmt(price, plit) + new[pm.end(1):]
                changes.append(('price_and_multiple', plit + ' / ' + mlit,
                                fmt(price, plit) + ' / ' + fmt(want_m, mlit)))
        # The guard after the number rejects a number this pattern only half-matched: another digit, or a
        # decimal point followed by a digit, still to come. It must not reject the sentence's own full stop,
        # which is how AMOC's page kept "لسه أعلى من السعر 11.37." while the card moved to 11.29: a price
        # claim at the end of a sentence was invisible to this pass, so it was never brought to the card's price.
        m = re.search(SAL + r'(?:\s+\u0627\u0644\u062d\u0627\u0644\u064a)?\s+' + NUM + r'(?![\d]|[.,]\d)', new)
        if m and new[m.end(1):].lstrip().startswith('%'):
            m = None   # a percentage, not a price claim: "\u0627\u0644\u0633\u0639\u0631 \u0627\u0644\u062d\u0627\u0644\u064a 94% \u0645\u0646 \u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629" is a ratio and is not rewritten here
        if m:
            lit = m.group(1)
            want = fmt(price, lit)
            if not same(price, lit):
                changes.append(('price', lit, want))
                new = new[:m.start(1)] + want + new[m.end(1):]
            # figures in the same sentence, each recomputed from the base the sentence prints
            for pat, kind, fn in (
                (r'(\u062d\u0648\u0627\u0644\u064a\s+)' + NUM + r'(%\s*\u0645\u0646\s+' + BOOK + r'(?:\s+' + NUM + r')?)', 'book_pct', None),
                # «مرة القيمة الدفترية» as well as «مرة الدفترية»: the longer form is what every page in this shape
                # prints, and without it the multiple beside a rewritten price was left frozen (31 December 2026).
                (r'(\u062d\u0648\u0627\u0644\u064a\s+)' + NUM + r'(\s*\u0645\u0631\u0629\s+(?:' + BOOK + r'|' + BOOK_SHORT + r')(?:\s+' + NUM + r')?)', 'book_x', None),
            ):
                mm = re.search(pat, new)
                if mm:
                    lit2 = mm.group(2)
                    base = None
                    bm = re.search(BOOK + r'\s+' + NUM, new) or re.search(BOOK_SHORT + r'\s+' + NUM, new) or re.search(r'\u0639\u0644\u0649\s+' + NUM, new)
                    if bm:
                        base = num(bm.group(1))
                    if base:
                        want = price / base * 100 if kind == 'book_pct' else price / base
                        if not same(want, lit2):
                            changes.append((kind, lit2, fmt(want, lit2)))
                            new = new[:mm.start(2)] + fmt(want, lit2) + new[mm.end(2):]
            # Every scenario clause in the sentence, not only the base case. This used to search for
            # "\u0645\u0646 \u0627\u0644\u062d\u0627\u0644\u0629 \u0627\u0644\u0623\u0633\u0627\u0633\u064a\u0629 (V) \u0628\u062d\u0648\u0627\u0644\u064a N%" alone, so a sentence that compares the price with
            # four scenarios had its first percentage brought to the new price and the rest left frozen:
            # nine pages printed a live price beside percentages computed at an older one. The sign
            # convention of the printed figure is kept (NARE prints 31 after the "less than" words, DTPP
            # prints -7 after the same words), so a re-render changes the number, never how it reads.
            hits = []
            for sm in re.finditer(r'\(' + NUM + r'[^()]{0,40}?\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+(-?(?:[\d][\d.,]*[\d]|[\d]))%', new):
                base = num(sm.group(1))
                if not base:
                    continue
                if '\u0625\u0644\u0649' in sm.group(0).split(')')[0]:
                    continue   # "(A \u0625\u0644\u0649 B) \u0628\u062d\u0648\u0627\u0644\u064a N%" is a range, and the range pass below owns it. Rewriting it
                               # here too made the two passes trade the figure back and forth: the file ended up identical,
                               # but every run reported two pages changed. A converged tree must report zero.
                lit3 = sm.group(2)
                want = (price - base) / base * 100
                if not lit3.lstrip().startswith('-'):
                    want = abs(want)
                if not same(want, lit3):
                    hits.append((sm.start(2), sm.end(2), lit3, fmt(want, lit3)))
            for a, b, lit3, rep in reversed(hits):
                changes.append(('scenario_pct', lit3, rep))
                new = new[:a] + rep + new[b:]
            rm = re.search(r'\(' + NUM + r'\s*\u0625\u0644\u0649\s+' + NUM + r'\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%', new)
            if rm:
                high = num(rm.group(2))
                if high:
                    want = (price - high) / high * 100
                    if not same(want, rm.group(3)):
                        changes.append(('range_pct', rm.group(3), fmt(want, rm.group(3))))
                        new = new[:rm.start(3)] + fmt(want, rm.group(3)) + new[rm.end(3):]
            # The same range claim with the range printed in words instead of inside the parentheses:
            # "\u0646\u0637\u0627\u0642 \u0627\u0644\u0642\u064a\u0645\u0629 A \u0625\u0644\u0649 B\u060c \u0648\u0627\u0644\u0633\u0639\u0631 P \u0641\u0648\u0642 \u0627\u0644\u0646\u0637\u0627\u0642 \u0628\u062d\u0648\u0627\u0644\u064a N%". Three pages printed a stale figure in it (FAIT 13 for 15,
            # HDBK 60 for 59, SAUD 36.8 for 42) because neither this pass nor the check could see the shape. A parenthesised
            # base between the range and the percentage means the percentage has its own base and is not this shape.
            for wm in re.finditer(NUM + r'\s*\u0625\u0644\u0649\s*' + NUM, new):
                if wm.start() and new[wm.start()-1] == '(' and wm.end() < len(new) and new[wm.end()] == ')':
                    continue   # the parenthesised range clause, which the range pass above already owns
                pm = re.search(r'\u0628\u062d\u0648\u0627\u0644\u064a\s+(-?(?:[\d][\d.,]*[\d]|[\d]))%', new[wm.end():])
                if not pm:
                    continue
                if ')' in new[wm.end():wm.end()+pm.start()]:
                    continue
                high = num(wm.group(2))
                if not high:
                    continue
                lit4 = pm.group(1)
                want = (price - high) / high * 100
                if not lit4.lstrip().startswith('-'):
                    want = abs(want)
                if not same(want, lit4):
                    a0 = wm.end() + pm.start(1); b0 = wm.end() + pm.end(1)
                    changes.append(('words_range_pct', lit4, fmt(want, lit4)))
                    new = new[:a0] + fmt(want, lit4) + new[b0:]
            # a base named only in words cannot be recomputed here
            for um in re.finditer(r'\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%\s*\u0645\u0646\s+\u062d\u0633\u0627\u0628\u0646\u0627', new):
                unresolved.append(('base_in_words', um.group(1), sent[:80]))
        out.append(new)
    return ' '.join(out) if len(out) > 1 else out[0], changes, unresolved


def sync_page(page, card):
    """Returns (new_page, changes, unresolved). Does not write."""
    code = card.get('code')
    price = num(card.get('price'))
    pdate = card_date(card)
    if not price or not pdate:
        return page, [], [('no card price', '', '')]
    changes, unresolved = [], []

    def walk(o, path=''):
        if isinstance(o, dict):
            lab = str(o.get('label_ar') or '')
            if isinstance(o.get('value'), (int, float)) and SAL_SOUQ in lab and '\u0627\u0644\u0633\u0648\u0642' in lab:
                if ('%.2f' % float(o['value'])) != ('%.2f' % price):
                    changes.append((path + '.value', '%.2f' % float(o['value']), '%.2f' % price))
                    o['value'] = float('%.2f' % price)
                aso = str(o.get('as_of_ar') or '')
                dm = re.search(r'(\d{1,2})\s+(\S+)\s+(\d{4})', aso)
                if dm and MONTHS.get(dm.group(2).strip('\u060c).')):
                    have = (int(dm.group(3)), MONTHS[dm.group(2).strip('\u060c).')], int(dm.group(1)))
                    if have != pdate:
                        new = aso[:dm.start()] + date_ar(pdate) + aso[dm.end():]
                        changes.append((path + '.as_of_ar', dm.group(0), date_ar(pdate)))
                        o['as_of_ar'] = new
            for k, v in o.items():
                if k == 'as_of_ar' and 'label_ar' in o and not (SAL_SOUQ in lab and '\u0627\u0644\u0633\u0648\u0642' in lab):
                    continue   # a labelled block owns its own close date: see the note at rewrite_text's date pass
                walk(v, path + '.' + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, path + '[%d]' % i)
        elif isinstance(o, str):
            new, ch, un = rewrite_text(o, price, pdate, code)
            if ch:
                changes.extend([(path + '.' + c[0], c[1], c[2]) for c in ch])
            unresolved.extend(un)
            if new != o:
                return new
        return None

    def walk_apply(o, path=''):
        if isinstance(o, dict):
            lab = str(o.get('label_ar') or '')
            if isinstance(o.get('value'), (int, float)) and SAL_SOUQ in lab and '\u0627\u0644\u0633\u0648\u0642' in lab:
                if ('%.2f' % float(o['value'])) != ('%.2f' % price):
                    o['value'] = float('%.2f' % price)
                aso = str(o.get('as_of_ar') or '')
                dm = re.search(r'(\d{1,2})\s+(\S+)\s+(\d{4})', aso)
                if dm and MONTHS.get(dm.group(2).strip('\u060c).')):
                    have = (int(dm.group(3)), MONTHS[dm.group(2).strip('\u060c).')], int(dm.group(1)))
                    if have != pdate:
                        o['as_of_ar'] = aso[:dm.start()] + date_ar(pdate) + aso[dm.end():]
            for k, v in list(o.items()):
                if k == 'as_of_ar' and 'label_ar' in o and not (SAL_SOUQ in lab and '\u0627\u0644\u0633\u0648\u0642' in lab):
                    continue   # a labelled block owns its own close date: see the note at rewrite_text's date pass
                o[k] = walk_apply(v, path + '.' + k)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                o[i] = walk_apply(v, path + '[%d]' % i)
        elif isinstance(o, str):
            new, _, _ = rewrite_text(o, price, pdate, code)
            return new
        return o

    walk(page)
    # ONE SENTENCE IS ONE FINDING (31 December 2026). HRHO printed the same "base_in_words 250" line twice and the
    # report counted it as 2, because the sentence sits in two strings on that page and each visit appended its own
    # entry. A reader seeing a count of 2 for one code cannot tell a duplicate from a second defect, so the list is
    # de-duplicated on the finding itself before it is returned or counted.
    unresolved = list(dict.fromkeys(unresolved))
    if not changes:
        return page, [], unresolved
    page = walk_apply(page)
    return page, changes, unresolved


def main(root, check=False, verbose=False):
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    n_pages = n_changed = n_figs = 0
    unresolved = []
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        card = cards.get(code)
        if not card:
            continue
        n_pages += 1
        page = json.load(open(p))
        new, changes, un = sync_page(page, card)
        for u in un:
            unresolved.append((code, u))
        if changes:
            n_changed += 1
            n_figs += len(changes)
            if verbose:
                print('%s (%d):' % (code, len(changes)))
                for path, old, want in changes[:8]:
                    print('   %-46s %s -> %s' % (path.replace('.stocks.' + code, ''), old, want))
            if not check:
                raw = open(p, 'rb').read()
                open(p, 'wb').write(dump_like(new, raw, json.loads(raw.decode('utf8'))))
    for code, u in unresolved:
        print('STALE %s: %s %s (%s)' % (code, u[0], u[1], u[2]))
    print(json.dumps({'pages': n_pages, 'pages_changed': n_changed, 'figures_changed': n_figs,
                      'cannot_recompute': len(unresolved), 'written': not check}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, check='--check' in sys.argv, verbose='-v' in sys.argv))
