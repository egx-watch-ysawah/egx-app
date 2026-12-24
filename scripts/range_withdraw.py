#!/usr/bin/env python3
"""range_withdraw.py ROOT [--check]

A card may print a band only while the plan still carries one.

fairvalue/ranges.json is the authority on whether a stock has a band. A row with no range (computed
false, band_kind none) has no band, but its pb card can still carry the band it had before the
withdrawal, and the row's stored_range keeps a copy of it: stored_range is a memory of the band, not
the band. Six cards read that memory as if it were live on 10 Dec 2026 (AIH, APSW, CERA, EGTS, SPIN,
TWSA), printing a band the plan had already withdrawn and a distance outside it that ran to hundreds
of percent.

pb_reprice's guard refuses to write a band onto a card that has none. It cannot see a card that
already had one, so this pass is the other half: when the plan row has no band and the card still
prints one, the card is moved to the no-range shape the app already knows (status no_range, no range,
no marker, zero confidence, a headline that says there is no range and the price, and a reason line
built from the row's own reason code). A sentence that talks about the band is dropped, sentence by
sentence, so the true lines beside it stay.

A card whose plan row carries a band is never touched. A card with no plan row is reported, not
guessed at. Idempotent.
Usage: python3 scripts/range_withdraw.py [ROOT] [--check]
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from price_only_sync import dump_like   # keep each card in the JSON style it already uses
from price_sync import fmt_price        # the card's price as stored: 2 decimals from 1 up, the real tick decimals below 1

MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']

# The row's own reason code, in the words a reader gets. The line claims nothing the row does not say:
# "no base" means the plan has no base to build a band on, which is what base null, method null and
# mult null on the row mean. A code with no line here is reported and the card says only that there is
# no band, never a reason nobody wrote.
REASON_AR = {
    'no base': 'مفيش أساس معتمد في نموذج التقييم نبني عليه النطاق',
    'base_invalid': 'الأساس اللي كان عليه النطاق مش صالح',
    # BONY, 13 December 2026, by his decision: the arithmetic is on current inputs and the comparison is what fails.
    # The reader is told that, not that an input is unconfirmed, because saying the input is unsure would be false.
    'peer_band_far_below': 'المقارنة بالشركات المشابهة مش بتوصف سهم بيتداول بحوالي نص قيمته الدفترية، والحد الأدنى طالع أكتر من 3 مرات سعر السوق',
    # The rule behind BONY's decision, applied to a row by band_guard_below.py rather than by hand: the low bound is
    # three times the market price or more. No ratio is printed here because the sentence is per code, and the card's
    # own withheld_note on the row carries the number for anyone who needs it.
    # EGSA, 20 December 2026, by main's decision: the share count is not reconciled. 2,106,248,826 comes from
    # market cap over price in the store, 37,324,984 from the filing, and a factor of 56.4 is as likely a
    # corporate action the filing predates as a derivation error. Every per-share figure rests on it, so the
    # band goes with it. The two numbers and the factor are printed because a reader must be able to see what
    # is unresolved, not just that something is.
    # The mirror of band_far_below_price, 20 December 2026: the same guard on the high bound. The sentence keeps the
    # low side's words and names the other bound, because the low side's sentence on an upper-side card would be
    # false about which bound failed.
    'band_far_above_price': 'الحد الأعلى للنطاق كان بعيد عن سعر السوق بفارق كبير، ومقارنة بعيدة كده مش بتوصف السهم، والنطاق متحفظ عليه مش ناقص',
    'shares_count_unresolved': 'عدد الأسهم مش محسوم: 2,106,248,826 سهم محسوبين من القيمة السوقية على السعر في بيانات السوق، مقابل 37,324,984 سهم في الإفصاح، والفارق بينهم 56.4 مرة. مش عارفين إذا كان الفارق ده تجزئة أو أسهم مجانية حصلت بعد تاريخ الإفصاح ولا خطأ في الاشتقاق، فالنطاق وأي رقم للسهم متحفظ عليهم لحد ما يتحسم من الإفصاح وسجل إجراءات الشركة.',
}

# Withheld is not absent, and it is a fact the card carries rather than a phrase a reader parses out of prose. The
# chip, the confidence line and the date line all read this one field, so they cannot spell the same state two ways.
# Two kinds of withheld exist in the data today and each gets its own value: the computed low bound sits three times
# the market price or more, so the arithmetic cannot describe the stock (band_far_below_price, eight cards), and the
# peer comparison the range rests on does not describe the stock (peer_band_far_below, BONY). A third kind gets a
# third value here, never a generic 'withheld'. Absent field = the card is not withheld.
WITHHELD_STATE = {'band_far_below_price': 'withheld_calculation_unusable',
                  'peer_band_far_below': 'withheld_comparison_unusable',
                  'shares_count_unresolved': 'withheld_shares_count_unresolved',
                  'band_far_above_price': 'withheld_calculation_unusable'}
# Main's ruling of 17 December, second round: no card in the withheld set may carry a string that says the range is
# absent. So the field is no longer pinned to a pilot list - every card whose reason is a withheld kind gets it - and
# the three cards whose own confidence line said "مفيش نطاق" (GDWA, ELKA, BONY) get the withheld line instead. The
# other six keep the confidence sentence they already had; their words were never absent wording.
WITHHELD_CONFIDENCE = 'ثقة صفر: النطاق محتجز، مش ناقص.'
CONFIDENCE_PILOT = {'GDWA', 'ELKA', 'BONY'}
BAND_WORD = re.compile(r'نطاق')
# A clause can name the band without the word: «فوقه»، «تحته»، «فيه»، or a pronoun subject whose antecedent was
# the band. Once the clause carrying the band is gone, those point at nothing, and a comparison to a thing that
# does not exist is worse than the sentence it replaced (main, 20 December 2026).
BAND_REFERENT = re.compile(r'^(فوقه|تحته|فيه|منه|عليه|حوله|هو|هي|ده|دي|حتى|وبالتالي)\b|\b(فوقه|تحته)\b')
NOT_THE_BAND = re.compile(r'52\s*أسبوع|٥٢')


def ar_date(iso):
    return '%d %s %s' % (int(iso[8:10]), MONTHS[int(iso[5:7]) - 1], iso[:4])


# The guard's own sentence, said at the top of the card rather than at item six of the list. The number a reader
# needs is the distance, and a withheld card that buries it in a numbered list under "ثقة صفر" gives him the shape
# of a card with no range instead of the reason this one lost its range. The price named here is the card's own, which
# is the price the header shows, so the sentence and the header cannot disagree about which price it means.
GUARD_REASON = 'band_far_below_price'


def f2(v):
    """The app's own number format on the card: three decimals below 1, two from 1 up, so the sentence and the
    header cannot print the same price two ways."""
    return ('%.3f' % v) if abs(v) < 1 else ('%.2f' % v)


PEER_REASON = 'peer_band_far_below'
ABOVE_REASON = 'band_far_above_price'
ARABIC = re.compile(r'[\u0600-\u06FF]')


def guard_headline(row, d):
    """The distance sentence for a withheld row, or None for every other row."""
    reason = str((row or {}).get('reason') or '')
    if reason == PEER_REASON:
        # The peer sentence carries its own comparison, the way the band sentence carries its distance: the peer
        # band's lower bound against the price, stated as a bound rather than an exact multiple so the page does not
        # put a valuation-shaped number on a card whose point is that the comparison cannot describe the stock
        # (main, 17 December: carry the comparison, and keep the multiple off the band sentence).
        return ('فيه نطاق محسوب للسهم ده من مضاعفات الشركات المشابهة، بس مش بنعرضه: الحد الأدنى اللي طالع منها '
                'أكتر من 3 مرات سعر السوق، والمقارنة دي مش بتوصف سهم بيتداول بحوالي نص قيمته الدفترية. '
                'النطاق متحفظ عليه، مش ناقص.')
    if reason == ABOVE_REASON:
        # The mirror of the below sentence, for the rows band_guard_below writes with its English NOTE_ABOVE. Until
        # 21 December this reason fell through to the row's own note, so the first above-side row withheld in a build
        # would have printed an English sentence on an Arabic card - and the multiple with it, which the 17 December
        # ruling keeps off the card. QA ran AIH's real row through this file at HEAD and got exactly that sentence.
        # Same rule as the below path: no multiple, no stored range - a range existed, its high bound sits far from
        # the market price, and the band is withheld rather than absent.
        return ('فيه نطاق محسوب للسهم ده، بس مش بنعرضه: النطاق طالع من حسابات على مدخلاته، والحد الأعلى اللي طلع منها '
                'بعيد عن سعر السوق بفارق كبير، والمقارنة دي مش بتوصف السهم. النطاق متحفظ عليه، مش ناقص.')
    if reason != GUARD_REASON:
        return None
    sr = (row or {}).get('stored_range') or {}
    low = sr.get('low')
    px = d.get('price')
    if not isinstance(low, (int, float)) or low <= 0 or not isinstance(px, (int, float)) or px <= 0:
        return None
    # The ratio is read off the price the guard judged, not recomputed from the card's rounded low: the card prints
    # 4.20 for a low of 4.1997, and dividing that puts a second value for the same fact on the page (8.20 here
    # against the row's own 8.23).
    gp = row.get('guard_price')
    if not isinstance(gp, (int, float)) or gp <= 0:
        gp = px
    # Main's ruling of 17 December: print neither the multiple nor stored_range. The sentence says a range
    # existed, that it is withheld rather than absent, and that the reason is the gap between the computed
    # low bound and the price - in words, because the number is what made a reader take it as a valuation.
    return ('فيه نطاق محسوب للسهم ده، بس مش بنعرضه: الحد الأدنى اللي طلع من الحساب بعيد عن سعر السوق '
            'بفارق كبير، ومقارنة على المسافة دي مش بتوصف السهم. النطاق متحفظ عليه، مش ناقص.')


def plan_band(row):
    """The plan's answer to 'does this stock have a band': both edges present on its own row."""
    r = (row or {}).get('range') or {}
    return r.get('low') is not None and r.get('high') is not None


