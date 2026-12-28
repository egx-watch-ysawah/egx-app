#!/usr/bin/env python3
"""roce_fcf_from_statement.py CODE STATEMENT.txt [--json]: ROCE and free cash flow, read off the statement.

WHY (main, 28 December 2026, his words: «صلح دلوقتي ونزل الحاجة صح من أول مرة»). One convention across every code:
  ROCE = operating profit / capital employed, where capital employed = total assets - current liabilities, and
         operating profit is the profit from operating before finance income and finance cost - gross profit plus the
         other operating income lines, less selling, administrative, board and other operating expenses.
  FCF  = net cash from operating activities minus payments to acquire fixed assets.
Every value carries the statement it came from and the date of the period, and the page prints which base and which
numerator it used. A line that is not in the statement is a refusal with the line's name, never a zero and never a guess.

CALIBRATION, ADCI 9M to 30/9/2026 (the code whose record value 9.0% turned out to be gross profit over capital
employed): on this convention it is 55,916,267 / 950,508,628 = 5.88%, and its free cash flow is
(56,583,215) - (35,230,607) = -91,813,822, against the record's -91,813,773 - 49 pounds apart on 91 million, which is
the arithmetic that confirmed the FCF convention.

Usage: python3 scripts/roce_fcf_from_statement.py ADCI /tmp/adci_text.md
Exit: 0 computed; 1 a line the convention needs is not in the statement; 2 cannot read the file.
"""
import json
import re
import sys

AR = '٠١٢٣٤٥٦٧٨٩'


def ad(s):
    for a, b in zip(AR, '0123456789'):
        s = s.replace(a, b)
    s = s.replace('٫', '.').replace('٬', '').replace('\u200f', '')
    # SPACE-GROUPED THOUSANDS. ARCC writes 538 042 383 for 538,042,383 and (142 124 720) for a payment, so a space
    # between groups of three is a thousands separator, not a column break. Joined before any cell is read, or the
    # number becomes three small ones and the ratio built on it is fiction.
    s = re.sub(r'(\d{1,3}(?: \d{3})+)', lambda m: m.group(1).replace(' ', ','), s)
    return s


def cells(line):
    """The amount cells on one table row, left to right. The note column is dropped: it holds a small reference like
    «(٣٤)», and reading it as an amount is how the first version of this file reported selling expenses of 34 pounds."""
    raw = re.findall(r'\(?-?\d[\d,]*(?:\.\d+)?\)?', ad(line))
    out = []
    for i, c in enumerate(raw):
        n = val(c)
        if c.startswith('(') and c.endswith(')') and n is not None and 0 < abs(n) <= 99 and len(raw) > i + 1:
            continue
        out.append(c)
    return out


MALFORMED = []


def well_formed(c):
    """A number's digit groups are three apart, or it has no grouping at all. ACAMD's statement extracts «(١,٠٩٧٨,٤١٣)»
    and «(١٠٠,٩٦٢٩٢)» - comma groups of four and five - which is the PDF's text layer breaking the number, not the
    company writing it that way. A cell that fails this is refused rather than parsed into a plausible wrong figure."""
    d = c.strip('()').replace(',', '')
    if ',' in c:
        groups = c.strip('()').split(',')
        if len(groups) > 1 and any(len(g) != 3 for g in groups[1:]):
            return False
        if not (1 <= len(groups[0]) <= 3):
            return False
    return bool(d.replace('.', '').isdigit())


def val(s):
    s = s.strip()
    if not well_formed(s):
        MALFORMED.append(s)
        return None
    neg = s.startswith('(') and s.endswith(')')
    s = s.strip('()').replace(',', '')
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


