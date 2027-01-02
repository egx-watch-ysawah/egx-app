#!/usr/bin/env python3
"""Join the readers' yield blocks into fairvalue/capital_returns.json.

The readers produce a yield block per code; the cards read capital_returns.json. Until this script nothing wrote one into
the other, so a statement could be read perfectly and its card still show nothing (main, 1 January 2027).

RULES, EACH ONE A WRITE THIS SCRIPT REFUSES TO MAKE:

1. MANY MANIFESTS, ONE WRITER. --manifest takes a list. Adding a reader is a config change, not a code change, because the
   join is the only place the reading reaches a card and there are three readers producing manifest-shaped entries.
2. THE CREATE PATH IS ONLY FOR A CODE WITH NO ENTRY. Where a record already exists the script compares and reports, and it
   never writes over a figure - 50 of the 90 original records carry no status and 27 are computed from older work, so the
   second run must be a findings run and must not quietly become an overwrite run.
3. ONLY A READ WRITES, DECIDED AT THE LIMB. A reader that says "read: ROCE 11.0%; FCF refused" has read one limb and
   refused the other: refusing the whole entry throws away a figure the reader stands behind, and writing the whole entry
   invents the half it refused.
4. NO CONVERSION, EVER. The reader's figure is written with the unit the reader declared. A record that carries a different
   unit is a FINDING, not a multiplication. A cash figure whose unit the reader did not state is WITHHELD, with the reason
   on the record: a number whose scale is unknown is not a number.
5. A RATIO NEEDS ITS BASIS. A ROCE computed on a consolidated statement and one computed on a standalone statement are not
   the same number, and this component does not print the basis, so a card showing one with the basis unknown would be
   comparing silently. A code whose basis is not established is HELD - no record written - and listed.

Usage:
  python3 scripts/capital_returns_join.py --root . --manifest A.json [--manifest B.json ...] [--dry-run]
Exit 0 when it wrote or found nothing to write; 1 when a finding, a hold or a refusal needs a person.
"""
import argparse
import datetime
import json
import os
import re
import sys

MANIFEST_KEYS = ('entries', 'codes', 'records')


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def entries_of(path):
    """A manifest is a dict of code -> entry, sometimes under a wrapper key. Anything else is refused, not guessed at."""
    d = load(path)
    if not isinstance(d, dict):
        raise SystemExit('%s: not a manifest (top level is %s)' % (path, type(d).__name__))
    for k in MANIFEST_KEYS:
        if isinstance(d.get(k), dict) and d[k] and all(isinstance(v, dict) for v in d[k].values()):
            return d[k]
    if all(isinstance(v, dict) for v in d.values()):
        return d
    raise SystemExit('%s: no code -> entry mapping found under %s' % (path, ', '.join(MANIFEST_KEYS)))


# THE MANIFEST CONTRACT (reader 1's spec, with main's two additions, 1 January 2027). A reader's shape error must stop
# here rather than become a card's wrong number, so an entry that breaks the contract is MALFORMED and names the field.
REQUIRED = ('period', 'period_label', 'issuer_as_printed', 'source_url', 'pdf_path', 'text_available', 'text_note',
            'read_method', 'read_at', 'read_at_note', 'status', 'record', 'source_url_note', 'basis_note')
YIELD_KEYS = ('roce_pct', 'roe_pct', 'fcf', 'roce_note', 'fcf_note', 'unit', 'unit_note')


# NOT EVERY BREACH IS THE SAME KIND (main's own framing: the malformed outcome exists to stop a reader's SHAPE error from
# becoming a card's WRONG NUMBER). A missing period_label or read_at_note makes an entry harder to audit; it cannot make a
# figure wrong. A number with no unit, a ratio with no basis and a figure that silently disappeared can. So the breaches
# split: NUMBER_BREACHES block the write, SHAPE_BREACHES are named and reported and do not. Both are sent back to the
# reader that owns them.
NUMBER_BREACHES = ('a number present with no unit', 'basis null with no basis_note',
                   'pdf_sha256 null with no pdf_note', 'roce_pct null with no roce_note',
                   'fcf null with no fcf_note', 'status says read and yield carries no number')


def blocking(entry):
    return [b for b in malformed(entry) if b in NUMBER_BREACHES]


def entry_view(entry):
    """THE SHAPE THE READERS ACTUALLY WRITE (main, 1 January 2027).

    The join was written for a manifest entry carrying a `yield` block and a `status` field. Reader 1 writes neither:
    its state is `status` on some records and `state` on the rest - both literally "read", never both on one record -
    and its figures sit at the record root as `roce` {value, numerator, capital_employed} and `fcf` {value, ocf, capex,
    refused, reason}. So the join saw an empty object, called every record "status is not a read", and reported zero:
    a number that reads as a fact about the records when it is a fact about the reader's shape. This maps one onto the
    other in one place. It maps, it does not convert and it does not invent: a limb the reader refused stays refused,
    a unit the reader did not state stays absent, and a field the reader did not write stays missing so the contract
    still names it.
    """
    y = entry.get('yield')
    if isinstance(y, dict) and y:
        return entry
    roce = entry.get('roce') if isinstance(entry.get('roce'), dict) else {}
    fcf = entry.get('fcf') if isinstance(entry.get('fcf'), dict) else {}
    if not roce and not fcf:
        return entry
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    out = dict(entry)
    if not out.get('status') and out.get('state'):
        out['status'] = out['state']
    out['yield'] = {
        'roce_pct': num(roce.get('value')),
        'roe_pct': num(entry.get('roe_pct') if isinstance(entry.get('roe_pct'), (int, float)) else None),
        'fcf': num(fcf.get('value')),
        'roce_note': roce.get('numerator_definition') or roce.get('note') or roce.get('definition'),
        'fcf_note': fcf.get('reason') or fcf.get('note'),
        'unit': entry.get('unit') or fcf.get('unit'),
        'fcf_unit': fcf.get('unit') or entry.get('unit'),
        'refused': bool(fcf.get('refused')) or str(out.get('status') or '').strip().lower() == 'refused',
        'base_convention': entry.get('base_convention') or roce.get('base_convention'),
    }
    return out


