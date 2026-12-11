#!/usr/bin/env python3
"""Remove every relative word that claims 'today' from a figure that carries its own date.

Why: a page told the reader «أذون الخزانة لسنة النهارده 26.35%» while the same page
dated the T-bill curve to 6 December 2026, five days earlier. A relative word on a
dated third-party figure is a false statement about time, not a style choice.

Two shapes are fixed differently:
  * the sentence already states the figure's date (an auction date, a central-bank
    month, a statements date): the relative word is dropped and the date stays.
  * the sentence does not state the date (the T-bill curve strings): the curve's own
    date is written in, taken from studies_rest/studies_rest/pb/<CODE>.json curve_date.

Session-relative template strings ("including today's session") become "آخر جلسة",
which is true on any day the reader opens the page.

Run with --check to count without writing.
"""
import glob
import json
import re
import sys

CURVE_DATE_AR = '6 ديسمبر 2026'  # studies_rest/studies_rest/pb/*.json -> curve_date 2026-12-06
CURVE_NOTE = 'أرقام ' + CURVE_DATE_AR

# (regex, replacement, why)
RULES = [
    # T-bill curve strings: no date in the sentence, so write the curve's date in.
    (r'أذون سنة النهارده\s*([0-9][0-9.,]*%)',
     r'أذون سنة \1 (' + CURVE_NOTE + ')', 'T-bill: date written in from curve_date'),
    (r'أذون سنة النهارده',
     'أذون سنة، ' + CURVE_NOTE, 'T-bill label: date written in from curve_date'),
    (r'أذون الخزانة لسنة النهارده\s*([0-9][0-9.,]*%)',
     r'أذون الخزانة لسنة \1 (' + CURVE_NOTE + ')', 'T-bill: date written in from curve_date'),
    (r'أذون الخزانة لسنة النهارده',
     'أذون الخزانة لسنة، ' + CURVE_NOTE, 'T-bill label: date written in from curve_date'),
    (r'\(النهارده\)', '(' + CURVE_NOTE + ')', 'bare (النهارده) after a T-bill figure'),

    # Bond yield / inflation: the auction date or central-bank month is in the same
    # sentence, so the relative word goes and the date stays.
    ('فايدة السندات النهارده', 'فايدة السندات', 'auction date already in the sentence'),
    ('التضخم الحضري النهارده', 'التضخم الحضري', 'central-bank month already in the sentence'),
    ('% النهارده لحوالي', '% لحوالي', 'the % is the starting point of the path, not today'),

    # Figures whose date is stated on the same page elsewhere.
    ('العائد على الدفاتر النهارده', 'العائد على الدفاتر', 'statements date stated on the page'),
    ('لأن السعر النهارده على الأسهم', 'لأن السعر على الأسهم', 'price is the session close, dated on the page'),

    # Session-relative templates: "today's session" is only true during a session.
    ('شامل جلسة النهارده)', 'شامل جلسة آخر يوم)', 'session template'),
    ('شامل النهارده)', 'شامل آخر جلسة)', 'session template'),
    ('فتح النهارده', 'فتح آخر جلسة', 'session template'),
    ('سعر النهارده بـ X%', 'آخر إقفال بـ X%', 'session template'),
    # UNIP run-rate sentences: the figures come from the 30 September statements,
    # and two of them also carried the banned "number + مرة" shape.
    ('147.7 مليون لسنة كاملة النهارده)', '147.7 مليون لسنة كاملة)', 'run-rate, statements dated on the page'),
    ('التكلفة النهارده حوالي 23.5%', 'التكلفة على أرقام آخر قوائم حوالي 23.5%', 'cost of debt comes from the statements'),
    ('الشركة النهارده مش بتجيب نقدية', 'الشركة في آخر قوائم مش بتجيب نقدية', 'present state comes from the statements'),
    ('(أعلى من 2 مرة النهارده 0.0068)', '(مكرر حوالي 2.1 عن 0.0068)', 'banned number+مرة, and today claim'),
    ('(حوالي 2.1 مرة النهارده 0.0068)', '(مكرر حوالي 2.1 عن 0.0068)', 'banned number+مرة, and today claim'),
    ('(حوالي 7 مرات)', '(مكرر حوالي 7)', 'banned number+مرات'),
    ('عائد ثابت من النهارده', 'عائد ثابت من أول السنة الأولى', 'path start, not today'),
    # The market's multiple is computed at a close, so it is dated rather than "now".
    ('السوق دلوقتي بيدفع حوالي 6.4 مرة', 'السوق بيدفع حوالي 6.4 مرة على إقفال 26 نوفمبر 2026', 'multiple dated to its close'),
    ('السوق دلوقتي بيدفع حوالي 14.8 مرة', 'السوق بيدفع حوالي 14.8 مرة على إقفال 26 نوفمبر 2026', 'multiple dated to its close'),
    ('السوق دلوقتي بيدفع حوالي 17.6 مرة', 'السوق بيدفع حوالي 17.6 مرة على إقفال 26 نوفمبر 2026', 'multiple dated to its close'),
]

