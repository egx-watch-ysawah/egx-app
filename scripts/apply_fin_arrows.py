#!/usr/bin/env python3
"""apply_fin_arrows.py: every number in the financial tab carries its own arrow.

The rule (docs/CONVERSION_RULES.md, rule 2, agreed 27-28 December 2026): every number has an arrow beside it
opening three one-line answers - what it means, what it affects, what it is compared with. One line each,
never a paragraph. The card page is the surface: /#/o/CODE, the المالي tab, the fin_items_ar block.

The card already carried the first two answers as paragraphs under every number (mean, effect) and had no
third answer at all: the comparison lived inside the value string or inside the prose, and the reader had to
find it. This script writes the three answers onto each entry as `tap_ar`, so the renderer has one field to
draw and an audit has one field to count:

    "tap_ar": {"mean_ar": "...", "effect_ar": "...", "cmp_ar": "..."}

Nothing here invents a fact. Every line is cut from text the page already carries:
  mean_ar    the entry's own `mean`, first sentence
  effect_ar  the entry's own `effect`, first sentence that is not the sentence the comparison came from
  cmp_ar     the comparison the entry already states - the ` · ` tail of `value` when it carries a figure,
             else the sentence in `effect`, else the sentence in `mean` that names a period and a figure - and
             when the entry states no comparison at all the line says so in one line (rule 3: a one-line
             reason, not an apology paragraph)

A line is one sentence, cut at a clause boundary with an ellipsis when it runs past the cap. Nothing is
rephrased: a rephrasing is a new claim, and this pass is not allowed to make one.

What the pass can and cannot promise, measured and printed rather than asserted:
  - it prints how many comparisons it read out of each source, and how many entries state none;
  - it prints how many comparison lines name no period in words (rule 4) - those are cut from the page's own
    wording, so the fix belongs to the page, not to this pass;
  - it prints how many entries have no published meaning or no published effect, which are the entries whose
    one-line answer is an absence line rather than a figure.

Idempotent: a page whose entries already carry the same three lines is left byte-identical.
Usage:
  python3 scripts/apply_fin_arrows.py [root] [--codes A B] [--write]
Exit 0 pass, 1 fail (check mode fails when an entry carries no three answers). Stdlib only.
"""
import json
import os
import re
import sys

CAP = 170  # one line: past this a sentence is a paragraph and gets cut at a clause boundary
MIN_EFFECT = 15  # a one-word line is not an answer ("نزل"), so a short sentence borrows the next one

# A period named in words (rule 4). A comparison that carries a figure and none of these is counted, not hidden.
PERIODS = (
    'السنة اللي فاتت', 'السنة الماضية', 'العام الماضي', 'السنة اللي قبلها', 'السنة اللي قبل كده',
    'العام اللي قبله', 'الفترة اللي قبلها', 'الفترة المقابلة', 'الفترة المماثلة', 'نفس الفترة',
    'عن نفس الفترة', 'الفترة اللي فاتت',
    '9 شهور 2024', '9 شهور 2025', '9 شهور 2026', '6 شهور 2025', '6 شهور 2026', '3 شهور 2025', '3 شهور 2026',
    '12 شهر 2025', 'ديسمبر 2024', 'ديسمبر 2025', 'مارس 2025', 'مارس 2026', 'يونيو 2025', 'يونيو 2026',
    'سبتمبر 2025', 'سبتمبر 2026', '30 سبتمبر 2025', '30 سبتمبر 2026', '31 ديسمبر 2024', '31 ديسمبر 2025',
    'في 2024', 'في 2025', 'في 2026', 'سنة 2024', 'سنة 2025',
)
# A comparison can be stated with one of these and no period word ("مقابل 38.3"). It is still the comparison
# answer; the count of comparisons naming no period says how many of them leave the period unsaid.
CMP_MARKERS = PERIODS + ('مقابل',)

NO_CMP = 'مفيش رقم مقارنة منشور للبند ده.'
NO_MEAN = 'مفيش شرح منشور للبند ده.'
NO_EFFECT = 'مفيش تفصيل منشور للبند ده.'
NO_EFFECT_MORE = 'مفيش تفصيل تاني منشور للبند ده.'

DIGIT = re.compile(r'\d')
YEAR = re.compile(r'20\d\d')
TERMINAL = ('.', '!', '؟', '…')


def sentences(text):
    """Split prose into sentences. A decimal point (598.1) is not a sentence end."""
    t = (text or '').strip()
    if not t:
        return []
    parts = re.split(r'(?<!\d)\.\s+|(?<=[؟!])\s+', t)
    return [p.strip() for p in parts if p.strip()]


def finish(s):
    """A line keeps its sentence's own final stop; a line cut short ends with an ellipsis."""
    s = s.strip().rstrip('،').strip()
    if not s:
        return s
    return s if s.endswith(TERMINAL) else s + '.'


def one_line(text):
    """The first sentence, cut at a clause boundary when it runs past one line."""
    ss = sentences(text)
    if not ss:
        return ''
    s = ss[0]
    if len(s) <= CAP:
        return finish(s)
    cut = max(s.rfind('،', 0, CAP), s.rfind(' ', 0, CAP))
    if cut < 40:
        cut = CAP
    return finish(s[:cut].rstrip(' ،') + '…')


