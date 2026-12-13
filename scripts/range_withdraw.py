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
}
BAND_WORD = re.compile(r'نطاق')
NOT_THE_BAND = re.compile(r'52\s*أسبوع|٥٢')


def ar_date(iso):
    return '%d %s %s' % (int(iso[8:10]), MONTHS[int(iso[5:7]) - 1], iso[:4])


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


def withdraw(d, row, code):
    """Move one card to the no-range shape. Returns the list of what changed, for the log."""
    changed = []
    price = d.get('price')
    pdate = str(d.get('price_date') or '')
    reason = REASON_AR.get(str((row or {}).get('reason') or ''))
    for k, v in (('status', 'no_range'), ('range', None), ('width_pct', None), ('price_marker', None),
                 ('above_range_flag', False), ('above_range_pct', None), ('below_range_pct', None),
                 ('confidence_ar', 'ثقة صفر: مفيش نطاق.'), ('confidence_level', 'none'),
                 ('basis', 'none (recorded point only)')):
        if d.get(k) != v:
            changed.append([k, d.get(k), v])
            d[k] = v
    if d.pop('method_ar', None) is not None:
        changed.append(['method_ar', 'dropped', None])
    if d.pop('band_edge_ar', None) is not None:
        changed.append(['band_edge_ar', 'dropped', None])
    px = fmt_price(price) if isinstance(price, (int, float)) else None
    head = 'مفيش نطاق لسهم %s.%s' % (code, (' آخر سعر مسجل %s.' % px) if px else '')
    if d.get('headline_ar') != head:
        changed.append(['headline_ar', d.get('headline_ar'), head])
        d['headline_ar'] = head
    why = 'مفيش نطاق للسهم ده دلوقتي'
    if reason:
        why += ': ' + reason
    if px:
        why += '. آخر سعر مسجل %s' % px
        if pdate:
            why += ' بتاريخ %s' % ar_date(pdate)
        why += '.'
    else:
        why += '.'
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
    R = (json.load(open(os.path.join(root, 'fairvalue/ranges.json'), encoding='utf8'))['rows'] or {})
    withdrawn, already, norow, unknown = [], [], [], set()
    for f in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        raw = open(f, 'rb').read()
        d = json.loads(raw.decode('utf8'))
        code = d.get('code') or os.path.basename(f)[:-5]
        row = R.get(code)
        if row is None:
            norow.append(code)
            continue
        if plan_band(row) or not card_band(d):
            if not plan_band(row) and not card_band(d):
                already.append(code)
            continue
        if str(row.get('reason') or '') not in REASON_AR and row.get('reason'):
            unknown.add(str(row.get('reason')))
        changed, dropped = withdraw(d, row, code)
        withdrawn.append((code, changed, dropped))
        if not CHECK:
            open(f, 'wb').write(dump_like(d, raw, json.loads(raw.decode('utf8'))))
    print(json.dumps({'cards_withdrawn': len(withdrawn), 'cards_already_no_range': len(already),
                      'cards_with_no_plan_row': len(norow), 'written': not CHECK}, ensure_ascii=False))
    for code, changed, dropped in withdrawn:
        print('  WITHDRAWN %-6s band %s, %d band sentence(s) dropped, %d field(s) changed'
              % (code, 'printed' if dropped or changed else '?', dropped, len(changed)))
    if norow:
        print('  NO PLAN ROW: ' + ' '.join(norow))
    if unknown:
        print('  REASON CODE WITH NO SENTENCE (the card says only that there is no band): ' + ', '.join(sorted(unknown)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
