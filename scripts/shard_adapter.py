#!/usr/bin/env python3
"""shard_adapter.py: put a reader's shard into the shape the join reads, inventing nothing.

WHY THIS EXISTS (main, 1 January 2027). Reader 2's shard arrives as an ARRAY of entries with flat fields -
code, name, state, period, statement_date, unit, pages, url, roce_value, roce_numerator, roce_base, fcf, reason.
The join - scripts/capital_returns_join.py, the one writer that carries reading onto a card - reads a DICT keyed by
code, and maps reader 1's root `roce`/`fcf` OBJECTS into its `yield` block. Handed the array it stops:
"no code -> entry mapping found under entries, codes, records". So this converts at the boundary and leaves the join
strict, because the join is the one writer for three readers and loosening it would loosen it for all of them.

IT MAPS, IT DOES NOT CONVERT AND IT DOES NOT INVENT - the same rule the join's own mapper states. `roce_value`,
`roce_numerator` and `roce_base` are grouped into the `roce` object the join expects; `url` becomes `source_url`;
`state` stays `state` and the join maps it to `status`. `ocf` and `capex` pass through ONLY when the reader wrote them:
a shard that carries a free cash flow and not its two inputs produces an fcf object with the value and no inputs, which
is exactly the shape test_fcf_capex_sign reports as a finding and the card refuses to print. Nothing is filled in.

WHAT IT REFUSES: an entry with no code, a duplicate code, and a shard whose entries are not objects. It does not refuse
a refusal - a refused or unreadable entry is a real state and it is carried with its reason.

Run:
  python3 scripts/shard_adapter.py --in shard.json --out fairvalue/statement_reader_manifest_shard2.json [--dry-run]
"""
import argparse
import json
import os
import sys

NUM = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def entries_of(doc):
    """The reader's entries, from the shapes a shard has been seen in. Anything else is refused, not guessed at."""
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict):
        for k in ('entries', 'codes', 'records'):
            v = doc.get(k)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                return [dict(entry, code=entry.get('code') or code) for code, entry in v.items()]
    raise SystemExit('not a shard: no entries array or code -> entry mapping found')


def convert_entry(e):
    """One reader entry in the shape the join reads: its own fields, keyed by code, with the working in `record`.

    THE READER'S OWN FIELDS ARE CARRIED THROUGH UNTOUCHED. An earlier version copied a list of keys and dropped everything
    else, which silently removed the `yield` block and the contract fields (issuer_as_printed, pdf_path, read_method,
    read_at, text_available and the notes) - and the join refused every entry for a missing yield block. A converter that
    discards what it does not recognise is not a converter, it is a filter with a friendly name. So the entry is copied,
    `url` is renamed to `source_url` because that is the name the join reads, and the rest is the reader's own.
    """
    if not isinstance(e, dict):
        raise SystemExit('not an entry: %s' % type(e).__name__)
    code = str(e.get('code') or '').strip()
    if not code:
        raise SystemExit('an entry carries no code')
    out = dict(e)
    out['code'] = code
    # THE JOIN ASKS FOR `status`; this reader writes `state`. One is the other's name, not a different fact.
    if out.get('status') is None and out.get('state') is not None:
        out['status'] = out['state']
    url = e.get('url') if e.get('url') is not None else e.get('source_url')
    if url is not None:
        out['source_url'] = url
    # the flat roce fields, for the older shard shape that carried them at the root
    roce = {}
    for src, dst in (('roce_value', 'value'), ('roce_numerator', 'numerator'), ('roce_base', 'capital_employed')):
        if NUM(e.get(src)) is not None:
            roce[dst] = e[src]
    if roce:
        out['roce'] = roce
    fcf = {}
    if NUM(e.get('fcf')) is not None:
        fcf['value'] = e['fcf']
    for k in ('ocf', 'capex'):
        if NUM(e.get(k)) is not None:
            fcf[k] = e[k]
    if e.get('fcf_reason') is not None:
        fcf['reason'] = e['fcf_reason']
    if fcf:
        out['fcf'] = fcf
    # THE JOIN TAKES A FIGURE'S WORK FROM THE ENTRY'S `record` OBJECT (scripts/capital_returns_join.py: record_of(), the
    # create path, and the fill path that gives a record its ocf and capex). The working is read from the `yield` block
    # when the reader writes one, and from the flat root fields otherwise; only the fields the reader actually wrote go in,
    # so a shard without ocf and capex still cannot fill anything.
    rec = {}
    y = e.get('yield') if isinstance(e.get('yield'), dict) else {}
    rv = NUM(y.get('roce_pct')) if y else None
    if rv is not None:
        rec['roce'] = {'value': rv}
        if NUM(y.get('roce_numerator')) is not None:
            rec['roce']['numerator'] = y['roce_numerator']
        den = NUM(y.get('roce_denominator')) if NUM(y.get('roce_denominator')) is not None else NUM(y.get('roce_base'))
        if den is not None:
            rec['roce']['denominator'] = den
        if NUM(y.get('prior')) is not None:
            rec['roce']['prior'] = y['prior']
    yf = NUM(y.get('fcf')) if y else None
    if yf is not None:
        rec['fcf'] = {'value': yf}
        for k in ('ocf', 'capex', 'prior'):
            if NUM(y.get(k)) is not None:
                rec['fcf'][k] = y[k]
    if y.get('unit') or out.get('unit'):
        rec['unit'] = y.get('unit') or out.get('unit')
    if roce and 'roce' not in rec:
        rec['roce'] = {'value': roce['value']} if 'value' in roce else {}
        if 'numerator' in roce:
            rec['roce']['numerator'] = roce['numerator']
        if 'capital_employed' in roce:
            rec['roce']['denominator'] = roce['capital_employed']
    if fcf and 'fcf' not in rec:
        rec['fcf'] = dict(fcf)
    if rec:
        out['record'] = rec
    return out


