#!/usr/bin/env python3
"""Tests for scripts/publish_stock.py: a finished stock publishes, an unfinished one is refused BY NAME, and there is
no way to publish past the refusal.

The test that matters is not that a complete card passes. It is that a deliberately incomplete card is refused, that the
refusal names which of the five is missing, and that no flag, environment variable or partial path can bypass it - a
publish path that can be told to skip a check is the failure the runner exists to stop.
"""
import json, os, shutil, subprocess, sys, tempfile

bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

ROOT = os.path.dirname(os.path.abspath(__file__))
CODE = 'TSTZ'

def tree(record, verdicts='default'):
    """A repo-shaped tree with one card page, one capital-returns record and the verdict file the chip is drawn
    from, committed so page_unchanged can read it. The word lives in verdicts.json, not in the record: the gate
    reads the file the reader's chip reads (main, 31 December 2026)."""
    d = tempfile.mkdtemp()
    for sub in ('fairvalue', 'scripts', 'studies_rest/studies_rest/pb', 'studies_rest/studies_rest/pages'):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    for f in ('card_page_prose_check.py', 'publish_stock.py'):
        shutil.copy(os.path.join(ROOT, 'scripts', f), os.path.join(d, 'scripts'))
    json.dump({CODE: record}, open(os.path.join(d, 'fairvalue', 'capital_returns.json'), 'w'), ensure_ascii=False)
    if verdicts == 'default':
        verdicts = {'words': {CODE: '\u0645\u062a\u062f\u062e\u0644\u0634'}, 'why_ar': {CODE: '\u0627\u0644\u0639\u0627\u0626\u062f \u0623\u0642\u0644 \u0645\u0646 \u0627\u0644\u0639\u062a\u0628\u0629.'}, 'refused': {}}
    json.dump(verdicts, open(os.path.join(d, 'fairvalue', 'verdicts.json'), 'w'), ensure_ascii=False)
    # exactly one of the two: a fixture with neither is refused by the one-or-the-other rule, which is what P9 pins.
    json.dump({'code': CODE, 'name_ar': 'شركة اختبار', 'price': 10.0, 'price_date': '2026-12-27', 'status': 'range',
               'range': {'low': 9.0, 'high': 12.0}, 'confidence_ar': 'ثقة ضعيفة.'},
              open(os.path.join(d, 'studies_rest/studies_rest/pb/%s.json' % CODE), 'w'), ensure_ascii=False)
    json.dump({'version': 1, 'stocks': {CODE: {'code': CODE, 'name_ar': 'شركة اختبار'}}},
              open(os.path.join(d, 'studies_rest/studies_rest/pages/%s.json' % CODE), 'w'), ensure_ascii=False)
    subprocess.run(['git', 'init', '-q'], cwd=d)
    subprocess.run(['git', 'add', '-A'], cwd=d)
    subprocess.run(['git', '-c', 'user.email=t@t', '-c', 'user.name=t', 'commit', '-qm', 'base'], cwd=d)
    return d

def run(d, *extra):
    return subprocess.run([sys.executable, os.path.join(d, 'scripts', 'publish_stock.py'), CODE, '--root', d] + list(extra),
                          capture_output=True, text=True)

COMPLETE = {
    'name': 'شركة اختبار', 'basis': 'consolidated', 'period': '9M to 30 Sep 2026',
    'roce': {'value': 10.8, 'reason_ar': ''},
    'fcf': {'value': 241.3, 'ocf': 515.9, 'capex': 274.6, 'reason_ar': ''},
    'verdict': {'good': 'لأ', 'recommend': 'لأ', 'why_ar': 'العائد أقل من العتبة.', 'bar_ar': 'العتبة بتاعتنا ١٥٪.'},
    'drawer_notes': [
        'معناها (العائد): ١٠٫٨٪ = أرباح التشغيل على متوسط رأس المال.',
        'بتأثر على (العائد): جزء كبير من أرباح التشغيل إعادة تقييم.',
        'مقارنة بـ (العائد): مفيش نسبة مقارنة، رأس المال القديم مش في القوائم.',
        'معناها (التدفق الحر): كاش التشغيل ناقص الإنفاق.',
        'بتأثر على (التدفق الحر): الإنفاق العقاري محسوب تشغيلي.',
        'مقارنة بـ (التدفق الحر): نفس الفترة ٩ شهور ٢٠٢٥ كانت ٢٠٢٫٧.',
    ],
}

