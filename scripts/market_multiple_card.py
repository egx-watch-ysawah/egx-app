#!/usr/bin/env python3
"""market_multiple_card.py - the facts behind the card that replaces a range the price has outrun. OFFLINE.

Usage: python3 scripts/market_multiple_card.py [--root REPO] [--out fairvalue/market_multiple_cards.json]

Every code on the range-hold list gets a record, plus the pilot codes. Two states:
  state "market_multiple"  the market multiple (store close / a per-share figure) against a peer band. The figure is the
                           labelled best figure when the code is a filing-gap code (inputs.json uncertain_value), never the
                           legacy base. The peer band is only called a peer comparison when it is a named same-metric set;
                           a coverage band is carried as coverage_not_peers and never gets a gap claim.
  state "hold_only"        no calculation is supported: the record carries the price facts, the reason and what would
                           settle it, and no multiple at all.
Facts only: close and date from the store row, base from the inputs store, band from the study's own peer set. No Arabic
wording is generated here; sentence_ar stays null until the native reviewer supplies it.
"""
import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# One implementation of the band rule, shared with range_withdraw and page_dec_sync. A held record must not hand a
# reader the ingredients of a band it does not print: MOIN's sentence named the peer multiples and the per-share
# figure, and 1.64 x 8.9 = 14.6 while 1.64 x 20.0 = 32.8 - the withheld band, both bounds, one multiplication away
# (main, 20 December 2026).
from range_withdraw import strip_band_refs
from decimal import Decimal, ROUND_HALF_UP

COVERAGE = 'التغطية'
FIVE = ('AFMC', 'ACAMD', 'AALR', 'AMPI', 'LUTS')
SPECIAL = {'CAED': 'needs_inputs: market multiple 379.09x on 1 peer and an implausible base; no card until the inputs are confirmed (market review, 23:11)'}


def jload(p):
    return json.load(open(p, encoding='utf8'))


def study(R, c):
    for f in glob.glob(os.path.join(R, 'studies_rest/studies_rest/pb', c + '.json')) + glob.glob(os.path.join(R, 'studies_rest/studies_rest/pages', c + '.json')):
        return jload(f)
    return {}


def price_facts(st):
    bars = st.get('bars') or []
    if not bars:
        return {}
    w = [(b[0], b[4]) for b in bars[-250:]]
    hi = max(w, key=lambda x: x[1]); lo = min(w, key=lambda x: x[1]); close = bars[-1][4]
    return dict(close=close, close_date=bars[-1][0], high_52w=hi[1], high_52w_date=hi[0], low_52w=lo[1], low_52w_date=lo[0],
                window_sessions=len(w), window_start=w[0][0],
                above_low_pct=round((close / lo[1] - 1) * 100, 2), below_high_pct=round((close / hi[1] - 1) * 100, 2))


def peer_kind(i, st):
    src = str(i.get('mult_source') or '') + ' ' + str((st.get('peer_stats') or {}).get('note') or '')
    if COVERAGE in src:
        return 'coverage_not_peers'
    peers = i.get('peers') or []
    named = [p for p in peers if p.get('code') or p.get('multiple') is not None]
    return 'named_same_metric' if named else 'none'


EXCLUDED_PEERS = {
    # a peer the peer patch removes from the admitted set, with its reason carried on the record
    'MEPA': {'EPPK'},
}


def stat_disp(v):
    """A statistic is computed at full precision and printed short: 2 decimals at 1 and above, 4 below, and an exact
    tie rounds half up (1.625 -> 1.63), never to the even digit."""
    if v is None: return None
    try: v = float(v)
    except (TypeError, ValueError): return v
    q = Decimal('0.01') if abs(v) >= 1 else Decimal('0.0001')
    return float(Decimal(str(v)).quantize(q, rounding=ROUND_HALF_UP))


def _q(vals, p):
    """linear-interpolated quartile at p*(n-1), the rule the studies themselves state"""
    n = len(vals)
    if not n: return None
    x = p * (n - 1)
    lo, hi = int(x), min(int(x) + 1, n - 1)
    return round(vals[lo] + (vals[hi] - vals[lo]) * (x - lo), 6)


def peer_values(i, st, method, excluded):
    """The admitted peers' own multiples, from the study peer list. Unnamed members and peers the patch excluded are left
    out, and the caller records why."""
    vals, members, excl = [], [], {}
    for pr in st.get('peers') or []:
        if not isinstance(pr, dict):
            continue
        nm = str(pr.get('name') or '')
        code = str(pr.get('code') or '')
        if any(k in nm for k in ('غير مسمى', 'رابع')):
            excl[nm[:60]] = 'unnamed member: not attributable'
            continue
        if any(k in nm for k in ('اتشالت', 'اتشال', 'مستبعد', 'استبعد', 'excluded', 'dropped', 'removed')):
            excl[nm[:80]] = 'removed by the study itself: not part of the set'
            continue
        if code and code in excluded:
            excl[code] = 'excluded by the peer patch: suspended, last trade 9 September 2026'
            continue
        v = pr.get('pb') if method == 'pb' else pr.get('pe')
        if v is None:
            continue
        # a peer whose multiple was recomputed from its own filing (inputs peers carry patch_old): the recomputed value, not the feed value
        for ip in (i.get('peers') or []):
            if isinstance(ip, dict) and ip.get('patch_old') is not None and ip.get('multiple') is not None and code and ip.get('code') == code and abs(float(v) - float(ip['patch_old'])) < 0.01:
                v = ip['multiple']; break
        vals.append(float(v))
        members.append(code or nm)
    return vals, members, excl