# Each entry: (key, [line labels in the order the statements use them], which column). Column 0 is the current period,
# 1 the comparative. A row's cells are read from the right of the label, so the first number is the current period.
LINES = {
    'gross': ['مجمل الربح', 'إجمالي مجمل الربح', 'Gross profit'],
    # A PRINTED OPERATING PROFIT OUTRANKS A BUILT-UP ONE. Most Egyptian statements print the line themselves; where
    # they do, the figure is the statement's own statement and the components are used only to check it. Where both
    # exist and disagree, both are refused - a disagreement means one of the two reads is wrong and there is no way
    # to tell which from the text.
    'op_profit': ['الربح التشغيلي', 'أرباح التشغيل', 'الربح من التشغيل', 'صافي الربح التشغيلي',
                  'Operating profit', 'Operating income', 'Net operating profit', 'Net operating income'],
    'selling': ['مصروفات البيع والتوزيع', 'المصروفات البيعية والتسويقية', 'مصروفات بيع وتوزيع',
                'مصروفات البيع', 'Selling and distribution', 'Selling and marketing'],
    'admin': ['مصروفات عمومية وادارية', 'مصروفات عمومية وإدارية', 'General and administrative'],
    'board': ['رواتب مقطوعة', 'بدلات حضور'],
    'other_exp': ['مصروفات وخسائر متنوعة', 'Other expenses'],
    'other_prov': ['مخصصات بخلاف مخصص الاهلاك', 'Provisions other than depreciation'],
    'other_inc': ['ايرادات وارباح متنوعة', 'Other income'],
    'prov_released': ['مخصصات انتفى الغرض منها', 'Provisions no longer required'],
    'fx': ['فروق عملة', 'Exchange differences'],
    'finance_inc': ['فوائد دائنه', 'Finance income'],
    'finance_cost': ['مصروفات تمويلية', 'Finance cost', 'Interest expense'],
    'total_assets': ['اجمالي الاصول', 'إجمالي الأصول', 'مجموع الأصول', 'Total assets'],
    'cur_liab': ['اجمالي الالتزامات المتداولة', 'إجمالي الالتزامات المتداولة', 'مجموع الالتزامات المتداولة',
                 'Total current liabilities'],
    'ocf': ['صافى التدفقات النقدية من الأنشطة التشغيلية', 'صافي التدفقات النقدية من الأنشطة التشغيلية',
            'صافى النقدية الناتجة من أنشطة التشغيل', 'صافي النقدية الناتجة من أنشطة التشغيل',
            'صافى التدفقات النقدية الناتجة من أنشطة التشغيل', 'صافي التدفقات النقدية الناتجة من أنشطة التشغيل',
            'صافي التدفقات النقدية الناتجة من انشطة التشغيل', 'صافى التدفقات النقدية الناتجة من انشطة التشغيل',
            'صافي التدفقات النقدية المستخدمة في أنشطة التشغيل', 'صافى التدفقات النقدية المستخدمة في انشطة التشغيل',
            'صافي التدفقات النقدية المستخدمة فى أنشطة التشغيل', 'صافى التدفقات النقدية المستخدمة فى انشطة التشغيل',
            'صافي النقدية المستخدمة في أنشطة التشغيل',
            'Net cash from operating activities', 'Net cash flows from operating activities'],
    'capex': ['مدفوعات لاقتناء أصول ثابتة', 'مدفوعات لاقتناء اصول ثابتة', 'مدفوعات لشراء أصول ثابتة',
              'مدفوعات لشراء اصول ثابتة', 'مدفوعات لشراء أصول ثابتة (بالصافي)', 'Purchase of property'],
}


NOT_THIS = {
    # A SHARE OF AN ASSOCIATE'S OPERATING PROFIT IS NOT THE COMPANY'S OPERATING PROFIT. ROTO matched a one-line
    # associate's share («نصيب الشركة في ارباح تشغيل ...») and published a return of 0.99%.
    'op_profit': ('نصيب الشركة', 'نصيب الشركه', 'حصة الشركة', 'share of', 'Share of', 'associate', 'associates'),
    'total_assets': ('غير المتداولة', 'غير متداوله', 'المتداولة', 'Non-current', 'Current'),
    'cur_liab': ('غير المتداولة', 'غير متداوله', 'Non-current'),
}