# P1: a finished stock is READY.
d = tree(dict(COMPLETE))
p = run(d)
t('P1 a stock with all five is READY', p.returncode == 0 and p.stdout.startswith('READY'), (p.returncode, p.stdout[-300:], p.stderr[-200:]))

# P2: no verdict is refused, and the refusal names the verdict.
d2 = tree(dict(COMPLETE), verdicts={'words': {}, 'why_ar': {}, 'refused': {}}); p2 = run(d2)
t('P2 a stock with no verdict is refused and the refusal names the verdict',
  p2.returncode == 1 and 'REFUSED' in p2.stdout and 'verdict:' in p2.stdout, (p2.returncode, p2.stdout[:400]))

# P3: a number with neither a value nor a refusal-with-reason is refused, by name.
rec = json.loads(json.dumps(COMPLETE)); rec['fcf'] = {'value': None, 'reason_ar': ''}
d3 = tree(rec); p3 = run(d3)
t('P3 a blank number is refused and the refusal names roce_fcf',
  p3.returncode == 1 and 'roce_fcf' in p3.stdout and 'fcf' in p3.stdout, (p3.returncode, p3.stdout[:400]))

# P4: a page that MOUNTS the arrow is refused when one of its three tagged lines is missing, and the line is named.
# The record carries a why object, which is what makes the arrow mount; without one the page is NOT_OPTED below and
# there is no arrow to be missing a line from (main, 1 January 2027).
rec = json.loads(json.dumps(COMPLETE))
rec['why'] = {'roce': {'short': [n for n in rec['drawer_notes'] if 'العائد' in n]},
              'fcf': {'short': [n for n in rec['drawer_notes'] if 'التدفق' in n and not n.startswith('مقارنة')]}}
d4 = tree(rec); p4 = run(d4)
t('P4 a mounting arrow missing its comparison line is refused, in lines, with the number named',
  p4.returncode == 1 and 'ARROW_ANSWERS' in p4.stdout and 'line' in p4.stdout and 'fcf' in p4.stdout,
  (p4.returncode, p4.stdout[:500]))

# P4b: the same record without a why object does not mount the arrow at all. It is READY, it is reported NOT_OPTED in
# pages, and the observation does not touch the exit code - a page is not refused for not having the structured block.
rec = json.loads(json.dumps(COMPLETE)); rec.pop('why', None)
d4b = tree(rec); p4b = run(d4b)
t('P4b a record with no why object is READY and is reported NOT_OPTED in pages, not refused',
  p4b.returncode == 0 and p4b.stdout.startswith('READY') and 'NOT_OPTED' in p4b.stdout and 'page' in p4b.stdout,
  (p4b.returncode, p4b.stdout[:500]))

# P5: prose the rules say should be a shape refuses the stock, and the refusal names the prose. The rule that fires
# here is 4: a comparison naming a number with no period in words. It is the same fault the fixture hit while this test
# was being written - the runner refused its own test data, which is the behaviour the test is pinning.
rec = json.loads(json.dumps(COMPLETE))
rec['drawer_notes'][5] = 'مقارنة بـ (التدفق الحر): نفس الفترة ٢٠٢٥ كانت ٢٠٢٫٧.'
d5 = tree(rec)
p5 = run(d5)
t('P5 prose the rules say should be a shape is refused, and the refusal names the prose',
  p5.returncode == 1 and 'prose:' in p5.stdout, (p5.returncode, p5.stdout[:400]))