def convert(doc):
    out, seen = {}, {}
    for e in entries_of(doc):
        c = convert_entry(e)
        if c['code'] in seen:
            raise SystemExit('two entries for %s - one shard, one entry per code' % c['code'])
        seen[c['code']] = True
        out[c['code']] = c
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='src', required=True)
    ap.add_argument('--out', dest='dst', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    doc = json.load(open(a.src, encoding='utf-8'))
    keyed = convert(doc)
    entries = list(keyed.values())
    with_roce = sum(1 for e in entries if isinstance((e.get('record') or {}).get('roce'), dict))
    with_fcf = sum(1 for e in entries if NUM(((e.get('record') or {}).get('fcf') or {}).get('value')) is not None)
    with_inputs = sum(1 for e in entries if NUM((((e.get('record') or {}).get('fcf') or {})).get('ocf')) is not None
                      and NUM((((e.get('record') or {}).get('fcf') or {})).get('capex')) is not None)
    print('%d entries, %d with a roce, %d with a free cash flow, %d of those with both inputs'
          % (len(entries), with_roce, with_fcf, with_inputs))
    if with_fcf and with_inputs < with_fcf:
        print('  %d carry a free cash flow with no ocf or capex: the card will refuse to print those, and '
              'test_fcf_capex_sign reports them as findings' % (with_fcf - with_inputs))
    if a.dry_run:
        print('dry run: nothing written')
        return 0
    body = dict(doc) if isinstance(doc, dict) else {}
    body['entries'] = keyed
    body['adapter'] = {'source': os.path.basename(a.src), 'entries_in': len(entries_of(doc)),
                       'entries_out': len(keyed), 'invented': 'nothing: absent fields stay absent'}
    tmp = a.dst + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(body, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(tmp, a.dst)
    # A RUN THAT REPORTS WORK IT DID NOT DO IS WORSE THAN ONE THAT FAILS: read it back before saying so.
    back = json.load(open(a.dst, encoding='utf-8'))
    if not isinstance(back.get('entries'), dict) or len(back['entries']) != len(keyed):
        raise SystemExit('%s: wrote %d entries and read back %s' % (a.dst, len(keyed), type(back.get('entries')).__name__))
    print('wrote %s: %d entries keyed by code' % (a.dst, len(back['entries'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