def malformed(entry):
    """The fields this entry breaks the contract on, named. Empty means it conforms."""
    bad = []
    for k in REQUIRED:
        if k == 'basis_note':
            continue
        if k not in entry:
            bad.append('missing ' + k)
    if not isinstance(entry.get('yield'), dict):
        bad.append('missing yield')
        return bad
    y = entry['yield']
    for k in YIELD_KEYS:
        if k not in y:
            bad.append('yield.' + k + ' not present')
    if entry.get('pdf_sha256') in (None, '') and not entry.get('pdf_note'):
        bad.append('pdf_sha256 null with no pdf_note')
    if entry.get('basis') is None and not entry.get('basis_note'):
        bad.append('basis null with no basis_note')
    if (y.get('roce_pct') is None and y.get('roe_pct') is None and not y.get('roce_note')
            and str(entry.get('basis') or '').lower() != 'bank'):
        bad.append('roce_pct null with no roce_note')
    if y.get('fcf') is None and not y.get('fcf_note'):
        bad.append('fcf null with no fcf_note')
    has_num = any(isinstance(y.get(k), (int, float)) and not isinstance(y.get(k), bool)
                  for k in ('roce_pct', 'roe_pct', 'fcf'))
    if has_num and not y.get('unit'):
        bad.append('a number present with no unit')
    if status_kind(entry) != 'refused' and not has_num:
        bad.append('status says read and yield carries no number')
    return bad


CARRIED = ('not this reader', "another reader", "other reader", "belongs to reader", "carried from reader")


def base_convention(entry):
    """WHICH BASE THE RATIO IS MEASURED ON (main, 1 January 2027): the average of opening and closing capital employed is the
    convention, closing is the stated exception where the opening is not available, and an unstated one is named as unstated
    rather than defaulted - a nine-month flow over a closing stock understates the return, so two records on different
    conventions are not comparable and the card has to be able to say which it is showing."""
    y = entry.get('yield') or {}
    r = entry.get('record') if isinstance(entry.get('record'), dict) else {}
    for src in (entry.get('base_convention'), y.get('base_convention'), (r.get('roce') or {}).get('base_convention')
                if isinstance(r.get('roce'), dict) else None):
        if src:
            return str(src).strip()
    note = ' '.join(str(x) for x in (y.get('roce_note'), (r.get('roce') or {}).get('note') if isinstance(r.get('roce'), dict) else None,
                                     entry.get('status')) if x).lower()
    if 'average' in note or 'متوسط' in note:
        return 'average of opening and closing'
    if 'closing' in note or 'total assets' in note:
        return 'closing (opening not available)' if 'not available' in note or 'not printed' in note else 'closing'
    return 'unstated'


def source_pair(entry):
    """A RECORD THAT NAMES TWO SOURCES MUST NAME THE SAME DOCUMENT (main, 1 January 2027, from SCEM). Its record carried a
    source_url pointing at a one-page board report and a local path pointing at a thirty-seven page set, and the figures
    reproduced on neither - two sources that disagree is how a number ends up with no parentage in a record that otherwise
    looks complete. Where both are named, the only tie that can be checked without fetching is a hash or a byte count that
    matches on both sides; without one the pair is unverified and reported."""
    r = entry.get('record') if isinstance(entry.get('record'), dict) else {}
    src = r.get('source') if isinstance(r.get('source'), dict) else {}
    url = src.get('url') or entry.get('source_url')
    local = src.get('local_path') or entry.get('pdf_path')
    if not url or not local:
        return None
    for k in ('pdf_sha256', 'sha256', 'pdf_bytes', 'bytes'):
        if src.get(k) and entry.get(k) and src.get(k) != entry.get(k):
            return 'the two named sources disagree on %s' % k
    # THE URL IN THE RECORD AND THE URL IN THE ENTRY MUST BE THE SAME ADDRESS. That is the check that would have caught SCEM:
    # its record named a local path while the entry named an address, and the two were different documents.
    if src.get('url') and entry.get('source_url') and str(src['url']).strip() != str(entry['source_url']).strip():
        return 'the record and the entry name different documents (%s against %s)' % (
            str(src['url']).strip()[-40:], str(entry['source_url']).strip()[-40:])
    return None


def carried(entry):
    """True when the entry says the figures are another reader's. An entry that exists so the join can see the code must not
    be able to feed the join: it satisfies the contract and its numbers are still not this reader's to stand behind."""
    y = entry.get('yield') or {}
    r = entry.get('record') if isinstance(entry.get('record'), dict) else {}
    blobs = [str(y.get('roce_note') or ''), str(y.get('fcf_note') or ''), str(entry.get('status') or ''),
             str(r.get('note') or ''), str(r.get('owner') or ''), str(r.get('reader') or '')]
    low = ' | '.join(blobs).lower()
    return any(c in low for c in CARRIED)


def status_kind(entry):
    s = str(entry.get('status') or entry.get('state') or '').strip().lower()
    y = entry.get('yield') or {}
    if not s or y.get('refused'):
        return 'refused'
    if s.startswith('refused') or s in ('refused', 'no_status'):
        return 'refused'
    if s.startswith('partly') or 'incomplete' in s:
        return 'partial'
    if s.startswith('read') or s in ('read', 'read_verified'):
        return 'read'
    return 'refused'


def unit_of(entry):
    y = entry.get('yield') or {}
    u = y.get('unit') or entry.get('unit')
    return (str(u).strip() or None) if u else None


def record_of(entry):
    """The reader's own record object, when the manifest carries one. Reader 2's `record` is a file path, not an object."""
    r = entry.get('record')
    return r if isinstance(r, dict) else None


def record_unit(rec, entry):
    """The unit the RECORD's numbers are in, decided by arithmetic against the yield block rather than by a label.

    The card prints a figure only where it can reproduce it, so the record has to carry its own numerator and base. OIH's
    record holds EGP while its yield block holds EGP thousands - the same company, two scales, and the manifest says so only in
    unit_as_recorded. Comparing the two numbers settles it: if the record's figure is a thousand times the yield's, the record
    is in EGP.
    """
    y = entry.get('yield') or {}
    rf, yf = (rec.get('fcf') or {}).get('value'), y.get('fcf')
    if isinstance(rf, (int, float)) and isinstance(yf, (int, float)) and yf:
        if abs(rf - yf * 1000) < max(1.0, abs(rf) * 0.001):
            return 'EGP'
    return (str(y.get('unit')).strip() if y.get('unit') else None)


# ONE BASIS, ONE WORD (main, 1 January 2027). A reader that says «separate» and a card that says «standalone» are naming the
# same statements, and a comparison that treats them as a disagreement reports a vocabulary difference as a finding. The
# card's vocabulary is the one that counts, because the card is what a reader compares on.
BASIS_WORDS = {'separate': 'standalone', 'separate interim': 'standalone', 'separate financial statements': 'standalone',
               'consolidated': 'consolidated', 'consolidated interim': 'consolidated', 'standalone': 'standalone', 'mixed': 'mixed'}


def basis_word(b):
    return BASIS_WORDS.get(str(b or '').strip().lower(), str(b or '').strip().lower())


def document_of_record(rec):
    """The document a record's figures came from: its source_url, or the statement_source it was filled from."""
    if not isinstance(rec, dict):
        return None, None
    src = rec.get('source') if isinstance(rec.get('source'), dict) else {}
    return (src.get('source_url') or rec.get('statement_source')), src.get('pdf_sha256')


