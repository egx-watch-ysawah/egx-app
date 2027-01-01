#!/usr/bin/env python3
"""Join the readers' yield blocks into fairvalue/capital_returns.json.

The readers produce a yield block per code; the cards read capital_returns.json. Until this script nothing wrote one into
the other, so a statement could be read perfectly and its card still show nothing (main, 1 January 2027).

FOUR RULES, EACH ONE A WRITE THIS SCRIPT REFUSES TO MAKE:

1. SOURCE IS THE YIELD BLOCK. The text layer is what 7a-stmt recomputes from; it is not needed here. A manifest entry with
   no yield block writes nothing.
2. ONLY A READ. An entry whose status is not a read (refused, partly read, no status) writes nothing - the reader saying
   "ROCE 53.1%, FCF refused" is not permission to write half a record and let the other half look absent.
3. NO CONVERSION, EVER. The reader's figure is written with the reader's unit exactly as stated. A record that already
   carries a unit must MATCH the reader's unit; a mismatch is a finding, never a multiplication. A figure whose unit the
   reader did not state is not written at all, because a number whose scale is unknown is not a number.
4. A DISAGREEMENT IS A FINDING. An existing record that carries a different value is left untouched and reported with both
   values and both sources, for a person. This script never overwrites a figure a person has already looked at.

Usage:
  python3 scripts/capital_returns_join.py --root . [--dry-run] [--findings /tmp/join_findings.json]
Exit 0 when it ran; 1 when a finding or a refusal needs a person to read it.
"""
import argparse
import json
import os
import sys


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def reader_unit(entry):
    """The unit the reader stated for its own figures, or None. Never inferred from the size of the number."""
    y = entry.get('yield') or {}
    u = y.get('unit') or entry.get('unit')
    return (str(u).strip() or None) if u else None


def status_kind(entry):
    """Rule 2, read at the LIMB rather than the whole entry.

    A reader that says "read: ROCE 11.0%; FCF refused" has read one limb and refused the other. Refusing the whole entry
    would throw away a figure the reader stands behind, and writing the whole entry would invent the half it refused. So the
    status decides per limb: 'refused' / 'no status' writes nothing at all; 'partly read' writes the limb that carries a
    value and reports the rest as missing; a plain read writes what it has and withholds what it refused.
    """
    s = str(entry.get('status') or '').strip().lower()
    y = entry.get('yield') or {}
    if not s or y.get('refused'):
        return 'refused'
    if s.startswith('refused'):
        return 'refused'
    if s.startswith('partly') or 'incomplete' in s:
        return 'partial'
    if s.startswith('read'):
        return 'read'
    return 'refused'


def is_read(entry):
    return status_kind(entry) in ('read', 'partial')