def card_band(d):
    r = d.get('range') or {}
    return r.get('low') is not None and r.get('high') is not None


def band_sentences(text):
    """The sentences in one card string that put the band in front of a reader. Every mention of the band
    word is one, except the 52-week trading range, which is the stock's own price history and not a band.

    A line whose FIRST sentence is about the band is a band line and goes whole: what follows it is written
    about that sentence ("ده رقم حدي مش متوقع..." reads on from the band sensitivity before it), and a
    dependent clause left behind is worse than a line a reader never sees. A band sentence later in the
    line is cut out and the true sentences before and after it stay."""
    if not isinstance(text, str) or not BAND_WORD.search(text):
        return 0, text
    sents = re.split(r'(?<=[.!؟])\s+', text)
    is_band = [bool(BAND_WORD.search(s) and not NOT_THE_BAND.search(s)) for s in sents]
    if not any(is_band):
        return 0, text
    if is_band[0]:
        return sum(is_band), ''
    keep = [s for s, b in zip(sents, is_band) if not b]
    return sum(is_band), ' '.join(keep)


def strip_band_refs(text):
    """Drop what a sentence says about the band, and only that.

    A withheld card must not carry a sentence about a band it no longer prints, but the rest of the line is the
    card's own judgement and stays. The unit is the clause, not the sentence: a line that ends «والسعر فوق النطاق
    بكتير» loses that clause and keeps the four before it, and a line that opens «السعر بعيد جدا عن النطاق» loses
    that clause and keeps the label and everything after it. Nothing is reworded and nothing is added; the line
    reads shorter (main, 20 December 2026, after APSW printed «النطاق واسع بقصد» under a headline saying the
    range was withheld)."""
    if not isinstance(text, str) or not BAND_WORD.search(text):
        return text, 0
    dropped = 0
    out_sents = []
    for sent in re.split(r'(?<=[.!؟])\s+', text):
        if not BAND_WORD.search(sent) or NOT_THE_BAND.search(sent):
            out_sents.append(sent)
            continue
        label, rest = '', sent
        if ':' in sent:
            label, rest = sent.split(':', 1)
            label += ':'
        clauses = [c for c in re.split(r'،', rest)]
        kept = []
        first_dropped = False
        for i, c in enumerate(clauses):
            if BAND_WORD.search(c) and not NOT_THE_BAND.search(c):
                dropped += 1
                if not kept:
                    first_dropped = True
                continue
            kept.append(c.strip())
        if first_dropped and kept:
            # Main's rule of 20 December 2026, the one narrow exception to "do not reword": when the clause that
            # opened the element is the one removed, the conjunction it left behind has no antecedent. The
            # conjunction goes and nothing else is touched, so «وحوالي 7.5 مرة الدفاتر» reads «حوالي 7.5 مرة
            # الدفاتر» and the fact survives. A leading conjunction in any other position keeps its antecedent.
            kept[0] = re.sub(r'^[وف]\s*', '', kept[0])
        body = '، '.join(x for x in kept if x)
        if body and not body.rstrip().endswith(('.', '!', '؟')):
            body = body.rstrip() + '.'
        joined = (label + ' ' + body).strip() if label else body
        if dropped and joined and BAND_REFERENT.search(joined.split(':', 1)[-1].strip()):
            # The element cannot stand without the clause that was removed: it goes whole and is logged.
            dropped += 1
            continue
        if joined and joined != ':':
            out_sents.append(joined)
    final = [x for x in out_sents if x.strip()]
    if dropped and len(final) < len(out_sents) + dropped and final:
        final[0] = re.sub(r'^[وف]\s*', '', final[0])
    return ' '.join(final), dropped


