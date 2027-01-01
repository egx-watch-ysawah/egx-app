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

# 4b. THE SHAPE THE READER ACTUALLY SENDS NOW: a `yield` block carrying the working, `state` and no `status`, and the
# contract fields. A converter that copies a list of keys drops the yield block and the join then refuses every entry for
# "no yield block" - which is exactly what happened on the first run against the real shard.
Y = os.path.join(tmp, 'yield.json')
json.dump({'entries': [{'code': 'DDDD', 'state': 'read', 'period': '9M to 30 Sep 2026', 'period_label': '9M to 30 Sep 2026',
                        'statement_date': '2026-09-30', 'unit': 'EGP', 'url': 'https://example.invalid/DDDD.pdf',
                        'issuer_as_printed': 'D PLC', 'pdf_path': 'x.pdf', 'pdf_sha256': 'abc', 'read_method': 'image read',
                        'read_at': '2027-01-01', 'text_available': True,
                        'yield': {'roce_pct': 11.01, 'fcf': 139517496, 'ocf': 142642468, 'capex': 3124972,
                                  'roce_numerator': 42045249, 'roce_denominator': 381962782, 'roce_base': 381962782,
                                  'unit': 'EGP'}}]}, open(Y, 'w', encoding='utf-8'))
yc = os.path.join(tmp, 'yield_out.json')
rc, out = run(['scripts/shard_adapter.py', '--in', Y, '--out', yc])
yd = (json.load(open(yc, encoding='utf-8')).get('entries') or {}).get('DDDD', {})
report(yd.get('yield', {}).get('fcf') == 139517496, 'the yield block survives the conversion', list(yd.keys())[:12])
report(yd.get('record', {}).get('fcf') == {'value': 139517496, 'ocf': 142642468, 'capex': 3124972},
       'the working reaches the record object from the yield block', yd.get('record', {}).get('fcf'))
report(yd.get('record', {}).get('roce', {}).get('denominator') == 381962782,
       'and the denominator travels under the name the join reads', yd.get('record', {}).get('roce'))
report(yd.get('status') == 'read', 'state becomes status, which is a rename and not a new fact', yd.get('status'))
report(yd.get('issuer_as_printed') == 'D PLC' and yd.get('pdf_sha256') == 'abc' and yd.get('read_at') == '2027-01-01',
       'the contract fields the reader wrote are carried through, not filtered out', [k for k in yd if k in ('issuer_as_printed', 'pdf_sha256', 'read_at')])
rc, out = run(['scripts/capital_returns_join.py', '--root', '.', '--manifest', yc, '--dry-run'])
report('no yield block' not in out, 'and the join does not refuse it for a missing yield block', out.strip()[-200:])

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

# 7. THE VOCABULARY CONTROL: a basis the card cannot name fails the build. This is the check that catches a reader's new
# basis word before it reaches a card and prints the absence sentence over a record that has a basis - "single set" was
# exactly that case tonight, and the word is in the card's vocabulary now, so the control uses one that is not.
named = json.load(open('fairvalue/capital_returns.json', encoding='utf-8'))
first = next(c for c, r in named.items() if isinstance(r, dict) and str(r.get('basis') or '').strip())
named[first]['basis'] = 'perimeterless'
vocab = os.path.join(tmp, 'cr_unknown_basis.json')
json.dump(named, open(vocab, 'w', encoding='utf-8'))
rc, out = run(['test_basis_source_quotes.py'], env={'CR_PATH': vocab})
report(rc != 0 and 'perimeterless' in out,
       'a basis the card cannot name fails the vocabulary check', out.strip()[-260:])
rc, out = run(['test_basis_source_quotes.py'])
report(rc == 0, 'and the tree as it stands passes it, so the control is the only thing that made it red', out.strip()[-200:])

# 8. THE FILL FOR A RECORD THAT HAS NEVER CARRIED A FIGURE (main, 1 January 2027, on OBRI). The cash fill used to live
# inside the ratio-fill branch, so a record whose ratio was complete and whose cash figure was absent was reported as a
# disagreement instead of being filled. Three cases, and the two that must NOT fill matter as much as the one that must.
def fill_case(name, record, entry_record, expect):
    root = tempfile.mkdtemp(prefix='fill-')
    os.makedirs(os.path.join(root, 'fairvalue'))
    json.dump({'TESTX': record}, open(os.path.join(root, 'fairvalue', 'capital_returns.json'), 'w', encoding='utf-8'))
    man = os.path.join(root, 'm.json')
    # A VALID ENTRY, because a malformed one is refused before any fill runs - and then the two negative cases would
    # pass for the wrong reason, which is the failure mode this whole file exists to avoid.
    json.dump({'entries': {'TESTX': {'code': 'TESTX', 'status': 'read', 'unit': 'EGP', 'state': 'read',
                                     'period_label': '9M to 30 Sep 2026', 'issuer_as_printed': 'TESTX S.A.E',
                                     'pdf_path': 'x.pdf', 'pdf_sha256': 'abc', 'pdf_note': 'opened',
                                     'text_available': True, 'text_note': 'text layer present',
                                     'read_method': 'image read', 'read_at': '2027-01-01',
                                     'read_at_note': 'one pass', 'source_url': 'https://example.invalid/TESTX.pdf',
                                     'source_url_note': 'index address', 'basis': 'consolidated',
                                     'basis_note': 'the cover says المجمعة',
                                     'yield': {'roce_pct': 10.0, 'fcf': 100, 'ocf': 150, 'capex': 50, 'unit': 'EGP',
                                               'roce_note': 'operating result over capital employed',
                                               'fcf_note': 'operating less capex', 'unit_note': 'EGP'},
                                     'record': entry_record}}}, open(man, 'w', encoding='utf-8'))
    rc, out = run(['scripts/capital_returns_join.py', '--root', root, '--manifest', man])
    rec = json.load(open(os.path.join(root, 'fairvalue', 'capital_returns.json'), encoding='utf-8'))['TESTX']
    got = rec.get('fcf')
    ok = (got is None) if expect is None else (isinstance(got, dict) and got.get('value') == expect
                                               and got.get('ocf') == 150 and got.get('capex') == 50)
    report(ok, name, out.strip()[-160:])

fill_case('a record with no fcf key at all is filled from a reader that carries value, ocf and capex',
          {'roce': {'value': 10.0, 'reason_ar': ''}}, {'fcf': {'value': 100, 'ocf': 150, 'capex': 50}, 'unit': 'EGP'}, 100)
fill_case('and it is NOT filled when the three do not reproduce',
          {'roce': {'value': 10.0, 'reason_ar': ''}}, {'fcf': {'value': 100, 'ocf': 160, 'capex': 50}, 'unit': 'EGP'}, None)
fill_case('and it is NOT filled on a record somebody marked unverified',
          {'roce': {'value': 10.0, 'reason_ar': ''}, 'source': {'unverified_at': '2027-01-01'}},
          {'fcf': {'value': 100, 'ocf': 150, 'capex': 50}, 'unit': 'EGP'}, None)

print('\n%d failure(s)' % len(FAILS))
sys.exit(1 if FAILS else 0)