def norm(s):
    """The same text with the spellings that vary between statements folded together, so a label is a phrase and not
    a spelling. Applied to the line and to the label alike - a variant the reader has to enumerate is a variant that
    gets missed, which is how ACTF and AMII lost capital employed over a hamza on «الإلتزامات»."""
    s = ad(s)
    s = re.sub(r'[\(\[][^\)\]]*[\)\]]', ' ', s)          # a parenthetical inside a label: «(المستخدمة في)»
    s = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', s)      # diacritics and tatweel
    s = s.replace('**', ' ').replace('__', ' ')               # markdown emphasis around a label or a figure
    for a, b in (('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ٱ', 'ا'), ('ة', 'ه'), ('ى', 'ي'), ('ئ', 'ي'), ('ؤ', 'و')):
        s = s.replace(a, b)
    # THE ARTICLE «ال» IS NOT PART OF THE NAME. «المصروفات العمومية والإدارية» and «مصروفات عمومية وإدارية» are the
    # same line on two companies' statements and did not match, which is MASR failing outright.
    s = re.sub(r'(?<![\u0621-\u064A])ال(?=[\u0621-\u064A]{3,})', '', s)
    return re.sub(r'\s+', ' ', s)


# THE RULE FOR TWO CANDIDATES: where two candidate rows give DIFFERENT numbers, the code is refused rather than the
# first one taken; where they agree there is nothing to choose. A label legitimately appears in a note and again in the
# statement - the block and the printed-versus-built check exist to choose between them - but two rows that disagree
# mean one of the two reads is wrong and the document does not say which.
def find(text, labels, col=0, key=None, last=False, scope=None):
    """(value, the line it came from). With last=True the LAST match wins, which is what a total printed twice needs:
    DSCW's operating cash total appears once before tax and interest paid and once after, and the convention names the
    after figure. A line whose own numbers are malformed is skipped rather than read."""
    src = scope if scope is not None else text
    hits = []
    for lab in labels:
        NL = norm(lab).lower()
        for line in src.splitlines():
            L = norm(line).lower()
            if NL in L and not any(norm(b).lower() in L for b in NOT_THIS.get(key or '', ())):
                if line_bad(line):
                    continue
                # THE CASH-FLOW RECONCILIATION REPEATS THE INCOME STATEMENT'S WORDS. «أرباح التشغيل قبل التغيرات في
                # رأس المال العامل» is not operating profit; it has taken ACAMD, GDWA, HDBK, ISMA, MASR.
                if key == 'op_profit' and any(norm(x).lower() in L for x in (
                        'قبل التغيرات في رأس المال العامل', 'قبل التغيرات فى رأس المال العامل',
                        'قبل التغير في رأس المال العامل', 'قبل التغييرات في رأس المال العامل',
                        'before changes in working capital')):
                    continue
                # A TABLE ROW, NOT A SENTENCE. LCSW matched a line of the directors' commentary and produced an
                # operating profit of two pounds. A row carries the figure in a cell; prose carries it in a clause.
                if key in ('op_profit', 'gross', 'ocf', 'capex', 'total_assets', 'cur_liab'):
                    if '|' not in line and not L.strip().startswith(NL):
                        continue
                # A DASH IN THE CURRENT-PERIOD CELL IS AN ABSENT FIGURE, NOT A SIGNAL TO READ THE NEXT CELL. ACAMD's
                # capex row prints a dash for this period and the prior-year figure sits in the cell beside it;
                # falling through produced a free cash flow of 139,075,656 that mixed two periods.
                if '|' in line:
                    parts = [x.strip() for x in line.split('|')]
                    li = None
                    for pi, part in enumerate(parts):
                        if NL in norm(part).lower():
                            li = pi
                            break
                    if li is not None:
                        rest = [x for x in parts[li + 1:] if x.strip() != '']
                        r0 = norm(rest[0]).strip() if rest else ''
                        if r0 and set(r0) <= set('-\u2013\u2014\u2212'):
                            continue
                nums = cells(line)
                if len(nums) > col:
                    v = val(nums[col])
                    # A BARE ONE- OR TWO-DIGIT CELL IS A NOTE REFERENCE, NOT AN AMOUNT. TALM's administrative row is
                    # «| General and administrative expenses | 25 | (609,533,155) |» and 25 is a note number; reading
                    # it as the expense threw away a clean statement.
                    if v is not None and 0 < abs(v) < 100:
                        for nxt in nums[col + 1:]:
                            w = val(nxt)
                            if w is not None and abs(w) >= 1000:
                                v = w
                                break
                    if v is not None:
                        hits.append((v, line.strip()[:120]))
        if hits and not last:
            return hits[0]
    if hits:
        return hits[-1]
    return None, None