# The page prose is the third surface. ranges.json is the plan, pb/<CODE>.json is the card, and
# studies_rest/studies_rest/pages/<CODE>.json is the text the page actually renders: on 20 December 2026 SPIN's
# top_warning_ar printed the withheld band with both bounds and a 449.8% distance while the card beside it said the
# range was withheld, and the guard that counted twenty cards had never looked here. The rule is the card's rule:
# the clause that names the band goes, every other clause stays exactly as written, and a 52-week range is not a band.
def strip_page_prose(node, path='', log=None):
    """Apply the clause rule to every string in one page's stock object. Returns the number of clauses dropped.

    A string that would become empty is left alone and reported instead: an empty field on a page is a worse
    state than a sentence that needs a decision, and the pilot exists to surface those, not to guess at them."""
    dropped = 0
    if isinstance(node, dict):
        for k in list(node.keys()):
            v = node[k]
            if isinstance(v, str):
                kept, n = strip_band_refs(v)
                if n:
                    if not kept.strip():
                        node[k] = ''
                        dropped += n
                        if log is not None:
                            log.append(['DROPPED-ELEMENT', path + '/' + k, v])
                        continue
                    if kept != v:
                        node[k] = kept
                        dropped += n
                        if log is not None:
                            log.append([path + '/' + k, v, kept])
            else:
                dropped += strip_page_prose(v, path + '/' + k, log)
    elif isinstance(node, list):
        keep = []
        for i, v in enumerate(node):
            if isinstance(v, str):
                kept, n = strip_band_refs(v)
                if n and not kept.strip():
                    dropped += n
                    if log is not None:
                        log.append(['DROPPED-ELEMENT', '%s[%d]' % (path, i), v])
                    continue
                if n and kept != v:
                    dropped += n
                    if log is not None:
                        log.append(['%s[%d]' % (path, i), v, kept])
                keep.append(kept if n else v)
            else:
                dropped += strip_page_prose(v, '%s[%d]' % (path, i), log)
                keep.append(v)
        node[:] = keep
    return dropped


