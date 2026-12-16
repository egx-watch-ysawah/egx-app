#!/usr/bin/env python3
# one-off: inserted the " (سعر 26 نوفمبر 2026)" marker on cards shipped before the hold-label rule. Run by hand and not wired to any workflow (marked 16 Dec 2026).
# QA-approved retroactive option-B markers (2 Dec 2026): cards shipped before the hold-label rule
# carry a printed 26-Nov peer multiple under a 1 Dec heading with no marker. Insert
# " (سعر 26 نوفمبر 2026)" right after the printed multiple. Text-only; no numbers change.
import json, re, sys

ROOT = sys.argv[1]
TARGETS = {'MASR': ('OBRI', '2.37'), 'BONY': ('OBRI', '2.37'), 'HRHO': ('AFDI', '2.36')}
MARKER = ' (\u0633\u0639\u0631 26 \u0646\u0648\u0641\u0645\u0628\u0631 2026)'
FIELDS = ('headline_ar', 'method_ar', 'lines_ar', 'confidence_ar')

def label_str(text, code, num):
    pat = re.compile(r'(?<![A-Za-z0-9])' + re.escape(code) + r'\s+' + re.escape(num) + r'(?![\d.])')
    n = [0]
    def rep(m):
        if text[m.end():m.end() + 6] == ' (\u0633\u0639\u0631 ': return m.group(0)
        n[0] += 1
        return m.group(0) + MARKER
    return pat.sub(rep, text), n[0]

def walk(o, code, num, n):
    if isinstance(o, str):
        out, k = label_str(o, code, num); n[0] += k; return out
    if isinstance(o, list): return [walk(x, code, num, n) for x in o]
    if isinstance(o, dict): return {k: walk(v, code, num, n) for k, v in o.items()}
    return o

def dump_pb(obj): return json.dumps(obj, ensure_ascii=False, indent=2) + '\n'
def dump_tpl(obj): return json.dumps(obj, ensure_ascii=False, indent=1)

total = 0
for card, (code, num) in TARGETS.items():
    pp = '%s/studies_rest/studies_rest/pb/%s.json' % (ROOT, card)
    raw = open(pp, encoding='utf-8').read()
    pb = json.loads(raw)
    assert dump_pb(pb) == raw, 'pb round-trip failed: ' + card
    n = [0]
    for f in FIELDS:
        if f in pb: pb[f] = walk(pb[f], code, num, n)
    assert n[0] >= 1, 'no insertion in pb ' + card
    open(pp, 'w', encoding='utf-8').write(dump_pb(pb))
    print(card, 'pb insertions:', n[0]); total += n[0]

tp = ROOT + '/fairvalue/card_templates.json'
raw = open(tp, encoding='utf-8').read()
tpl = json.loads(raw)
assert dump_tpl(tpl) == raw, 'tpl round-trip failed'
for card, (code, num) in TARGETS.items():
    tR = tpl['rows'].get(card)
    assert tR and tR.get('fields'), 'no tpl row ' + card
    n = [0]
    for k in list(tR['fields'].keys()):
        tR['fields'][k] = walk(tR['fields'][k], code, num, n)
    assert n[0] >= 1, 'no insertion in tpl ' + card
    print(card, 'tpl insertions:', n[0]); total += n[0]
open(tp, 'w', encoding='utf-8').write(dump_tpl(tpl))
print('total insertions:', total)
