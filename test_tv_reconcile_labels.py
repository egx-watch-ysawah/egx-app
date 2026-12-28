"""The reconcile block must not read as a broken check, and a same-vendor comparison must not read as a reconciliation.

Written 28 December 2026 with the wording change. Both faults were live: seven sessions of «مفيش جلسة اتقارنت في التشغيل
ده.» read as a failure when the truth was that no independent reference exists, and the 16 December entry counted 51
differences between TradingView and TradingView as a reconciliation.

    python3 test_tv_reconcile_labels.py
"""
import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import tv_reconcile_labels as L  # noqa: E402

bad = 0
n = 0


def t(msg, cond, extra=''):
    global bad, n
    n += 1
    print(('PASS ' if cond else 'FAIL ') + msg + ((' -> ' + str(extra)) if extra and not cond else ''))
    if not cond:
        bad += 1


NOW = datetime.datetime(2026, 12, 28, 9, 0, 0)
LEDGER = {'tv_reconcile': [{'date': '2026-12-16', 'checked_at': '2026-12-16T17:25:49+02:00', 'compared': 221,
                            'closes_differ': [{}] * 51, 'ref_source': 'TradingView', 'corroborated': False}]}

b = L.recon_block(None, LEDGER, NOW, 'TradingView scan (delayed 15 min)', '2026-11-26')
t('the empty block carries a state, not just false', b.get('state') == 'single_source', b)
t('the sentence says the source is single', 'مصدر واحد' in b['label_ar'] and 'TradingView' in b['label_ar'], b['label_ar'])
t('the sentence names the last independent reference by date', '26 نوفمبر 2026' in b['label_ar'], b['label_ar'])
t('the sentence says no independent comparison was ever run', 'مفيش مقارنة مستقلة اتعملت' in b['label_ar'], b['label_ar'])
t('it no longer says a session was not compared in this run', 'مفيش جلسة اتقارنت' not in b['label_ar'], b['label_ar'])
t('the last entry keeps its numbers and is marked same-vendor', b['last']['compared'] == 221 and b['last']['differ'] == 51 and b['last']['kind'] == 'same_vendor', b['last'])

b2 = L.recon_block(None, LEDGER, NOW, 'TradingView scan', '2026-11-26', second_source_since='2026-12-28')
t('once a second source runs, the state says so and dates it', b2['state'] == 'second_source' and '28 ديسمبر 2026' in b2['label_ar'], b2['label_ar'])

lab = L.recon_label({'TradingView'}, 'TradingView scan')
t('a same-vendor comparison is labelled same_vendor', lab['kind'] == 'same_vendor' and lab['corroborated'] is False, lab)
lab2 = L.recon_label({'Starta Markets'}, 'TradingView scan')
t('an independent one is labelled independent', lab2['kind'] == 'independent' and lab2['corroborated'] is True, lab2)
t('a real entry passes through untouched', L.recon_block({'date': '2026-12-16'}, LEDGER, NOW, 'x', 'y') == {'date': '2026-12-16'})

print('%d checks, %d failed' % (n, bad))
sys.exit(1 if bad else 0)