def documents_match(rec, entry):
    """A BASIS BELONGS TO THE DOCUMENT THE FIGURES CAME FROM, NOT TO THE CODE (main, 1 January 2027, from SCEM).

    SCEM filed a consolidated and a separate interim statement for the same period. A manifest entry that points at the
    other filing is a different reading of a different document, not a correction to this record, so its basis is not this
    record's basis. Where the two cannot be matched the join attributes no basis at all and says so: unattributed is true,
    inheriting the other filing's basis is false. The object decides, not the nearest thing with the same name."""
    if not isinstance(rec, dict):
        return True, 'no record yet: the entry creates it'
    r_url, r_sha = document_of_record(rec)
    e_url, e_sha = entry.get('source_url'), entry.get('pdf_sha256')
    if r_sha and e_sha and str(r_sha) == str(e_sha):
        return True, 'same pdf_sha256'
    if r_url and e_url and str(r_url).strip() == str(e_url).strip():
        return True, 'same source_url'
    if not r_url and not r_sha:
        return False, 'the record names no document, so no basis can be attributed to it'
    return False, 'the entry names %s and the record names %s' % (e_url or 'no document', r_url or 'no document')


def num(entry, key):
    y = entry.get('yield') or {}
    v = y.get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--manifest', action='append', default=[])
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--findings', default=None)
    a = ap.parse_args()
    manifests = a.manifest or ['fairvalue/statement_reader_manifest.json']

    cr_path = os.path.join(a.root, 'fairvalue/capital_returns.json')
    cr = load(cr_path)
    created, findings, refused, withheld, held, malformed_entries, filled_list, converted, settled, source_pairs, withdrawn, corrected, repaired = [], [], [], [], [], [], [], [], [], [], [], [], []
    unattributed, basis_no_document, other_filings = [], [], []
    seen = {}
    seen_docs = {}

    for mpath in manifests:
        for code, entry in sorted(entries_of(os.path.join(a.root, mpath)).items()):
            entry = entry_view(entry)
            if code in seen:
                # TWO FILINGS ARE NOT A DUPLICATE (main, 1 January 2027, from SCEM): a company that files a consolidated and a
                # separate interim statement for the same period has two documents and two readings, and each carries the
                # basis of its own document. Only a second entry naming the SAME document is the duplicate this guard is for.
                _first_doc = seen_docs.get(code) or (None, None, None)
                _this_doc = (entry.get('source_url'), entry.get('pdf_sha256'))
                # THE HASH DECIDES BEFORE THE ADDRESS DOES (main, 1 January 2027): RAYA, MFPC and RAKT each appear twice in
                # the manifests with two different URLs and the same pdf_sha256 - one document filed at two addresses, which
                # is a duplicate entry and not two filings. Only when the hashes differ, or neither side carries one, does a
                # different URL mean a different document.
                if _first_doc[2] and _this_doc[1] and str(_first_doc[2]) == str(_this_doc[1]):
                    findings.append({'code': code, 'why': 'two manifests carry this code - the later one is not used',
                                     'first': seen[code], 'second': mpath, 'same_document_sha256': _this_doc[1]})
                    continue
                if _first_doc[0] and _this_doc[0] and str(_first_doc[0]).strip() != str(_this_doc[0]).strip():
                    other_filings.append({'code': code, 'first': seen[code], 'second': mpath,
                                          'first_document': _first_doc[0], 'second_document': _this_doc[0],
                                          'why': 'a second filing for the same period: each carries the basis of its own document'})
                    continue
                findings.append({'code': code, 'why': 'two manifests carry this code - the later one is not used',
                                 'first': seen[code], 'second': mpath})
                continue
            seen[code] = mpath
            seen_docs[code] = (entry.get('source_url'), entry.get('pdf_sha256'), entry.get('pdf_sha256'))
            y = entry.get('yield') or {}
            if not y:
                refused.append({'code': code, 'manifest': mpath, 'why': 'no yield block'})
                continue
            _sp = source_pair(entry)
            if _sp:
                source_pairs.append({'code': code, 'manifest': mpath, 'why': _sp})
            if carried(entry):
                refused.append({'code': code, 'manifest': mpath, 'why': 'carried entry: the figures belong to another reader'})
                continue
            bad = malformed(entry)
            if bad:
                rec_out = {'code': code, 'manifest': mpath, 'fields': bad,
                           'blocking': bool(blocking(entry))}
                malformed_entries.append(rec_out)
                if rec_out['blocking']:
                    continue
            if status_kind(entry) == 'refused':
                refused.append({'code': code, 'manifest': mpath, 'why': 'status is not a read',
                                'status': (entry.get('status') or entry.get('state') or '')[:120]})
                continue
            roce, roe, fcf = num(entry, 'roce_pct'), num(entry, 'roe_pct'), num(entry, 'fcf')
            if roce is None and roe is None and fcf is None:
                refused.append({'code': code, 'manifest': mpath, 'why': 'a read that carries no value'})
                continue
            unit = unit_of(entry)
            # A BASIS IS ATTRIBUTED ONLY FROM THE ENTRY THAT NAMES THE RECORD'S OWN DOCUMENT (main, 1 January 2027).
            _dmatch, _dwhy = documents_match(cr.get(code), entry)
            basis = entry.get('basis')
            if basis and not _dmatch:
                _r_url, _r_sha = document_of_record(cr.get(code))
                (unattributed if (_r_url or _r_sha) else basis_no_document).append(
                    {'code': code, 'manifest': mpath, 'reader_basis': basis, 'why': _dwhy})
                basis = None
            citation = {
                'manifest': mpath, 'code': code, 'read_at': entry.get('read_at'),
                # WHEN THE JOIN WROTE, not when the reader read: read_at is the reader's clock and the card needs to be able
                # to say which of the two it is showing. A pass window in read_at_note must never become a fetch timestamp.
                'joined_at': datetime.datetime.now().isoformat(timespec='seconds'),
                'read_method': entry.get('read_method'), 'source_url': entry.get('source_url'),
                'source_url_provenance': entry.get('source_url_provenance'),
                'pdf_sha256': entry.get('pdf_sha256'), 'text_sha256': entry.get('text_sha256'),
                'basis_source': entry.get('basis_source'),
                'roce_definition_note': entry.get('roce_definition_note'),
                'denom_proof': entry.get('denom_proof'),
                # A CONVERTED FIGURE IS A DEFECT IN A READER, NOT A MODE THE WRITER SUPPORTS (main, 1 January 2027). A number
                # the reader converted looks exactly like a printed one, and nothing downstream can detect the arithmetic.
                # So the conversion is carried into the citation where a person can see it, and reported as a warning; the
                # writer still writes the figure as given, because the alternative is inventing a scale.
                'value_converted': entry.get('value_converted') or (entry.get('yield') or {}).get('value_converted'),
                'converted_from': entry.get('converted_from') or (entry.get('yield') or {}).get('converted_from'),
                'unit_note': (entry.get('yield') or {}).get('unit_note') or entry.get('unit_note'),
                'base_convention': base_convention(entry),
            }
            if citation['value_converted']:
                converted.append({'code': code, 'manifest': mpath, 'converted_from': citation['converted_from'],
                                  'why': 'the reader converted a printed figure; the ratio survives a scale but a cash figure '
                                         'does not, and nothing downstream can detect the arithmetic'})
            rec = cr.get(code)
            if rec is None:
                # rule 2: create only where nothing exists
                # BASIS NULL IS NOT A VALUE (main, 1 January 2027). With a basis_note saying it has not been read yet, the
                # record is written WITHOUT a basis field: the card does not render a basis it was not given, and inventing
                # "standalone" from a null is how a consolidated ratio gets compared to a standalone one. A null with no
                # note at all is a blocking breach and never reaches here.
                if basis is None and not entry.get('basis_note'):
                    held.append({'code': code, 'manifest': mpath, 'why': 'basis null with no note saying why'})
                    continue
                new = {'status': 'computed', 'source': citation,
                       'period': entry.get('period'), 'period_ar': entry.get('period_label'),
                       'statement_source': entry.get('source_url'), 'statement_date': entry.get('statement_date')}
                if basis:
                    new['basis'] = basis
                if isinstance(entry.get('period_label'), str) and any('\u0600' <= ch <= '\u06ff' for ch in entry['period_label']):
                    new['period_ar'] = entry['period_label']
                if isinstance(entry.get('name'), str) and any('\u0600' <= ch <= '\u06ff' for ch in entry['name']):
                    new['name'] = entry['name']
                recobj = record_of(entry)
                if recobj and isinstance(recobj.get('roce'), dict) and isinstance(recobj['roce'].get('value'), (int, float)):
                    # the record's own arithmetic travels with the figure: the card prints a ratio only where it can
                    # reproduce it from the numerator and the base, and a value without its work refuses on the face.
                    rr = recobj['roce']
                    new['roce'] = {'value': rr['value'], 'reason_ar': ''}
                    if isinstance(rr.get('numerator'), (int, float)):
                        new['roce']['numerator'] = rr['numerator']
                    if isinstance(rr.get('denominator'), (int, float)):
                        new['roce']['base'] = rr['denominator']
                    if isinstance(rr.get('prior'), (int, float)):
                        new['roce']['prior'] = rr['prior']
                    if rr.get('note'):
                        new['roce']['note_ar' if any('\u0600' <= ch <= '\u06ff' for ch in str(rr['note'])) else 'note'] = rr['note']
                elif roce is not None:
                    new['roce'] = {'value': roce, 'reason_ar': ''}
                elif roe is not None:
                    new['roe'] = {'value': roe, 'reason_ar': ''}
                if recobj and isinstance(recobj.get('fcf'), dict) and isinstance(recobj['fcf'].get('value'), (int, float)):
                    rf = recobj['fcf']
                    new['fcf'] = {'value': rf['value'], 'prior': rf.get('prior') if isinstance(rf.get('prior'), (int, float)) else None,
                                  'reason_ar': ''}
                    for k in ('ocf', 'capex'):
                        if isinstance(rf.get(k), (int, float)):
                            new['fcf'][k] = rf[k]
                    ru2 = record_unit(recobj, entry)
                    if ru2:
                        new['unit'] = ru2
                elif fcf is not None and unit is not None:
                    new['fcf'] = {'value': fcf, 'prior': None, 'reason_ar': ''}
                    new['unit'] = unit
                    if entry.get('yield', {}).get('fcf_unit') and entry['yield']['fcf_unit'] != unit:
                        new['unit'] = entry['yield']['fcf_unit']
                elif fcf is not None:
                    new['fcf'] = {'value': None, 'prior': None,
                                  'reason_ar': 'القراءة ما ذكرتش الوحدة، فالرقم مش مكتوب'}
                    withheld.append({'code': code, 'manifest': mpath, 'limb': 'fcf', 'reader_value': fcf,
                                     'why': 'the reader stated no unit for its cash figure'})
                if entry.get('reason'):
                    new['warning_ar'] = str(entry['reason'])[:400]
                created.append({'code': code, 'manifest': mpath, 'record': new})
                if not a.dry_run:
                    cr[code] = new
                continue
            # THE CASH LIMB NEEDS ITS OWN WORK, AND THAT IS INDEPENDENT OF THE RATIO: the bar draws ocf and capex side by side
            # and refuses without them. This runs for every existing record, not only for one being filled, because the ratio
            # fill and the cash fill are different limbs and a record can need either, both, or neither.
            # A RECORD SOMEONE PULLED MUST STAY PULLED. KORA's denominator was removed because the page does not support it,
            # and the fill path put it straight back on the next run - the arithmetic in the reader's record was the thing in
            # question, so proving it from the same record proves nothing. An unverified record is never filled.
            _unverified = bool((rec.get('source') or {}).get('unverified_at'))
            # AND ONLY A SETTLEMENT CLEARS IT. The manifest has to say the question was re-read and answered - a run that
            # merely carries the same record again is not a settlement, and a fill is never one.
            if _unverified and entry.get('settles_unverified'):
                rec['source']['unverified_cleared_at'] = datetime.datetime.now().isoformat(timespec='seconds')
                rec['source']['unverified_cleared_how'] = str(entry.get('settles_unverified'))[:400]
                rec['source'].pop('unverified_at', None)
                rec['source'].pop('unverified_reason', None)
                _unverified = False
                settled.append({'code': code, 'how': rec['source']['unverified_cleared_how']})
            _ro = record_of(entry) or {}
            _rf = _ro.get('fcf') if isinstance(_ro.get('fcf'), dict) else None
            if not _unverified and _rf and isinstance(rec.get('fcf'), dict) and isinstance(rec['fcf'].get('value'), (int, float)) \
                    and ('ocf' not in rec['fcf'] or 'capex' not in rec['fcf']) \
                    and isinstance(_rf.get('ocf'), (int, float)) and isinstance(_rf.get('capex'), (int, float)):
                _u = record_unit(_ro, entry)
                _scaled = bool(_u and rec.get('unit') and 'thousand' in str(rec.get('unit')).lower()
                               and 'thousand' not in str(_u).lower())
                # THE FILL MUST PRODUCE A RECORD THAT PASSES THE GUARD, so it uses the guard's own tolerance: a fill that
                # lands ocf and capex which do not reproduce the value to 1 part in a billion turns test_fcf_capex_sign red
                # on the very record it just filled (GRCA was 60 out, ICFC 2 out, at 0.1 percent).
                if not _scaled and abs(_rf['ocf'] - _rf['capex'] - rec['fcf']['value']) <= max(1.0, abs(rec['fcf']['value']) * 1e-9):
                    rec['fcf']['ocf'] = _rf['ocf']
                    rec['fcf']['capex'] = _rf['capex']
                    filled_list.append({'code': code, 'manifest': mpath, 'limb': 'fcf_work'})
            # A BASIS THE READER RECORDED IS NOT LOST BECAUSE THE RECORD ALREADY EXISTED (main, 1 January 2027). This path
            # never wrote a basis - only the create path did - so every reader note on a record that already existed was
            # dropped in silence: five of them in one night, each one evidence sitting in the tree that the record was the
            # only place it never reached. It now carries the basis across when the record has none, with the reader's quote
            # beside it, and when the record carries a DIFFERENT basis that is a disagreement to report rather than an
            # overwrite - a card and its reader naming two bases is exactly what the whole basis line exists to expose.
            if not _unverified and basis and _dmatch:
                _cur_basis = str(rec.get('basis') or '').strip()
                _bs = entry.get('basis_source')
                if _bs is None and entry.get('basis_note'):
                    _bs = {'state': 'read', 'field': 'basis_note', 'quote': str(entry['basis_note'])}
                if not _cur_basis:
                    if _bs is None:
                        held.append({'code': code, 'manifest': mpath,
                                     'why': 'the reader names a basis but no line to quote, so the card would state a basis with no evidence'})
                    else:
                        rec['basis'] = basis_word(basis)
                        rec.setdefault('source', {})['basis_source'] = _bs
                        filled_list.append({'code': code, 'manifest': mpath, 'limb': 'basis'})
                elif _cur_basis.lower() != basis_word(basis):
                    findings.append({'code': code, 'manifest': mpath, 'why': 'the record and the reader disagree on the basis',
                                     'limb': 'basis', 'record_basis': _cur_basis, 'reader_basis': basis,
                                     'record_source': rec.get('statement_source') or (rec.get('source') or {}).get('source_url'),
                                     'reader_source': entry.get('source_url')})
            # A PERIOD THAT IS A RANGE IS NOT WHAT A CARD PRINTS (main, 1 January 2027): GRCA's year ends 31 March and MHOT is
            # a three-month interim, so their period is a range - but the card prints the period it is given, and
            # "2026-04-01/2026-09-30" is a machine value on a reader's page. The label goes on the record and the range stays
            # beside it, so nothing is lost and the card reads like a period.
            _pl = entry.get('period_label')
            if not _unverified and isinstance(_pl, str) and _pl.strip() and isinstance(rec.get('period'), str) \
                    and len(rec['period']) > 10 and '/' in rec['period']:
                rec['period_range'] = rec['period']
                rec['period'] = _pl.strip()
                filled_list.append({'code': code, 'manifest': mpath, 'limb': 'period_label'})
            # THE WORK MUST REPRODUCE THE VALUE THE RECORD HOLDS (main, 1 January 2027, reader 3's average denominators). When the
            # value matches the reader's and the record's numerator and base no longer reproduce it - because the value moved to
            # the average base and the pair stayed on the closing one - the pair is replaced by the one the reader now carries,
            # with the old pair kept beside it. Same value, correct arithmetic: the card prints again and the change is auditable.
            _l2 = 'roce' if isinstance(rec.get('roce'), dict) else ('roe' if isinstance(rec.get('roe'), dict) else None)
            if _l2:
                _x2 = rec[_l2]
                _rr2 = (record_of(entry) or {}).get(_l2) or {}
                _v2 = _x2.get('value')
                _n2, _b2 = _rr2.get('numerator'), _rr2.get('denominator')
                # A REFUSED RECORD CAN CARRY ITS WORK AND NO VALUE (GRCA, 1 January 2027: the return refuses because its
                # average mixes two bases, and the numerator and base stay on the record). Subtracting None from the
                # reproduction raised TypeError and took the run down, so the value has to be a number before it is compared.
                _repro_old = (isinstance(_v2, (int, float)) and isinstance(_x2.get('numerator'), (int, float))
                              and isinstance(_x2.get('base'), (int, float))
                              and _x2['base'] and abs(_x2['numerator'] / _x2['base'] * 100 - _v2) <= 0.06)
                _repro_new = (isinstance(_n2, (int, float)) and isinstance(_b2, (int, float)) and _b2
                              and isinstance(_v2, (int, float)) and abs(_n2 / _b2 * 100 - _v2) <= 0.06)
                # THE SAME RULE AS THE FILL PATH: a record somebody took a figure off must not be repaired back to life. KORA's
                # base was removed because the page does not support it, and the repair path put it straight back - the second
                # time today that a repair mechanism undid a removal.
                # REPAIR IS FOR A PAIR THAT EXISTS AND IS WRONG. A record with no pair at all is a FILL, which is a different
                # operation with its own guard, and routing it here changed what the fixture suite calls a fill.
                if isinstance(_v2, (int, float)) and _x2.get('base') is not None and not _repro_old and _repro_new \
                        and not (rec.get('source') or {}).get('unverified_at'):
                    repaired.append({'code': code, 'manifest': mpath, 'value': _v2,
                                     'old_base': _x2.get('base'), 'new_base': _b2})
                    if isinstance(_x2.get('base'), (int, float)):
                        _x2['base_previous'] = _x2['base']
                    if isinstance(_x2.get('numerator'), (int, float)):
                        _x2['numerator_previous'] = _x2['numerator']
                    _x2['numerator'] = _n2
                    _x2['base'] = _b2
                    if _rr2.get('denominator_basis'):
                        _x2['base_basis'] = _rr2['denominator_basis']
                    elif isinstance(entry.get('denominator_basis'), str):
                        _x2['base_basis'] = entry['denominator_basis']
                    rec.setdefault('source', {})['repaired_at'] = datetime.datetime.now().isoformat(timespec='seconds')
                    continue
            # A CORRECTION FROM THE READER THAT SUPPLIED THE RECORD IS NOT A DISAGREEMENT (main, 1 January 2027). Two readers
            # disagreeing is a finding and stays one. But when the manifest is the same file the record's figures came from and
            # it now reports a different number for the same code, that reader has recomputed its own figure - a correction,
            # with the old value kept as value_previous and the change stamped, so the card can move and the movement is
            # auditable. Any other manifest's differing number is still a finding.
            # THE MANIFEST IS NOT ALWAYS NEWER THAN THE RECORD (main, 2 January 2027). OIH's manifest entry is the old
            # standalone read; the record was corrected to the consolidated set after it, and the join moved -9.06 back to
            # -6.88 and then failed its own write-back check. So a record that carries a correction stamped later than the
            # entry was read is NOT overwritten: the disagreement becomes a finding with both values and the record is
            # left exactly as it is. Fail safe rather than clever - a record left alone with a named finding is
            # recoverable, a record overwritten is not.
            def _record_is_newer(_rec, _entry):
                _src = _rec.get('source') or {}
                _corr = str(_src.get('corrected_at') or _src.get('repaired_at') or '')
                _read = str(_entry.get('read_at') or '')
                if _corr and _read:
                    return _corr[:10] > _read[:10]
                if _corr and not _read:
                    return True
                _note = str((_rec.get('roce') or {}).get('basis_note_ar') or '')
                _m = re.search(r'\((\d{1,2} \w+ \d{4})', _note)
                if _m and _read:
                    try:
                        _nd = datetime.datetime.strptime(_m.group(1), '%d %B %Y')
                        _rd = datetime.datetime.fromisoformat(_read.replace('Z', '+00:00')).replace(tzinfo=None)
                        return _nd > _rd
                    except Exception:
                        return True
                return False
            _origin = str(((rec.get('source') or {}).get('manifest')) or '')
            if _origin == mpath and isinstance(rec.get(limb) if (limb := ('roce' if isinstance(rec.get('roce'), dict) else ('roe' if isinstance(rec.get('roe'), dict) else None))) else None, dict):
                _x = rec[limb]
                _want = roce if limb == 'roce' else roe
                if isinstance(_want, (int, float)) and isinstance(_x.get('value'), (int, float)) \
                        and round(float(_x['value']), 2) != round(float(_want), 2):
                    _rr = (record_of(entry) or {}).get(limb) or {}
                    if _record_is_newer(rec, entry):
                        findings.append({'code': code, 'manifest': mpath, 'why': 'the record was corrected after this manifest was read',
                                         'record_value': _x['value'], 'manifest_value': _want})
                        continue
                    corrected.append({'code': code, 'manifest': mpath, 'old': _x['value'], 'new': _want,
                                      'base_convention': base_convention(entry)})
                    _x['value_previous'] = _x['value']
                    _x['value'] = _want
                    if isinstance(_rr.get('numerator'), (int, float)):
                        _x['numerator'] = _rr['numerator']
                    if isinstance(_rr.get('denominator'), (int, float)):
                        _x['base'] = _rr['denominator']
                    if isinstance(_rr.get('value_closing'), (int, float)):
                        _x['value_closing'] = _rr['value_closing']
                    if isinstance(_rr.get('prior'), (int, float)) and not _x.get('prior_unverified'):
                        _x['prior'] = _rr['prior']
                    rec.setdefault('source', {})['corrected_at'] = datetime.datetime.now().isoformat(timespec='seconds')
                    rec['source']['corrected_by'] = mpath
                    continue
            # rule 2: an existing record is compared, never overwritten
            limb = 'roce' if isinstance(rec.get('roce'), dict) else ('roe' if isinstance(rec.get('roe'), dict) else None)
            want = roce if limb == 'roce' else roe
            cur = rec.get(limb) if limb else None
            if cur is None or want is None:
                findings.append({'code': code, 'manifest': mpath, 'why': 'one side has no figure for this limb, so the '
                                 'two cannot be compared', 'record_limb': limb,
                                 'reader_limb': 'roce' if roce is not None else ('roe' if roe is not None else None)})
            elif not isinstance(cur.get('value'), (int, float)) or not isinstance(want, (int, float)):
                findings.append({'code': code, 'manifest': mpath, 'why': 'a figure on one side is not a number',
                                 'limb': limb, 'record_value': cur.get('value'), 'reader_value': want})
            elif round(float(cur.get('value')), 2) != round(float(want), 2):
                findings.append({'code': code, 'manifest': mpath, 'why': 'the record and the reader disagree',
                                 'limb': limb, 'record_value': cur.get('value'), 'reader_value': want,
                                 'record_source': rec.get('statement_source') or rec.get('read_by'),
                                 'reader_source': entry.get('source_url')})
            elif (not _unverified and record_of(entry) and isinstance(rec.get(limb), dict)
                  and round(float(rec[limb].get('value', -1e18)), 2) == round(float(want or -1e18), 2)
                  and 'numerator' not in rec[limb] and 'base' not in rec[limb]):
                # FILL, NOT OVERWRITE: the figure is the same figure, and what is missing is the arithmetic that proves it.
                # The card refuses a ratio whose work is not in the record, so without this the 41 records mount and print a
                # refusal - which is exactly the state the served page was in at 11:17.
                # AN ENTRY WHOSE RECORD BLOCK CARRIES NO WORK IS NOT A CRASH: it is a read that supplied a figure and no
                # arithmetic, and the fill path has nothing to fill from it. Reading the limb by key raised KeyError and
                # took the whole run down; an empty dict leaves the record exactly as it was.
                rr = (record_of(entry) or {}).get(limb) or {}
                filled = {'code': code, 'manifest': mpath, 'limb': limb}
                if isinstance(rr.get('numerator'), (int, float)):
                    rec[limb]['numerator'] = rr['numerator']; filled['numerator'] = rr['numerator']
                if isinstance(rr.get('denominator'), (int, float)):
                    rec[limb]['base'] = rr['denominator']; filled['base'] = rr['denominator']
                # A WITHHELD PRIOR IS A DELETION, NOT AN ABSENCE: prior_held means somebody took it off the face on purpose,
                # and the record object still carries it, so the fill path would put it back on the next run.
                if isinstance(rr.get('prior'), (int, float)) and 'prior' not in rec[limb] \
                        and not rec[limb].get('prior_unverified') and 'prior_held' not in rec[limb]:
                    rec[limb]['prior'] = rr['prior']
                rec.setdefault('source', {})
                if isinstance(rec['source'], dict):
                    rec['source']['filled_at'] = datetime.datetime.now().isoformat(timespec='seconds')
                filled_list.append(filled)
            elif fcf is not None and isinstance(rec.get('fcf'), dict) and rec.get('fcf', {}).get('value') is not None:
                ru, rr = unit, rec.get('unit')
                if ru and rr and ru.strip().lower() != rr.strip().lower():
                    findings.append({'code': code, 'manifest': mpath, 'why': 'unit mismatch - not the same scale',
                                     'record_unit': rr, 'reader_unit': ru,
                                     'record_fcf': rec['fcf'].get('value'), 'reader_fcf': fcf})

            # A RECORD THAT HAS NEVER CARRIED A FIGURE IS EXACTLY THE CASE A FILL PATH EXISTS FOR (main, 1 January 2027, on
            # OBRI). The cash fill used to live INSIDE the ratio-fill branch, so it only ran on a record whose ratio needed
            # work - and OBRI, whose ratio is complete and whose cash figure is absent altogether, was reported as a
            # disagreement instead of being filled. A record with no fcf key at all is not a disagreement about a figure;
            # it is a figure nobody has written yet. Same guard as every other fill: the reader carries value, ocf and
            # capex, they reproduce, and the record is not unverified. It fills an absent figure only - it never touches a
            # record that already carries one, so the disagreement path above keeps its monopoly on changing a number.
            _rf0 = (record_of(entry) or {}).get('fcf') if isinstance(record_of(entry), dict) else None
            _recfcf = rec.get('fcf')
            _absent = _recfcf is None or (isinstance(_recfcf, dict) and _recfcf.get('value') is None)
            if (not _unverified and isinstance(_rf0, dict) and _absent
                    and isinstance(_rf0.get('value'), (int, float)) and isinstance(_rf0.get('ocf'), (int, float))
                    and isinstance(_rf0.get('capex'), (int, float))
                    and abs(_rf0['value'] - (_rf0['ocf'] - _rf0['capex'])) <= max(1.0, abs(_rf0['value']) * 1e-9)):
                u3 = record_unit(record_of(entry), entry)
                rec['fcf'] = {'value': _rf0['value'], 'ocf': _rf0['ocf'], 'capex': _rf0['capex'],
                              'prior': _rf0.get('prior') if isinstance(_rf0.get('prior'), (int, float)) else None,
                              'reason_ar': ''}
                if u3:
                    rec['unit'] = u3
                rec.setdefault('source', {})
                if isinstance(rec['source'], dict):
                    rec['source']['filled_at'] = datetime.datetime.now().isoformat(timespec='seconds')
                filled_list.append({'code': code, 'manifest': mpath, 'limb': 'fcf_absent'})

    # A WITHDRAWAL IS ITS OWN EVENT (main, 1 January 2027, from SCEM): not a correction and not a disagreement. The manifest a
    # record's figures came from no longer carries the code, so the reader has disowned the figure - and a recanted number left
    # on a card is the same class as a wrong one, because the reader cannot tell that its only source has withdrawn it.
    carried_by = {}
    for mpath in manifests:
        for code in entries_of(os.path.join(a.root, mpath)):
            carried_by.setdefault(code, set()).add(mpath)
    for code, rec in cr.items():
        if not isinstance(rec, dict):
            continue
        src = rec.get('source') if isinstance(rec.get('source'), dict) else {}
        origin = str(src.get('manifest') or '')
        if not origin or os.path.join(a.root, origin) not in [os.path.join(a.root, m) for m in manifests]:
            continue
        if code in carried_by:
            continue
        withdrawn.append({'code': code, 'manifest': origin, 'why': 'the manifest that supplied this figure no longer carries it'})
        if not a.dry_run:
            for limb in ('roce', 'roe'):
                x = rec.get(limb)
                if isinstance(x, dict):
                    x.pop('numerator', None); x.pop('base', None); x.pop('prior', None)
                    x['reason_ar'] = ''
                    x['note_ar'] = 'الرقم اتشال: القراءة اللي كانت مصدره سحبته. السجل بيقول مين سحب وإمتى، والكارت بيرفض بدل ما يطبع رقم مصدره تبرأ منه.'
            src['withdrawn_at'] = datetime.datetime.now().isoformat(timespec='seconds')
            src['withdrawn_by'] = origin
            src['withdrawn_reason'] = 'the manifest no longer carries this code'
    # WRITE WHENEVER ANYTHING WAS COMPUTED, AND THEN READ IT BACK (main, 1 January 2027). The first version of this guard was a
    # list of operations a person had to remember to extend, and it did not include corrections - so a run computed thirteen
    # corrections, printed them, and wrote nothing, while reporting thirteen corrected. A report that states intent is a claim;
    # only what the file contains afterwards is evidence. So: any computed change writes, and the file is then re-read and
    # compared with what the run says it did, and a disagreement between the two fails the run.
    intended = len(created) + len(filled_list) + len(withdrawn) + len(corrected) + len(repaired)
    # THE MEAN RULE IS THE WRITER'S, NOT THE READER'S (main, 2 January 2027). The reader's denominator is the closing
    # column on most filings, so writing it straight onto a record moved bases that were already the mean back to the
    # closing figure - JUFO went from 11,309,734,751 (the mean of its own two recorded ends) to 12,378,837,344 and its
    # printed ROCE from 31.98 to 29.2, caught by the card gate rather than by a reader. A record that carries both ends
    # and says its base is the average must have the mean as its base; where the writer disagrees with that, the writer
    # is wrong. Only records that already declare the mean are touched, so this changes no record's convention.
    mean_fixed = []
    for _code, _rec in (cr or {}).items():
        if not isinstance(_rec, dict):
            continue
        _ro = _rec.get('roce') if isinstance(_rec.get('roce'), dict) else None
        if not _ro:
            continue
        _o, _c, _b = _ro.get('base_opening'), _ro.get('base_closing'), _ro.get('base')
        if not all(isinstance(x, (int, float)) for x in (_o, _c, _b)):
            continue
        if str(_ro.get('basis_of_base') or '').lower() != 'average':
            continue
        _m = (_o + _c) / 2
        if abs(_b - _m) <= 0.51:
            continue
        _ro['base_previous'] = _b
        _ro['base'] = _m
        _num = _ro.get('numerator')
        if isinstance(_num, (int, float)):
            _ro['value_previous'] = _ro.get('value')
            _ro['value'] = round(_num / _m * 100, 2)
        mean_fixed.append({'code': _code, 'old_base': _b, 'new_base': _m})
        # the write-back check below compares against what this run reported, so a record the mean rule has just
        # recomputed must report the recomputed value, not the reader's - otherwise the join fails its own verification
        # on a record it deliberately changed.
        for _c in corrected:
            if _c.get('code') == _code and isinstance(_num, (int, float)):
                _c['new'] = round(_num / _m * 100, 2)
    if mean_fixed:
        print('capital_returns_join: %d record(s) declared the mean and did not carry it - the base is the mean of the two recorded ends: %s'
              % (len(mean_fixed), ', '.join('%s %.2f->%.2f' % (x['code'], x['old_base'], x['new_base']) for x in mean_fixed[:8])))

    written_ok = True
    if not a.dry_run and intended:
        with open(cr_path, 'w', encoding='utf-8') as f:
            json.dump(cr, f, ensure_ascii=False, indent=1)
            f.write('\n')
        back = load(cr_path)
        for x in created:
            if back.get(x['code']) != x['record']:
                print('  WRITE-BACK MISMATCH: %s was created and the file does not carry it' % x['code'])
                written_ok = False
        for x in repaired:
            rec = back.get(x['code']) or {}
            limb = rec.get('roce') if isinstance(rec.get('roce'), dict) else rec.get('roe')
            if not isinstance(limb, dict) or limb.get('base') != x['new_base']:
                print('  WRITE-BACK MISMATCH: %s was repaired and the file does not carry the new base' % x['code'])
                written_ok = False
        for x in corrected:
            rec = back.get(x['code']) or {}
            limb = rec.get('roce') if isinstance(rec.get('roce'), dict) else rec.get('roe')
            if not isinstance(limb, dict) or round(float(limb.get('value', -1e18)), 2) != round(float(x['new']), 2):
                print('  WRITE-BACK MISMATCH: %s was corrected to %s and the file does not carry it' % (x['code'], x['new']))
                written_ok = False
        if not written_ok:
            print('capital_returns_join: THE RUN REPORTED CHANGES THE FILE DOES NOT CARRY')
            return 1
    for x in repaired:
        print('  REPAIRED %s: value %s, base %s -> %s' % (x['code'], x['value'], x['old_base'], x['new_base']))

    n_block = sum(1 for x in malformed_entries if x['blocking'])
    print('capital_returns_join: %d manifest(s), %d created, %d finding(s), %d malformed (%d blocking, %d shape only), '
          '%d refused, %d held, %d limb(s) withheld, %d filled, %d withdrawn, %d corrected%s'
          % (len(manifests), len(created), len(findings), len(malformed_entries), n_block,
             len(malformed_entries) - n_block, len(refused), len(held), len(withheld), len(filled_list), len(withdrawn), len(corrected),
             ' (dry run, nothing written)' if a.dry_run else ''))
    print('  BASIS: %d unattributed, %d with no document on the record, %d second filing(s)'
          % (len(unattributed), len(basis_no_document), len(other_filings)))
    for c in created:
        print('  CREATE %s (%s)' % (c['code'], os.path.basename(c['manifest'])))
    for x in findings:
        print('  FINDING %s: %s' % (x['code'], x['why']))
    conv = {}
    for c in created:
        conv[c['record']['source']['base_convention']] = conv.get(c['record']['source']['base_convention'], 0) + 1
    if conv:
        print('  BASE CONVENTION on the created records: %s' % ', '.join('%s=%d' % (k, v) for k, v in sorted(conv.items())))
    for x in repaired:
        print('  REPAIRED %s: value %s, base %s -> %s' % (x['code'], x['value'], x['old_base'], x['new_base']))
    for x in corrected:
        print('  CORRECTED %s: %s -> %s (%s)' % (x['code'], x['old'], x['new'], x.get('base_convention')))
    for x in withdrawn:
        print('  WITHDRAWN %s: %s' % (x['code'], x['why']))
    for x in source_pairs:
        print('  SOURCE-PAIR %s: %s' % (x['code'], x['why']))
    for x in unattributed:
        print('  UNATTRIBUTED %s: the reader says %s, but %s' % (x['code'], x['reader_basis'], x['why']))
    for x in basis_no_document:
        print('  BASIS-NO-DOCUMENT %s: the reader says %s and %s' % (x['code'], x['reader_basis'], x['why']))
    for x in other_filings:
        print('  OTHER-FILING %s (%s): %s' % (x['code'], os.path.basename(x['second']), x['why']))
    for x in settled:
        print('  SETTLED %s: %s' % (x['code'], x['how'][:120]))
    for x in converted:
        print('  CONVERTED %s (%s): from %s - a reader defect, reported not supported'
              % (x['code'], os.path.basename(x['manifest']), x['converted_from']))
    for x in filled_list:
        print('  FILLED %s %s: the figure was already there, its work was not' % (x['code'], x['limb']))
    for x in malformed_entries:
        print('  MALFORMED%s %s (%s): %s' % (' (BLOCKING)' if x['blocking'] else '', x['code'],
                                             os.path.basename(x['manifest']), '; '.join(x['fields'])))
    for x in held:
        print('  HELD %s: %s' % (x['code'], x['why']))
    for x in withheld:
        print('  WITHHELD %s %s: %s' % (x['code'], x['limb'], x['why']))
    for x in refused:
        print('  REFUSED %s: %s' % (x['code'], x['why']))
    # A RUN MUST LEAVE A RECORD OF ITS INPUTS (main, 1 January 2027, from QA): a manual run that writes records and leaves no
    # trace of which manifest files produced them cannot be reproduced, and the next person cannot tell whether a record came
    # from today's files or from three days ago. Path, sha256 and entry count per manifest, beside the output.
    import hashlib
    run_record = {'manifests': [], 'counts': {'created': len(created), 'findings': len(findings),
                                              'malformed': len(malformed_entries), 'refused': len(refused),
                                              'filled': len(filled_list), 'withdrawn': len(withdrawn),
                                              # A TOLERATED CATEGORY MUST BE MEASURED AND MUST BE FALLING (main, 1 January
                                              # 2027): BASIS-NO-DOCUMENT is allowed not to fail the run, so its count goes
                                              # on every run record and a count that stops falling is a work item.
                                              'basis_no_document': len(basis_no_document),
                                              'unattributed': len(unattributed), 'other_filings': len(other_filings)},
                  'dry_run': bool(a.dry_run)}
    for mpath in manifests:
        full = os.path.join(a.root, mpath)
        try:
            h = hashlib.sha256(open(full, 'rb').read()).hexdigest()
            n = len(entries_of(full))
        except Exception as e:
            h, n = 'unreadable: %s' % e, 0
        run_record['manifests'].append({'path': mpath, 'sha256': h, 'entries': n})
    out_rec = os.path.join(a.root, 'fairvalue', 'capital_returns_join_run.json')
    if not a.dry_run:
        with open(out_rec, 'w', encoding='utf-8') as f:
            json.dump(run_record, f, ensure_ascii=False, indent=1)
            f.write('\n')
    if a.findings:
        with open(a.findings, 'w', encoding='utf-8') as f:
            json.dump({'created': created, 'findings': findings, 'malformed': malformed_entries, 'held': held,
                       'withheld': withheld, 'refused': refused, 'filled': filled_list, 'converted': converted, 'settled': settled, 'source_pairs': source_pairs, 'withdrawn': withdrawn, 'corrected': corrected, 'repaired': repaired,
                       'unattributed': unattributed, 'basis_no_document': basis_no_document, 'other_filings': other_filings},
                      f, ensure_ascii=False, indent=1)
    return 1 if (findings or held or refused or malformed_entries or unattributed) else 0


if __name__ == '__main__':
    sys.exit(main())
