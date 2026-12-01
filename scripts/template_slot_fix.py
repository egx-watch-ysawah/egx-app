"""Put back, as slotted sentences, five lines that the template generator had dropped because they printed the study price as text.
Each override is the original pb sentence with its price and price multiple turned into slots; a clause whose base is not recorded is cut.
Run on main's card_templates.json, then run pb_reprice.py."""
import json, sys, bisect
root = sys.argv[1]; f = f'{root}/fairvalue/card_templates.json'
T = json.load(open(f))
OV = {  # code: (field, original pb index, slotted sentence)
 'IDRE': ('lines_ar', 2, 'القيمة الدفترية 4.1341 جنيه للسهم، والسعر {price:2} بيساوي {pb:2} مرة الدفاتر، والشركات المقارنة من 1.61 لـ2.37 مرة.'),
 'COMI': ('lines_ar', 2, 'السعر {price:2} يعني {pb:2} مرة الدفترية.'),
 'EGAL': ('lines_ar', 3, 'السعر {price:2} يعني حوالي {pe:2} مرة ربح السنة بعد حصة العاملين.'),
}
for code, (k, idx, s) in OV.items():
    r = T['rows'][code]; kept = r['index_map'][k]
    assert idx not in kept
    pos = bisect.bisect(kept, idx); kept.insert(pos, idx); r['fields'][k].insert(pos, s)
    for sl in ('price', 'pb', 'pe'):
        n = s.count('{' + sl + ':')
        if n: r['slots_used'][sl] = r['slots_used'].get(sl, 0) + n
json.dump(T, open(f, 'w'), ensure_ascii=False, indent=1)
print('overrides', len(OV))
