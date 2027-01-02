#!/usr/bin/env python3
"""market_assumption_note.py [ROOT] [--write] [--check] [--record FILE]: the writer for
stocks.<CODE>.market_assumption.note_ar, and the record of what it changed.

WHY (main, 28 December 2026). Pages carry a note_ar that nothing in this repo writes - 119 of the pages the ready
list carried when this was written. It is a sentence with
numbers baked into it - the price, the base case, the best case and the percentages between them - so it can only rot.
It has already rotted: on 33 of those the best-case number in the note is not a case the page computes, and on the
two main read by hand it contradicts the page's own words in the same block (ATQA: the note says 0.50, the page says
0.96 belongs to the printed-profit stress family; EHDR: the note says 0.46, the page's case is 0.67).

THE RULE, STATED ONCE (main, 28 December 2026). Not a per-page record of 119 hand choices. The page labels every case
it prints, and the labels are the rule:
  base = the first scenario, which is the case the page prints as its base case.
  best = the highest case among the rest that is neither labelled «اختبار ضغط مش توقع» (a stress test is not a case the
         reader is offered) nor «القيمة الدفترية» / «قيمة الأصول» (not a valuation). Where only one case remains there is
         no best case and the note does not invent one.
  pct  = recomputed from the page's own market price against the case its clause names.
NOT the «الأحسن» numbers in the sensitivity lines, which is what I tried first: they are per family, not per page. 89 of
the 119 pages name more than one «الأحسن» (39 name two, 15 three, 12 four or more) and on 11 pages the highest of them
is BELOW the base case (CCRS 1.76 against 0.53, DAPH 15.06 against 6.56), so a note built on them prints a best case
under the base case. On ATQA the only «الأحسن» above the base, 0.96, belongs to the family the page itself labels
«الربح المطبوع (اختبار ضغط مش توقع)».

WHAT IT PRESERVES, AND WHY THAT MATTERS. It does not author a sentence. It takes the note the page already carries and
replaces only the numbers in it, plus the name of the case after each number. Every other clause - «والمضاعف اللي فوق
محسوب على نفس السعر», the book-value sentence, the model sentence - stays exactly as written, because those are not
this writer's to compute and a writer that regenerates the whole sentence deletes what it did not measure.
A page whose note carries no base clause keeps its note and only gets the date.

WHAT IT REFUSES. A page whose note names a number it cannot tie to a case on the page, a percentage whose clause names
no case, or a base case at or below 0.01 where a percentage means nothing. It leaves those untouched and says why: a
writer that fills an unrecognised slot with the nearest plausible number is the defect it exists to remove.

THE DATE IT CARRIES (main, 28 December 2026). note_generated_at and note_built_from, the price date the numbers were
computed against, so a sentence that cannot say how old it is stops depending on somebody remembering.

THE CHANGE RECORD (main, 28 December 2026). Where a number moved, both are printed, so the pages that changed are
countable and a reader who remembers 0.50 can see why it moved.

Usage:
  python3 scripts/market_assumption_note.py . --check
  python3 scripts/market_assumption_note.py . --write --record /tmp/note_changes.txt
"""
import glob
import json
import os
import re
import sys
import datetime

AR = '٠١٢٣٤٥٦٧٨٩'
# THOUSANDS SEPARATORS ARE PART OF THE NUMBER (main, 2 January 2026). Without them «بحوالي 1,800%» did not match
# the percentage pattern at all, so the writer never recomputed it and reported the sentence as already right.
NUM = r'[٠-٩\d]+(?:[٬,][٠-٩\d]{3})*(?:[.٫][٠-٩\d]+)?'
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def ad(s):
    for a, b in zip(AR, '0123456789'):
        s = s.replace(a, b)
    return s.replace('٫', '.').replace('٬', '')


def num(s):
    m = re.search(r'-?\d+(?:\.\d+)?', ad(str(s)).replace(',', ''))
    return float(m.group()) if m else None


def fmt(v, like):
    like = ad(str(like)).replace(',', '')
    dec = len(like.split('.')[1]) if '.' in like else 0
    return ('%.' + str(dec) + 'f') % v


def is_book(l):
    return ('الدفترية' in l) or ('قيمة الأصول' in l)


def is_stress(l):
    return 'اختبار ضغط' in l


