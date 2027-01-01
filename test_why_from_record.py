#!/usr/bin/env python3
"""test_why_from_record.py: the arrow template answers three questions per limb from the record, or names the one it cannot.

THE MEASUREMENT IT ANSWERS: 1 of 226 served records carried a `why` object, so 225 cards mount no arrow. The template in
ui2026/whyFromRecord.ts builds the three answers from the record's own fields and the three fixed definitions, and names
a missing answer instead of leaving a line out or borrowing one from another number.

What is asserted, over every record in fairvalue/capital_returns.json:
  1. every limb comes back with exactly three short lines and three full ones;
  2. no short line is empty, and a line that could not be built says which answer is missing and why;
  3. the three definition lines are the same three sentences on every card - they are definitions, not descriptions;
  4. no line names a stock code: a sentence built from the record cannot mention which record it came from.

Usage: python3 test_why_from_record.py [--json fairvalue/capital_returns.json]
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
LIMBS = ('roce', 'fcf', 'price')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=os.path.join(ROOT, 'fairvalue', 'capital_returns.json'))
    args = ap.parse_args()
    recs = json.load(open(args.json, encoding='utf-8'))
    recs = {k: v for k, v in recs.items() if isinstance(v, dict)}
    js = (
        "(async()=>{const {whyFromRecord}=await import('./ui2026/whyFromRecord.ts');"
        "const recs=JSON.parse(require('fs').readFileSync(process.argv[1],'utf8'));"
        "const out={};for(const [k,v] of Object.entries(recs)){if(!v||typeof v!=='object')continue;out[k]=whyFromRecord(v);}"
        "console.log(JSON.stringify(out));})();"
    )
    # tsx runs the .ts import; node cannot. The JSON goes through a temp file so the record never rides on a command line.
    tmp = os.path.join('/tmp', 'why_records.json')
    json.dump(recs, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    proc = subprocess.run(['node', os.path.join(ROOT, 'node_modules', '.bin', 'tsx'), '-e', js, tmp],
                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    if proc.returncode != 0:
        print('FAIL the template did not run: ' + (proc.stdout or '')[-400:])
        return 1
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    fails = []
    def check(name, ok, detail=''):
        print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' - ' + str(detail)[:200]))
        if not ok:
            fails.append(name)

    bad_counts, bad_empty, borrowed = [], [], []
    for code, limbs in out.items():
        for limb in LIMBS:
            e = limbs.get(limb) or {}
            s, f = e.get('short') or [], e.get('full') or []
            if len(s) != 3 or len(f) != 3:
                bad_counts.append((code, limb, len(s), len(f)))
            for line in s + f:
                if not str(line).strip():
                    bad_empty.append((code, limb))
                if code.lower() in str(line).lower():
                    borrowed.append((code, limb, str(line)[:60]))
    check('every limb answers three questions, in short and full (%d records)' % len(out), not bad_counts, bad_counts[:5])
    check('no answer is an empty line', not bad_empty, bad_empty[:5])
    check('no line names the stock it was built from', not borrowed, borrowed[:5])

    # The definitions are the same sentences on every card, which is what makes them definitions.
    defs = {}
    for code, limbs in out.items():
        for limb in LIMBS:
            line = (limbs[limb]['short'] or [''])[0]
            defs.setdefault(limb, set()).add(line)
    check('each metric has exactly one definition line across every record',
          all(len(defs.get(l, set())) == 1 for l in LIMBS), {l: len(defs.get(l, set())) for l in LIMBS})

    # A record that cannot supply a figure must SAY so rather than omit the line.
    hollow = {'roce': {'refused': True}, 'fcf': {'refused': True}}
    js2 = ("(async()=>{const {whyFromRecord}=await import('./ui2026/whyFromRecord.ts');"
           "console.log(JSON.stringify(whyFromRecord(%s)));})();" % json.dumps(hollow))
    p2 = subprocess.run(['node', os.path.join(ROOT, 'node_modules', '.bin', 'tsx'), '-e', js2], cwd=ROOT,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    if p2.returncode != 0:
        check('a record with no figures still answers', False, (p2.stdout or '')[-200:])
    else:
        h = json.loads(p2.stdout.strip().splitlines()[-1])
        named = all(any('(' in ln and ('مابيحملش' in ln or 'مفيش' in ln) for ln in h[l]['short'][1:]) for l in LIMBS)
        check('a record with no figures names the answer that is missing instead of leaving it out', named, h['roce']['short'])
    print('\n%d failure(s)' % len(fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
