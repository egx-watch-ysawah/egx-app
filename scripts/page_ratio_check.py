#!/usr/bin/env python3
"""page_ratio_check.py: does a study page's book multiple reproduce from that page's own price and book?

WHY THIS EXISTS (main, 28 December 2026): COMI's page printed «السعر 127.6 (إقفال 27 ديسمبر 2026) يعني حوالي
1.70 مرة القيمة الدفترية» beside a book of 73.99. 127.6 / 73.99 = 1.7243, so 1.72; 1.70 was the 6 December
price. It survived every green check because nothing reads the study page data: the release gate reads the pb
card, and COMI's card carries no ratio sentence at all. The page files have no writer either - news_pull.py
writes only the seven news fields, and study_page_build.py is a one-off import with no caller because the specs
it eats are not in the repo. So this checks a surface nothing maintains, read-only.

TWO PASSES, AND EACH PRINTS ITS OWN POPULATION:
  A. structured: market_price.value / book_value.value against the first multiple in price_to_book_ar.
  B. sentence: a sentence that prints a price AND a book AND a multiple (COMI's shape, where the price sits in
     prose and the book may live only in an effect string). The usual page sentence - «السعر حوالي 3.3 مرة
     القيمة الدفترية 21.24» - states no price, so pass A covers it and pass B cannot.

A PASS HERE MEANS LITTLE AND THE COUNTS SAY SO. It deliberately does not compare the page to the pb card: the
page is often dated before the card's last reprice and most sentences carry no date, so that comparison would
report staleness as error and error as staleness - the GRCA/AXPH mistake with a wider blast radius.

Usage: python3 scripts/page_ratio_check.py [--root .] [--codes A B] [--json]
Exit 0 pass, 1 a multiple that does not reproduce, 2 nothing checkable.
"""
import json, glob, os, re, sys, argparse

Q = r'(?:ال)?(?:قيمة|قيمته|قيمتها)'
MULT = re.compile(r'([\d]+(?:[.,]\d+)?)\s*مرة\s+' + Q + r'\s*(?:ال)?دفترية')
BOOK_AFTER = re.compile(Q + r'\s*(?:ال)?دفترية\s*\(?\s*([\d]+(?:[.,]\d+)?)')
# A price stated in prose: "السعر 127.6 (إقفال 27 ديسمبر 2026)" - the number is followed by a parenthetical.
PRICE_PAREN = re.compile(r'السعر\s*([\d]+(?:[.,]\d+)?)\s*\(')
DATED = re.compile(r'إقفال\s+\d{1,2}\s+\S+\s+\d{4}')

def tol(txt):
    # The tolerance follows the precision the page prints, read off the printed string: 3.3 against 3.26 is
    # right at one decimal, 1.70 against 1.72 is not right at two.
    dec = len(txt.split('.')[1]) if '.' in txt else 0
    return 1.0 * 10 ** (-dec) + 1e-9

def num(x):
    try: return float(str(x).replace(',', ''))
    except Exception: return None

def val(d, key):
    v = (d or {}).get(key)
    return num(v.get('value')) if isinstance(v, dict) else None

def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--codes', nargs='*')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    A = {'checked': 0, 'total': 0}
    B = {'checked': 0, 'total': 0, 'undated': 0}
    bad = []
    for path in sorted(glob.glob(os.path.join(a.root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(path)[:-5]
        if a.codes and code not in a.codes: continue
        try: doc = json.load(open(path, encoding='utf-8'))
        except Exception: continue
        st = (doc.get('stocks') or {}).get(code) or {}
        price = val(st, 'market_price'); book = val(st, 'book_value')
        ptb = st.get('price_to_book_ar') or ''
        # A page can state its book only in a neighbouring sentence (COMI: «ده الأساس اللي القيمة الدفترية
        # (73.99 للسهم) متبني عليها»), and some pages carry no book_value object at all. Fall back to the first
        # book figure written anywhere on the page, so the multiple is still checked against the page's own book.
        page_book = book
        if not page_book:
            for raw in strings(st):
                mbk = BOOK_AFTER.search(raw)
                if mbk:
                    page_book = num(mbk.group(1)); break
        # ---- pass A: the structured sentence
        m = MULT.search(ptb)
        if m:
            A['total'] += 1
            r = num(m.group(1)); rt = m.group(1)
            if price and book and book > 0 and r is not None:
                A['checked'] += 1
                calc = round(price / book, 2)
                if abs(calc - r) > tol(rt):
                    bad.append({'pass': 'A', 'code': code, 'printed': r, 'price': price, 'book': book,
                                'recomputed': calc, 'dated': bool(DATED.search(ptb)), 'sentence': ptb[:150]})
        # ---- pass B: a price stated in prose beside a multiple
        for raw in strings(st):
            for s in re.split(r'(?<=[.؟!])\s+', raw):
                mb = MULT.search(s)
                if not mb: continue
                B['total'] += 1
                mp = PRICE_PAREN.search(s)
                if not mp: continue
                r = num(mb.group(1)); rt = mb.group(1); p = num(mp.group(1))
                mbk = BOOK_AFTER.search(s)
                bk = num(mbk.group(1)) if mbk else page_book
                if not p or not r or not bk or bk <= 0: continue
                if abs(p - r) < 1e-9: continue
                B['checked'] += 1
                if not DATED.search(s): B['undated'] += 1
                calc = round(p / bk, 2)
                if abs(calc - r) > tol(rt):
                    bad.append({'pass': 'B', 'code': code, 'printed': r, 'price': p, 'book': bk,
                                'recomputed': calc, 'dated': bool(DATED.search(s)), 'sentence': s[:150]})
    lineA = 'checked: %d of %d price_to_book sentences, market_price / book_value' % (A['checked'], A['total'])
    lineB = 'checked: %d of %d page sentences, %d undated, price stated in prose' % (B['checked'], B['total'], B['undated'])
    if a.json:
        print(json.dumps({'passA': A, 'passB': B, 'disagree': bad}, ensure_ascii=False, indent=1))
    print('POPULATION A ' + lineA)
    print('POPULATION B ' + lineB)
    for d in bad:
        print('  FAIL [%s] %s prints %s, %s / %s = %s%s' % (d['pass'], d['code'], d['printed'], d['price'], d['book'],
              d['recomputed'], '' if d['dated'] else ' (undated)'))
    print('RESULT ' + ('FAIL %d' % len(bad) if bad else 'PASS'))
    if not (A['checked'] or B['checked']): return 2
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