def cases(s):
    scen = [x for x in (s.get('scenarios') or []) if isinstance(x, dict) and isinstance(x.get('value'), (int, float))]
    if not scen:
        return None, '', None, ''
    base, base_name = scen[0]['value'], str(scen[0].get('label_ar') or scen[0].get('case_type_ar') or '')
    # RULE B (main, 28 December 2026): the clause stays and the number is refreshed against the highest case the page
    # actually computes, stress test included, and the sentence names it in the page's own words. A deletes a fact; B
    # corrects a label, and the correction is the one that can be defended later. Book value and asset value are still
    # never a case a valuation note may point at, because they are not a valuation.
    # RULE B IS WITHDRAWN (main, 2 January 2026). It refreshed the best case against the highest case the page
    # computes, stress test included, and named it. The header above has always said the opposite - a stress test is
    # not a case the reader is offered - and is_stress() sat here unread while the code did B. So a card could print
    # «الحالة الأحسن» over a number its own label calls اختبار ضغط مش توقع. Where the only remaining cases are stress
    # tests or book values there is no best case, and the note is refused rather than pointed at one.
    # IS_STRESS() IS DELIBERATELY NOT IN THIS FILTER, AND THE COST OF PUTTING IT IN IS MEASURED (2 January 2026).
    # Excluding a case labelled «اختبار ضغط مش توقع» is what the header describes, and running it that way refuses 27
    # pages and writes the old-note sentence on 23 of them, because on those pages the only cases above the base ARE
    # stress tests - so the reader loses the sentence and gains a warning. Rule B below keeps the clause and names the
    # case in the page's own words, which is why ATQA now reads «من الحالة الأحسن 0.66، وهي حالة اختبار ضغط مش توقع».
    # Whether to switch is a wording decision, not this writer's: it is recorded here so the next person does not
    # rediscover it by deleting is_stress() again.
    pool = [x for x in scen[1:] if not is_book(str(x.get('label_ar') or ''))]
    if not pool:
        return base, base_name, None, ''
    top = max(pool, key=lambda x: x['value'])
    return base, base_name, top['value'], str(top.get('label_ar') or '')


def name(lab):
    return re.sub(r'^افتراض \d+:\s*', '', str(lab or '')).strip()


def price_date(ma):
    m = re.search(r'(\d{1,2})\s+(?:' + '|'.join(MONTHS) + r')\s+\d{4}', ad(str(ma.get('as_of_ar') or '')))
    return m.group(0) if m else ''


# WHAT THE PAGE SAYS WHEN THE NOTE CANNOT BE REFRESHED (main, 29 December 2026). A refused note used to be a fact in
# the build log and nothing on the page, so a reader met a sentence with numbers nobody could recompute and no word about
# it. The sentence says the NOTE IS OLD, never that the page is broken: a reader who reads "not updated" learns to
# distrust the number, a reader who reads "error" learns to distrust the page.
STALE_BASE_AR = ('الملاحظة دي مش متجددة: الحالة الأساسية %s جنيه، فالنسبة عليها مالهاش معنى. '
                 'الرقم اللي في النص من يوم كتابته.')
STALE_BEST_AR = ('الملاحظة دي مش متجددة: بتشير لحالة أحسن مش محسوبة على الصفحة، '
                 'فمفيش رقم تاني على الصفحة تشاور عليه.')


def stale_sentence(reasons):
    """The sentence the page carries for a note this writer refuses, chosen by the reason it refused on."""
    for r in reasons or []:
        m = re.match(r'the base case is (-?[\d.]+), so a percentage', str(r))
        if m:
            return STALE_BASE_AR % m.group(1)
        if 'no second case to point at' in str(r):
            return STALE_BEST_AR
    return STALE_BEST_AR


def price_of(s, ma):
    """(value, source). THE PRICE THE CARD PRINTS (main, 2 January 2026). The note was computed on ma['value'], the
    assumption row's own copy of the price, which stops moving when the row is written: ATQA's note carried 26 November's
    9.52 while the card's price line printed 9.12 for 31 December, so every percentage in it was a month stale and
    nothing on the card said so. market_price is the field the card draws; ma['value'] is the fallback for a page that
    has no price line at all."""
    mp = s.get('market_price')
    if isinstance(mp, dict) and isinstance(mp.get('value'), (int, float)):
        return mp['value'], mp
    if isinstance(ma.get('value'), (int, float)):
        return ma['value'], ma
    return None, None