def arabic_note(note):
    """The row's own sentence, but only when it can be printed on an Arabic card.

    Two guards write their own note into the row and both write it in English (band_guard_below's NOTE and
    NOTE_ABOVE), because it is the record of the arithmetic for whoever reads the row. It must never become the
    sentence a reader sees: on 21 December an AIH card printed "the band is arithmetic on its own inputs ... at a
    3.03x of the market price" - English, carrying the multiple the 17 December ruling keeps off the card. A card
    that falls back to the class's Arabic sentence is better than a card that says English, and a card that says
    nothing is better than that. PHGC's own note is Arabic and still reaches the card unchanged."""
    s = str(note or '').strip()
    return s if s and ARABIC.search(s) else ''


WITHDRAWAL_LOG = os.path.join('fairvalue', 'withdrawal_log.json')

# «اتسحب النطاق في <date>، ومش بيرجع غير لما السبب يتحل.» - the act the log records, on its own sentence under the
# reason the card already states. The date is read from the log at render time and never typed into a card: the log is
# the only place the date exists (main, 22 Dec 2026). The second clause is generic because every entry written so far
# carries an empty returns_when; when one is recorded it replaces the clause, so the sentence never asserts a return
# condition the record does not hold.
# «اتسحب النطاق في <date>.» AND NOTHING ABOUT RETURNING, unless the log entry records a condition (main, 24 December
# 2026). The clause used to print for every entry - "does not come back until the reason is resolved" - which a reader
# takes as "coming back", and nobody has promised that: no date, no owner, no commitment. Exactly one of the 33 entries
# records a returns_when, so 32 sentences lose the clause and get shorter and truer. The recorded condition is printed
# verbatim after a lead-in that says what it is; the template stops supplying words that repeat the record.
WITHDRAWN_LEAD = 'اتسحب النطاق في %s.'
WITHDRAWN_RETURN = ' شرط الرجوع: %s'
# The sentence this writer owns, from its marker to the end of the field. It is always the last sentence, because this
# writer is the only thing that appends it. Removing it before writing is what makes the field rebuilt rather than
# appended to: two of the 33 carried two sentences because the first came from a different date source and the old
# guard only asked whether its own exact sentence was already there.
WITHDRAWN_SENTENCE = re.compile(r'\s*اتسحب النطاق في \d{2}/\d{2}/\d{4}[،.].*$', re.S)


