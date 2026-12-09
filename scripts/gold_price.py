#!/usr/bin/env python3
"""Keep the last successful gold read in gold/last_price.json.

The gold tab draws its price from api.gold-api.com. When that read fails the tab shows
this file's price, stamped as آخر قراءة, never as now. A failed read leaves the previous
file alone: an old read with its date is honest, a constant wearing a date is not.
"""
import datetime
import json
import os
import sys
import urllib.request

PATH = 'gold/last_price.json'
URL = 'https://api.gold-api.com/price/XAU'


def main():
    try:
        with urllib.request.urlopen(URL, timeout=25) as r:
            j = json.load(r)
        p = float(j.get('price') or 0)
        if p <= 0:
            raise ValueError('price missing')
    except Exception as e:
        print('gold_price: read failed, keeping the last one:', e)
        return 0
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    out = {
        'kind': 'gold-last-price',
        'price': round(p, 2),
        'read_at_utc': now.isoformat().replace('+00:00', 'Z'),
        'source': 'api.gold-api.com/price/XAU',
        'note': 'Last successful read. The gold tab shows this as آخر قراءة with its stamp when the live read fails, never as now.',
    }
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('gold_price: wrote', out['price'], out['read_at_utc'])
    return 0


sys.exit(main())