# P6: a page that changed under the record is refused - a stock does not come back for patching.
d6 = tree(dict(COMPLETE))
pg = json.load(open(os.path.join(d6, 'studies_rest/studies_rest/pages/%s.json' % CODE)))
pg['stocks'][CODE]['name_ar'] = 'اسم اتغير'
json.dump(pg, open(os.path.join(d6, 'studies_rest/studies_rest/pages/%s.json' % CODE), 'w'), ensure_ascii=False)
p6 = run(d6)
t('P6 a page that differs from the published one is refused, naming page_unchanged',
  p6.returncode == 1 and 'page_unchanged' in p6.stdout, (p6.returncode, p6.stdout[:400]))

# P7: NO BYPASS. The runner has no force flag, no environment variable and no partial path: a refusal is the end.
src = open(os.path.join(ROOT, 'scripts', 'publish_stock.py'), encoding='utf-8').read()
t('P7 there is no bypass: no --force flag, no environment override, no way to publish past a refusal',
  '--force' not in src and 'os.environ' not in src and 'add_argument' in src and src.count('add_argument') == 3)

# P8: an unknown code is refused, not passed: a check that cannot see its subject has not checked it.
d8 = tree(dict(COMPLETE))
p8 = subprocess.run([sys.executable, os.path.join(d8, 'scripts', 'publish_stock.py'), 'NOPE', '--root', d8],
                    capture_output=True, text=True)
t('P8 a code with no record is refused with exit 2, never READY',
  p8.returncode == 2 and p8.stdout.startswith('REFUSED'), (p8.returncode, p8.stdout[:200]))

# P9: the range and its withholding reason are one or the other. A card carrying both tells two readers two things.
d9 = tree(dict(COMPLETE))
pb = json.load(open(os.path.join(d9, 'studies_rest/studies_rest/pb/%s.json' % CODE)))
pb['range'] = {'low': 9.0, 'high': 12.0}
pb['no_range_reason_ar'] = 'الشركات المقارنة مش كفاية.'
json.dump(pb, open(os.path.join(d9, 'studies_rest/studies_rest/pb/%s.json' % CODE), 'w'), ensure_ascii=False)
p9 = run(d9)
t('P9 a range and a withholding reason at once is refused, naming peers_range',
  p9.returncode == 1 and 'peers_range' in p9.stdout, (p9.returncode, p9.stdout[:400]))

# P10: THE GATE READS THE FILE THE CHIP READS. A record whose own verdict block carries all four fields is still not
# finished when the word is not in verdicts.json - the file the page draws the chip from. This is the case the old check
# passed and the chip could not draw: the check read a different file from the page, which was the defect.
d10 = tree(dict(COMPLETE), verdicts={'words': {}, 'why_ar': {}, 'refused': {}})
p10 = run(d10)
t('P10 a record with its own verdict block but no word in verdicts.json is refused, naming the verdict',
  p10.returncode == 1 and 'verdict:' in p10.stdout and '6_verdict          MISSING' in p10.stdout,
  (p10.returncode, p10.stdout[:400]))

# P11: a word with no reason sentence beside it is refused: the five ask for the word AND one reason sentence.
d11 = tree(dict(COMPLETE), verdicts={'words': {CODE: '\u0645\u062a\u062f\u062e\u0644\u0634'}, 'why_ar': {}, 'refused': {}})
p11 = run(d11)
t('P11 a word with no reason sentence in verdicts.json is refused, naming the verdict',
  p11.returncode == 1 and 'verdict:' in p11.stdout and 'reason sentence' in p11.stdout, (p11.returncode, p11.stdout[:400]))

# P12: A REFUSAL IS NOT A WORD. The rule refusing a record by name is a recorded judgment, not a finished verdict, so
# the card stays refused and the refusal says which one the rule gave. (Three typed words - BONY, CCAP, MCQE - are the
# live case: they passed this component until the gate started reading verdicts.json.)
d12 = tree(dict(COMPLETE), verdicts={'words': {}, 'why_ar': {}, 'refused': {CODE: 'no roce'}})
p12 = run(d12)
t('P12 a refusal by the rule is not a word: refused, naming the rule\'s refusal',
  p12.returncode == 1 and 'refused by the rule' in p12.stdout and 'no roce' in p12.stdout, (p12.returncode, p12.stdout[:400]))

print('bad=%d' % bad)
sys.exit(1 if bad else 0)