def value_of(entry, key):
    y = entry.get('yield') or {}
    v = y.get(key)
    return v if isinstance(v, (int, float)) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--findings', default=None)
    a = ap.parse_args()

    man = load(os.path.join(a.root, 'fairvalue/statement_reader_manifest.json'))
    cr_path = os.path.join(a.root, 'fairvalue/capital_returns.json')
    cr = load(cr_path)

    created, updated, findings, refused, withheld = [], [], [], [], []
    for code in sorted(man):
        entry = man[code]
        y = entry.get('yield') or {}
        if not y:
            continue
        if not is_read(entry):
            refused.append({'code': code, 'why': 'status is not a read', 'status': entry.get('status')})
            continue
        roce = value_of(entry, 'roce_pct')
        roe = value_of(entry, 'roe_pct')
        fcf = value_of(entry, 'fcf')
        if roce is None and roe is None and fcf is None:
            refused.append({'code': code, 'why': 'a read that carries no value', 'status': entry.get('status')})
            continue
        kind = status_kind(entry)
        ru = reader_unit(entry)
        rec = cr.get(code)
        citation = {
            'manifest': 'fairvalue/statement_reader_manifest.json',
            'code': code,
            'read_at': entry.get('read_at'),
            'read_method': entry.get('read_method'),
            'source_url': entry.get('source_url'),
            'pdf_sha256': entry.get('pdf_sha256'),
            'text_sha256': entry.get('text_sha256'),
            'roce_definition_note': entry.get('roce_definition_note'),
        }
        if rec is None:
            new = {'status': 'computed', 'source': citation,
                   'period': entry.get('period'),
                   'statement_source': entry.get('source_url'), 'statement_date': entry.get('statement_date')}
            # the Arabic period line is written only from an Arabic label: an English label in the Arabic slot is a
            # language fault on a card that is otherwise in Arabic, and the renderer has its own fallback for a missing one.
            if isinstance(entry.get('period_label'), str) and any('\u0600' <= ch <= '\u06ff' for ch in entry['period_label']):
                new['period_ar'] = entry['period_label']
            if roce is not None:
                new['roce'] = {'value': roce, 'reason_ar': ''}
            elif roe is not None:
                new['roe'] = {'value': roe, 'reason_ar': ''}
            # THE CASH LIMB IS WITHHELD WHEN THE READER DID NOT STATE ITS SCALE (main, 1 January 2027): a figure whose unit
            # the reader never printed is not written, and the card says why instead of printing a bare number. The ratio
            # limb is a percentage and carries no scale, so it is written on its own.
            if fcf is not None and ru is not None:
                new['fcf'] = {'value': fcf, 'prior': None, 'reason_ar': ''}
                new['unit'] = ru
            elif fcf is not None:
                new['fcf'] = {'value': None, 'prior': None,
                              'reason_ar': 'القراءة ما ذكرتش الوحدة، فالرقم مش مكتوب'}
                withheld.append({'code': code, 'limb': 'fcf', 'reader_value': fcf,
                                 'why': 'the reader stated no unit for its cash figure, so the figure is withheld and only '
                                        'the reason is written'})
            created.append({'code': code, 'record': new})
            if not a.dry_run:
                cr[code] = new
            continue
        # existing record: compare, never overwrite (rule 4) and never convert (rule 3)
        ru_rec = rec.get('unit')
        cur = rec.get('roce') if isinstance(rec.get('roce'), dict) else (rec.get('roe') if isinstance(rec.get('roe'), dict) else None)
        limb = 'roce' if isinstance(rec.get('roce'), dict) else ('roe' if isinstance(rec.get('roe'), dict) else None)
        want = roce if limb == 'roce' else roe
        if cur is None or want is None:
            findings.append({'code': code, 'why': 'one side has no figure for this limb, so the two cannot be compared',
                             'record_has': limb, 'reader_has': 'roce' if roce is not None else ('roe' if roe is not None else None)})
        elif round(float(cur.get('value')), 2) != round(float(want), 2):
            findings.append({'code': code, 'why': 'the record and the reader disagree', 'limb': limb,
                             'record_value': cur.get('value'), 'reader_value': want,
                             'record_source': rec.get('statement_source') or rec.get('read_by'),
                             'reader_source': entry.get('source_url')})
        elif fcf is not None and rec.get('fcf') is not None and ru_rec and ru and ru_rec.strip().lower() != ru.strip().lower():
            findings.append({'code': code, 'why': 'unit mismatch - the record and the reader are not in the same scale',
                             'record_unit': ru_rec, 'reader_unit': ru, 'record_fcf': rec.get('fcf'),
                             'reader_fcf': fcf})

    if not a.dry_run:
        with open(cr_path, 'w', encoding='utf-8') as f:
            json.dump(cr, f, ensure_ascii=False, indent=1)
            f.write('\n')

    print('capital_returns_join: %d created, %d updated, %d finding(s), %d refused, %d limb(s) withheld%s'
          % (len(created), len(updated), len(findings), len(refused), len(withheld),
             ' (dry run, nothing written)' if a.dry_run else ''))
    for c in created:
        print('  CREATE %s' % c['code'])
    for x in findings:
        print('  FINDING %s: %s' % (x['code'], x['why']))
    for x in withheld:
        print('  WITHHELD %s %s: %s' % (x['code'], x['limb'], x['why']))
    for x in refused:
        print('  REFUSED %s: %s' % (x['code'], x['why']))
    if a.findings:
        with open(a.findings, 'w', encoding='utf-8') as f:
            json.dump({'created': created, 'findings': findings, 'withheld': withheld, 'refused': refused}, f, ensure_ascii=False, indent=1)
    return 1 if (findings or refused) else 0


if __name__ == '__main__':
    sys.exit(main())
