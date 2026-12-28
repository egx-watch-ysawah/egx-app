"""A price written in Arabic-Indic digits must survive price_sync whole, not half converted.

«السعر ٢٫٨٦ جنيه» is a price of 2.86 written the way Arabic prose often writes it. On 28 December 2026 the pass read
it as 2.0 - «٢» matched, «٫» ended the number because it is U+066B and not in [\\d,.] - and the rewrite put the ASCII
price in front of the rest of the run: «السعر 2.87٫٨٦ جنيه». The figure was half converted and the sentence said a
price nobody wrote.

What this test pins, and what it refuses:
  1. the run is read whole, so the card's text price T is 2.86 and not 2.0;
  2. the run is replaced whole - the sentence ends up «السعر 2.87 جنيه» with nothing left of «٫٨٦»;
  3. every OTHER Arabic-Indic run in the sentence is byte-identical to what it was: the writer fixes the figure it
     owns and does not normalise the card's prose;
  4. a percent written in Arabic-Indic digits is recomputed whole too;
  5. an ASCII card behaves exactly as before (the widening must not change the common path);
  6. the thousands separator «٬» is part of the number: «٢٬٥٠٠» is 2500, not 2.

Usage: python3 test_price_arabic_digits.py
"""
import os, sys, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import price_sync as ps  # noqa: E402

fails = []


def t(name, ok, x=None):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  %r' % (x,)))
    if not ok:
        fails.append(name)


def card(headline, price=2.87, low=2.5, high=2.9):
    return {'code': 'TEST', 'price': price, 'range': {'low': low, 'base': 2.7, 'high': high},
            'headline_ar': headline, 'lines_ar': []}


AR = '٠١٢٣٤٥٦٧٨٩٫٬'


def ar_runs(s):
    """every maximal run of Arabic-Indic digits and separators, in order"""
    out, cur = [], ''
    for ch in s:
        if ch in AR:
            cur += ch
        elif cur:
            out.append(cur)
            cur = ''
    if cur:
        out.append(cur)
    return out


# 1 and 2. the price run, read and written whole
d = card('السعر ٢٫٨٦ جنيه، والقيمة الدفترية ١٫٥ جنيه للسهم')
claims, problems, T = ps.scan(d, {})
t('the card\'s text price reads as 2.86, not 2.0', T == 2.86, T)
t('the price claim is the whole run «٢٫٨٦»', any(c.get('lit') == '٢٫٨٦' for c in claims),
  [c.get('lit') for c in claims])
t('no claim is made against the first digit alone', not any(c.get('lit') == '٢' for c in claims),
  [c.get('lit') for c in claims])
d = card('السعر ٢٫٨٦ جنيه، والقيمة الدفترية ١٫٥ جنيه للسهم')
changed, problems, T = ps.sync_card(d, {}, 'TEST', 2.86)
t('no problems raised', not problems, problems)
t('the sentence reads «السعر 2.87 جنيه»', d['headline_ar'].startswith('السعر 2.87 جنيه'), d['headline_ar'])
t('nothing is left of the old run («٫٨٦» is gone)', '٫٨٦' not in d['headline_ar'], d['headline_ar'])

# 3. the other runs are untouched, byte for byte
t('the other Arabic-Indic run is byte-identical', 'القيمة الدفترية ١٫٥ جنيه' in d['headline_ar'], d['headline_ar'])
t('exactly one Arabic-Indic run survives, and it is the one that was never a price',
  ar_runs(d['headline_ar']) == ['١٫٥'], ar_runs(d['headline_ar']))
# and on a sentence with several untouched runs, none of them moves
d = card('السعر ٢٫٨٦ جنيه، القيمة الدفترية ١٫٥ جنيه للسهم، ومكرر الربحية ٤٫٢ مرة عند سعر ١٢ جنيه')
before = ar_runs(d['headline_ar'])
d2 = card('السعر ٢٫٨٦ جنيه، القيمة الدفترية ١٫٥ جنيه للسهم، ومكرر الربحية ٤٫٢ مرة عند سعر ١٢ جنيه')
ps.sync_card(d2, {}, 'TEST', 2.86)
after = ar_runs(d2['headline_ar'])
t('the run that was the price is the only one that changed',
  after == [r for r in before if r != '٢٫٨٦'], (before, after, d2['headline_ar']))

# 4. a percent in Arabic-Indic digits is recomputed whole: 2.87 / 1.5 = 191.3%
d = card('السعر ٢٫٨٦ جنيه والقيمة الدفترية ١٫٥ جنيه للسهم. السعر بيساوي حوالي ١٩٠٫٧% من القيمة الدفترية.')
ps.sync_card(d, {}, 'TEST', 2.86)
t('the Arabic-Indic percent is rewritten whole, not half',
  '191.3%' in d['headline_ar'] and '٫٧%' not in d['headline_ar'], d['headline_ar'])

# 5. the ASCII path is unchanged
d = card('السعر 2.86 جنيه، والقيمة الدفترية 1.5 جنيه للسهم')
claims, problems, T = ps.scan(d, {})
t('an ASCII card still reads its text price', T == 2.86, T)
d = card('السعر 2.86 جنيه، والقيمة الدفترية 1.5 جنيه للسهم')
ps.sync_card(d, {}, 'TEST', 2.86)
t('an ASCII card still rewrites to 2.87', d['headline_ar'].startswith('السعر 2.87 جنيه'), d['headline_ar'])

# 6. the thousands separator is part of the number
t('«٢٬٥٠٠» is 2500', ps.num('٢٬٥٠٠') == 2500, ps.num('٢٬٥٠٠'))
t('«١٫٥» is 1.5', ps.num('١٫٥') == 1.5, ps.num('١٫٥'))
t('an ASCII figure still reads as before', ps.num('1,234.5') == 1234.5, ps.num('1,234.5'))

# 7. idempotence: a second pass changes nothing
d = card('السعر ٢٫٨٦ جنيه، والقيمة الدفترية ١٫٥ جنيه للسهم')
ps.sync_card(d, {}, 'TEST', 2.86)
once = d['headline_ar']
again, _p, _T = ps.sync_card(d, {}, 'TEST', 2.87)
t('a second pass is a no-op', d['headline_ar'] == once and not again, (once, d['headline_ar'], again))

print()
if fails:
    print('FAILED %d of %d' % (len(fails), len(fails) + 13 + 1))
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
print('all checks passed')