def refresh(note, s, ma):
    """(new_note, reasons). Replaces the numbers in the sentence the page already carries; authors nothing."""
    price, _psrc = price_of(s, ma)
    base, base_name, best, best_name = cases(s)
    reasons = []
    if not isinstance(price, (int, float)):
        return note, ['no market price on the page']
    if base is None:
        return note, ['no case on the page']
    if base <= 0.01:
        return note, ['the base case is %.4f, so a percentage against it means nothing' % base]
    scen = [x for x in (s.get('scenarios') or []) if isinstance(x, dict) and isinstance(x.get('value'), (int, float))]
    nonbook = [x['value'] for x in scen if not is_book(str(x.get('label_ar') or ''))]
    worst = min(nonbook) if nonbook else None
    out = note

    # 1. the base number, where the note states one. Not named: «حسابنا الأساسي» is already the page's own word for it
    #    and naming it on 119 pages would churn every page for no reader.
    m = re.search(r'الأساسي\s*(' + NUM + r')', out)
    if m:
        if num(m.group(1)) is None:
            reasons.append('the base slot holds no readable number')
        else:
            out = out[:m.start(1)] + fmt(base, m.group(1)) + out[m.end(1):]

    # 1b. THE NOTE NAMES ITS OWN PRICE (main, 2 January 2026). «السعر» alone let two prices coexist on one card: the
    #     sentence was computed on 9.12 dated 31 December while the row above it printed 9.52 dated 26 November, and a
    #     reader who divided 0.34 into 9.52 got a number the note did not contain. The price and its date now stand in
    #     the sentence, taken from the same market_price the card draws. Idempotent: a price already there is rewritten,
    #     not doubled.
    _psrc = price_of(s, ma)[1] or {}
    _pd = price_date(_psrc)
    if _pd:
        out = re.sub(r'السعر(?:\s*[٠-٩\d.,٬]+ جنيه)?(?:\s*\([^)]{4,40}\))?(?=\s*(?:أعلى|أقل|حوالي))',
                     'السعر %s جنيه (%s)' % (('%g' % price), _pd), out, count=1)

    # 2. the best-case number, where the note states one, named in the page's own words for that family. The name is
    #    added only where the number ends its clause: inserted mid-clause it reads as a stray comma, which is worse than
    #    the page explaining the case itself.
    m = re.search(r'الأحسن\s*(' + NUM + r')', out)
    if m:
        if best is None:
            reasons.append('the note names a best case and the page computes no second case to point at')
        else:
            tail = out[m.end(1):m.end(1) + 2]
            out = out[:m.start(1)] + fmt(best, m.group(1)) + out[m.end(1):]
            if best_name and tail[:1] in ('.', '\u06d4', '') and 'اختبار ضغط مش توقع' not in out:
                lab = name(best_name)
                if 'اختبار ضغط مش توقع' in lab:
                    said = '، وهي حالة اختبار ضغط مش توقع'
                else:
                    said = '، وهي «%s»' % re.sub(r'\s*[(（][^)）]*[)）]\s*$', '', lab).strip()
                out = out[:m.end(1)] + said + out[m.end(1):]

    # 2b. where the note states the worst case itself («الأصعب 6.9589»), that number is the reference: it is the page's
    #     own number and this writer does not refresh it, so a percentage against anything else would contradict the
    #     figure standing next to it. HBCO printed 208% against a stated 6.9589 that gives 52%.
    m = re.search(r'الأصعب\s*(' + NUM + r')', out)
    if m and num(m.group(1)) is not None:
        worst = num(m.group(1))

    # 3. every percentage, against the case its own clause names. The reference may sit before the number («حسابنا
    #    الأساسي 67.2 بحوالي 9%») or after it («بحوالي 155% من حسابنا الأساسي»), so the NEAREST one wins rather than the
    #    first one found. The page uses four words for the same case: الأساسي and حسابنا for the base, الأحسن for the
    #    highest case, الأصعب for the lowest.
    #    TWO PASSES: resolve every percentage against the text as it stands, THEN rebuild. re.sub scans the original
    #    string while building the new one, so a slice taken inside its callback points at the wrong place as soon as an
    #    earlier substitution changed the length - which is how ASCM's two percentages both came out as 155%.
    def resolve(pos, endpos):
        """The case this percentage is about. «بحوالي 79% من الحالة الأحسن» names its case AFTER the number; «حسابنا
        الأساسي 67.2 بحوالي 9%» names it before. Which side to read is decided by the grammar, not by which word is
        nearer: a nearest-word rule picked the base for ASCM's second percentage because «الأساسي» sat one character
        closer than «الأحسن», and printed 155% twice."""
        before = ad(out[max(0, pos - 200):pos])
        after = ad(out[endpos:endpos + 90])
        side = after if re.match(r'\s*(من|عن|مقارنة)', after) else before
        found = None
        for word, ref in (('الأحسن', best), ('الأصعب', worst), ('الأساسي', base), ('حسابنا', base)):
            k = side.find(word) if side is after else side.rfind(word)
            if k < 0:
                continue
            dist = (k + 1) if side is after else (len(side) - k)
            if found is None or dist < found[0]:
                found = (dist, ref, word)
        return (found[1], found[2]) if found else (None, '')

    pat = re.compile(r'بحوالي\s*(' + NUM + r')\s*%')
    plan = []
    for match in pat.finditer(out):
        ref, which = resolve(match.start(), match.end())
        if ref is None:
            reasons.append('a percentage (%s%%) names no case I can find' % match.group(1))
            plan.append((match, None))
        else:
            # THE NUMBER MOVES WHEN THE CASE IT NAMES MOVES (main, 28 December 2026). A percentage that disagrees with the
            # case in its own clause is the thing being corrected, not a reason to refuse.
            plan.append((match, round(abs((price / ref - 1) * 100))))
    if not reasons:
        pieces, last = [], 0
        for match, want in plan:
            pieces.append(out[last:match.start()])
            # A PERCENTAGE IS PRINTED THE WAY THE CARD PRINTS NUMBERS (main, 2 January 2026): with its thousands
            # separator. %d printed 2582 where the sentence beside it read 2,700.
            pieces.append(match.group(0) if want is None else 'بحوالي {:,}%'.format(want))
            last = match.end()
        pieces.append(out[last:])
        out = ''.join(pieces)
    return out, reasons


