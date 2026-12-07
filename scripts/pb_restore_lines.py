#!/usr/bin/env python3
"""pb_restore_lines.py: after pb_reprice.py, put back lines_ar sentences that the template re-render dropped from the 10 cards (the nine plus VLMRA) whose pb text had been reworded
after the template was made (ACGC ALUM AMER EDFM ISMA MPCO SCFM UEGC UNIP). A line comes back only if it does not mention the price ("السعر"); sentences with a price figure stay out.
Usage: python3 scripts/pb_restore_lines.py <main_pb_dir> <new_pb_dir>   (order and position of the restored lines follow the main file)"""
import json, sys, os, re
src, dst = sys.argv[1], sys.argv[2]; out = []
NINE = ('ACGC', 'ALUM', 'AMER', 'EDFM', 'ISMA', 'MPCO', 'SCFM', 'UEGC', 'UNIP', 'VLMRA')
for f in sorted(os.listdir(dst)):
    if not f.endswith('.json'): continue
    if f[:-5] not in NINE: continue
    a = json.load(open(os.path.join(dst, f), encoding='utf-8')); b = json.load(open(os.path.join(src, f), encoding='utf-8'))
    if a.get('lines_ar') == b.get('lines_ar') or not isinstance(b.get('lines_ar'), list): continue
    # A line the reprice rewrote is not a lost line: it is the same sentence with a new number. Compare by shape
    # (digits masked) so only a sentence the new list does not carry in any form is restored, and a card can never
    # end up printing the old wording of a line beside the new one.
    shape = lambda t: re.sub(r'\d+(?:[.,]\d+)*', '#', str(t))
    have = {shape(x) for x in a['lines_ar']}
    lost = [(i, x) for i, x in enumerate(b['lines_ar']) if x not in a['lines_ar'] and 'السعر' not in x and shape(x) not in have]
    if not lost: continue
    new = list(a['lines_ar'])
    for i, x in lost: new.insert(min(i, len(new)), x)
    a['lines_ar'] = new; out.append([a['code'], [i for i, _ in lost]])
    open(os.path.join(dst, f), 'w', encoding='utf-8').write(json.dumps(a, ensure_ascii=False, indent=2) + '\n')
print(len(out), out)
