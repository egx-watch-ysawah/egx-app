#!/usr/bin/env python3
# one-off: old provenance text on GIHD MAAL NHPS MMAT made to follow the live peer dates, closes and multiples. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_provenance9.py (idempotent). Usage: python3 scripts/fix_provenance9.py <root>
GIHD MAAL NHPS MMAT: old provenance text (basis, peers[].source, peer_stats.note, sources label, UTOP card line) follows the live peer dates, closes and multiples of the card.
Numbers come from the card (peers, multiples, store close); only the old date phrases are replaced."""
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
def ar(d): return '%d %s %d' % (int(d[8:]), MON[int(d[5:7]) - 1], int(d[:4]))
def en(d): return '%d %s' % (int(d[8:]), EN[int(d[5:7]) - 1])
def r(x, n): return str(Decimal(repr(round(x, 8))).quantize(Decimal(1).scaleb(-n), ROUND_HALF_UP))
idx = json.load(open(root + '/store/index.json', encoding='utf-8'))['rows']
def rw(c, fn):
    f = root + '/studies_rest/studies_rest/pb/' + c + '.json'; raw = open(f, encoding='utf-8').read(); d = json.loads(raw); fn(d)
    open(f, 'w', encoding='utf-8').write(json.dumps(d, indent=2, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
def stats(d):
    m = d['multiples']; return m['low'], m['base'], m['high']
def dates(d):
    ds = sorted({p['date'] for p in d['peers']}); top = ds[-1]; late = {p.get('code') or p.get('name'): p['date'] for p in d['peers'] if p['date'] != top}
    return top, late
def exc_ar(late): return ''.join('، وبـ%s %s' % (k, ar(v)) for k, v in late.items()) if False else ''.join('، و%s %s' % (k, ar(v)) for k, v in late.items())
def f_dev(d):                                   # GIHD MAAL NHPS: P/E developers table
    top, late = dates(d); lo, ba, hi = stats(d)
    d['basis'] = re.sub(r'q1 [\d.]+ / median [\d.]+ / q3 [\d.]+', 'q1 %s / median %s / q3 %s' % (r(lo, 3), r(ba, 3), r(hi, 3)), d['basis'])
    ex = ''.join(', %s %s' % (k, en(v)) for k, v in late.items())
    d['basis'] = d['basis'].replace('feed 26 Nov)', 'feed %s%s)' % (en(top), ex)).replace('from the 26 Nov 2026 scan', 'from the %s 2026 scan%s' % (en(top), ex))
    for p in d['peers']:
        s = p.get('source') or ''
        if s.startswith('مكرر ربحية من مسح 26 نوفمبر 2026'): p['source'] = s.replace('مسح 26 نوفمبر 2026', 'إقفال ' + ar(p['date']))
        if s.startswith('كارت يوتوبيا: إقفال 26 نوفمبر 81.7'):
            cl = idx['UTOP']['close']; assert idx['UTOP']['date'] == p['date']
            p['source'] = re.sub(r'إقفال 26 نوفمبر 81\.7', 'إقفال %s %s' % (ar(p['date'])[:-5], r(cl, 1)), s); p['source'] = re.sub(r'= 21\.18 مرة', '= %s مرة' % r(cl / 3.8574, 3), p['source'])
    n = d['peer_stats']['note']; d['peer_stats']['note'] = n.replace('(مسح 26 نوفمبر 2026)', '(إقفال %s%s)' % (ar(top), exc_ar(late))).replace('من مسح 26 نوفمبر 2026', 'من إقفال %s%s' % (ar(top), exc_ar(late)))
for c in ('GIHD', 'MAAL', 'NHPS'): rw(c, f_dev)
def f_mmat(d):
    top, late = dates(d); lo, ba, hi = stats(d)
    pv = {p['code']: p for p in d['peers']}
    def sub(m): return '%s %s' % (m.group(1), r(pv[m.group(1)]['pb'], 2))
    d['basis'] = re.sub(r'(?<=\()ELWA [\d.]+, PHTV [\d.]+, MHOT [\d.]+, SDTI [\d.]+', lambda m: ', '.join('%s %s' % (k, r(pv[k]['pb'], 2)) for k in ('ELWA', 'PHTV', 'MHOT', 'SDTI')), d['basis'])
    d['basis'] = re.sub(r'q1 [\d.]+ / median [\d.]+ / q3 [\d.]+', 'q1 %s / median %s / q3 %s' % (r(lo, 2), r(ba, 2), r(hi, 2)), d['basis'])
    for p in d['peers']:
        s = p.get('source') or ''
        if 'مسح 28 نوفمبر 2026 (شمعة 26 نوفمبر)' in s: p['source'] = s.replace('مسح 28 نوفمبر 2026 (شمعة 26 نوفمبر)', 'إقفال ' + ar(p['date']))
    for s_ in d['sources']:
        if 'مسح TradingView، 28 نوفمبر 2026، شمعة 26 نوفمبر' in s_.get('label', ''): s_['label'] = s_['label'].replace('مسح TradingView، 28 نوفمبر 2026، شمعة 26 نوفمبر', 'مسح TradingView، إقفال %s%s' % (ar(top), exc_ar(late)))
rw('MMAT', f_mmat)