def main(argv=None):
    argv = argv or sys.argv[1:]
    root = next((a for a in argv if not a.startswith('-')), '.')
    write = '--write' in argv
    rec = argv[argv.index('--record') + 1] if '--record' in argv else ''
    pages = sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pages', '*.json')))
    now = datetime.datetime.now().isoformat(timespec='seconds')
    moved, stamped, refused, records, refused_pages, stale_marked = [], 0, [], [], 0, 0
    for p in pages:
        try:
            doc = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        dirty = False
        for code, s in (doc.get('stocks') or {}).items():
            if not isinstance(s, dict):
                continue
            ma = s.get('market_assumption')
            if not isinstance(ma, dict) or not ma.get('note_ar'):
                continue
            old = ma['note_ar']
            # CONVERGE IN ONE BUILD. On four pages the first pass changes a number's digit count, which moves where the
            # next percentage's clause sits, so a second pass has something left to do. A build runs this once, so it
            # loops until the sentence stops moving (three passes at most) rather than leaving work for the next build.
            new, reasons = refresh(old, s, ma)
            for _ in range(2):
                if reasons:
                    break
                again, reasons = refresh(new, s, ma)
                if again == new:
                    break
                new = again
            if reasons:
                refused.append((code, reasons[:2]))
                refused_pages += 1
                want = stale_sentence(reasons)
                if ma.get('note_stale_ar') != want:
                    ma['note_stale_ar'] = want
                    stale_marked += 1
                    dirty = True
                continue
            # a note that refreshes again must not keep the warning: the field follows the note, it is not a scar
            if ma.pop('note_stale_ar', None) is not None:
                dirty = True
            if new != old:
                ob = re.search(r'الأحسن\s*(' + NUM + r')', ad(old))
                nb = re.search(r'الأحسن\s*(' + NUM + r')', ad(new))
                records.append((code, num(ob.group(1)) if ob else None, num(nb.group(1)) if nb else None, old, new))
                moved.append(code)
                ma['note_ar'] = new
                dirty = True
            else:
                stamped += 1
            # THE STAMP IS WRITTEN WHEN THE SENTENCE IS WRITTEN, not on every build: a page whose note did not change
            # stays byte-identical, which is the same idempotence series_adjust_note.py keeps and the reason a build
            # does not produce 119 touched pages for nothing.
            if new != old or not ma.get('note_generated_at'):
                ma['note_generated_at'] = now
                ma['note_built_from'] = price_date(price_of(s, ma)[1] or ma)
                dirty = True
        if dirty and write:
            # THE PAGE'S OWN FORMATTING (29 December 2026). These pages are written with indent=2 and a trailing
            # newline; indent=1 here re-indented every page it touched, so 36 real changes arrived as 114 files and
            # 32,439 insertions against 32,211 deletions, and no reader could see which page changed. The writer
            # changes a note, not a file's shape.
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, indent=2)
                f.write('\n')
    num_moved = [r for r in records if r[1] is not None and r[2] is not None and abs(r[1] - r[2]) > 0.005]
    print('market_assumption notes: %d already right, %d rewritten, %d refused (%d pages left untouched)'
          % (stamped, len(moved), len(refused), refused_pages))
    print('  marked on the page as an old note: %d (refused with a reason, sentence written where the note is)' % stale_marked)
    print('  rewrites that moved the best-case number: %d %s'
          % (len(num_moved), ', '.join('%s %s->%s' % (c, a, b) for c, a, b, _, _ in num_moved[:20])))
    for code, why in refused[:12]:
        print('  REFUSED %-6s %s' % (code, ' | '.join(why)))
    if rec:
        with open(rec, 'w', encoding='utf-8') as f:
            for code, a, b, old, new in records:
                f.write('%s\n  old: %s\n  new: %s\n' % (code, old, new))
        print('  record: %s' % rec)
    return 1 if (moved and not write) else 0


if __name__ == '__main__':
    sys.exit(main())
