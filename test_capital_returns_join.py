#!/usr/bin/env python3
"""test_capital_returns_join.py: every rule the join has, proved on fixtures rather than on the live tree.

The join wrote 154 records before anything ran it but a person. A writer whose rules are only exercised by hand is a writer whose
rules are beliefs, so each rejection path gets an entry here and each write path gets one, and the two checks that had never
fired - the source-pair trip-wire and the withdrawal - get the cases they were built for.

Run: python3 test_capital_returns_join.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'scripts', 'capital_returns_join.py')
fails = 0


def report(ok, name, detail=''):
    global fails
    if not ok:
        fails += 1
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, ('  ' + detail) if not ok and detail else ''))


def base_entry(code, **over):
    e = {'code': code, 'period': '9M to 30 Sep 2026', 'period_label': '9M to 30 Sep 2026',
         'issuer_as_printed': code, 'source_url': 'https://example.invalid/%s.pdf' % code, 'pdf_path': '/tmp/%s.pdf' % code,
         'pdf_sha256': 'a' * 64, 'text_available': False, 'text_note': 'image only', 'read_method': 'image',
         'read_at': '2027-01-01', 'read_at_note': 'pass window', 'status': 'read', 'record': {'code': code},
         'source_url_note': 'from the address file', 'basis': 'consolidated', 'basis_note': 'stated on the cover',
         'yield': {'roce_pct': 10.0, 'roe_pct': None, 'fcf': 1000, 'roce_note': None, 'fcf_note': None,
                   'unit': 'EGP', 'unit_note': 'printed'}}
    e.update(over)
    return e


def run(root):
    q = subprocess.run([sys.executable, SCRIPT, '--root', root, '--manifest', 'fairvalue/m.json',
                        '--findings', os.path.join(root, 'f.json')], capture_output=True, text=True)
    out = q.stdout + q.stderr
    try:
        f = json.load(open(os.path.join(root, 'f.json'), encoding='utf-8'))
    except Exception:
        f = {}
    return q.returncode, out, f


def main():
    tmp = tempfile.mkdtemp()
    try:
        root = os.path.join(tmp, 'root')
        os.makedirs(os.path.join(root, 'fairvalue'))
        recs = {'FILLME': {'status': 'computed', 'roce': {'value': 10.0, 'reason_ar': ''}},
                'WITHME': {'status': 'computed', 'source': {'manifest': 'fairvalue/m.json'},
                           'roce': {'value': 5.0, 'reason_ar': '', 'numerator': 1, 'base': 20}},
                'DIFFER': {'status': 'computed', 'roce': {'value': 99.0, 'reason_ar': ''}}}
        json.dump(recs, open(os.path.join(root, 'fairvalue/capital_returns.json'), 'w', encoding='utf-8'))
        m = {
            'NEWONE': base_entry('NEWONE'),
            'FILLME': base_entry('FILLME', record={'code': 'FILLME', 'roce': {'value': 10.0, 'numerator': 5, 'denominator': 50}}),
            'DIFFER': base_entry('DIFFER'),
            'NOUNIT': base_entry('NOUNIT', yield_={'roce_pct': 10.0}) if False else base_entry('NOUNIT'),
            'CARRIED': base_entry('CARRIED'),
            'REFUSEDX': base_entry('REFUSEDX', status='refused: wrong document'),
            'PAIR': base_entry('PAIR', record={'code': 'PAIR', 'source': {'url': 'https://other.invalid/PAIR.pdf',
                                                                          'local_path': '/tmp/PAIR.pdf'}}),
        }
        m['NOUNIT']['yield'] = dict(m['NOUNIT']['yield']); m['NOUNIT']['yield']['unit'] = None
        m['CARRIED']['yield'] = dict(m['CARRIED']['yield']); m['CARRIED']['yield']['roce_note'] = "not this reader's record"
        m['REFUSEDX']['yield'] = dict(m['REFUSEDX']['yield']); m['REFUSEDX']['yield']['refused'] = True
        # a withdrawal: WITHME's figures came from this manifest, and the manifest no longer carries it
        json.dump(m, open(os.path.join(root, 'fairvalue/m.json'), 'w', encoding='utf-8'))

        rc, out, f = run(root)
        codes = lambda key: [x['code'] for x in f.get(key, [])]
        report('NEWONE' in codes('created'), 'a code with no record is created', out[-300:])
        report('FILLME' in codes('filled'), 'a matching value with no work is filled, not overwritten', out[-300:])
        report('DIFFER' in codes('findings'), 'a differing value is a finding and the record is untouched', out[-300:])
        report('NOUNIT' in codes('malformed') and any(x['code'] == 'NOUNIT' and x['blocking']
                                                      for x in f.get('malformed', [])),
               'a number with no unit is a BLOCKING malformed entry', out[-300:])
        report('CARRIED' in codes('refused'), 'a carried entry cannot feed the join', out[-300:])
        report('REFUSEDX' in codes('refused'), 'a refused status writes nothing', out[-300:])
        report('PAIR' in codes('source_pairs'), 'a record naming a different document is a SOURCE-PAIR warning', out[-300:])
        report('WITHME' in codes('withdrawn'), 'a code the manifest no longer carries is WITHDRAWN', out[-300:])
        after = json.load(open(os.path.join(root, 'fairvalue/capital_returns.json'), encoding='utf-8'))
        report(after['DIFFER']['roce']['value'] == 99.0, 'the differing record still holds its own value', json.dumps(after['DIFFER']))
        report('base' not in after['WITHME']['roce'] and after['WITHME'].get('source', {}).get('withdrawn_at'),
               'the withdrawn record keeps its value and loses its proof', json.dumps(after['WITHME']))
        report('numerator' in after['FILLME']['roce'], 'the filled record now carries its work', json.dumps(after['FILLME']))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d failure(s)' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