def withdrawal_dates(root):
    """code -> {'date': 'YYYY-MM-DD', 'returns_when': str} for the codes whose latest logged event is a withdrawal."""
    path = os.path.join(root, WITHDRAWAL_LOG)
    if not os.path.exists(path):
        return {}
    try:
        entries = json.load(open(path, encoding='utf8')).get('entries') or []
    except Exception:
        return {}
    out = {}
    for e in entries:
        code = str(e.get('code') or '').upper()
        if not code:
            continue
        date = str(e.get('date') or '')
        if code not in out or date >= out[code]['date']:
            out[code] = {'date': date, 'event': e.get('event') or 'withdrawn',
                         'returns_when': (e.get('returns_when') or '').strip(),
                         # the entry's own sentence for why the band went, in the card's own Arabic. The card badge
                         # reads this rather than the newest disclosure line for the stock (main, 22 Dec 2026).
                         'headline': (e.get('headline') or '').strip()}
    return {c: w for c, w in out.items() if w['event'] == 'withdrawn'}


def dated_withdrawal_line(w):
    """The sentence for one log entry, in the card's own date style (dd/mm/yyyy).

    The date comes from the log entry and from nowhere else - not the card's price date, not the build date, not the row
    note. One card carried 21/12 over a log entry dated 20/12 because an earlier build wrote the price date, and nothing
    removed it (main, 24 December 2026)."""
    iso = w.get('date') or ''
    if len(iso) != 10:
        return None
    when = '%s/%s/%s' % (iso[8:10], iso[5:7], iso[:4])
    line = WITHDRAWN_LEAD % when
    cond = (w.get('returns_when') or '').strip()
    if cond:
        line += WITHDRAWN_RETURN % (cond if cond.endswith('.') else cond + '.')
    return line


def add_withdrawal_date(d, w):
    """Append the dated sentence to the card's no-range reason, once. Returns True when it wrote."""
    line = dated_withdrawal_line(w)
    if not line:
        return False
    why = d.get('no_range_reason_ar')
    if not isinstance(why, str) or not why.strip():
        return False
    base = WITHDRAWN_SENTENCE.sub('', why).rstrip()
    new = (base + ' ' + line) if base else line
    if new == why:
        return False
    d['no_range_reason_ar'] = new
    if d.get('headline_ar') == why:
        d['headline_ar'] = new
    return True


