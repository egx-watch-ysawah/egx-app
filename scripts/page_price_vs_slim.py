#!/usr/bin/env python3
"""page_price_vs_slim.py ROOT [--check]

Every price a page prints must be the price the app holds for that stock.

The app holds one price per stock and it is the slim row's: fairvalue/ranges_slim.json is regenerated from
store/<CODE>.json on every close build, while a page's prose is written from the pb card, and the card is a
session behind whenever close-build has not repriced since the last close. On 11 December 2026 that gap was 70
pages and 96 sentences: AMOC's prose said 11.37 against a slim row of 11.29, FAIT's said 48.38 against 48.20, and
the decision card above the prose was already rendering the slim price, so those pages contradicted themselves.

What counts as a price claim here: "السعر <n>", "آخر سعر مسجل <n>" and "على سعر <n>", inside the blocks a reader
reads a price in (the decision card, the market assumption, the financial summary, the why line, the scenarios and
the price-to-book line). A sentence that names a month is not counted: it dates its own figure and says which
session the number belongs to, which is honest at any later close (EGREF, TYCN).

  python3 scripts/page_price_vs_slim.py .            # report, exit 1 when any page disagrees
  python3 scripts/page_price_vs_slim.py . --quiet    # totals only

This is the acceptance test for the pilot that moves these sentences to price slots, and the gate that keeps a
new one from appearing quietly: it counts what a reader can see, not what a renderer would produce.

It used to be currency-blind: EGSA's fin_summary_ar converts a dollar profit into pounds and prints the exchange
rate after «على سعر» (57.58 مليون دولار, يعني حوالي 2,994 مليون جنيه على سعر 52.0), and the gate read 52.0 as a share
price against a slim price of 8.94. Proved on 14 December 2026 by reading the sentence: 52.0 is EGP per USD, and the
share price in the same sentence is 8.94, which agrees. An «على سعر» figure in a sentence that names both currencies
is a conversion, not a claim about the share price, and is now skipped. With that, the gate reports 0 disagreements
and gates the build: the pilot it was the acceptance test for was abandoned in favour of running the sync with the
codes as arguments, so the promise of a pilot is gone from the tree and the gate stands on its own.
"""
import glob
import json
import os
import re
import sys

NUM = r'([\d][\d.,]*[\d]|[\d])'
CLAIMS = (
    ('price', re.compile(r'السعر(?:\s+الحالي)?\s+' + NUM)),
    ('last_price', re.compile(r'آخر\s+سعر\s+مسجل\s+' + NUM)),
    ('at_price', re.compile(r'على\s+سعر\s+' + NUM)),
)
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'ابريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'اغسطس',
          'سبتمبر', 'أكتوبر', 'اكتوبر', 'نوفمبر', 'ديسمبر']
DATED = re.compile('|'.join(MONTHS))
BLOCKS = ('dec_ar', 'market_assumption', 'fin_summary_ar', 'why_ar')
# The four blocks above are the definition the 11 December record was taken on: 70 pages, 96 sentences. A wider set
# (scenarios, fin_items_ar, price_to_book_ar, summary_points_ar) finds 87 pages and 194 sentences, and the pilot's
# acceptance test has to use ONE of them, so the narrow set is the default and the wide one is asked for by name.
WIDE_BLOCKS = BLOCKS + ('scenarios', 'scenarios_note_ar', 'price_to_book_ar', 'fin_items_ar', 'summary_points_ar')


def num(s):
    try:
        return float(str(s).replace(',', ''))
    except (TypeError, ValueError):
        return None


def decs(lit):
    return len(lit.split('.')[1]) if '.' in lit else 0


def same(value, lit):
    """Half the printed unit plus a hair, the one rounding rule the page sync and its checker share."""
    v = num(lit)
    return v is not None and abs(value - v) <= 0.5 * (10 ** -decs(lit)) * 1.02 + 1e-9


def walk(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, path + '.' + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, path + '[%d]' % i)
    elif isinstance(o, str):
        yield path, o


def main(root, quiet=False, wide=False):
    blocks = WIDE_BLOCKS if wide else BLOCKS
    slim_path = os.path.join(root, 'fairvalue/ranges_slim.json')
    if not os.path.exists(slim_path):
        print('no fairvalue/ranges_slim.json under %s: nothing to compare against' % root)
        return 2
    slim = json.load(open(slim_path, encoding='utf-8'))['rows']
    pages = sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json')))
    bad, dated, no_row = [], 0, []
    for pf in pages:
        code = os.path.basename(pf)[:-5]
        row = slim.get(code)
        if not row or row.get('price') is None:
            no_row.append(code)
            continue
        price = float(row['price'])
        page = json.load(open(pf, encoding='utf-8'))
        st = (page.get('stocks') or {}).get(code) or {}
        problems = []
        for path, s in walk(st):
            block = path.split('.')[1] if path.startswith('.') else path
            if not any(block.startswith(b) for b in blocks):
                continue
            for sent in re.split(r'(?<=[.!؟])\s+|\n', s):
                for label, pat in CLAIMS:
                    for m in pat.finditer(sent):
                        if DATED.search(sent):
                            dated += 1
                            continue
                        if m.group(1) and sent[m.end(1):].lstrip().startswith('%'):
                            continue   # "السعر الحالي 101% من القيمة الدفترية" is a ratio, not a price
                        if label == 'at_price' and re.search(r'مشتق|=|القيمة السوقية', sent):
                            continue   # a derivation FROM a price (a share count, a yield on a rounded base), not a claim about it
                        if label == 'at_price' and 'دولار' in sent and 'جنيه' in sent:
                            continue   # a currency conversion, not a price: EGSA «2,994 مليون جنيه على سعر 52.0» is EGP per USD
                        if same(price, m.group(1)):
                            continue
                        problems.append((path, label, m.group(1), '%.2f' % price, sent.strip()[:120]))
        if problems:
            bad.append((code, price, problems))
    if not quiet:
        for code, price, problems in bad:
            print('DIFFERS %s (slim price %s)' % (code, price))
            for path, label, printed, want, sent in problems[:6]:
                print('   %-30s %-11s printed %-10s slim %-10s %s' % (path.replace('.stocks.' + code, ''), label, printed, want, sent))
    n_sent = sum(len(p[2]) for p in bad)
    print('pages %d, compared %d, agree %d, differ %d, sentences that differ %d, dated and exempt %d, no slim price %d%s'
          % (len(pages), len(pages) - len(no_row), len(pages) - len(no_row) - len(bad), len(bad), n_sent,
             dated, len(no_row), ' (wide block set)' if wide else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, quiet='--quiet' in sys.argv, wide='--wide' in sys.argv))
