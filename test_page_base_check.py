"""page_base_check: it must count the two faults it exists for, ignore the shape that only looked like one, and never fail a build.

Written 28 December 2026 with the script. The first version read any «حوالي X مرة ربح ... (base)» and called six pages
arithmetic faults whose sentence was our own assumption multiple, not the market price over that base: PHAR's «سابنا
الأساسي بيوصل حوالي 4.7 مرة ربح السنة (5.65)» is a multiple of our estimate. So the test pins the shape as well as
the counts, because a report that invents faults is the same fault as a check that misses them.

    python3 test_page_base_check.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'page_base_check.py')
bad = 0
n = 0


def t(msg, cond, extra=''):
    global bad, n
    n += 1
    print(('PASS ' if cond else 'FAIL ') + msg + ((' -> ' + str(extra)) if extra and not cond else ''))
    if not cond:
        bad += 1


def tree(pages, cards):
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'studies_rest/studies_rest/pages'))
    os.makedirs(os.path.join(d, 'studies_rest/studies_rest/pb'))
    for code, body in pages.items():
        json.dump(body, open(os.path.join(d, 'studies_rest/studies_rest/pages', code + '.json'), 'w'), ensure_ascii=False)
    for code, body in cards.items():
        json.dump(body, open(os.path.join(d, 'studies_rest/studies_rest/pb', code + '.json'), 'w'), ensure_ascii=False)
    return d


def run(root):
    p = subprocess.run([sys.executable, SCRIPT, root], capture_output=True, text=True)
    return p.returncode, p.stdout


# 1. a page whose multiple is arithmetic-correct on a stale base: both faults, and it still exits 0
d = tree({'AAAA': {'lines_ar': ['السعر حوالي 12.4 مرة ربح الـ12 شهر (16.9928).']}},
         {'AAAA': {'code': 'AAAA', 'price': 209.3, 'eps': {'main': 19.2417}}})
rc, out = run(d)
t('a stale base is counted once', 'the printed base is not the card\'s base: 1' in out, out)
t('and its arithmetic fault is counted too', 'not the price over its own printed base: 1' in out, out)
t('a reports-only check exits 0 with faults found', rc == 0, rc)

# 2. the same sentence on a card that holds the base it prints: nothing counted
d = tree({'BBBB': {'lines_ar': ['السعر حوالي 10.88 مرة ربح الـ12 شهر (19.2417).']}},
         {'BBBB': {'code': 'BBBB', 'price': 209.3, 'eps': {'main': 19.2417}}})
rc, out = run(d)
t('a current base and correct arithmetic counts nothing', 'not the card\'s base: 0' in out and 'printed base: 0' in out, out)

# 3. our own assumption multiple is not a market multiple and must not be counted
d = tree({'CCCC': {'lines_ar': ['سابنا الأساسي بيوصل حوالي 4.7 مرة ربح السنة (5.65).']}},
         {'CCCC': {'code': 'CCCC', 'price': 94.4, 'eps': {'main': 5.65}}})
rc, out = run(d)
t('an assumption multiple is not read as the price over that base', 'sentence(s) on 0 page(s)' in out, out)

# 4. the report does not call anything a pass
rc, out = run(ROOT)
t('the summary line says what it establishes, not "pass"', 'consistent with the base the sentence prints' in out and 'pass' not in out.lower(), out)
t('the real tree is reported without failing the build', rc == 0, rc)

print('%d checks, %d failed' % (n, bad))
sys.exit(1 if bad else 0)
