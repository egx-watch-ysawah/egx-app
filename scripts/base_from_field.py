#!/usr/bin/env python3
# one-off: moved six range bases from the card's prose to a structured field with the statement's own date, run once by
# hand on 30 December 2026 (ACGC ALUM COPR COSG ELEC ENGC), and not wired to any workflow. It is kept because the rule
# it applies - the field must be the base within half a printed unit, or the code is refused and left on its prose base -
# is the check that made the conversion safe, and the next conversion should use it rather than re-derive it.
"""base_from_field.py ROOT [CODE ...]: take a range's base date from the statement's own date, and name the field it
came from, instead of the date the prose was read.

WHY (main, 30 December 2026). Twenty-five codes take their base out of the Arabic card prose - base_source
"text:lines_ar[0]" or "text:basis" - so a published range depends on the wording and the ordering of a sentence rather
than on a field. The date is wrong with it: HRHO's base_date is 2026-11-26, which is the day the number was read, while
the statements it came from are dated 30 September 2026, so the field tells a reader the number is two weeks old when
the statement is two and a half months old.

WHAT IT DOES. For each code it reads the page's own structured book value (book_value.value) and the statement date it
carries (book_value.as_of_ar, an Arabic date), and writes those two facts onto the range: base_source names the field,
base_date becomes the statement's date.

WHAT IT REFUSES. It does not move a base. The structured field is printed to two decimals, so on a code whose base
carries four it is the same number rounded; the script checks that the field equals the base within half a printed unit
and refuses the code if it does not, because a base that moves is a finding, not a result. A code whose page carries no
book_value at all is refused by name and keeps its prose base, rather than being given a number from somewhere else to
close a count.

Usage: python3 scripts/base_from_field.py . --check
       python3 scripts/base_from_field.py . --write CODE [CODE ...]
"""
import json
import os
import re
import sys

MONTH = {'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'ابريل': 4, 'مايو': 5, 'يونيو': 6, 'يوليو': 7,
         'أغسطس': 8, 'اغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10, 'اكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12}
MONTHS = list(MONTH)
AR = '٠١٢٣٤٥٦٧٨٩'


def western(s):
    return ''.join(str(AR.index(c)) if c in AR else c for c in str(s))


def ar_date(text):
    """'بتاريخ 30 سبتمبر 2026' -> '2026-09-30'. None when the sentence carries no full date."""
    s = western(text)
    m = re.search(r'(\d{1,2})\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})', s)
    if not m:
        return None
    d, mon, y = int(m.group(1)), MONTH[m.group(2)], int(m.group(3))
    return '%04d-%02d-%02d' % (y, mon, d)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def dump(p, d):
    # ranges.json IS MINIFIED BY EVERY OTHER WRITER (ranges_reprice, band_guard_below, slim_regen), and this one wrote
    # it with indent=1: 145,662 bytes on one line became 190,037 on 8,392, and the publisher had to minify 0006 by
    # hand before it could land. The style of the file belongs to the file, not to the writer that touched it.
    if os.path.basename(p) == 'ranges.json':
        with open(p, 'w', encoding='utf-8') as f:
            f.write(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n')
        return
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write('\n')


def main(argv):
    root = next((a for a in argv if not a.startswith('-')), '.')
    write = '--write' in argv
    only = [a for a in argv[1:] if not a.startswith('-')] if len(argv) > 1 else []
    inp_p = os.path.join(root, 'fairvalue', 'inputs.json')
    rng_p = os.path.join(root, 'fairvalue', 'ranges.json')
    inp, rng = load(inp_p), load(rng_p)
    irows, rrows = inp.get('rows') or {}, rng.get('rows') or {}

    fixed, refused, moved = [], [], []
    for code in (only or sorted(irows)):
        i = irows.get(code)
        if not i or str(i.get('base_source') or '')[:5] not in ('text:',):
            continue                       # already a field, or not a prose base: not this script's business
        page = os.path.join(root, 'studies_rest', 'studies_rest', 'pages', '%s.json' % code)
        if not os.path.exists(page):
            refused.append((code, 'no page')); continue
        doc = load(page)
        s = (list((doc.get('stocks') or {}).values()) or [{}])[0]
        bv = s.get('book_value') or {}
        val, when = bv.get('value'), ar_date(bv.get('as_of_ar') or '')
        if not isinstance(val, (int, float)) or not when:
            refused.append((code, 'the page carries no structured book value with a statement date')); continue
        base = i.get('base')
        if not isinstance(base, (int, float)):
            refused.append((code, 'the row carries no base')); continue
        # the field is printed to its own precision: equal within half a printed unit, or it is not the same number
        dp = len(str(val).split('.')[1]) if '.' in str(val) else 0
        if abs(val - base) > 0.5 * 10 ** (-dp) * 1.001 + 1e-9:
            refused.append((code, 'the field %.6g is not the base %.6g within its printed rounding' % (val, base))); continue
        if str(i.get('base_date') or '') == when and str(i.get('base_source') or '').startswith('field:'):
            continue                        # already done
        moved.append((code, i.get('base_source'), i.get('base_date'), 'field:book_value.value', when, base, val))
        if write:
            for row in (i, rrows.get(code) or {}):
                if not row:
                    continue
                row['base_source'] = 'field:book_value.value'
                row['base_date'] = when
                row['base_field_note'] = ('the field is printed to %d dp (%s); the base keeps the statement read\'s precision'
                                          % (dp, val))
    if write and moved:
        dump(inp_p, inp); dump(rng_p, rng)
    print('base from field: %d code(s) moved, %d refused' % (len(moved), len(refused)))
    for c, src0, d0, src1, d1, base, val in moved:
        print('  %-6s %s -> %s   date %s -> %s   base %.6g unchanged (field %.6g)' % (c, src0, src1, d0, d1, base, val))
    for c, why in refused:
        print('  REFUSED %-6s %s' % (c, why))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
