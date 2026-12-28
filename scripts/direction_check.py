#!/usr/bin/env python3
"""direction_check.py ROOT [--json]

THE WORD AGAINST THE MARKER. Every numeric check in this tree compares numbers with numbers, so a card can
print a price that sits INSIDE its own range and still say «أقل من النطاق» above it, with every figure on the
card arithmetically correct. VLMRA did exactly that on 23 December 2026: the price line read 24.28 and the
headline read «السعر 23.70 أقل من النطاق التقريبي (23.98 إلى 32.02) بحالي 1.2%». price_check saw two prices in
one card; nothing looked at the word. That is this check's whole subject.

Part 1 - the word against the marker. For every card, the marker is computed from the card's OWN price and
OWN range (above / below / inside), then every sentence the reader sees is read for a direction phrase and
compared with it. A sentence naming a direction the marker contradicts is a finding, printed with the sentence.

Part 2 - the branches nothing has counted. A templated row carries one branch per marker ({{if:marker=...}}),
and the branch that prints today is chosen by the card's current marker. This counts the rows that carry such a
branch and the rows whose branch was built at a marker the card no longer carries, which is the row where the
sentence and the card can part company.

Excluded, counted, never silently passed: a counterfactual sentence («من غير الخصم», «بدون الخصم», «لو ...»,
«سيناريو») states a direction about a range the card is not printing, so it is not a claim about this marker.
A card with no range makes no direction claim and is counted as no_range, not as a pass.

  python3 scripts/direction_check.py .            # report, exit 1 on any finding
  python3 scripts/direction_check.py . --json     # machine readable
"""
import glob
import json
import os
import sys

FIELDS = ('headline_ar', 'method_ar', 'confidence_ar')
LIST_FIELDS = ('lines_ar',)

# A direction phrase, and the marker it asserts. Order matters: the longer, more specific phrase first, so
# «أقل من الطرف الأدنى» is read as below rather than as a bare «أقل من».
WORDS = [
    ('أقل من الطرف الأدنى', 'below'),
    ('تحت الطرف الأدنى', 'below'),
    ('أقل من النطاق', 'below'),
    ('تحت النطاق', 'below'),
    ('أسفل النطاق', 'below'),
    ('فوق الطرف الأعلى', 'above'),
    ('أعلى من الطرف الأعلى', 'above'),
    ('فوق النطاق', 'above'),
    ('أعلى من النطاق', 'above'),
    ('جوه النطاق', 'inside'),
    ('داخل النطاق', 'inside'),
]
# A phrase is only a claim about THIS card when the sentence is about the share price: «في النطاق» alone is how
# these cards say "the middle of the range applied to EPS", and «2.36 مرة فوق النطاق» is a peer's multiple, not
# this price. So a claim needs the price named in the sentence, and needs to stand on its own - not negated, not
# attached to a multiple, not the middle-of-range phrase.
PRICE_WORDS = ('السعر', 'سعر السهم', 'سعر الورقة', 'إقفال', 'الاقفال')
NOT_A_CLAIM = ('مش ', 'ولا ', 'غير ', 'مرة ', 'الأوسط', 'الاوسط')
COUNTERFACTUAL = ('من غير الخصم', 'بدون الخصم', 'بدون ', 'لو ', 'لو اتحسبت', 'سيناريو', 'افتراض', 'حساسية',
                  'على أساس', 'يبقى', 'حساب تاني')


def marker_of(d):
    """The marker the card's own numbers give. None when the card prints no range: no range, no claim."""
    r = d.get('range') or {}
    try:
        lo, hi, p = float(r.get('low')), float(r.get('high')), float(d.get('price'))
    except (TypeError, ValueError):
        return None
    if not (lo and hi):
        return None
    return 'above' if p > hi else 'below' if p < lo else 'inside'


# Only phrases that place the price against a RANGE count as a direction claim. Bare فوق/تحت/أعلى/أقل appear in
# "أعلى سعر" and "فوق المتوسط" and would have made this counter 210 sentences wide on the first run - a number
# that large is not a finding, it is the wrong question.
DIRECTION_WORDS = ['فوق النطاق', 'تحت النطاق', 'جوه النطاق', 'داخل النطاق', 'أعلى من النطاق', 'أقل من النطاق']


def claims(sentence):
    """Every direction the sentence asserts about the share price, in the order the phrases appear, without
    double-counting a longer phrase's shorter tail and without reading a negated or multiple-attached phrase as a
    claim."""
    if not any(w in sentence for w in PRICE_WORDS):
        return []
    found, taken = [], []
    for phrase, m in WORDS:
        start = 0
        while True:
            i = sentence.find(phrase, start)
            if i < 0:
                break
            before = sentence[max(0, i - 18):i]
            if not any(a <= i < b for a, b in taken) and not any(n in before for n in NOT_A_CLAIM):
                found.append((i, m))
                taken.append((i, i + len(phrase)))
            start = i + 1
    return [m for _, m in sorted(found)]


