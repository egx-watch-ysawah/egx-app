#!/usr/bin/env python3
"""test_band_sentence_report.py: the report names a stuck label, and stays silent on the two kinds that only look like one.

The report found nothing in the tree on its first run, which is a fine state for a tree and a useless one for a check: a check
with no case it has actually bitten on is a claim. These are the three cases that separate the population it exists for from the
two that sit next to it - a sentence that is the card's own band, a sentence that is a sensitivity, and a sentence whose band has
drifted by a few piastres.

Run: python3 test_band_sentence_report.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'scripts', 'band_sentence_report.py')
fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def card(code, low, high, sentence):
    return {'code': code, 'price': 32.66, 'range': {'low': low, 'base': 42.72, 'high': high},
            'headline_ar': '', 'lines_ar': [sentence]}


def main():
    tmp = tempfile.mkdtemp()
    try:
        root = os.path.join(tmp, 'root')
        pb = os.path.join(root, 'studies_rest', 'studies_rest', 'pb')
        os.makedirs(pb)
        cards = {
            'EQAL': card('EQAL', 27.75, 62.36, 'السعر 32.66 جوه النطاق التقريبي (27.75 إلى 62.36).'),
            'STUK': card('STUK', 27.75, 62.36, 'السعر 32.66 جوه النطاق التقريبي (27.23 إلى 62.36).'),
            'SENS': card('SENS', 27.75, 62.36, 'حساسية: على أساس السنة المالية 2025/2026 لوحدها النطاق يبقى 27.23 إلى 61.19.'),
            'SCEN': card('SCEN', 27.75, 62.36, 'سيناريو متحفظ: النطاق يبقى 20.00 إلى 45.00 لو الأرباح نزلت.'),
        }
        for code, c in cards.items():
            json.dump(c, open(os.path.join(pb, code + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        q = subprocess.run([sys.executable, SCRIPT, '--root', root], capture_output=True, text=True)
        out = q.stdout
        report('STUK' in out and 'BETWEEN STUK' in out, 'a band drifted by a few piastres is named', out[-400:])
        report('BETWEEN EQAL' not in out, 'the card\'s own band is not named', out[-400:])
        report('BETWEEN SENS' not in out, 'a sensitivity is not named, however close it sits', out[-400:])
        report('BETWEEN SCEN' not in out, 'a scenario forty per cent away is not named', out[-400:])
        report('1 IN THE SPACE BETWEEN' in out, 'the count is one, and it is the stuck one', out[-400:])
        report(q.returncode == 0, 'a report never blocks', 'rc=%d' % q.returncode)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d failure(s)' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
