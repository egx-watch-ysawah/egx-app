#!/usr/bin/env python3
"""test_shard_adapter.py: the boundary conversion, and the guard that catches what it would let through.

WHAT IS BEING PROVED, AND WHY EACH CHECK COULD FAIL (main, 1 January 2027):
1. The join REFUSES a reader shard as it arrives - an array of flat entries - and says so in words. This is the failure
   that would otherwise look like "the merge ran and found nothing".
2. After scripts/shard_adapter.py converts it, the join ACCEPTS it. Same document, same figures, one shape change.
3. The adapter invents nothing: ocf and capex appear in the converted entry only when the reader wrote them, so a shard
   that carries a free cash flow without its inputs produces a record the card refuses to print - visibly, not silently.
4. Two entries for one code are refused rather than the later one winning.
5. The capex guard BITES on a new figure with no inputs: a record outside the frozen baseline fails the build. Without
   this control the guard is a claim, not a check.
"""
import json
import os
import subprocess
import sys
import tempfile

FAILS = []


def report(ok, name, detail=''):
    if not ok:
        FAILS.append(name)
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + str(detail)) if not ok and detail else ''))


def run(args, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, env=e)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


SHARD = {'generated_at': '2027-01-01T19:23:09+02:00', 'entries': [
    {'code': 'AAAA', 'state': 'read', 'period': '9M to 30 Sep 2026', 'statement_date': '2026-09-30',
     'unit': 'EGP', 'pages': '9 cash flows', 'url': 'https://example.invalid/AAAA.pdf',
     'roce_value': 12.5, 'roce_numerator': 100, 'roce_base': 800, 'fcf': 50, 'reason': None},
    {'code': 'BBBB', 'state': 'read', 'period': '9M to 30 Sep 2026', 'statement_date': '2026-09-30',
     'unit': 'EGP', 'pages': '9 cash flows', 'url': 'https://example.invalid/BBBB.pdf',
     'roce_value': 7.0, 'roce_numerator': 70, 'roce_base': 1000, 'fcf': -30, 'ocf': 70, 'capex': 100,
     'reason': None},
    {'code': 'CCCC', 'state': 'refused', 'period': None, 'statement_date': None, 'unit': None, 'pages': None,
     'url': None, 'roce_value': None, 'roce_numerator': None, 'roce_base': None, 'fcf': None,
     'reason': 'not published as a statement set'},
]}

tmp = tempfile.mkdtemp(prefix='shard-')
raw = os.path.join(tmp, 'reader.json')
converted = os.path.join(tmp, 'converted.json')
json.dump(SHARD, open(raw, 'w', encoding='utf-8'))

# 1. the join refuses the array as it arrives
rc, out = run(['scripts/capital_returns_join.py', '--root', '.', '--manifest', raw, '--dry-run'])
report(rc != 0 and 'no code -> entry mapping' in out,
       'the join refuses the reader shard as it arrives, in words rather than by finding nothing', out.strip()[-200:])

# 2. the adapter converts, and reads its own output back
rc, out = run(['scripts/shard_adapter.py', '--in', raw, '--out', converted])
report(rc == 0 and os.path.exists(converted), 'the adapter writes a keyed manifest', out.strip()[-200:])
doc = json.load(open(converted, encoding='utf-8'))
report(isinstance(doc.get('entries'), dict) and sorted(doc['entries']) == ['AAAA', 'BBBB', 'CCCC'],
       'the converted entries are keyed by code, all three carried', sorted((doc.get('entries') or {}).keys()))

# 3. the join accepts the converted file - same figures, one shape change
rc, out = run(['scripts/capital_returns_join.py', '--root', '.', '--manifest', converted, '--dry-run'])
report('no code -> entry mapping' not in out, 'the join accepts the converted manifest', out.strip()[-300:])

# 4. it invents nothing: ocf and capex only where the reader wrote them
a, b = doc['entries']['AAAA'], doc['entries']['BBBB']
report('ocf' not in a['fcf'] and 'capex' not in a['fcf'] and a['fcf']['value'] == 50,
       'a free cash flow with no inputs stays without inputs rather than being filled in', a['fcf'])
report(b['fcf'].get('ocf') == 70 and b['fcf'].get('capex') == 100,
       'the inputs the reader did write are carried through', b['fcf'])
report(a['roce'] == {'value': 12.5, 'numerator': 100, 'capital_employed': 800},
       'the flat roce fields become the object the join maps', a.get('roce'))
report(doc['entries']['AAAA'].get('record', {}).get('roce') == {'value': 12.5, 'numerator': 100, 'denominator': 800},
       'and the same figure is in the record object the join takes its work from', doc['entries']['AAAA'].get('record'))
report(doc['entries']['BBBB'].get('record', {}).get('fcf') == {'value': -30, 'ocf': 70, 'capex': 100},
       'the record object carries ocf and capex where the reader wrote them, which is what fills a record', doc['entries']['BBBB'].get('record'))
report('ocf' not in doc['entries']['AAAA'].get('record', {}).get('fcf', {}),
       'and a record object with no ocf cannot fill one, so the shard without inputs still cannot reach a card',
       doc['entries']['AAAA'].get('record'))
report(doc['entries']['CCCC'].get('state') == 'refused' and doc['entries']['CCCC'].get('reason'),
       'a refusal is carried as a refusal with its reason, not dropped', doc['entries']['CCCC'])

# 5. two entries for one code are refused
dup = os.path.join(tmp, 'dup.json')
json.dump({'entries': SHARD['entries'] + [dict(SHARD['entries'][0])]}, open(dup, 'w', encoding='utf-8'))
rc, out = run(['scripts/shard_adapter.py', '--in', dup, '--out', os.path.join(tmp, 'dup_out.json')])
report(rc != 0 and 'two entries' in out, 'two entries for one code are refused rather than the later one winning',
       out.strip()[-160:])

# 6. THE NEGATIVE CONTROL: a new figure with no inputs fails the capex guard
cr = json.load(open('fairvalue/capital_returns.json', encoding='utf-8'))
cr['ZZZZTEST'] = {'fcf': {'value': -1000, 'prior': None, 'reason_ar': ''}}
bad = os.path.join(tmp, 'cr_with_new_no_inputs.json')
json.dump(cr, open(bad, 'w', encoding='utf-8'))
rc, out = run(['test_fcf_capex_sign.py'], env={'CR_PATH': bad})
report(rc != 0 and 'ZZZZTEST' in out,
       'a free cash flow with no ocf or capex that is not in the frozen baseline fails the build',
       out.strip()[-300:])
rc, out = run(['test_fcf_capex_sign.py'])
report(rc == 0, 'and the tree as it stands passes, so the control is the only thing that made it red',
       out.strip()[-200:])

print('\n%d failure(s)' % len(FAILS))
sys.exit(1 if FAILS else 0)
