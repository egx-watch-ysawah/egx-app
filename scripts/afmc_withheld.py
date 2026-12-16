# one-off: withheld AFMC in ranges.json and made its pb card and slim row say the same, in the no-range wording. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""AFMC is withheld in ranges.json (range null, marker null). Make the pb card and its slim row say the same, using the existing no-range wording."""
import json, sys
root = sys.argv[1]; pf = f'{root}/studies_rest/studies_rest/pb/AFMC.json'; sf = f'{root}/fairvalue/ranges_slim.json'
d = json.load(open(pf)); price = d['price']
d.update({'status': 'no_range', 'range': None, 'width_pct': None, 'price_marker': None, 'above_range_flag': False, 'above_range_pct': None, 'below_range_pct': None,
          'headline_ar': 'مفيش نطاق لسهم AFMC. آخر سعر مسجل %s.' % price,
          'no_range_reason_ar': 'مفيش نطاق لسهم AFMC. آخر سعر مسجل %s بتاريخ 30 نوفمبر 2026.' % price,
          'confidence_ar': 'ثقة صفر: مفيش نطاق.', 'confidence_level': 'none', 'basis': 'none (recorded point only)'})
d.pop('method_ar', None)
d['lines_ar'] = [x for x in d['lines_ar'] if 'النطاق يبقى' not in x and 'مجموعة التغطية' not in x]
open(pf, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
S = json.load(open(sf)); r = S['rows']['AFMC']
for k in ('status', 'range', 'width_pct', 'price', 'price_marker', 'price_date', 'above_range_flag', 'above_range_pct', 'below_range_pct', 'confidence_level', 'confidence_ar', 'tier', 'basis'):
    r[k] = d.get(k)
json.dump(S, open(sf, 'w'), ensure_ascii=False, indent=1)
print(d['headline_ar'], len(d['lines_ar']))
