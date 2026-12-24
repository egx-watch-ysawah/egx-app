#!/usr/bin/env python3
"""A multiple printed before "على القيمة الدفترية" or "على الربح المحوّل لسنة" must be the card's own price over its own base.

The catalogue in price_sync.py covered "N مرة القيمة الدفترية" and "N مرة الأرباح" but not the "على" wording, so
those sentences kept the multiple computed at an earlier price while the price claim in the same sentence moved.
14 December: COSG printed "السعر 1.34 يعني حوالي 1.86 على القيمة الدفترية" with 1.34 / 0.7026 = 1.91, and MEPA printed
3.69 beside its own 3.46 on the same card.

Two things this test holds besides the fix itself: a historical claim keeps its number ("ما تداولش تحت 3.46 ... أقل
إقفال 1.21" is 1.21 over the book value, not this card's price over it), and a card whose base is printed elsewhere
in the same card is still recomputed from that base.

Run: python3 test_pb_ratio_on_wording.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PBDIR = os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pb')


def run_tree(codes):
    """Copy the named cards into a temp tree, run the real pass on it, return {code: card after}."""
    tmp = tempfile.mkdtemp(prefix='ratio-on-')
    try:
        dst = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pb')
        os.makedirs(dst)
        for c in codes:
            shutil.copy(os.path.join(PBDIR, c + '.json'), os.path.join(dst, c + '.json'))
        # the pass reads the card inputs for the bases it cannot find in the text
        os.makedirs(os.path.join(tmp, 'fairvalue'))
        shutil.copy(os.path.join(ROOT, 'fairvalue', 'inputs.json'), os.path.join(tmp, 'fairvalue', 'inputs.json'))
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'price_sync.py'), tmp,
                            '--only=' + ','.join(codes)], capture_output=True, text=True)
        assert r.returncode == 0, (r.returncode, r.stdout[-800:], r.stderr[-800:])
        return {c: json.load(open(os.path.join(dst, c + '.json'), encoding='utf-8')) for c in codes}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def line_with(card, needle):
    for l in card.get('lines_ar') or []:
        if needle in l:
            return l
    raise AssertionError('no line carrying %r in %s' % (needle, card.get('code')))


def main():
    out = run_tree(['COSG', 'MEPA'])

    # COSG: the book value per share is printed in the card (0.7026), the price claim in the sentence is the card's price
    cosg = out['COSG']
    l = line_with(cosg, 'على القيمة الدفترية')
    p, b = float(cosg['price']), 0.7026
    want = '%.2f على القيمة الدفترية' % (p / b)
    assert want in l, 'COSG must print %s, line is: %s' % (want, l)
    assert '1.86 على القيمة الدفترية' not in l, 'the stale multiple survived: %s' % l

    # MEPA: the current multiple follows the price claim, the historical one keeps the price it belongs to
    mepa = out['MEPA']
    # both claims sit on the same line, so they are told apart by their own clause: the historical one is the
    # bound ("ما تداولش تحت 3.46"), the current one carries the card's price claim.
    line = line_with(mepa, 'ما تداولش')
    clauses = line.split('،')
    cur = next(cl for cl in clauses if 'على القيمة الدفترية' in cl and 'تحت' not in cl)
    hist = next(cl for cl in clauses if 'على القيمة الدفترية' in cl and 'تحت' in cl)
    p, b = float(mepa['price']), 0.3497
    assert ('%.2f على القيمة الدفترية' % (p / b)) in cur, 'MEPA must print %s, clause is: %s' % ('%.2f' % (p / b), cur)
    assert '3.69 على القيمة الدفترية' not in cur, 'the stale multiple survived: %s' % cur
    assert '3.46 على القيمة الدفترية' in hist, 'the historical claim must keep its own number: %s' % hist

    print('PASS ratio on wording: every case held')


if __name__ == '__main__':
    main()