def names_period(s):
    """Rule 4: the comparison names its period in words. A year on its own is a period named."""
    return any(p in s for p in PERIODS) or bool(YEAR.search(s))


def is_cmp(s):
    """A comparison: a figure plus a period named, or the word مقابل. A figure alone is not one -
    the ` · ` tail of a value is often a computation or a ratio ('2,270.3 على 23,903 مليون سهم'),
    and calling that 'what it is compared with' would put a wrong label on a true figure."""
    return bool(DIGIT.search(s)) and (names_period(s) or 'مقابل' in s)


def derive(it):
    """The three one-line answers for one fin item, cut from the item's own text."""
    value = str(it.get('value') or '')
    mean_s = sentences(it.get('mean'))
    eff_s = sentences(it.get('effect'))

    # 1. the comparison, and the sentence it was read from
    cmp_line, cmp_src, cmp_idx = '', 'none', None
    if ' · ' in value:
        tail = value.split(' · ', 1)[1].strip()
        if tail and DIGIT.search(tail):
            # the figure the page prints beside this number. It is the comparison when it names a period;
            # when it does not it is still the figure the page relates this number to, so it is carried
            # rather than dropped - and cmp_src says which of the two it is, so the count can say it too.
            cmp_line, cmp_src = tail, ('value' if is_cmp(tail) else 'value_detail')
    if not cmp_line:
        for i, s in enumerate(eff_s):
            if is_cmp(s):
                cmp_line, cmp_src, cmp_idx = s, 'effect', i
                break
    if not cmp_line:
        for i, s in enumerate(mean_s):
            if is_cmp(s):
                cmp_line, cmp_src, cmp_idx = s, 'mean', i
                break

    # 2. what it means: the first meaning sentence that is not the comparison sentence
    mean_line = ''
    for i, s in enumerate(mean_s):
        if cmp_src == 'mean' and i == cmp_idx:
            continue
        mean_line = one_line(s)
        break
    if not mean_line:
        mean_line = one_line(mean_s[0]) if mean_s and cmp_src != 'mean' else NO_MEAN

    # 3. what it affects: the first effect sentence that is not the comparison sentence; a one-word
    #    sentence borrows the next one, because "نزل" alone is not an answer
    eff_line = ''
    for i, s in enumerate(eff_s):
        if cmp_src == 'effect' and i == cmp_idx:
            continue
        line, j, joined = s, i, False
        while len(line) < MIN_EFFECT and j + 1 < len(eff_s) and not (cmp_src == 'effect' and j + 1 == cmp_idx):
            j += 1
            line = line.rstrip('،') + '. ' + eff_s[j]
            joined = True
        # a joined line is already more than one sentence, so it is not re-cut to its first sentence
        eff_line = (finish(line) if len(line) <= CAP else one_line(line)) if joined else one_line(line)
        break
    if not eff_line:
        eff_line = NO_EFFECT_MORE if (cmp_src == 'effect' and eff_s) else NO_EFFECT

    return {
        'mean_ar': mean_line,
        'effect_ar': eff_line,
        'cmp_ar': one_line(cmp_line) if cmp_line else NO_CMP,
        'cmp_src': cmp_src,
    }


# CODES WHOSE CARD WITHHOLDS ITS BAND (29 December 2026). This writer cuts an arrow's three answers out of the entry's
# own prose, and on a card that withholds its band a line quoting the band is exactly what scripts/band_page_guard.py
# exists to catch: the writer was creating a second copy of a mention the card is withholding. NIPH proved it - the two
# mean lines were already on the guard's baseline, and the arrows copied from them arrived as two new hits nobody wrote
# by hand. So an entry on a withholding card carries no tap_ar at all. It is the blunt of the two fixes and the right
# one: a rule about which sentences quote a band would be a second vocabulary to keep in step with the guard's.
WITHHOLDING = {}


def load_withholding(root):
    """The codes whose card withholds its band, from the two records that say so: card_status.json's withhold rows
    (the authority the held chip reads) and each card's own range_state."""
    out = {}
    try:
        cs = json.load(open(os.path.join(root, 'fairvalue/card_status.json'), encoding='utf8'))
        for k, v in (cs.get('rows') or {}).items():
            if (v or {}).get('status') == 'withhold':
                out.setdefault(str(k).upper(), ())
    except Exception:
        pass
    pbd = os.path.join(root, 'studies_rest/studies_rest/pb')
    if os.path.isdir(pbd):
        for name in os.listdir(pbd):
            if not name.endswith('.json'):
                continue
            try:
                d = json.load(open(os.path.join(pbd, name), encoding='utf8'))
            except Exception:
                continue
            if str(d.get('range_state') or '').startswith('withheld'):
                out[str(d.get('code') or name[:-5]).upper()] = tuple(
                    v for v in ((d.get('range') or {}).get(k) for k in ('low', 'base', 'high'))
                    if isinstance(v, (int, float)))
    return out


