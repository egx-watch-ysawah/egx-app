"""What the reconcile block says, in words a reader cannot mistake.

The block used to say, every build since 17 December 2026, `reconciled: false` with «مفيش جلسة اتقارنت في التشغيل ده.».
That reads as a check that broke. What it actually means is that there is no independent reference to compare against,
because the app has one price source by decision (TradingView, 30 November 2026) and Starta - the last independent
input - stopped at its final bar on 26 November. Those are different statements and only one of them is true.

So the block now carries a state and a sentence that name the single source, the last independent reference and the fact
that no independent comparison was ever run against it. When a second source does run, `state` becomes
`second_source` and the sentence says since when, because by then it will have happened.

It also stops a same-vendor comparison being counted as a reconciliation: an entry whose reference is the same feed the
store was written from carries `kind: same_vendor`, so the 51 differences of 16 December 2026 read as one vendor
disagreeing with itself, not as 51 wrong closes.
"""
import datetime

MONTHS_AR = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def dm_ar(ymd):
    """26 November 2026 in Arabic, from an ISO date. Empty string when the date is not one."""
    s = str(ymd or '')[:10]
    try:
        d = datetime.date.fromisoformat(s)
    except Exception:
        return ''
    return '%d %s %d' % (d.day, MONTHS_AR[d.month - 1], d.year)


def recon_label(srcs, tv_src):
    """The sources a reconciliation actually compared. A date whose reference is the same feed the store was written
    from is not corroboration, and the entry says so instead of reading as two sources agreeing."""
    keys = sorted(k for k in srcs if k)
    ref = keys[0] if len(keys) == 1 else ('mixed: ' + ', '.join(keys) if keys else 'unknown')
    ok = ref == 'Starta Markets'
    lab = ('المقارنة: إقفال المسح المخزّن (TradingView) مقابل إقفال المتجر (%s)، فده مقارنة بين مصدرين.' % ref if ok
           else 'المقارنة: إقفال المسح المخزّن (TradingView) مقابل إقفال المتجر (%s)، فالمصدر واحد والفرق هنا معناه اتفاق قراءتين مش مصدرين متطابقين.' % ref)
    return {'ref_source': ref, 'scan_source': tv_src, 'compared_sources': 'TradingView vs ' + ref,
            'corroborated': ok, 'kind': 'independent' if ok else 'same_vendor', 'label_ar': lab}


def recon_block(recon, ledger, now, tv_src, last_starta_bar, second_source_since=''):
    """What tv_close_rows.json carries as `reconcile`.

    A run that reconciled nothing says why, names the single source, names the last independent reference and says
    plainly that no independent comparison was ever run against it. A run that did reconcile returns its own entry.
    """
    if recon:
        return recon
    last = (ledger.get('tv_reconcile') or [None])[-1]
    prev = None
    if isinstance(last, dict) and last.get('date'):
        prev = {'date': last.get('date'), 'checked_at': last.get('checked_at'), 'compared': last.get('compared'),
                'differ': len(last.get('closes_differ') or []), 'scan_source': last.get('scan_source') or tv_src,
                'store_source': last.get('ref_source'), 'corroborated': last.get('corroborated'),
                'kind': last.get('kind') or ('independent' if last.get('corroborated') else 'same_vendor')}
    starta = dm_ar(last_starta_bar)
    if second_source_since:
        state = 'second_source'
        label = ('مفيش مقارنة مع Starta في التشغيل ده. المصدر الأساسي واحد (TradingView)، والمقارنة المستقلة بقت مع مصدر تاني '
                 '(Yahoo) من %s.' % dm_ar(second_source_since))
    else:
        state = 'single_source'
        label = ('مفيش مقارنة مستقلة: الأرقام كلها من مصدر واحد (TradingView). آخر مرجع مستقل هو شمعة Starta في %s، '
                 'ومفيش مقارنة مستقلة اتعملت عليها ولا مرة.' % (starta or '26 نوفمبر 2026'))
    return {'date': None, 'reconciled': False, 'state': state, 'checked_at': now.isoformat(timespec='seconds'),
            'label_ar': label, 'last': prev}
