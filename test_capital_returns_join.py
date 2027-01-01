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


def run(root, manifests=('fairvalue/m.json',)):
    cmd = [sys.executable, SCRIPT, '--root', root, '--findings', os.path.join(root, 'f.json')]
    for m in manifests:
        cmd += ['--manifest', m]
    q = subprocess.run(cmd, capture_output=True, text=True)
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
                'DIFFER': {'status': 'computed', 'roce': {'value': 99.0, 'reason_ar': ''}},
                # A BASIS BELONGS TO THE DOCUMENT THE FIGURES CAME FROM (main, 1 January 2027, from SCEM): MISDOC's record
                # names one document and the entry names another, so the entry's basis is not this record's basis.
                'MISDOC': {'status': 'computed', 'basis': 'standalone',
                           'source': {'manifest': 'fairvalue/m.json', 'source_url': 'https://example.invalid/MISDOC-other.pdf'},
                           'roce': {'value': 3.0, 'reason_ar': ''}},
                'SAMEDOC': {'status': 'computed', 'basis': 'consolidated',
                            'source': {'manifest': 'fairvalue/m.json', 'source_url': 'https://example.invalid/SAMEDOC.pdf'},
                            'roce': {'value': 4.0, 'reason_ar': ''}},
                # A BASIS THE READER RECORDED IS NOT LOST BECAUSE THE RECORD ALREADY EXISTED (main, 1 January 2027)
                'FILLBASIS': {'status': 'computed',
                              'source': {'manifest': 'fairvalue/m.json', 'source_url': 'https://example.invalid/FILLBASIS.pdf'},
                              'roce': {'value': 6.0, 'reason_ar': ''}},
                'KEEPBASIS': {'status': 'computed', 'basis': 'standalone',
                              'source': {'manifest': 'fairvalue/m.json', 'source_url': 'https://example.invalid/KEEPBASIS.pdf'},
                              'roce': {'value': 7.0, 'reason_ar': ''}}}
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
            'MISDOC': base_entry('MISDOC'),
            'SAMEDOC': base_entry('SAMEDOC'),
            'FILLBASIS': base_entry('FILLBASIS', basis='consolidated',
                                    basis_note='the statement titles read المجمعة on every page'),
            'KEEPBASIS': base_entry('KEEPBASIS', basis='consolidated'),
        }
        m['NOUNIT']['yield'] = dict(m['NOUNIT']['yield']); m['NOUNIT']['yield']['unit'] = None
        m['CARRIED']['yield'] = dict(m['CARRIED']['yield']); m['CARRIED']['yield']['roce_note'] = "not this reader's record"
        m['REFUSEDX']['yield'] = dict(m['REFUSEDX']['yield']); m['REFUSEDX']['yield']['refused'] = True
        # a withdrawal: WITHME's figures came from this manifest, and the manifest no longer carries it
        json.dump(m, open(os.path.join(root, 'fairvalue/m.json'), 'w', encoding='utf-8'))
        # TWO FILINGS, ONE CODE: the same period filed as a consolidated and as a separate statement is two documents and
        # two readings, not a duplicate entry.
        m2 = {'SAMEDOC': base_entry('SAMEDOC', source_url='https://example.invalid/SAMEDOC-separate.pdf',
                                    basis='standalone', pdf_sha256='b' * 64,
                                    record={'code': 'SAMEDOC', 'roce': {'value': 4.0, 'numerator': 4, 'denominator': 100}}),
              # THE SAME DOCUMENT AT TWO ADDRESSES IS NOT TWO FILINGS (main, 1 January 2027, from RAYA, MFPC and RAKT):
              # the hash decides before the URL does.
              'MISDOC': base_entry('MISDOC', source_url='https://example.invalid/MISDOC-mirror.pdf',
                                   basis='consolidated')}
        json.dump(m2, open(os.path.join(root, 'fairvalue/m2.json'), 'w', encoding='utf-8'))

        rc, out, f = run(root)
        rc2, out2, f2 = run(root, ('fairvalue/m.json', 'fairvalue/m2.json'))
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
        report(any(x['code'] == 'FILLBASIS' and x.get('limb') == 'basis' for x in f.get('filled', [])),
               'a basis the reader recorded reaches a record that had none', out[-400:])
        _fb = after.get('FILLBASIS') or {}
        report(_fb.get('basis') == 'consolidated' and isinstance((_fb.get('source') or {}).get('basis_source'), dict)
               and 'المجمعة' in str((_fb.get('source') or {}).get('basis_source', {}).get('quote', '')),
               'the filled basis carries the reader\'s line beside it', json.dumps(_fb, ensure_ascii=False)[:300])
        report(any(x['code'] == 'KEEPBASIS' and x.get('limb') == 'basis' for x in f.get('findings', [])),
               'a record whose basis differs from the reader\'s is a finding, not an overwrite', out[-400:])
        report((after.get('KEEPBASIS') or {}).get('basis') == 'standalone',
               'the disagreeing record keeps its own basis', json.dumps(after.get('KEEPBASIS'), ensure_ascii=False)[:200])
        report('MISDOC' in codes('unattributed'),
               'an entry naming a different document does not attribute its basis to the record', out[-400:])
        report(after['MISDOC'].get('basis') == 'standalone',
               'the record whose document differs keeps its own basis', json.dumps(after.get('MISDOC')))
        report('SAMEDOC' not in codes('unattributed'),
               'an entry naming the record\'s own document attributes its basis', out[-400:])
        report('SAMEDOC' in [x['code'] for x in f2.get('other_filings', [])],
               'a second filing for the same period is an OTHER-FILING, not a duplicate finding', out2[-400:])
        report(not [x for x in f2.get('findings', []) if x['code'] == 'SAMEDOC' and 'two manifests carry this code' in x['why']],
               'a second filing is never reported as a duplicate entry', out2[-400:])
        _dups = [x for x in f2.get('findings', []) if x['code'] == 'MISDOC' and 'two manifests carry this code' in x['why']]
        report(bool(_dups) and _dups[0].get('same_document_sha256') == 'a' * 64,
               'the same document at two addresses is a duplicate entry, decided on the hash', json.dumps(f2.get('findings', []))[:400])
        report('MISDOC' not in [x['code'] for x in f2.get('other_filings', [])],
               'a mirror is never reported as a second filing', out2[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('\n%d failure(s)' % fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