REGEX_RULES = {r[0] for r in RULES[:5]}

GLOBS = [
    'studies_rest/studies_rest/pages/*.json',
    'studies_rest/studies_rest/*.json',
    'ui2026/*.json',
]
CODE_FILES = [
    # term description: the bar shows the year's low and high, not today's
    ('ui2026/ExplainLists.ts', 'بين أقل وأعلى سعر النهارده', 'بين أقل وأعلى سعر في السنة'),
]


def main(check):
    total = 0
    per_rule = {i: 0 for i in range(len(RULES))}
    touched = []
    for g in GLOBS:
        for path in sorted(glob.glob(g)):
            try:
                text = open(path, encoding='utf-8').read()
            except Exception:
                continue
            new = text
            hits = 0
            for i, (pat, rep, _why) in enumerate(RULES):
                rx = pat if pat in REGEX_RULES else re.escape(pat)
                new, n = re.subn(rx, rep, new)
                if n:
                    per_rule[i] += n
                    hits += n
            if hits:
                total += hits
                touched.append((path, hits))
                if not check:
                    json.loads(new)  # refuse to write a file that stops being valid JSON
                    open(path, 'w', encoding='utf-8').write(new)
    # Scenario label: the bracket names the rate, not the date. Pages that carry a
    # rate_explain_ar sentence dating the curve above the scenarios keep the short
    # label; the two that do not carry the date in the label itself.
    LAB = '(أذون سنة، أرقام 6 ديسمبر 2026)'
    for path in sorted(glob.glob('studies_rest/studies_rest/pages/*.json')):
        try:
            text = open(path, encoding='utf-8').read()
        except Exception:
            continue
        if LAB not in text:
            continue
        page = json.loads(text)['stocks']
        has_intro = '6 ديسمبر 2026' in (page[list(page)[0]].get('rate_explain_ar') or '')
        new = text.replace(LAB, '(أذون سنة)' if has_intro else '(أذون سنة، 6 ديسمبر 2026)')
        total += text.count(LAB)
        touched.append((path, text.count(LAB)))
        if not check:
            json.loads(new)
            open(path, 'w', encoding='utf-8').write(new)

    for path, old, new in CODE_FILES:
        try:
            text = open(path, encoding='utf-8').read()
        except Exception:
            continue
        if old in text:
            n = text.count(old)
            total += n
            touched.append((path, n))
            if not check:
                open(path, 'w', encoding='utf-8').write(text.replace(old, new))
    print(('CHECK: ' if check else 'FIXED: ') + str(total) + ' strings in ' + str(len(touched)) + ' files')
    for i, (_p, _r, why) in enumerate(RULES):
        if per_rule[i]:
            print('  %4d  %s' % (per_rule[i], why))
    for path, hits in touched:
        print('  %-58s %d' % (path, hits))
    # anything left that still claims today next to a figure
    left = []
    for g in GLOBS:
        for path in sorted(glob.glob(g)):
            try:
                t = open(path, encoding='utf-8').read()
            except Exception:
                continue
            for m in re.finditer(r'(?<![\u0621-\u064A])(النهارده|النهاردة)(?![\u0621-\u064A])', t):
                left.append((path, t[max(0, m.start() - 60):m.end() + 60]))
    print('residual النهارده in data files: ' + str(len(left)))
    for path, ctx in left[:20]:
        print('  ' + path + ' | ' + ctx.replace('\n', ' '))


if __name__ == '__main__':
    main('--check' in sys.argv)