def line_bad(line):
    # RAW GROUPS FIRST. ad() joins space-separated thousands, which is exactly what a scrambled cell exploits: ARAB's
    # total assets print as three groups where the last is one digit, and after the join that reads as a number that
    # parses, balances, and is wrong. The grouping is checked before the join, on the digits as printed.
    raw = line
    for a, b in zip(AR, '0123456789'):
        raw = raw.replace(a, b)
    for m in re.finditer(r'(?<![\d,])(\d+(?: \d+)+)', raw):
        groups = m.group(1).split(' ')
        if len(groups) > 1 and any(len(g) != 3 for g in groups[1:]):
            return True
    L = ad(line)
    for m in re.finditer(r'\d[\d,\.]*\d', L):
        tok = m.group(0)
        if ',' in tok:
            for part in tok.split('.')[0].split(',')[1:]:
                if len(part) != 3:
                    return True
    for m in re.finditer(r'\d{1,3}(?: \d+)+', L):
        groups = m.group(0).split(' ')
        for g in groups[1:]:
            if len(g) != 3:
                return True
    return False


def broken_digits(text):
    """Numbers whose comma groups are not three apart, anywhere in the document. ACAMD's text layer writes
    a thousands group four or five digits long, and a document that does this cannot be trusted to hand back a
    figure - a reader that ignores it will produce a confident number from a corrupted one. The check runs on the
    whole document before any line is read, and one such number refuses the code."""
    bad = []
    for m in re.finditer(r'\d[\d,\.]*\d', ad(text)):
        tok = m.group(0)
        if ',' not in tok:
            continue
        parts = tok.split('.')[0].split(',')
        for part in parts[1:]:
            if len(part) != 3:
                bad.append(tok)
                break
    return bad


INCOME_HEAD = ('قائمة الدخل', 'قائمه الدخل', 'قائمة الأرباح والخسائر', 'قائمه الارباح والخسائر',
               'الأرباح والخسائر', 'income statement', 'statement of profit or loss')
BLOCK_END = ('قائمة المركز المالي', 'قائمه المركز المالي', 'قائمة التدفقات النقدية', 'قائمه التدفقات النقديه',
             'قائمة التغير في حقوق الملكية', 'statement of financial position', 'statement of cash flows',
             'بيان التغير في حقوق الملكية')


def income_blocks(text):
    """Every candidate income statement block, in document order, plus the whole text as a last resort."""
    lines = text.splitlines()
    heads = [i for i, line in enumerate(lines) if any(h in norm(line).lower() for h in INCOME_HEAD)]
    out = []
    for start in heads:
        end = len(lines)
        for j in range(start + 1, len(lines)):
            L = norm(lines[j]).lower()
            if any(b in L for b in BLOCK_END):
                end = j
                break
        out.append('\n'.join(lines[start:end]))
    out.append(text)
    return out