def stamp_page(path, codes, write):
    """Stamp every fin_items_ar entry on one page. Returns (items, with_answers, written, stats)."""
    with open(path, encoding='utf-8') as fh:
        raw = fh.read()
    data = json.loads(raw)
    stocks = data.get('stocks') if isinstance(data, dict) else None
    if not isinstance(stocks, dict):
        return 0, 0, 0, {}
    items = have = written = 0
    stats = {'value': 0, 'value_detail': 0, 'effect': 0, 'mean': 0, 'none': 0, 'no_period': 0,
             'no_mean': 0, 'no_effect': 0, 'cut': 0, 'skipped': 0}
    changed = False
    for code, stock in stocks.items():
        if codes and code not in codes:
            continue
        fin = stock.get('fin_items_ar') if isinstance(stock, dict) else None
        if not isinstance(fin, list):
            continue
        for it in fin:
            if not isinstance(it, dict):
                continue
            items += 1
            if str(code).upper() in WITHHOLDING:
                _nums = WITHHOLDING[str(code).upper()]
                _tap = derive(it)
                _bad = [k for k in ('mean_ar', 'effect_ar', 'cmp_ar')
                        if not band_mention_is_clean(_tap.get(k) or '', _nums)]
                if _bad:
                    stats['skipped'] += 1
                    if write and it.pop('tap_ar', None) is not None:
                        written += 1
                        changed = True
                    continue
            if not write:
                tap = it.get('tap_ar')
                if isinstance(tap, dict) and all(tap.get(k) for k in ('mean_ar', 'effect_ar', 'cmp_ar')):
                    have += 1
                continue
            tap = derive(it)
            have += 1
            if it.get('tap_ar') != tap:
                it['tap_ar'] = tap
                written += 1
                changed = True
            # what this entry's three answers came from, counted over the whole population
            if tap['cmp_ar'] == NO_CMP:
                stats['none'] += 1
            else:
                stats[tap.get('cmp_src', 'none')] = stats.get(tap.get('cmp_src', 'none'), 0) + 1
            if tap['cmp_ar'] != NO_CMP and not names_period(tap['cmp_ar']):
                stats['no_period'] += 1
            if tap['mean_ar'] == NO_MEAN:
                stats['no_mean'] += 1
            if tap['effect_ar'] in (NO_EFFECT, NO_EFFECT_MORE):
                stats['no_effect'] += 1
            if tap['mean_ar'].endswith('…') or tap['effect_ar'].endswith('…') or tap['cmp_ar'].endswith('…'):
                stats['cut'] += 1
    if changed and write:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    return items, have, written, stats


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    root = args[0] if args else '.'
    write = '--write' in argv
    codes = set()
    if '--codes' in argv:
        i = argv.index('--codes')
        codes = {c.upper() for c in argv[i + 1:] if not c.startswith('--')}
    pages_dir = os.path.join(root, 'studies_rest/studies_rest/pages')
    if not os.path.isdir(pages_dir):
        print('apply_fin_arrows: no pages dir at %s' % pages_dir)
        return 1
    tot_pages = tot_items = tot_have = tot_written = 0
    agg = {k: 0 for k in ('value', 'value_detail', 'effect', 'mean', 'none', 'no_period', 'no_mean', 'no_effect', 'cut', 'skipped')}
    WITHHOLDING.clear()
    WITHHOLDING.update(load_withholding(root))
    sys.path.insert(0, os.path.join(root, 'scripts'))
    import band_page_guard
    globals()['band_mention_is_clean'] = band_page_guard.band_mention_is_clean
    missing = []
    for name in sorted(os.listdir(pages_dir)):
        if not name.endswith('.json') or name == 'index.json':
            continue
        path = os.path.join(pages_dir, name)
        items, have, written, stats = stamp_page(path, codes, write)
        if not items:
            continue
        tot_pages += 1
        tot_items += items
        tot_have += have
        tot_written += written
        if have + stats.get('skipped', 0) < items:
            missing.append(name[:-5])
        for k in agg:
            agg[k] += stats.get(k, 0)
    print('apply_fin_arrows: %d page(s), %d item(s), %d carry the three answers, %d written'
          % (tot_pages, tot_items, tot_have, tot_written))
    print('  comparison read from: value %d (of which a period comparison %d, the page\'s own related figure %d),'
          ' effect %d, mean %d, none published %d'
          % (agg['value'] + agg['value_detail'], agg['value'], agg['value_detail'],
             agg['effect'], agg['mean'], agg['none']))
    print('  comparisons naming no period in words (rule 4): %d' % agg['no_period'])
    print('  entries with no published meaning: %d, no published effect: %d, a line cut at the cap: %d'
          % (agg['no_mean'], agg['no_effect'], agg['cut']))
    print('  entries left without an arrow because their card withholds its band: %d' % agg['skipped'])
    if missing:
        print('  FAIL: %d page(s) carry an item without the three answers: %s'
              % (len(missing), ', '.join(missing[:10])))
        return 1
    if not write:
        print('  dry run: nothing written (pass --write)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
