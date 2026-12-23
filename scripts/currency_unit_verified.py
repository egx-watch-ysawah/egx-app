#!/usr/bin/env python3
"""One-off migration (ran 19 December 2026): set unit_verified / unit_source / unit_unverified_reason_ar on
stock_currency.json. Idempotent, so it is safe to re-run, but no build calls it and none should.

The rule (agreed with main, 19 December 2026): a currency is verified when a source
outside our own store states it. The issuer and the exchange count as outside; our
own study and store files do not.

- The pound is the market default and the map's own scan note (TradingView scanner,
  all EGX stocks, 28 Nov 2026) is the outside source for it, so every EGP row is
  verified by that note.
- A non-EGP currency is a departure from that default, so the row itself must name
  an outside source: a second_source_status that is not a "NOT..." refusal, or a
  second_source_url. A row whose only evidence is a study or store file of ours is
  unverified, and the page prints «عملة غير مؤكدة» instead of a unit.

Idempotent: re-running rewrites the same fields from the same inputs.
"""
import json
import sys

PATH = 'stock_currency.json'
EGP_SOURCE = ('market default: the map scan note - TradingView scanner, all EGX stocks, '
              '28 Nov 2026 (282 EGP of 298); the non-EGP rows are the 16 the same scan named')
UNVERIFIED_AR = ('العملة مسجلة في ملف دراسة عندنا بس، ومفيش مصدر برّه بيقول إن السهم بيتداول بالدولار.')


def outside_source(row):
    """The outside source that states this row's currency, or None."""
    ss = row.get('second_source_status')
    if isinstance(ss, str) and ss.strip() and not ss.strip().upper().startswith('NOT'):
        url = row.get('second_source_url')
        return 'second source: ' + ss.strip() + ((' - ' + url.strip()) if isinstance(url, str) and url.strip() else '')
    url = row.get('second_source_url')
    if isinstance(url, str) and url.strip():
        return 'second source: ' + url.strip()
    return None


def main():
    m = json.load(open(PATH, encoding='utf-8'))
    changed = {'verified': 0, 'unverified': 0}
    for row in m['stocks']:
        cur = str(row.get('currency') or '').upper()
        src = outside_source(row)
        if cur == 'EGP':
            row['unit_verified'] = True
            row['unit_source'] = EGP_SOURCE
            row.pop('unit_unverified_reason_ar', None)
            changed['verified'] += 1
        elif src:
            row['unit_verified'] = True
            row['unit_source'] = src
            row.pop('unit_unverified_reason_ar', None)
            changed['verified'] += 1
        else:
            row['unit_verified'] = False
            row['unit_source'] = None
            row['unit_unverified_reason_ar'] = UNVERIFIED_AR
            changed['unverified'] += 1
    m['unit_verified_rule'] = {
        'set_at': '2026-12-19',
        'rule': 'a currency is verified when a source outside our own store states it; issuer and exchange count, our own study and store files do not',
        'egp': 'verified by the map scan note for every row',
        'non_egp': 'verified only when the row names a second source',
    }
    json.dump(m, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    unv = [r['code'] for r in m['stocks'] if r.get('unit_verified') is False]
    print('verified', changed['verified'], 'unverified', changed['unverified'])
    print('unverified codes:', unv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