def withdraw(d, row, code):
    """Move one card to the no-range shape. Returns the list of what changed, for the log."""
    changed = []
    price = d.get('price')
    pdate = str(d.get('price_date') or '')
    # A row may carry its own sentence in withheld_note: the reason code names the class of fault, the note carries the
    # numbers for THIS card (PHGC's share count and book value are not EGSA's). Without a note the table's sentence is used.
    reason = arabic_note((row or {}).get('withheld_note')) or REASON_AR.get(str((row or {}).get('reason') or ''))
    wstate = WITHHELD_STATE.get(str((row or {}).get('reason') or ''))
    up = str(code).upper()
    withheld = bool(wstate)
    for k, v in (('status', 'no_range'), ('range', None), ('width_pct', None), ('price_marker', None),
                 ('above_range_flag', False), ('above_range_pct', None), ('below_range_pct', None),
                 ('confidence_level', 'none'),
                 ('range_state', wstate if withheld else None),
                 ('basis', 'none (band withheld)' if withheld else 'none (recorded point only)')):
        if d.get(k) != v:
            changed.append([k, d.get(k), v])
            d[k] = v
    # The confidence line is a card's own sentence. It is rewritten on the pilot alone; every other card keeps its
    # words, and the field sits beside them rather than replacing them.
    if withheld and up not in CONFIDENCE_PILOT:
        conf = d.get('confidence_ar')
        kept_conf, n_band = strip_band_refs(conf)
        if n_band and kept_conf != conf:
            changed.append(['confidence_ar', conf, kept_conf])
            d['confidence_ar'] = kept_conf
    if withheld and up in CONFIDENCE_PILOT and d.get('confidence_ar') != WITHHELD_CONFIDENCE:
        changed.append(['confidence_ar', d.get('confidence_ar'), WITHHELD_CONFIDENCE])
        d['confidence_ar'] = WITHHELD_CONFIDENCE
    if d.pop('method_ar', None) is not None:
        changed.append(['method_ar', 'dropped', None])
    if d.pop('band_edge_ar', None) is not None:
        changed.append(['band_edge_ar', 'dropped', None])
    px = fmt_price(price) if isinstance(price, (int, float)) else None
    gh = guard_headline(row, d)
    nm = str(d.get('name_ar') or '').strip()
    head = gh or (('مفيش نطاق لسهم %s (%s) دلوقتي%s' % (nm, up, (': ' + reason) if reason else '.'))
                  if nm else ('مفيش نطاق لسهم %s.%s' % (code, (' آخر سعر مسجل %s.' % px) if px else '')))
    if d.get('headline_ar') != head:
        changed.append(['headline_ar', d.get('headline_ar'), head])
        d['headline_ar'] = head
    why = 'مفيش نطاق للسهم ده دلوقتي'
    if reason:
        why += ': ' + reason
    if px:
        # A REASON THAT ALREADY ENDS IN A FULL STOP GETS ONE, NOT TWO (main, 24 December 2026). The row note for EGSA and
        # PHGC ends with a period, so the join produced ".." before the price sentence - and those are the same two cards
        # that carried the doubled withdrawal sentence, which is why two of 228 was not a rounding.
        why = why.rstrip().rstrip('.')
        why += '. آخر سعر مسجل %s' % px
        if pdate:
            why += ' بتاريخ %s' % ar_date(pdate)
        why += '.'
    else:
        why += '.'
    if gh:
        # the same sentence at the top and in the reason field, so the card says it once: the app drops the reason
        # line when it already carries the headline
        why = gh
    if d.get('no_range_reason_ar') != why:
        changed.append(['no_range_reason_ar', d.get('no_range_reason_ar'), why])
        d['no_range_reason_ar'] = why
    lines, dropped = [], 0
    for x in d.get('lines_ar') or []:
        n, keep = band_sentences(x)
        dropped += n
        if keep.strip():
            lines.append(keep)
    if dropped:
        changed.append(['lines_ar', '%d band sentence(s)' % dropped, '%d line(s)' % len(lines)])
        d['lines_ar'] = lines
    return changed, dropped


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    CHECK = '--check' in sys.argv
    ONLY = set()
    if '--codes' in sys.argv:
        ONLY = {c.strip().upper() for c in sys.argv[sys.argv.index('--codes') + 1].split(',') if c.strip()}
    R = (json.load(open(os.path.join(root, 'fairvalue/ranges.json'), encoding='utf8'))['rows'] or {})
    withdrawn, already, norow, unknown, realigned, dated = [], [], [], set(), [], []
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        raw = open(f, 'rb').read()
        d = json.loads(raw.decode('utf8'))
        code = d.get('code') or os.path.basename(f)[:-5]
        if ONLY and str(code).upper() not in ONLY:
            continue
        row = R.get(code)
        if row is None:
            norow.append(code)
            continue
        if plan_band(row) or not card_band(d):
            if not plan_band(row) and not card_band(d):
                # A card that is already in the no-range shape can still be carrying the generic headline from before
                # the guard learned to state the distance. Re-align it to the row's own reason, so a card withheld by
                # band_guard_below says why at the top whether it was withdrawn this session or an earlier one.
                gh = guard_headline(row, d)
                if gh and (d.get('headline_ar') != gh or d.get('no_range_reason_ar') != gh):
                    realigned.append(code)
                    d['headline_ar'] = gh
                    d['no_range_reason_ar'] = gh
                    if not CHECK:
                        open(f, 'wb').write(dump_like(d, raw, json.loads(raw.decode('utf8'))))
                else:
                    already.append(code)
            continue
        if str(row.get('reason') or '') not in REASON_AR and row.get('reason'):
            unknown.add(str(row.get('reason')))
        changed, dropped = withdraw(d, row, code)
        withdrawn.append((code, changed, dropped))
        if not CHECK:
            open(f, 'wb').write(dump_like(d, raw, json.loads(raw.decode('utf8'))))
    pages_dropped, pages_touched, page_log = 0, [], []
    if not CHECK:
        for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
            raw = open(f, 'rb').read()
            j = json.loads(raw.decode('utf8'))
            stocks = j.get('stocks') or {}
            hit = False
            for code, st in stocks.items():
                up = str(code).upper()
                if ONLY and up not in ONLY:
                    continue
                row = R.get(up)
                if not row or plan_band(row) or not WITHHELD_STATE.get(str(row.get('reason') or '')):
                    continue
                log = []
                n = strip_page_prose(st, '%s:%s' % (up, os.path.basename(f)), log)
                if n:
                    pages_dropped += n
                    hit = True
                    page_log.extend(log)
            if hit:
                pages_touched.append(os.path.basename(f))
                open(f, 'wb').write(dump_like(j, raw, json.loads(raw.decode('utf8'))))
    print(json.dumps({'cards_dated_with_the_withdrawal': len(dated),
                      'cards_withdrawn': len(withdrawn), 'cards_already_no_range': len(already),
                      'cards_realigned_to_the_guard_sentence': len(realigned),
                      'cards_with_no_plan_row': len(norow),
                      'page_band_clauses_dropped': pages_dropped, 'pages_touched': len(pages_touched),
                      'written': not CHECK}, ensure_ascii=False))
    for entry in page_log:
        print('  PAGE %-34s %s' % (entry[0], 'EMPTY, left alone' if entry[0] == 'PAGE-EMPTY' else 'dropped clause'))
        if len(entry) == 3:
            print('    was: %s' % entry[1])
            print('    now: %s' % entry[2])
    # A withdrawn band states the date the log records, on the cards that carry no range. Idempotent: the sentence is
    # added once and a re-render finds it already there.
    W = withdrawal_dates(root)
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(f, encoding='utf8'))
        code = str(d.get('code') or os.path.basename(f)[:-5]).upper()
        if ONLY and code not in ONLY:
            continue
        w = W.get(code)
        if not w:
            continue
        raw = open(f, 'rb').read()
        if add_withdrawal_date(d, w):
            dated.append(code)
            if not CHECK:
                open(f, 'wb').write(dump_like(d, raw, json.loads(raw.decode('utf8'))))

    for code, changed, dropped in withdrawn:
        print('  WITHDRAWN %-6s band %s, %d band sentence(s) dropped, %d field(s) changed'
              % (code, 'printed' if dropped or changed else '?', dropped, len(changed)))
    if norow:
        print('  NO PLAN ROW: ' + ' '.join(norow))
    if realigned:
        print('  REALIGNED to the guard sentence: ' + ' '.join(realigned))
    if unknown:
        print('  REASON CODE WITH NO SENTENCE (the card says only that there is no band): ' + ', '.join(sorted(unknown)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