def run(root):
    findings, excluded, no_range = [], [], []
    unread = []   # a sentence that names a direction and yielded no claim: in neither figure until now
    read = [0, 0]   # sentences with a direction claim, claims read: a clean report has to show it looked
    cards = 0
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
        code = os.path.basename(p)[:-5]
        d = json.load(open(p, encoding='utf-8'))
        cards += 1
        m = marker_of(d)
        if m is None:
            no_range.append(code)
            continue
        for f in FIELDS:
            s = d.get(f)
            if isinstance(s, str) and s:
                _read(code, f, None, s, m, findings, excluded, read, unread)
        for f in LIST_FIELDS:
            for i, s in enumerate(d.get(f) or []):
                if isinstance(s, str) and s:
                    _read(code, f, i, s, m, findings, excluded, read, unread)
    # Part 2: the marker branches in the templates.
    T = json.load(open(os.path.join(root, 'fairvalue/card_templates.json'), encoding='utf-8'))
    branch_rows, other_marker, branch_sentences = 0, [], 0
    for code, row in (T.get('rows') or {}).items():
        has_branch = False
        for k, v in (row.get('fields') or {}).items():
            for s in (v if isinstance(v, list) else [v]):
                if isinstance(s, str) and 'marker=' in s:
                    has_branch = True
                    branch_sentences += s.count('{{if:marker=')
        if has_branch:
            branch_rows += 1
            try:
                d = json.load(open(os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json'), encoding='utf-8'))
                cur = marker_of(d)
            except Exception:
                cur = None
            if cur is not None and row.get('marker_at_template') not in (None, cur):
                other_marker.append({'code': code, 'built_at': row.get('marker_at_template'), 'now': cur})
    return {'cards': cards, 'findings': findings, 'excluded': excluded, 'no_range': no_range,
            'claim_sentences': read[0], 'claims': read[1], 'unread': unread,
            'branch_rows': branch_rows, 'branch_sentences': branch_sentences,
            'built_at_other_marker': other_marker}


def _read(code, field, index, sentence, marker, findings, excluded, read, unread):
    if any(c in sentence for c in COUNTERFACTUAL):
        excluded.append({'code': code, 'field': field, 'index': index})
        return
    got = claims(sentence)
    if not got:
        # A DIRECTION WORD WITH NO CLAIM IS UNREAD, NOT CLEAN (main, 28 December 2026). This sentence used to be in
        # neither figure: not a claim read, not a finding - so a check that reported its population was reporting one
        # it had not examined. It is counted by name now, with the words it used.
        hit = [w for w in DIRECTION_WORDS if w in sentence]
        if hit:
            unread.append({'code': code, 'field': field, 'index': index, 'words': hit, 'sentence': sentence[:200]})
        return
    read[0] += 1
    read[1] += len(got)
    if any(g != marker for g in got) or len(set(got)) > 1:
        findings.append({'code': code, 'field': field, 'index': index, 'marker': marker,
                         'words': sorted(set(got)), 'sentence': sentence})


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    root = os.path.abspath(args[0] if args else '.')
    r = run(root)
    if '--json' in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r['findings'] else 0
    print('direction check: %d cards, %d with a range, %d with no range'
          % (r['cards'], r['cards'] - len(r['no_range']), len(r['no_range'])))
    print('  counterfactual sentences excluded (they name a range the card is not printing): %d' % len(r['excluded']))
    print('  marker branches: %d rows, %d branch sentences' % (r['branch_rows'], r['branch_sentences']))
    print('  rows whose branch was built at a marker the card no longer carries: %d %s'
          % (len(r['built_at_other_marker']),
             ' '.join('%s(%s->%s)' % (x['code'], x['built_at'], x['now']) for x in r['built_at_other_marker'][:12])))
    print('  direction claims read: %d in %d sentences' % (r['claims'], r['claim_sentences']))
    print('  UNREAD: %d sentence(s) name a direction and yielded no claim %s'
          % (len(r['unread']), ' '.join('%s:%s' % (x['code'], x['field']) for x in r['unread'][:12])))
    print('  direction words that disagree with the card\'s own marker: %d' % len(r['findings']))
    for f in r['findings']:
        print('FAIL %s %s%s marker %s, says %s -> %s'
              % (f['code'], f['field'], '[%d]' % f['index'] if f['index'] is not None else '',
                 f['marker'], '/'.join(f['words']), f['sentence'][:150]))
    return 1 if r['findings'] else 0


if __name__ == '__main__':
    sys.exit(main())
