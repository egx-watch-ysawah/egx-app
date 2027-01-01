#!/usr/bin/env python3
"""The re-read list for ROCE figures that will print without a second pass.

Why this file exists (1 January 2027): nine records carried a ROCE
percentage and eight of them carried no numerator and no base, so the
figure could not be reproduced by anyone - the reader's entry could, and
its fraction gives its own answer. The nine may take the reader's
fraction and print it, and the condition that makes that safe is that
the fact they are UNCONFIRMED survives them printing. A list in a
message dies at the next compaction; this file does not.

Run: python3 scripts/roce_reread_list.py [--write]
Without --write it prints the counts and changes nothing.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CR = os.path.join(ROOT, 'fairvalue', 'capital_returns.json')
MAN = os.path.join(ROOT, 'fairvalue', 'statement_reader_manifest_shard2.json')
OUT = os.path.join(ROOT, 'fairvalue', 'roce_reread_list.json')

# UPMS is on this list but is not a fill: it is the one code where BOTH
# sides carry a full fraction, its own pair reproduces its own answer,
# and it disagrees with the document on the numerator and the base both.
# That is a disagreement to read, not an absence of working to replace.
DISPUTED = {'UPMS'}


def build():
    cr = json.load(open(CR, encoding='utf-8'))
    man = json.load(open(MAN, encoding='utf-8'))['entries']
    rows, skipped = [], []
    for code, e in sorted(man.items()):
        y = e.get('yield') or {}
        pct, num, den = y.get('roce_pct'), y.get('roce_numerator'), y.get('roce_denominator')
        rec = cr.get(code) or {}
        ro = rec.get('roce') or {}
        printed = ro.get('value')
        # a finding is only this list's business when the two sides differ on the percentage
        if not isinstance(pct, (int, float)) or not isinstance(printed, (int, float)):
            continue
        if abs(printed - pct) < 0.005:
            continue
        url, date = e.get('url'), e.get('statement_date')
        # condition 1: the reader's side must carry its document, or the code goes to the re-read
        # list WITHOUT a fraction - a self-consistent fraction proves the division, not the figures
        has_doc = bool(url) and bool(date)
        if not has_doc:
            skipped.append(code)
        rows.append({
            'code': code,
            'printed_now': printed,
            'printed_before': printed,
            'reader_pct': pct,
            'reader_numerator': num,
            'reader_denominator': den,
            'document_url': url,
            'statement_date': date,
            'document_carried': has_doc,
            'record_had_fraction': isinstance(ro.get('operating_profit'), (int, float))
            and isinstance(ro.get('capital_employed'), (int, float)),
            'state': ('disputed_both_sides_pending_read' if code in DISPUTED
                      else ('ready_to_fill_pending_reread' if has_doc else 'pending_document')),
            'confirmed_by_second_pass': False,
        })
    return {
        'what': 'ROCE figures that print (or will print) without a second reading of the document',
        'rule': 'a figure on this list is unconfirmed until confirmed_by_second_pass is true; '
                'printed_now is what the card shows, printed_before is what it showed before any fill',
        'counts': {
            'listed': len(rows),
            'unconfirmed': sum(1 for r in rows if not r['confirmed_by_second_pass']),
            'disputed_not_a_fill': sum(1 for r in rows if r['state'].startswith('disputed')),
            'without_document': len(skipped),
        },
        'without_document': skipped,
        'entries': rows,
    }


def main():
    data = build()
    c = data['counts']
    print('listed %(listed)d, unconfirmed %(unconfirmed)d, disputed not a fill %(disputed_not_a_fill)d, '
          'without a document %(without_document)d' % c)
    for r in data['entries']:
        print('  %-5s prints %-8s reader %-7s %s/%s %s' % (
            r['code'], r['printed_now'], r['reader_pct'], r['reader_numerator'],
            r['reader_denominator'], r['state']))
    if '--write' in sys.argv:
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write('\n')
        back = json.load(open(OUT, encoding='utf-8'))
        assert back['counts'] == data['counts'], 'the file written does not read back'
        print('wrote %s (%d entries)' % (OUT, len(back['entries'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