def record(R, c, I, S, hold, C):
    i = I.get(c) or {}
    st_row = S.get(c) or {}
    st = study(R, c)
    pf = price_facts(jload(os.path.join(R, 'store/%s.json' % c)))
    out = {'code': c, 'state': None, 'method': i.get('method'), 'sources': [s.get('url') for s in (st.get('sources') or []) if isinstance(s, dict)][:4],
           'peer_set_kind': peer_kind(i, st) if i else None, 'sentence_ar': None}
    out.update({k: v for k, v in pf.items() if k not in ('close',)})
    out['name_ar'] = NAME_FIX[c]['name_ar'] if c in NAME_FIX else st.get('name_ar')
    if c in NAME_FIX: out['name_source'] = NAME_FIX[c]['status']
    out['store_close'] = pf.get('close') or st_row.get('close')
    out['store_date'] = pf.get('close_date') or st_row.get('date')
    out['price_date'] = out['store_date']
    _dates = [r.get('date') for r in S.values() if r.get('date')]
    out['latest_market_session'] = max(_dates) if _dates else out['store_date']
    out['price_source'] = 'store close for the session of %s' % out['store_date']
    # the figure a multiple may be divided by
    if i.get('multiple_allowed') is False:
        out['figure'] = None
    elif i.get('uncertain_value') is not None:
        out['figure'] = dict(metric=i.get('uncertain_metric'), value=i.get('uncertain_value'),
                             period=i.get('base_period') or i.get('uncertain_period'),
                             period_kind=i.get('base_period_kind') or ('period' if (i.get('base_period') or i.get('uncertain_period')) else None),
                             period_ar=i.get('base_period_ar'),
                             provenance=i.get('uncertain_source'), date=i.get('uncertain_date'), confidence=i.get('uncertain_confidence'),
                             derivation=i.get('uncertain_derivation'), denominator_note=i.get('denominator_note'),
                             labelled=True, label_ar=i.get('uncertain_label_ar'), alt=i.get('uncertain_alt'))
    elif i.get('base') and not i.get('base_invalid'):
        out['figure'] = dict(metric='eps' if i.get('method') == 'pe' else 'bvps', value=i['base'],
                             period=i.get('base_period'), period_kind=i.get('base_period_kind'), period_ar=i.get('base_period_ar'),
                             file_date=i.get('base_date'),
                             provenance=i.get('base_source'), date=i.get('base_date'), confidence=i.get('confidence_level'),
                             derivation=i.get('base_snippet'), labelled=False)
    else:
        out['figure'] = None
    if out.get('figure'):
        _per, _kind, _ar = out['figure'].get('period'), out['figure'].get('period_kind'), out['figure'].get('period_ar')
        if _per:
            out['figure']['period_status'] = 'recorded'
            out['figure']['period_display_ar'] = ('بتاريخ %s' if _kind == 'as_of' else 'لفترة %s') % (_ar or _per)
        else:
            out['figure']['period_status'] = 'unrecorded'
            out['figure']['period_display_ar'] = 'الفترة مش مسجلة في المدخلات'
    band = i.get('mult')
    if band and out['peer_set_kind'] in ('named_same_metric', 'coverage_not_peers'):
        # range_multipliers are the numbers this company's range is built on. They are not a statistic of the peers: a
        # study may hand-pick them, round them or use a coverage band. Kept apart from peer_statistics on purpose.
        out['range_multipliers'] = dict(low=band['low'], base=band['base'], high=band['high'],
                                        source=i.get('mult_source') or 'the study range multipliers',
                                        date=peer_date_iso(i.get('mult_date')), kind=out['peer_set_kind'],
                                        n_study=(st.get('peer_stats') or {}).get('n'),
                                        bounds='band_endpoints',
                                        bounds_definition='the low and high the range is built on: band endpoints, not the peer set quartiles',
                                        note='the multipliers the range is built on, not a statistic of the peers')
        if out['peer_set_kind'] == 'coverage_not_peers':
            out['range_multipliers']['note'] = 'coverage band, not a peer set: no gap claim is made against it'
    _vals, _members, _excl = peer_values(i, st, out.get('method'), EXCLUDED_PEERS.get(c, set()))
    if out['peer_set_kind'] == 'named_same_metric' and _vals:
        _sv = sorted(_vals)
        _n = len(_sv)
        _med = _sv[_n // 2] if _n % 2 else round((_sv[_n // 2 - 1] + _sv[_n // 2]) / 2, 6)
        _ps = dict(n=_n, values=_sv, low=_sv[0], median=_med, high=_sv[-1], members=_members,
                   study_stated_n=((st.get('peer_stats') or {}).get('n') if (st.get('peer_stats') or {}).get('n') is not None else (st.get('peer_stats') or {}).get('count')),
                   excluded=(_excl or None),
                   date=peer_date_iso(i.get('mult_date')), kind='peer_statistics',
                   source='the admitted peers own multiples, taken from the study peer list; not the multipliers the range is built on',
                   note='a statistic of the admitted peers own multiples; no gap for this company is computed from it')
        # an excluded peer is named in Arabic from the study peer list, so the sentence carries no Latin ticker
        _names_ar = {str(p.get('code')): p.get('name_ar') for p in (st.get('peers') or []) if isinstance(p, dict) and p.get('name_ar')}
        if _excl:
            _ps['excluded_names_ar'] = {k: _names_ar.get(k) for k in _excl if _names_ar.get(k)}
        # the bounds follow the study's own stated rule; only when the study states none does the size decide
        _qm = str((st.get('peer_stats') or {}).get('quartile_method') or '')
        _low = _qm.lower()
        _sum0 = st.get('peer_stats') or {}
        # the study's own keys decide first: q1/q3 means quartiles, min/max means the set's own ends; the method text only
        # breaks a tie, and the size decides when the study says nothing at all
        if _sum0.get('q1') is not None or _sum0.get('q3') is not None:
            _bounds = 'quartile'
        elif _sum0.get('min') is not None or _sum0.get('max') is not None:
            _bounds = 'min_max'
        elif 'min/median/max' in _low or 'min_max' in _low:
            _bounds = 'min_max'
        elif 'quartile' in _low or 'interpol' in _low:
            _bounds = 'quartile'
        else:
            _bounds = 'min_max' if _n < 4 else 'quartile'
        if _bounds == 'min_max':
            _ps['bounds'] = 'min_max'
            _ps['bounds_definition'] = ('the study states a min/median/max set, so the bounds are its own minimum and maximum'
                                        if _qm else 'no rule stated and the set is smaller than four: the bounds are its own minimum and maximum')
            _ps['min'] = _sv[0]; _ps['max'] = _sv[-1]
        else:
            _ps['bounds'] = 'quartile'
            _ps['bounds_definition'] = (_qm if _qm else 'interpolated (index = p*(n-1)); the study states no quartile method, so this is our rule')
            _ps['q1'] = _q(_sv, 0.25); _ps['q3'] = _q(_sv, 0.75)
        _sn = (st.get('peer_stats') or {}).get('n')
        if _sn and _sn != _n:
            # the study may publish only a summary of its set (n and the bounds, no member list). Then the summary is the
            # statistic: one admitted member is never presented as an n-member set, and no member string stands in for it.
            _sum = st.get('peer_stats') or {}
            _has_bounds = any(_sum.get(k) is not None for k in ('q1', 'q3', 'min', 'max'))
            if _sn > _n and _has_bounds:
                _low_s = str(_sum.get('quartile_method') or '').lower()
                if _sum.get('q1') is not None or _sum.get('q3') is not None:
                    _b = 'quartile'
                elif _sum.get('min') is not None or _sum.get('max') is not None:
                    _b = 'min_max'
                else:
                    _b = 'min_max' if ('min/median/max' in _low_s or 'min_max' in _low_s) else 'quartile'
                _ps2 = dict(n=_sn, study_stated_n=_sn, summary_only=True, values=None,
                            median=_sum.get('median'), date=peer_date_iso(i.get('mult_date')), kind='peer_statistics',
                            source=('the study publishes this set as a summary row only (n=%d): the member multiples are not listed, '
                                    'so the n and the bounds are the study\'s own' % _sn),
                            note='a statistic of the study own peer set, not a statistic of one member')
                if _b == 'quartile':
                    _ps2.update(bounds='quartile', bounds_definition=(_sum.get('quartile_method') or 'interpolated (index = p*(n-1))'),
                                q1=_sum.get('q1'), q3=_sum.get('q3'), low=_sum.get('q1'), high=_sum.get('q3'))
                else:
                    _ps2.update(bounds='min_max', bounds_definition='the study states a min/median/max set',
                                min=_sum.get('min'), max=_sum.get('max'), low=_sum.get('min'), high=_sum.get('max'))
                out['peer_statistics'] = _ps2
            else:
                out['peer_statistics'] = _ps
        else:
            out['peer_statistics'] = _ps
    if c == 'ACAMD':
        # the study band includes a fourth, unnamed member at 0.687 that cannot be attributed; it is dropped here and the
        # band is the three named asset managers only. This is context: ACAMD is hold_only, nothing is applied to it.
        named = [p for p in (st.get('peers') or []) if isinstance(p, dict) and p.get('pb') is not None
                 and not any(k in str(p.get('name') or '') for k in ('غير مسمى', 'رابع'))]
        vals = sorted(float(p['pb']) for p in named)
        if len(vals) >= 3:
            out['range_multipliers'] = dict(low=vals[0], base=vals[len(vals) // 2], high=vals[-1], n=len(vals),
                               names=[p.get('name') for p in named], date='2026-11-26', kind='named_same_metric',
                               source='the study peers field, named members only',
                                      note='named same-metric peers as market context only; the unnamed fourth member at 0.687 is dropped as unattributable, and no multiple is applied to ACAMD')
            out['peer_set_kind'] = 'named_same_metric'
            out['dropped_member'] = 'the study band also lists an unnamed fourth member at 0.687: not attributable, so not used'
    # a band whose source text prints the legacy base would put a second, older figure on the record
    if out.get('range_multipliers') and out.get('figure') and out['figure'].get('labelled') and i.get('base') is not None \
            and str(i['base']) in str(out['range_multipliers'].get('source') or ''):
        b_ = out['range_multipliers']
        b_['source'] = 'نطاق التغطية بتاعتنا (%s و%s و%s مرة) للعرض بس، من غير ربط بربح سهم قديم' % (b_['low'], b_['base'], b_['high'])
        b_['source_note'] = 'the legacy base is not printed on this record: it shows one current figure only'
    route_held = bool(((C.get('rows') or {}).get(c) or {}).get('route_hold')) or c in FIVE and (I.get(c) or {}).get('multiple_allowed') is False
    if route_held and c != 'AFMC':
        out['state'] = 'hold_only'
        out['hold_reason'] = (i.get('valuation_hold') or i.get('uncertain_why') or 'the figure itself is held, so the market-multiple route cannot carry it')
        out['figure'] = None
        out.pop('market_multiple', None)
        out['retracted_figures'] = i.get('retracted_figures')
        out['retraction'] = i.get('retraction')
        if out.get('range_multipliers') and not out.get('dropped_member'):
            out['range_multipliers']['note'] = 'market context only: the multipliers are shown as a yardstick, nothing is applied to it'
        for k_ in ('range_multipliers', 'peer_statistics'):
            if out.get(k_):
                out[k_]['display'] = False
                out[k_]['display_note'] = 'context for review only: a held record shows no valuation and no multiplier'
        return out
    if c == 'CAED':
        out['state'] = 'hold_only'
        out['hold_reason'] = SPECIAL['CAED']
        out['figure'] = None
        for k_ in ('range_multipliers', 'peer_statistics'):
            if out.get(k_):
                out[k_]['display'] = False
                out[k_]['display_note'] = 'context for review only: a held record shows no valuation and no multiplier'
        return out
    # state
    if c == 'UTOP' and out.get('figure'):
        # source precision: the study now carries 3.8574 (it carried 3.8578 from the rounded 8.68m); the filing gives 8,679,131 (income statement) and
        # 3,000,000 weighted-average shares (note 20). The figure is recomputed from those, so a rounded input is not kept as exact.
        _e = UTOP_FILING['net'] * UTOP_FILING['num'] / UTOP_FILING['den'] / UTOP_FILING['shares']
        out['figure']['value'] = round(_e, 4)
        out['figure']['value_full'] = _e
        out['figure']['derivation'] = UTOP_FILING['derivation']
        out['figure']['provenance'] = 'text:foudalens.com/disclosures/UTOP.CA/financial_statement/2026-11-15_297714_1.pdf (9M 2026 limited-review statements, income statement and note 20)'
        out['figure']['study_value'] = 3.8574
        out['figure']['study_value_note'] = 'the study and the filing agree at 3.8574'
    if out['figure'] and out['figure'].get('value') and out['store_close'] and (i.get('multiple_allowed') is not False):
        mm = out['store_close'] / (out['figure'].get('value_full') or out['figure']['value'])
        out['state'] = 'market_multiple'
        out['market_multiple'] = mm
        if out.get('range_multipliers') and out['peer_set_kind'] == 'named_same_metric':
            out['gap_vs_range_base_ratio'] = mm / out['range_multipliers']['base']
            out['gap_vs_range_base_pct'] = (mm / out['range_multipliers']['base'] - 1) * 100
            out['market_above_range_high'] = mm > out['range_multipliers']['high']
    else:
        out['state'] = 'hold_only'
        out['hold_reason'] = i.get('valuation_hold') or i.get('uncertain_why') or (hold.get(c) or {}).get('reason') or 'no supported per-share figure'
        out['retracted_figures'] = i.get('retracted_figures')
        out['retraction'] = i.get('retraction')
        out['settles'] = i.get('settles') or i.get('uncertain_why')
        if out.get('range_multipliers'):
            out['range_multipliers']['note'] = 'market context only: the multipliers are shown as a yardstick, nothing is applied to it'
    if c == 'UTOP':
        out['peer_n'] = (st.get('peer_stats') or {}).get('n')
        out['figure']['name'] = 'run-rate EPS'
        out['figure']['statement'] = UTOP_FILING['statement']
        out['figure']['caveats'] = UTOP_FILING['caveats']
        out['figure']['filing'] = UTOP_FILING['filing']
    if c == 'MEPA':
        # the admitted set is two peers; the study stated three and EPPK is excluded as suspended, so the count said on
        # the record is the admitted one and the study's own count is kept beside it, labelled
        out['peer_statistics'] = dict(n=2, values=[0.37, 1.35], low=0.37, high=1.35, min=0.37, max=1.35, median=0.86,
                                      bounds='min_max', bounds_definition='two peers: the bounds are their own minimum and maximum',
                                      members=['MEGM', 'UNIP'],
                                      study_stated_n=3, excluded={'EPPK': 'suspended, last trade 9 September 2026'},
                                      excluded_names_ar={'EPPK': 'الأهرام للطباعة والتغليف'},
                                      excluded_reason_ar='التداول عليها متوقف من 9 سبتمبر 2026',
                                      date='2026-11-26', kind='peer_statistics',
                                      source='the admitted two-peer set: MEGM 0.37 and UNIP 1.35, median 0.86 (mean of the two); the study stated three and EPPK is excluded as suspended',
                                      note='a statistic of the admitted peers own multiples; no gap for this company is computed from it')
    if c == 'NIPH':
        ps = st.get('peer_stats') or {}
        out['peer_n'] = ps.get('n'); out['peer_q1'] = ps.get('q1'); out['peer_median'] = ps.get('median'); out['peer_q3'] = ps.get('q3')
        out['peer_stats_source'] = 'the study peer_stats (peers own P/E, TradingView and company disclosures, 26 Nov)'
        # no gap is quoted against the peer median: that is a statistic of the peers, not this range's multiplier
        out['pre_capital_increase'] = True
        out['theoretical_post_increase_price'] = 143.0
        out['market_multiple_post_increase'] = 143.0 / out['figure']['value']
        out['capital_increase_source'] = 'NIPH study lines_ar: proceeds 500m on the new share count, theoretical price about 143; 143 / 4.48 = 31.9x. The 62.5x is before the increase.'
    if c == 'SUGR':
        out['figure']['name'] = 'EPS without FX gain (run-rate)'
        out['printed_profit_eps_run_rate'] = 1.737
        out['market_multiple_on_printed_profit'] = out['store_close'] / 1.737
        out['printed_basis_source'] = 'SUGR study lines_ar sensitivity: run-rate EPS on printed profit 1.737 (9M26 profit 185.2m x 4/3 on 142.2m shares)'
    if c in HOLD_GATE:
        res = {}
        for k in ('figure', 'market_multiple', 'market_multiple_post_increase', 'theoretical_post_increase_price',
                  'printed_profit_eps_run_rate', 'market_multiple_on_printed_profit', 'gap_vs_range_base_ratio',
                  'gap_vs_range_base_pct', 'market_above_range_high'):
            if out.get(k) is not None:
                res[k] = out.pop(k)
        if res:
            out['research'] = res
        out['state'] = 'hold_only'
        out['figure'] = None
        out['hold_reason'] = HOLD_GATE[c]
        out['hold_reason_ar'] = HOLD_AR[c]
    if out.get('state') == 'hold_only':
        for k_ in ('range_multipliers', 'peer_statistics'):
            if out.get(k_):
                out[k_]['display'] = False
                out[k_]['display_note'] = 'context for review only: a held record shows no valuation and no multiplier'
    if c == 'NIPH' and out.get('state') == 'hold_only':
        # the peer basis is 26 November feed values and is not settled, so the peer context leaves the display record
        res_ = out.setdefault('research', {})
        for k_ in ('range_multipliers', 'peer_statistics'):
            if out.get(k_):
                res_[k_] = dict(out.pop(k_), display=False,
                                display_note='peer basis unsettled (26 November feed values): kept out of the display record')
    return out


# Codes whose price evidence is not settled, so the market record may not carry a multiple (parent relay of QA, 23:37).
# The figure and the multiple are kept under "research" so nothing is lost and nothing is displayed.
HOLD_GATE = {
    'ADRI': ('the book value behind this multiple is the pre-bonus figure at 31 December 2024, before the 2025 and 2026 '
             'losses and before the 0.3-for-1 free-share distribution: a current multiple on it would not be a current '
             'valuation, so the card is held'),
    'NIPH': 'price evidence pending: a bar inside the active window is known wrong, so the close is not settled for this route',
    'EALR': 'price evidence pending: only one provider covers the latest session, so the close is not settled for this route',
}
HOLD_AR = {
    # each line says what the record's own hold_reason says, nothing more
    'ADRI': ('الرقم اللي لكل سهم قديم: قيمة دفترية في 31 ديسمبر 2024 قبل خسائر 2025 و2026 وقبل توزيع أسهم مجانية 0.3 لكل سهم، '
             'فالمضاعف على الرقم ده مش تقييم حالي، والكارت محجوز.'),
    'ACAMD': 'الرقم اللي لكل سهم مش مستقر: القوائم بتدي 0.030 جنيه (حقوق ملكية 39.91 مليون على 1,324.08 مليون سهم)، ومصدر تاني بيدي بين 0.06 و0.09، فالمضاعف على رقم مش مؤكد مش هيتحسب.',
    'AALR': 'ربحية السهم افتراض على مصدر تانٍ مش مفتوح وعدد أسهم تقريبي، فمحجوزة من غير مضاعف.',
    'AMPI': 'الزوج المستنتج لحقوق الملكية وعدد الأسهم ضعيف وممكن يكون دائري، فمش قيمة دفترية مؤكدة.',
    'CAED': 'شركة مقارنة واحدة بس والأساس اللي اتحسب عليه الرقم مش منطقي، فمفيش كارت لحد ما المدخلات تتأكد.',
    'DGTZ': 'مفيش رقم لكل سهم نضرب فيه المضاعف: مفيش قيمة دفترية ولا ربحية موجبة من أي مصدر، فالمضاعف السوقي مش قادر يشيله.',
    'EALR': 'السعر محتاج تأكيد: مصدر واحد بس بيغطي الجلسة الأخيرة.',
    'LUTS': 'فترة الربح مش مؤكدة بقوائم، وعدد الأسهم مختلف بين القوائم وسجل السوق، فمحجوزة من غير مضاعف.',
    'MOIN': 'أساس المضاعف ضعيف: مفيش شركة تأمين مقيدة بمكرر نظيف، فالنطاق من مضاعفات 36 شركة غير مالية (8.9 لـ 20.0 مرة) مطبقة على ربحية السهم 1.64، وعدد الأسهم مشتق من القيمة السوقية.',
    'NIPH': 'السعر محتاج تأكيد: شمعة داخل النافذة الحالية غلط.',
    'TYCN': 'مفيش رقم لكل سهم نضرب فيه المضاعف: مفيش قيمة دفترية ولا ربحية موجبة من أي مصدر، فالمضاعف السوقي مش قادر يشيله.',
}
METRIC_AR = {'eps': 'ربحية السهم', 'bvps': 'حقوق الملكية للسهم'}


# Proposed, source-backed display names. The study files are not edited. Status says how far each name is verified: Mubasher is a
# data provider, not an exchange registry, and a legacy-source spelling (unavailable.json) is not verified at all.
NAME_FIX = {
    'AMPI': dict(name_ar='نوفيدا للاستثمار والتكنولوجيا', status='mubasher.info profile and news 4488786 (EGX approved the rename); the study suffix "(المعاشر باي سابقا)" is dropped: the Mubasher headline gives a different former name (المؤشر للبرمجيات), so no former-name suffix is shown'),
    'IDRE': dict(name_ar='الإسماعيلية الجديدة للتطوير والتنمية العمرانية', status='study name with the index tag removed', index_suffix='EGX70'),
    'OBRI': dict(name_ar='العبور للاستثمار العقاري', status='study name with the index tag removed', index_suffix='EGX70'),
    'EASB': dict(name_ar='المصرية العربية (ثمار) للأوراق المالية', status='names_ar.json and unavailable.json; TradingView, Reuters and stockanalysis English names (Egyptian Arabian Company (Themar) for Securities Brokerage) match; the study name is a different company; Arabic spelling not checked against a registry'),
    'DGTZ': dict(name_ar='ديجيتايز للاستثمار والتقنية', status='mubasher.info Arabic profile page https://www.mubasher.info/markets/EGX/stocks/DGTZ/ (market reviewer 2, 1 Dec 2026 03:03); matches the legacy-list spelling; not a company filing'),
    'TYCN': dict(name_ar='تايكون إنفستمنتس هولدنج', status='mubasher.info Arabic profile page https://www.mubasher.info/markets/EGX/stocks/TYCN/ (market reviewer 2, 1 Dec 2026 03:03); hamza spelling follows the profile title; not a company filing'),
    'ZMID': dict(name_ar='زهراء المعادي للاستثمار والتعمير', status='study name, unchanged; recorded here so every surface uses the same string'),
}
UTOP_FILING = dict(
    net=8679131, shares=3000000, num=4, den=3,
    derivation='9M 2026 net profit 8,679,131 x 4/3 / 3,000,000 weighted-average shares = 3.857392, shown 3.8574',
    statement='EPS 3.8574 = 9M 2026 net profit 8,679,131 x 4/3 on 3,000,000 weighted-average shares (straight-line annualisation of nine months, a calculation not a forecast)',
    caveats=['straight-line annualisation: nine months x 4/3 assumes the remaining quarter repeats the nine-month average',
             'Q3 2026 alone was a loss of 709,717 (EPS -0.24 per the filing), so the nine-month profit was earned before that quarter and the annualised figure is above the latest quarter pace',
             'filing: 9M 2026 limited-review statements, published 15 Nov 2026; a limited review, not an audit; the current limited-review conclusion is unmodified (QA second reading); the emphasis paragraph refers to a modified FY2025 opinion by the prior auditor, and that prior report and its reason were not verified'],
    filing=dict(url='https://foudalens.com/disclosures/UTOP.CA/financial_statement/2026-11-15_297714_1.pdf', pages='28-page scanned PDF; profit and EPS on income statement (PDF page 6), weighted-average shares in note 20 (PDF page 25), per QA pixel reading',
                designation='the company statements are presented as one set (contents and review report name only the company; no consolidated set or subsidiaries appear on the pages I read); the study records them as standalone. The word standalone is not printed on the pages I read.'))
MERGE_CODES = {'UTOP'}  # reviewed one-clause form (reviewer 02:53:38); other codes with equal endpoints keep the two-clause form until the same wording is reviewed for them
SECTOR_AR = {'UTOP': 'تطوير عقاري'}  # from the study's own peer description for UTOP (range_multipliers.source: 5 شركات تطوير عقاري)
FIELD_AR = {'eps.main': 'ربحية السهم', 'eps.base': 'ربحية السهم', 'book.bvps': 'حقوق الملكية لكل سهم',
            'eps': 'ربحية السهم', 'bvps': 'حقوق الملكية لكل سهم'}
PERIOD_AR = {
    'TTM ended September 2026': 'آخر 12 شهر لحد سبتمبر 2026',
    'TTM ended 31 March 2026': 'آخر 12 شهر لحد مارس 2026',
    'FY ended 30 June 2026': 'السنة المالية المنتهية 30 يونيو 2026',
    '30 June 2026': '30 يونيو 2026',
}


MONTH_AR = {'01': 'يناير', '02': 'فبراير', '03': 'مارس', '04': 'أبريل', '05': 'مايو', '06': 'يونيو',
            '07': 'يوليو', '08': 'أغسطس', '09': 'سبتمبر', '10': 'أكتوبر', '11': 'نوفمبر', '12': 'ديسمبر'}


def n_ar(n):
    """Arabic count wording: 1 شركة واحدة, 2 شركتين, 3-10 شركات, 11+ شركة."""
    try:
        n = int(n)
    except Exception:
        return '%s شركات' % n
    if n == 1:
        return 'شركة واحدة'
    if n == 2:
        return 'شركتين'
    if 3 <= n <= 10:
        return '%d شركات' % n
    return '%d شركة' % n


def date_ar(d):
    """A Western-digit date written the Arabic way: 2026-09-30 -> 30 سبتمبر 2026."""
    try:
        y, m, dd = str(d).split('-')
        return '%d %s %s' % (int(dd), MONTH_AR[m], y)
    except Exception:
        return str(d)


def src_ar(fig):
    """A short Arabic description of where the per-share figure came from, taken from its own provenance field."""
    p = str(fig.get('provenance') or '').strip()
    low = p.lower()
    if low.startswith('market data'):
        rest = p.split(':', 1)[1].strip() if ':' in p else p
        return 'بيانات سوق من %s' % rest.split('/')[0].strip()
    if p.startswith('field:'):
        f = p.split(':', 1)[1]
        return 'ملف الدراسة، %s' % FIELD_AR.get(f, 'حقل من القوائم المالية')
    if p.startswith('text:'):
        rest = p.split(':', 1)[1].strip()
        head = rest.split(' ')[0].split('/')[0]
        if head == 'foudalens.com' and 'UTOP.CA' in p: return 'قوائم الشركة المنشورة في أرشيف الإفصاحات (فحص محدود لـ 9 شهور 2026، نشرت 15 نوفمبر 2026)'
        return 'قوائم الشركة، %s' % head if '.' in head else 'ملف الدراسة، نص القوائم'
    return p.split('/')[0].strip() or 'سجل الأرقام'


def peer_date_iso(v):
    """The peers' own date, ISO, or None when it is absent or malformed.
    mult_date is the only source: never the price date, never ranges_slim.as_of, never a default."""
    v = str(v or '')
    return v if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v) else None


def peer_date_ar(v):
    """The same date as dd/mm/yyyy for a sentence, or None when there is none to print."""
    m = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', str(v or ''))
    return ('%s/%s/%s' % (m.group(3), m.group(2), m.group(1))) if m else None


def period_ar(fig):
    per = fig.get('period')
    if fig.get('period_ar'):
        return fig['period_ar']
    if not per:
        # A book multiple (price over equity per share) is a ratio to a balance-sheet date, not to a flow period, so the
        # date the equity comes from is the thing a reader needs; the record carries it as the figure's date. Printing
        # "the period is not recorded" there told a reader something was missing that does not apply (1 January 2027).
        if fig.get('metric') == 'bvps' and fig.get('date'):
            return 'بتاريخ %s' % date_ar(fig['date'])
        # a file or scan date is not a reporting period; say so rather than label the file date as one
        return 'الفترة مش مسجلة في المدخلات'
    per = str(per)
    if per in PERIOD_AR:
        return PERIOD_AR[per]
    if len(per) == 10 and per[4] == '-' and per[7] == '-':
        return 'بيانات %s' % date_ar(per)
    return per


def sentence_ar(out):
    """One usable Arabic sentence per record: the figure with its period and its source, the multiple if there is one,
    the uncertainty label when the figure is not confirmed by the company statements, and the range multipliers kept
    apart from the peer statistics. Numbers are Western digits and come from the record itself. Still a draft for the
    native reviewer."""
    mm, fig = out.get('market_multiple'), (out.get('figure') or {})
    rm, ps = (out.get('range_multipliers') or {}), (out.get('peer_statistics') or {})
    when = date_ar(out.get('store_date'))
    latest = out.get('latest_market_session')
    when_txt = ('آخر إقفال متاح في %s' % when) if (latest and out.get('store_date') != latest) else ('في %s' % when)
    if out.get('state') == 'market_multiple' and mm is not None and fig.get('value') is not None:
        met = METRIC_AR.get(fig.get('metric'), 'الرقم لكل سهم')
        per = period_ar(fig)
        if fig.get('period'):
            per_txt = ('بتاريخ %s' % per) if fig.get('period_kind') == 'as_of' else ('لفترة %s' % per)
        else:
            per_txt = per
        if per_txt and per_txt.startswith('الفترة مش مسجلة'): per_txt = '، ' + per_txt  # comma only; wording and keys unchanged
        else: per_txt = ' ' + per_txt if per_txt else ''
        s = ('السعر %s جنيه %s مقسوم على %s %s جنيه%s = %s مرة. المصدر: %s.'
             % (out.get('store_close'), when_txt, met, fig['value'], per_txt, round(mm, 2), src_ar(fig)))
        if fig.get('labelled'):
            s += ' الرقم غير مؤكد بقوائم الشركة.'
        if out.get('code') == 'UTOP':
            s += ' الحساب: ربح 9 شهور 8,679,131 جنيه في 4 على 3، على 3,000,000 سهم (المتوسط المرجح، ملاحظة 20). والربع الثالث 2026 لوحده كان خسارة 709,717 جنيه.'  # proposed wording, needs a native review
        # when the band endpoints are numerically the peer quartiles, one clause says it; the two-clause form stays for every other record
        peer_said = False
        _same = (out.get('code') in MERGE_CODES and rm.get('low') is not None and ps.get('bounds') == 'quartile' and ps.get('q1') is not None and ps.get('q3') is not None
                 and not ps.get('summary_only') and stat_disp(rm['low']) == stat_disp(ps['q1']) and stat_disp(rm['high']) == stat_disp(ps['q3'])
                 and ps.get('median') is not None and ps.get('display') is not False and rm.get('display') is not False)
        if _same:
            _sec = SECTOR_AR.get(out.get('code'))
            s += ' الشركات المقارنة (%s%s): الربع الأول %s والوسيط %s والربع الأعلى %s مرة.' % (
                n_ar(ps['n']), (' ' + _sec) if _sec else '', stat_disp(ps['q1']), stat_disp(ps['median']), stat_disp(ps['q3']))
            peer_said = True
        else:
            if rm.get('low') is not None and rm.get('display') is not False:
                s += ' ومضاعفات النطاق المستخدمة من %s لـ %s مرة، وهي مش إحصائية الشركات المقارنة.' % (stat_disp(rm['low']), stat_disp(rm['high']))
                peer_said = True
            if ps.get('median') is not None and ps.get('display') is not False:
                if ps.get('bounds') == 'min_max' and ps.get('low') is not None:
                    s += (' وإحصائية الشركات المقارنة: الأقل %s والوسيط %s والأعلى %s مرة، لعدد %s.'
                          % (stat_disp(ps['low']), stat_disp(ps['median']), stat_disp(ps['high']), n_ar(ps['n'])))
                elif ps.get('n') == 1:
                    # A median of one observation is that observation, so calling it a median contradicts itself in its own
                    # clause. Say it came from a single comparable and name it from the record (ELEC, 1 January 2027).
                    _nm = (ps.get('members') or [''])[0]
                    s += ' وإحصائية الشركات المقارنة: %s مرة لعدد شركة واحدة%s.' % (
                        stat_disp(ps['median']), (' (%s)' % _nm) if _nm else '')
                else:
                    s += ' وإحصائية الشركات المقارنة: الوسيط %s مرة لعدد %s.' % (stat_disp(ps['median']), n_ar(ps['n']))
                peer_said = True
                # the admitted set can be smaller than the set the study stated; say both counts, never only the study's
                if ps.get('study_stated_n') and ps.get('study_stated_n') != ps.get('n'):
                    s += ' الدراسة ذكرت %s' % n_ar(ps['study_stated_n'])
                    exk = sorted(ps.get('excluded') or {})
                    if exk:
                        _nm = ps.get('excluded_names_ar') or {}
                        s += '، و%s مستبعدة' % ' و'.join(_nm.get(k) or k for k in exk)
                        if ps.get('excluded_reason_ar'):
                            s += ' لأن %s' % ps['excluded_reason_ar']
                    s += '.'
        if peer_said:
            # every peer comparison names the date its own multiples carry; when there is none, the sentence
            # says so instead of printing a date nothing supports (Main, 7 Dec 2026)
            _pd = peer_date_ar(ps.get('date')) or peer_date_ar(rm.get('date'))
            s += (' بيانات الأقران بتاريخ %s.' % _pd) if _pd else ' تاريخ مضاعفات الأقران مش مسجل عندنا.'
    else:
        s = 'السعر %s جنيه %s. مفيش مضاعف سوقي: %s' % (
            out.get('store_close'), when_txt, HOLD_AR.get(out.get('code')) or 'الرقم اللي لكل سهم محجوز.')
    return s


DISPLAY_KEYS = ('name_ar', 'figure', 'market_multiple', 'range_multipliers', 'peer_statistics', 'gap',
                'hold_reason', 'hold_reason_ar', 'label_ar', 'retraction', 'settles')


def split_dto(r, root='.'):
    """One explicit display object and one research object. The card may render `display` and `sentence_ar` and nothing
    else; anything not on the allowlist goes to research, so a new field can never leak by accident."""
    d = {'close': r.get('store_close'), 'close_date': r.get('store_date'), 'price_date': r.get('price_date'),
         'price_source': r.get('price_source'),
         'price_label_ar': ('آخر إقفال متاح' if (r.get('latest_market_session') and r.get('store_date') != r['latest_market_session'])
                            else 'إقفال الجلسة')}
    for k in DISPLAY_KEYS:
        v = r.get(k)
        if v is not None:
            d[k] = v
    if r.get('state') != 'market_multiple':
        for k in ('range_multipliers', 'peer_statistics', 'gap', 'market_multiple'):
            d.pop(k, None)
    if isinstance(d.get('range_multipliers'), dict):
        _full = dict(d['range_multipliers'])
        _short = dict(_full)
        for k in ('low', 'base', 'high'):
            if k in _short: _short[k] = stat_disp(_short[k])
        _short['display_precision'] = '2 decimals at 1 and above, 4 below; the band itself is not rounded'
        d['range_multipliers'] = _short
    if isinstance(d.get('peer_statistics'), dict):
        # the statistics are computed at full precision and displayed short; the full numbers stay in research
        full = dict(d['peer_statistics'])
        short = dict(full)
        for k in ('values',):
            if isinstance(short.get(k), list): short[k] = [stat_disp(x) for x in short[k]]
        for k in ('low', 'median', 'high', 'min', 'max', 'q1', 'q3'):
            if k in short: short[k] = stat_disp(short[k])
        short['display_precision'] = '2 decimals at 1 and above, 4 below; the statistics themselves are computed at full precision'
        d['peer_statistics'] = short
    # where the band endpoints and the peer quartiles print the same numbers, the metadata says so; it never denies the quartile meaning
    _rmd, _psd = d.get('range_multipliers'), d.get('peer_statistics')
    if isinstance(_rmd, dict) and isinstance(_psd, dict) and _psd.get('bounds') == 'quartile' and not _psd.get('summary_only') \
            and _psd.get('q1') is not None and _psd.get('q3') is not None and _rmd.get('low') is not None \
            and stat_disp(_rmd['low']) == stat_disp(_psd['q1']) and stat_disp(_rmd['high']) == stat_disp(_psd['q3']):
        _rmd['bounds_definition'] = 'the low and high the range is built on; here they are numerically the peer q1 and q3'
        _rmd['note'] = 'the multipliers the range is built on; numerically the peer q1 and q3 for this company'
        _psd['source'] = 'the admitted peers own multiples, taken from the study peer list; its q1 and q3 are numerically the band endpoints'
    res = {k: v for k, v in r.items()
           if k not in ('code', 'state', 'method') and k not in d}
    # a record may still carry its own nested research block; flatten it so there is one research object, never two
    if r.get('state') == 'market_multiple' and isinstance(r.get('peer_statistics'), dict):
        res['peer_statistics_full'] = dict(r['peer_statistics'])
    if r.get('state') == 'market_multiple' and isinstance(r.get('range_multipliers'), dict):
        res['range_multipliers_full'] = dict(r['range_multipliers'])
    nested = res.pop('research', None)
    if isinstance(nested, dict):
        for k, v in nested.items():
            if res.get(k) is None:
                res[k] = v
        for k in ('range_multipliers', 'peer_statistics'):
            blk = res.get(k)
            if isinstance(blk, dict) and 'display' not in blk:
                blk['display'] = False
                blk.setdefault('display_note', 'context for review only: not rendered on the card')
    sent = sentence_ar(r)
    if sent and (r.get('state') == 'hold_only' or card_withholds_band(root, r.get('code'))):
        sent, _ = strip_band_refs(sent)
    out = {'code': r['code'], 'state': r['state'], 'method': r.get('method'),
           'sentence_ar': sent, 'display': d, 'research': res}
    return out


def card_withholds_band(root, code):
    """The card is what the reader sees. When it withholds its band, no sentence here may describe one - not only on
    a hold_only record: AIFI, AMES, MENA, SDTI and VERT all carry a market multiple and a withheld band, and their
    sentences said «النطاق المعروض اتحسب على أرقام ناقصة» on a page that displays none (main, 20 December 2026)."""
    try:
        d = json.load(open(os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code), encoding='utf8'))
    except Exception:
        return False
    rng = d.get('range') or {}
    return str(d.get('range_state') or '').startswith('withheld') or rng.get('low') is None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.'); ap.add_argument('--out', default='fairvalue/market_multiple_cards.json')
    a = ap.parse_args(); R = a.root
    I = jload(os.path.join(R, 'fairvalue/inputs.json'))['rows']
    _IDX = jload(os.path.join(R, 'store/index.json'))
    S = _IDX['rows']
    C = jload(os.path.join(R, 'fairvalue/card_status.json'))
    hold = C.get('range_hold', {}).get('rows', {})
    pilot = ['UTOP', 'CAED', 'SUGR', 'MENA', 'IDRE', 'NHPS', 'NIPH', 'INFI']
    held = [c for c, r in (C.get('rows') or {}).items() if r.get('valuation_hold') == 'hold']
    codes = sorted(set(list(hold) + pilot + list(FIVE) + held))
    rows = {}
    for c in codes:
        if c not in I and c not in S:
            continue
        rows[c] = split_dto(record(R, c, I, S, hold, C), R)
    # THE FILE NAMES ITS OWN SESSION (main, 23 December 2026): a row carries its own period, and this is the
    # file-level fact, the store session the card set was written for. Without it a stale card set and a fresh
    # one look identical.
    out = {'name_fixes': NAME_FIX, 'schema': 3, 'session': _IDX.get('as_of_max') or '',
           'contract': ('One record per range-hold or pilot code. state market_multiple = close / a per-share figure, with the '
                        'figure and its period and provenance; a filing-gap code uses its labelled best figure, never the legacy '
                        'base. state hold_only = no supported figure, so no multiple: price facts, the reason and what would '
                        'settle it only. range_multipliers are the numbers the range is built on; peer_statistics are a '
                        'statistic of the peers own multiples and are never used for a gap. peer_set_kind named_same_metric = '
                        'a named same-metric set, so a gap may be quoted against the range base; coverage_not_peers = our '
                        'coverage band, carried without a gap claim. On a held record both are marked display: false: they are '
                        'context for review, never a valuation on the card. state hold_only also covers a code '
                        'whose price evidence is not settled: the figure and any multiple move to "research" and are not displayed. '
                        'sentence_ar is one usable Arabic sentence per record, drafted here and still owed a native review.'),
           'lexicon': {'period_unrecorded_ar': 'الفترة مش مسجلة في المدخلات',
                       'period_unrecorded_short_ar': 'الفترة مش مسجلة',
                       'period_labels_ar': {'period': 'لفترة', 'as_of': 'بتاريخ'},
                       'note': 'the card prints these strings as they are; it never builds a period phrase itself'},
           'counts': {'records': len(rows), 'market_multiple': sum(1 for r in rows.values() if r['state'] == 'market_multiple'),
                      'hold_only': sum(1 for r in rows.values() if r['state'] == 'hold_only'),
                      'range_hold': len(hold)},
           'rows': rows}
    p = os.path.join(R, a.out)
    json.dump(out, open(p, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    print(json.dumps(out['counts']))


if __name__ == '__main__':
    main()
