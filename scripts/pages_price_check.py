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


def sentences(text):
    return [s for s in re.split(r'(?<=[.!؟])\s+|\n', text) if s.strip()]


def check_text(text, price, pdate, code=None):
    """Every price-derived claim in one string. Returns [(what, printed, expected_or_None, kind)].

    `expected` is the VALUE, not the value pre-formatted to the printed precision. It used to be the formatted
    string, and main compared the printed figure with it: EDFM's card price is 358.5, the page prints 359 (half up),
    '%.0f' % 358.5 is '358' (half to even), and the gate failed a page that was right - on every run, which blocked
    price-sync's commit step. A comparison belongs against the number, with the printed precision deciding the
    tolerance; only the display formats it."""
    out = []
    for dm in re.finditer(r'(?:\u0625\u063a\u0644\u0627\u0642|\u0625\u0642\u0641\u0627\u0644)\s+(\d{1,2})\s+(\S+)\s+(\d{4})', text):
        mon = MONTHS.get(dm.group(2).strip('\u060c).'))
        if mon and pdate and (int(dm.group(3)), mon, int(dm.group(1))) != pdate:
            out.append(('close_date', dm.group(0), '%04d-%02d-%02d' % pdate, 'date'))
    for s in sentences(text):
        # The first «السعر <n>» is the price claim, unless the number is followed by «مرة»: «السعر 4.4 مرة
        # الدفاتر» says the price is 4.4 times book, and the number is a multiple, not a price. Two pages
        # (GMCI, GSSC, 11 Dec 2026) were failed by that pattern on sentences that were right.
        m = None
        for cand in re.finditer(SAL + r'\s+' + NUM, s):
            if re.match(r'\s*\u0645\u0631\u0629', s[cand.end():cand.end() + 12]):
                continue
            m = cand
            break
        if not m:
            continue
        lit = m.group(1)
        out.append(('price', lit, price, 'value'))
        # percent of book value, when the sentence prints the base
        for bm in re.finditer(r'\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%\s*\u0645\u0646\s+' + BOOK + r'(?:\s+' + NUM + r')?', s):
            base = num(bm.group(2)) if bm.lastindex and bm.group(2) else None
            if base:
                out.append(('book_pct', bm.group(1), price / base * 100, 'value'))
        # a multiple of book value
        for bm in re.finditer(r'\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'\s*\u0645\u0631\u0629\s+\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629(?:\s+' + NUM + r')?', s):
            base = num(bm.group(2)) if bm.lastindex and bm.group(2) else None
            if base:
                out.append(('book_x', bm.group(1), price / base, 'value'))
        # distance above a scenario the sentence prints as the base
        for sm in re.finditer(r'\u0645\u0646\s+\u0627\u0644\u062d\u0627\u0644\u0629\s+\u0627\u0644\u0623\u0633\u0627\u0633\u064a\u0629\s*\(' + NUM + r'[^)]*\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%', s):
            base = num(sm.group(1))
            if base:
                out.append(('scenario_pct', sm.group(2), (price - base) / base * 100, 'value'))
        # The two claims the "السعر <n>" pattern cannot see, checked here with the same shape and the same
        # exemptions the sync uses (AFMC's last recorded price, ATLC's multiple beside its own price).
        if code not in EXEMPT_PRICE_CLAIM and not DATED_IN_SENTENCE.search(s):
            for pm in re.finditer(LAST_PRICE + NUM, s):
                out.append(('last_price', pm.group(1), price, 'value'))
            for mm in re.finditer(MULT_AT_PRICE, s):
                mv, pv = num(mm.group(1)), num(mm.group(2))
                if mv and pv:
                    out.append(('mult_at_price', mm.group(1), mv * price / pv, 'value'))
                    out.append(('price_at_mult', mm.group(2), price, 'value'))
        # distance above the top of a fair-value range the sentence prints
        for rm in re.finditer(r'\(' + NUM + r'\s*\u0625\u0644\u0649\s+' + NUM + r'\)\s*\u0628\u062d\u0648\u0627\u0644\u064a\s+' + NUM + r'%', s):
            high = num(rm.group(2))
            if high:
                out.append(('range_pct', rm.group(3), (price - high) / high * 100, 'value'))
    return out


def main(root, quiet=False):
    pages = sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json')))
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    ok, bad, noprice, unchecked = [], [], [], 0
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

        def walk(o, path=''):
            nonlocal seen
            if isinstance(o, dict):
                if 'label_ar' in o and 'value' in o:
                    structured(o, path)
                for k, v in o.items():
                    walk(v, path + '.' + k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, path + '[%d]' % i)
            elif isinstance(o, str) and (SAL in o or '\u0633\u0639\u0631 \u0645\u0633\u062c\u0644' in o or '\u0639\u0644\u0649 \u0633\u0639\u0631' in o):   # the two shapes below do not say السعر
                for what, printed, expected, kind in check_text(o, price, pdate, code):
                    seen += 1
                    if kind == 'date':
                        problems.append((path, what, printed, expected))
                    elif not same(num(expected), printed):
                        problems.append((path, what, printed, expected))
        walk(d)
        if not seen:
            noprice.append(code)
            continue
        if problems:
            bad.append((code, price, problems))
        else:
            ok.append(code)
    if not quiet:
        for code, price, problems in bad:
            print('FAIL %s (card price %s)' % (code, price))
            for path, what, printed, expected in problems[:6]:
                print('   %-34s %-13s printed %-12s expected %s' % (path.replace('.stocks.' + code, ''), what, printed,
                      ('%.6f' % expected).rstrip('0').rstrip('.') if isinstance(expected, float) else expected))
        for code in noprice:
            print('INFO %s: no price sentence in the page' % code)
    n_bad_fig = sum(len(p[2]) for p in bad)
    print('pages %d, with a price sentence %d, pass %d, fail %d, no price sentence %d, disagreeing figures %d'
          % (len(pages), len(pages) - len(noprice), len(ok), len(bad), len(noprice), n_bad_fig))
    if bad:
        worst = sorted(bad, key=lambda x: -len(x[2]))[:3]
        for code, price, problems in worst:
            print('WORST %s: %d disagreeing figures, card price %s' % (code, len(problems), price))
    return 1 if bad else 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, quiet='--quiet' in sys.argv))
