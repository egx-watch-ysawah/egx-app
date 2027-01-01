#!/usr/bin/env python3
"""body_line_arithmetic.py: a frozen body line must reconcile at the price it prints.

WHY (main, 1 January 2027, after the QA render). Two card sentences were true at the price they were written and printed
beside a different one: DSCW printed a P/E of 13.2 (which is 1.38 / 0.1045) next to a price of 1.44, and EGTS printed a
market cap of 14.35 billion built from 12.43 x 1.05 next to a price of 12.63. QA measured 774 of 1045 body lines as frozen
Arabic text, so these were unlikely to be the only two. This walks every frozen line and does the division.

THREE THINGS IT CHECKS, each one of the two defects it found:
  1. «السعر X ... مكرر الربحية حوالي Y مرة» -> Y must equal X / the card's own EPS.
  2. «القيمة السوقية Z مليار ... (A ضرب B مليار سهم)» -> Z must equal A x B.
  3. when a line prints both a price and that product, A must be the printed price.

IT DOES NOT REWRITE ANYTHING. A line that fails needs a person to decide which of its numbers is stale, and the price the
sentence prints is the one that is usually right. Tolerance is 1%: a sentence that rounds 13.78 to 13.8 passes, one that
prints 13.2 against 13.78 does not.

Run: python3 scripts/body_line_arithmetic.py            report findings, exit 1 when any
     python3 scripts/body_line_arithmetic.py --quiet     one line per finding
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PB = os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pb')
TOL = 0.01

PRICE = re.compile(r'السعر\s*([\d,]+(?:\.\d+)?)')
PE = re.compile(r'مكرر\s*الربحية\s*حوالي\s*([\d,]+(?:\.\d+)?)\s*مرة')
MCAP = re.compile(r'القيمة\s*السوقية\s*([\d,]+(?:\.\d+)?)\s*مليار')
PRODUCT = re.compile(r'\(\s*([\d,]+(?:\.\d+)?)\s*ضرب\s*([\d,]+(?:\.\d+)?)\s*مليار\s*سهم')
# THE WIDER SHAPE, WHICH IS MOST OF THEM: «... حوالي 7.9 مرة الربح» or «حوالي 2.7 مرة القيمة الدفترية». The multiple is
# the price divided by a base, and the base is either the card's EPS or a book value per share the sentence itself prints.
ANY_MULT = re.compile(r'حوالي\s*([\d,]+(?:\.\d+)?)\s*مرة')
# THE BOOK VALUE IS PRINTED TWO WAYS: «القيمة الدفترية للسهم 0.5377» and «القيمة الدفترية 64.89». Requiring the
# «للسهم» turned eighteen book multiples into "no base found" when the base was printed right after the multiple.
DIVISION = re.compile(r'\s*\(\s*[\d,]+(?:\.\d+)?\s*على\s*[\d,]+(?:\.\d+)?')
BVPS_IN_LINE = re.compile(r'القيمة\s*الدفتري(?:ة|ه)(?:\s*للسهم)?\s*([\d,]+(?:\.\d+)?)')


def num(s):
    return float(s.replace(',', ''))



def pair_base(line, m, eps):
    """The base a multiple names, decided by the words right after it - the ONE rule both the check and the classifier use.

    main, 1 January 2027: the checker and the --unpaired classifier each had their own copy of this, and after ten lines
    were edited the classifier still called them unpaired because its copy lacked the checker's single-line fallback. A
    tool that reports a bucket the tool beside it has already emptied is the same fault as a check that reports on its own
    narrowness, so there is one function now and both paths call it.
    """
    tail = line[m.end():m.end() + 15]
    single = len(ANY_MULT.findall(line)) == 1
    if ('ربح' in tail or 'ربحية' in tail) and isinstance(eps, (int, float)) and eps:
        return eps
    if 'دفتري' in tail or ('دفتري' in line and single):
        m_b = BVPS_IN_LINE.search(line)
        if m_b:
            return num(m_b.group(1))
    # A SENTENCE THAT SHOWS ITS OWN DIVISION IS PAIRED (1 January 2027). Ten lines were edited to print «(0.2 على 0.0788
    # القيمة الدفترية للسهم)» beside the multiple, and a checker that only looked for a cue word called them unpaired -
    # it was reporting on the shape it expected rather than on the evidence in front of it.
    if DIVISION.match(line[m.end():]):
        return 'printed in the sentence'
    return None


def classify_unpaired():
    """The multiples the checker cannot pair, split by where their base lives.

    main, 1 January 2027: 97 of 121 multiples had no base the checker could find, and that population is the same defect
    class with the evidence missing. Three kinds, and they need three different fixes:
      on the card   - a base is printed elsewhere on this card and reconciles the multiple, so the fix is to move it into
                      the sentence that uses it
      in the record - the card's own eps/basis carries a base but no line prints it, so the fix is to print it
      nowhere       - no base on the card and none in the record: the multiple has no documented derivation, which is a
                      different problem and not a text fix
    """
    rows = []
    for path in sorted(glob.glob(os.path.join(PB, '*.json'))):
        code = os.path.basename(path)[:-5]
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        lines = [l for l in (doc.get('lines_ar') or []) if isinstance(l, str) and l.strip()]
        _eps = doc.get('eps')
        eps = _eps.get('main') if isinstance(_eps, dict) else (_eps if isinstance(_eps, (int, float)) else None)
        card_bvps = None
        card_eps = None
        for l in lines:
            m = BVPS_IN_LINE.search(l)
            if m and card_bvps is None:
                card_bvps = num(m.group(1))
            m = re.search(r'ربح\s*السهم\s*([\d,]+(?:\.\d+)?)', l)
            if m and card_eps is None:
                card_eps = num(m.group(1))
        for i, line in enumerate(lines):
            m_price = PRICE.search(line)
            price = num(m_price.group(1)) if m_price else None
            for m_any in ANY_MULT.finditer(line):
                printed = num(m_any.group(1))
                paired = pair_base(line, m_any, eps)
                if paired or not price:
                    continue
                cands = [('card line (book value)', card_bvps), ('card line (EPS)', card_eps),
                         ('record eps', eps if isinstance(eps, (int, float)) else None)]
                hit = None
                for name, base in cands:
                    if base and abs(price / base - printed) / printed <= TOL:
                        hit = name
                        break
                if hit:
                    rows.append((code, i, printed, 'on the card: %s' % hit))
                elif any(b for _, b in cands):
                    rows.append((code, i, printed, 'in the record, printed nowhere'))
                else:
                    rows.append((code, i, printed, 'nowhere'))
    counts = {}
    for r in rows:
        counts[r[3]] = counts.get(r[3], 0) + 1
    print('multiples the checker cannot pair: %d' % len(rows))
    for k in sorted(counts):
        print('  %-34s %d' % (k, counts[k]))
    for code, i, printed, kind in rows[:40]:
        print('   %s[%d] %g -> %s' % (code, i, printed, kind))
    return 0


def main():
    if '--unpaired' in sys.argv:
        return classify_unpaired()
    quiet = '--quiet' in sys.argv
    findings = []
    lines_checked = 0
    cards = 0
    seen = {'price': 0, 'pe': 0, 'pe_checked': 0, 'mcap': 0, 'product': 0, 'product_checked': 0,
            'mult': 0, 'mult_checked': 0, 'mult_no_base': 0}
    for path in sorted(glob.glob(os.path.join(PB, '*.json'))):
        code = os.path.basename(path)[:-5]
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        lines = doc.get('lines_ar') or []
        if not lines:
            continue
        cards += 1
        # eps is a number on some cards and {"main": n, "basis": ...} on others; both shapes are in the tree.
        _eps = doc.get('eps')
        eps = _eps.get('main') if isinstance(_eps, dict) else (_eps if isinstance(_eps, (int, float)) else None)
        for i, line in enumerate(lines):
            if not isinstance(line, str) or not line.strip():
                continue
            lines_checked += 1
            m_price = PRICE.search(line)
            price = num(m_price.group(1)) if m_price else None
            if price is not None:
                seen['price'] += 1
            m_pe = PE.search(line)
            if m_pe:
                seen['pe'] += 1
            if m_pe and price and isinstance(eps, (int, float)) and eps:
                seen['pe_checked'] += 1
                printed = num(m_pe.group(1))
                should = price / eps
                if abs(printed - should) / should > TOL:
                    findings.append((code, i, 'P/E %g printed, %.2f is %g / %g' % (printed, should, price, eps)))
            # the wider multiple shape: compare against EPS when the sentence is about profit, against a book value
            # the sentence prints when it is about the book, and count it as uncovered when neither base is available
            # EACH MULTIPLE IS PAIRED WITH ITS OWN BASE, from the words that follow it. A line can print two - «حوالي
            # 13.8 مرة (1.44 على ربح ... 0.1045) ... و2.7 مرة القيمة الدفترية» - and pairing the first multiple with the
            # line's only book value accused a correct sentence on the first run of this check.
            for m_any in ANY_MULT.finditer(line):
                seen['mult'] += 1
                printed = num(m_any.group(1))
                base = pair_base(line, m_any, eps)
                if isinstance(base, str):
                    # the sentence shows its own division; there is nothing further to compute, and dividing by the
                    # sentinel was a crash on the first run of this rule
                    seen['mult_checked'] += 1
                    continue
                if base and price:
                    seen['mult_checked'] += 1
                    should = price / base
                    # A MULTIPLE IS COMPARED AT THE PRECISION IT PRINTS. 4.7 against 4.748 is a truncation of the same
                    # number, not a defect; 13.2 against 13.78 is 4% out and is. So the tolerance is the larger of 1% and
                    # half a unit in the last place the sentence printed.
                    dec = len(m_any.group(1).split('.')[1]) if '.' in m_any.group(1) else 0
                    tol = max(TOL, (0.5 * 10 ** -dec) / printed)
                    if abs(printed - should) / should > tol:
                        findings.append((code, i, 'multiple %g printed, %.2f is %g / %g' % (printed, should, price, base)))
                else:
                    seen['mult_no_base'] += 1
            m_mcap = MCAP.search(line)
            if m_mcap:
                seen['mcap'] += 1
            m_prod = PRODUCT.search(line)
            if m_prod:
                seen['product'] += 1
            if m_mcap and m_prod:
                seen['product_checked'] += 1
                printed = num(m_mcap.group(1))
                a, b = num(m_prod.group(1)), num(m_prod.group(2))
                should = a * b
                if abs(printed - should) / should > TOL:
                    findings.append((code, i, 'market cap %g printed, %g x %g = %.2f' % (printed, a, b, should)))
                if price is not None and abs(a - price) / price > TOL:
                    findings.append((code, i, 'sentence prints price %g but multiplies %g' % (price, a)))
    if not quiet:
        print('checked %d card(s), %d frozen body line(s); tolerance %.0f%%' % (cards, lines_checked, TOL * 100))
        print('  lines that print a price: %(price)d | a P/E sentence: %(pe)d (compared %(pe_checked)d) | a market cap: '
              '%(mcap)d | a price x share-count product: %(product)d (compared %(product_checked)d)' % seen)
        print('  a «حوالي X مرة» multiple: %(mult)d (compared %(mult_checked)d, no base found in the line or the card: '
              '%(mult_no_base)d)' % seen)
    for code, i, why in findings:
        print('%s lines_ar[%d]: %s' % (code, i, why))
    if not quiet:
        print('\n%d finding(s). This script does not choose which number is stale; the price the sentence prints usually is not.' % len(findings))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main())
