#!/usr/bin/env python3
"""Read return on equity from a bank's or financial group's own statements.

ROE = the profit for the period attributable to the owners of the parent, over the average of the owners' equity at
the start and the end of that period. Both figures come off the statement's own lines; the average is taken from the
comparative column the balance sheet prints, never from a remembered opening balance.

The same guards as the ROCE reader apply, for the same reasons:
  * a value is read only from a table row, never from a sentence;
  * a line whose own numbers are malformed is skipped rather than read;
  * a period and a base are printed beside every figure;
  * a null is a finding, not a step - the reason is named, and nothing is filled from a neighbouring line.

Usage: roe_from_statement.py CODE /path/to/statement.txt
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from roce_fcf_from_statement import ad, cells, find, income_blocks, line_bad, norm  # noqa: E402

NET = ['صافي الربح بعد الضريبة', 'صافى الربح بعد الضريبة', 'صافي الربح', 'صافى الربح',
       'صافي ربح الفترة', 'الربح الصافي', 'Profit for the period', 'Net profit for the period', 'Net profit']
EQUITY = ['إجمالي حقوق الملكية', 'اجمالي حقوق الملكية', 'حقوق الملكية العائدة لمساهمي الشركة الأم',
          'حقوق الملكية العائدة لمساهمى الشركة الام', 'حقوق الملكية', 'Total equity',
          "Total owners' equity", 'Total owners equity', 'Equity attributable to owners of the parent',
          'Equity attributable to the owners of the parent', 'Total shareholders equity',
          "Total shareholders' equity", 'Total equity attributable to owners',
          'Net Equity', 'Net equity', 'صافي حقوق الملكية', 'حقوق الملكية الصافية']
EXCLUDE = ('غير المسيطرة', 'غير المسيطر', 'non-controlling', 'minority',
           # A PRE-TAX FIGURE OVER EQUITY IS NOT ROE. SAUD returned 26.33% on «Net profit for the period before tax».
           'before tax', 'قبل الضريبة', 'قبل الضريبه',
           # A ROW OF THE STATEMENT OF CHANGES IN EQUITY IS NOT THE PROFIT FOR THE PERIOD. QNBE returned 38.94% on
           # «Profit for the Period / Year and retained earnings», an opening balance plus the profit.
           'retained earnings', 'أرباح مرحلة', 'ارباح مرحله',
           # "Total equity AND LIABILITIES" is the other side of the balance sheet, not the equity. CCAP's 21,583,622
           # is that line, and reading it as equity produced a return of -4.31% on a base three times too large.
           'and liabilities', 'liabilities and equity', 'والالتزامات', 'والخصوم')


def read(text, labels, col=0):
    """The first table row carrying the label with a number in that column, skipping minority-interest lines."""
    for line in text.splitlines():
        L = norm(line).lower()
        for lab in labels:
            if norm(lab).lower() in L:
                if any(norm(x).lower() in L for x in EXCLUDE):
                    break
                if line_bad(line):
                    break
                # A TABLE ROW, NOT A SENTENCE. ACTF matched "total equity" inside a note and read the equity as 4;
                # ASPI read 6. A row carries the figure in a cell, a sentence carries it in a clause.
                if '|' not in line and not L.strip().startswith(norm(lab).lower()):
                    break
                nums = cells(line)
                if len(nums) > col:
                    from roce_fcf_from_statement import val
                    v = val(nums[col])
                    if v is not None:
                        return v, line.strip()[:140]
                break
    return None, None


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    code, path = argv[0], argv[1]
    raw = open(path, encoding='utf-8').read()
    text = ad(raw)
    why = []
    net, net_src = read(text, NET, 0)
    eq_end, eq_end_src = read(text, EQUITY, 0)
    eq_open, eq_open_src = read(text, EQUITY, 1)
    if net is None:
        why.append('profit for the period not found')
    if eq_end is None:
        why.append('equity at the period end not found')
    if eq_open is None:
        why.append('equity at the start of the period not found (no comparative column)')
    avg = None
    roe = None
    if eq_end is not None and eq_open is not None:
        if eq_end <= 0 or eq_open <= 0:
            why.append('equity is not positive, so a return on it is not meaningful')
        elif not (0.25 <= eq_end / eq_open <= 4):
            why.append('the two equity figures are too far apart to be the same line (%s and %s)' % (eq_end, eq_open))
        else:
            avg = (eq_end + eq_open) / 2
    if net is not None and avg:
        roe = round(net / avg * 100, 2)
    if roe is None:
        # A REFUSED CODE CARRIES NO FIGURES EITHER. ACTF read an equity of 4 out of a note and ASPI read 6; a null
        # ratio beside a four-pound equity is a number waiting to be published by someone who reads only the fields.
        net = eq_end = eq_open = avg = None
    out = {
        'code': code,
        'roe_pct': roe,
        'roe_base_ar': 'حقوق الملكية = متوسط حقوق الملكية في أول الفترة وآخرها',
        'roe_numerator_ar': 'صافي الربح بعد الضريبة العائد لمساهمي الشركة الأم',
        'net_profit': net,
        'equity_end': eq_end,
        'equity_open': eq_open,
        'average_equity': avg,
        'sources': {'net': net_src, 'equity_end': eq_end_src, 'equity_open': eq_open_src},
        'absent': why,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if roe is not None else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