def bs_corrupt(text):
    """Balance-sheet keys whose own labelled lines are malformed. A document that corrupts the digits on its balance
    sheet cannot be trusted to hand back a clean figure from its cash-flow page. Restricted to the three totals on
    purpose: a malformed note line elsewhere is not a reason to throw away a statement.
    """
    bad = []
    groups = {
        'total_assets': LINES['total_assets'],
        'nca': ['اجمالي الاصول الغير متداوله', 'إجمالي الأصول الغير متداوله', 'مجموع الأصول غير المتداولة',
                'إجمالي الأصول غير المتداولة', 'اجمالي الاصول غير المتداولة', 'Total non-current assets'],
        'ca': ['اجمالي الاصول المتداولة', 'إجمالي الأصول المتداولة', 'مجموع الأصول المتداولة',
               'Total current assets'],
    }
    for key in ('total_assets', 'nca', 'ca'):
        for lab in groups[key]:
            NL = norm(lab).lower()
            for line in text.splitlines():
                if NL in norm(line).lower() and line_bad(line):
                    bad.append(key)
                    break
    return bad


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    code, path = argv[0], argv[1]
    try:
        raw = open(path, encoding='utf-8').read()
    except OSError as e:
        print('cannot read %s: %s' % (path, e))
        return 2
    text = ad(raw)
    got, why = {}, []
    blocks = income_blocks(text)
    INCOME_KEYS = ('gross', 'op_profit', 'selling', 'admin', 'board', 'other_exp', 'other_prov', 'other_inc',
                   'prov_released', 'fx', 'finance_inc', 'finance_cost')
    for key, labels in LINES.items():
        v, src = None, None
        if key in INCOME_KEYS:
            for blk in blocks:
                v, src = find(blk, labels, key=key)
                if v is not None:
                    break
        else:
            v, src = find(text, labels, key=key, last=(key == 'ocf'))
        if v is None:
            why.append(key)
        got[key] = v
        if src:
            got.setdefault('sources', {})[key] = src
    # operating profit: gross plus the other operating income, less the operating expenses. Finance income and finance
    # cost are excluded by definition, and so is the share of associates' profit.
    need = ['gross', 'selling', 'admin']
    missing = [k for k in need if got.get(k) is None]
    op = None
    if not missing:
        # A BUILD THAT IS MISSING ITS BIGGEST EXPENSES IS NOT AN OPERATING PROFIT. AFMC has no selling or
        # administrative line the set recognises, and summing what was left produced 4.04% out of gross profit minus
        # two small items - a number that looks like a return on capital and is really a gross margin. Where the
        # statement prints its own operating profit the figure is used; where it does not, the build must carry at
        # least one of selling and administrative, or the code is refused.
        if got.get('gross') is None or (got.get('selling') is None and got.get('admin') is None):
            why.append('operating profit cannot be built: gross profit or the selling/administrative lines are missing')
        else:
            op = got['gross'] + sum(got.get(k) or 0 for k in ('other_inc', 'prov_released', 'fx')) \
                 - sum(abs(got.get(k) or 0) for k in ('selling', 'admin', 'board', 'other_exp', 'other_prov'))
    # TOTAL ASSETS WHERE THE STATEMENT PRINTS ONLY THE TWO SUBTOTALS. ADCI's balance sheet has «إجمالي الأصول الغير
    # متداوله» and «إجمالي الأصول المتداولة» and no single total line, so the total is their sum - stated, not inferred.
    nca, _ = find(text, ['اجمالي الاصول الغير متداوله', 'إجمالي الأصول الغير متداوله', 'مجموع الأصول غير المتداولة',
                         'إجمالي الأصول غير المتداولة', 'اجمالي الاصول غير المتداولة',
                         'Total non-current assets'])
    ca, _ = find(text, ['اجمالي الاصول المتداولة', 'إجمالي الأصول المتداولة', 'مجموع الأصول المتداولة',
                        'Total current assets'])
    got['nca'], got['ca'] = nca, ca
    if got.get('total_assets') is None:
        if nca is not None and ca is not None:
            got['total_assets'] = nca + ca
            got['total_assets_from'] = 'غير المتداولة + المتداولة'
    # PRINTED VERSUS BUILT OPERATING PROFIT
    printed_op = got.get('op_profit')
    built_op = op
    if printed_op is not None and built_op is not None:
        if abs(printed_op - built_op) > max(abs(printed_op) * 0.01, 2):
            why.append('printed operating profit %s does not match the components summed (%s)' % (printed_op, built_op))
            printed_op = built_op = None
    op = printed_op if printed_op is not None else built_op
    if got.get('hard_refuse'):
        op = None
    ce = None
    if got.get('total_assets') is not None and got.get('cur_liab') is not None:
        ce = got['total_assets'] - got['cur_liab']
    # CAPEX MUST BE A REAL OUTFLOW. AFMC's statement has a line that matched the capex label and yielded 18 - a note
    # number, not a payment. A capex below a thousandth of operating cash flow, or positive, is refused rather than
    # subtracted, because subtracting 18 from 24,620 produces a free cash flow that looks plausible and is nonsense.
    if got.get('capex') is not None and got.get('ocf'):
        if got['capex'] > 0 or abs(got['capex']) < abs(got['ocf']) * 0.001:
            why.append('capex (read %s, refused as not a payment)' % got['capex'])
            got['capex'] = None
    # ARITHMETIC SELF-CHECK ON THE BALANCE SHEET. ARCC's text layer prints total assets as 818 563 10 464 while its
    # own two subtotals are 538,042,383 and 280,521,926, which sum to 818,564,309. A statement whose printed total
    # does not equal the sum of the lines above it has a broken extraction, and every other number on the page is
    # suspect - so the code is refused by name instead of being computed from the parts that happened to parse.
    ta = got.get('total_assets')
    nca, ca = got.get('nca'), got.get('ca')
    if ta is not None and nca is not None and ca is not None:
        if abs(ta - (nca + ca)) > 1:
            why.append('balance sheet does not add up (printed total %s, components sum %s)' % (ta, nca + ca))
            got['total_assets'] = None
            ta = None
            # THE WHOLE CODE IS REFUSED, not just the ratio. A text layer that corrupts digits on the balance sheet
            # gives no reason to trust the digits on the cash flow page of the same document. ARCC is the example:
            # its cash flow lines read cleanly and would have produced a free cash flow of 2,108,876,278 from a
            # statement whose total assets are printed as 818,563 against components summing to 818,564,309.
            got['hard_refuse'] = why[-1]
    if ta is None and nca is not None and ca is not None:
        got['total_assets'] = nca + ca
    fcf = None
    if got.get('ocf') is not None and got.get('capex') is not None:
        fcf = got['ocf'] - abs(got['capex'])
    if not got.get('hard_refuse'):
        # A TOTAL THAT COULD ONLY BE READ FROM A MALFORMED LINE REFUSES THE CODE. Where the same label also had a clean
        # row and that is the one used, the statement is readable and the code computes - the difference between ARCC,
        # whose only total-assets row is scrambled, and AMER, whose scrambled rows are elsewhere.
        bad = [k for k in bs_corrupt(text) if k == 'total_assets' and got.get('total_assets') is None]
        if bad:
            got['hard_refuse'] = 'balance sheet digits are corrupted (%s)' % ', '.join(bad)
            why.append(got['hard_refuse'])
    if got.get('hard_refuse'):
        fcf = None
    # A REFUSED CODE CARRIES NO RATIO AT ALL. The check above runs after capital employed has been computed from the
    # printed total, so ABUK was published at -177.52% on a statement this same run had just refused. The null is
    # written here, after the check, which is the only place it can be written safely.
    if got.get('hard_refuse'):
        op = None
        ce = None
    out = {
        'code': code,
        'roce_pct': round(op / ce * 100, 2) if op is not None and ce else None,
        'roce_base_ar': 'رأس المال المستخدم = إجمالي الأصول − الالتزامات المتداولة',
        'roce_numerator_ar': 'الربح التشغيلي قبل الإيرادات التمويلية ومصروفات التمويل',
        'operating_profit': op, 'capital_employed': ce,
        'fcf': fcf,
        'fcf_convention_ar': 'صافي التدفقات النقدية من الأنشطة التشغيلية − مدفوعات اقتناء الأصول الثابتة',
        'lines': {k: got.get(k) for k in got},
        'absent': why,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out['roce_pct'] is not None or fcf is not None else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
