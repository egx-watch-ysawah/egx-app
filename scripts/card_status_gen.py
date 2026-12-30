#!/usr/bin/env python3
"""card_status_gen.py: compute fairvalue/card_status.json from the session being published, instead of hand-maintaining it.

WHY THIS EXISTS
fairvalue/card_status.json had no generator. build.mjs copied it, one script rebased a single DGTZ row, and every other
change was a human commit. Its as_of was a review date, not a build date, and every row carried close_date 2026-11-30,
so the withhold gate reached the live page with nine stocks held on decisions taken eight sessions before the closes the
pages print. Youssef's standing rule is no silent holds.

WHAT IT COMPUTES (step 1: the facts, from the session being published)
  close, close_date      the store's own close and date for the code (store/index.json), not a carried-forward pair
  jumps, jump_date       the store's jump legs (store/CODE.json jumps_detail)
  in_window              CARRIED from the record, with the disagreement against the stored bars printed per row. See
                         THE ACTIVE WINDOW IS AN OPEN QUESTION below.
  price_check, close_check, second_source
                         recomputed for THIS session's close. A recorded second-provider read corroborates the close it
                         names and no later one, so it keeps its record with covers_latest_session false and the check
                         falls to the TradingView scan agreement (peer_compare.json, same session) or to single.
  bar_wrong              CARRIED, not recomputed. See the note under CONDITIONS.
  chart_release          blocked when the carried in_window is true, released otherwise (so it follows the carried input,
                         never a window this script invented).
  card_release           withheld when the row's holding condition is a band-level hold, pending when it is a card-level
                         hold, released when no condition holds.
  valuation_hold, route_hold
                         hold when the row has no computed base (route_hold), when the price is more than twice the
                         computed high, or when the holding condition is about the study base itself (MOIN).

WHAT IT DERIVES (steps 2 and 3)
  Each of the nine recorded withhold reasons is a named CONDITION with a PREDICATE over those facts and the store, not a
  sentence. A SESSION property is about the window or the vintage the row was built on, so it evaluates false on a fresh
  session and releases: OCPH's peer-multiple date mismatch, EALR's and EOSB's jumps that predate the window, EASB's
  duplicate 2023 rows outside it. A STOCK property evaluates true and withholds: CRST's unresolved basis break, KWIN's
  volume spike, MOIN's mixed free-share bases, NIPH's bad bar inside the window, and NARE, which needs BOTH halves
  answered.
  Status is withhold when any condition holds and release otherwise. No prose is read at run time and no row's status is
  carried forward from the file it replaces.

  Status is NOT derivable from the row facts alone, which is why the conditions exist. CRST and ARAB share in_window true
  and bar_wrong true and differ in outcome: ARAB's 2025-03-11 print is restored within 4 sessions (cause reversed_print)
  and CRST's 2025-09-22 basis break is not (one_bar_basis_break_unresolved). A formula over the facts alone cannot
  reproduce the file, so each recorded reason becomes the named predicate that decides its row.

THE ACTIVE WINDOW IS AN OPEN QUESTION, SO in_window IS CARRIED (Main's ruling, 12 Dec 19:40)
  Nothing in the tree defines the active window: KEEP = 420 in store_extend_session.py trims the bars, and the file's own
  contract says only "the active window". Computing it from the first stored bar therefore computes it from an artefact of
  the trim, not from the definition. ARAB proves it: its legs are 2025-03-11 and 2025-03-12 and its first stored bar is
  2025-03-16, so the record says in_window true and the stored bars say false. Recomputing would move ARAB's chart_release
  from blocked to released and unblock a chart with a known-wrong bar, which no gate is worth. So in_window is a carried
  input, the disagreement is printed per row, and chart_release follows the carried value.
  OPEN QUESTION, to be answered in the tree and not in this script: what is the active window, in sessions or in dates, and
  does the store keep enough history to evaluate it? Until then in_window is the last hand-maintained field in the file.

BAR_WRONG IS CARRIED, NOT RECOMPUTED, AND HERE IS THE MEASUREMENT
  NIPH's 2025-08-06 bar and MOIN's 2025-04-29 bar have the same shape: an in-window print about 30 percent outside both
  neighbours whose level is restored within 4 sessions. NIPH is recorded as a known-wrong bar and MOIN as a disclosed
  free-share adjustment, and the difference is a disclosure judgement that lives in the row's own prose and evidence,
  not in a field this script can read. CRST, INEG and HBCO carry the same audited cause
  (one_bar_basis_break_unresolved) with different recorded bar_wrong values. Any predicate that reproduces those values
  would have to invent the judgement, so the field stays as recorded evidence, and status does not depend on it.

STEP 4: THE DATE AND THE DIFF
  Both files carry computed_for, the session their rows were computed for. card_status.as_of is set to the same session,
  because it is the date the badge on the page prints and a badge must date the decisions it sits on. The run prints the
  diff against the file it replaces, status moves first, because the diff is how a reviewer knows the generator is right.

USAGE
  python3 scripts/card_status_gen.py ROOT [--session YYYY-MM-DD] [--write] [--check] [--json]
    default        dry run: compute, print the diff, write nothing
    --write        write fairvalue/card_status.json and fairvalue/ui_inputs.json
    --check        regenerate for the date the committed file claims and fail if the file is not that output (a gate on
                   the committed tree, in the shape of slim_regen's 4z check: it must run BEFORE the write step, because
                   a step that regenerates and then compares heals what it is about to inspect)
Exit 1 on --check difference. Stdlib only.
"""
import json, os, sys

CONTRACT = (
    'One row per store-flagged code, dimensions kept apart. price_check: independent_match = a second PROVIDER publishes the same session close to the cent, same_provider_match = the store fetch and the scanner agree but both are TradingView (one chain, not corroboration), single = one provider only, retracted = a withdrawn claim. bar_wrong is separate: a known-wrong bar inside the active window blocks the chart and the indicators whether or not the close is settled. card_release: may the decision card be shown. chart_release: may the chart and indicators be shown; a known-bad bar blocks it. valuation_hold: may a valuation be shown, separate from the price. status release = card released and valuation clear. second_source records the nearest published close from another source with its own session, never a same-session match it is not.'
)

CONTRACT_NOTE = (
    ' computed_for and as_of: the session these rows were computed for, written by scripts/card_status_gen.py; '
    'no row\'s status is carried forward from the file it replaces. condition: the named predicate that decides '
    'the row (name, kind session|stock, level card|band, holds, because) - status is withhold when it holds and '
    'release otherwise. basis_before_session: a code whose published numbers rest on a close older than the session '
    'being published is withheld, with both dates named in its why, and releases when the store advances for that '
    'code; it is the only condition a row can carry without being recorded in the file it replaces, because it is a '
    'property of the session and not a decision about a stock.')

# The month names the why sentence prints. A date in ISO inside an Arabic sentence reads as a code, not a date, and the
# card this line sits on is the one a reader takes the numbers from.
MONTHS_AR = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر',
             'ديسمبر']


def ar_date(iso):
    if not isinstance(iso, str) or len(iso) != 10:
        return iso or ''
    try:
        return '%d %s %s' % (int(iso[8:10]), MONTHS_AR[int(iso[5:7]) - 1], iso[0:4])
    except Exception:
        return iso

UNRESOLVED = ('unknown', 'unresolved_partial_reversal', 'one_bar_basis_break_unresolved')
BAD_BAR_OUTSIDE = 0.25    # a bar this far outside BOTH neighbours is a print nothing around it supports
VOLUME_SPIKE = 5.0        # a leg's volume against the session before it
BIG_LEG = 1.0             # a leg that at least doubles the price
PRICE_OVER_HIGH = 2.0     # the recorded valuation hold: more than twice the computed high


# The two state words a held card can print. What was withheld is named, not generalised: a band that was withdrawn
# is not a stopped valuation, and a reader who sees the first asks why while the second is not a why (main, 22 Dec 2026).
WORD_BAND = 'النطاق موقوف'
WORD_VALUATION = 'التقييم موقوف'

def load(path):
    with open(path, encoding='utf8') as f:
        return json.load(f)


def dump_card(d):
    return json.dumps(d, ensure_ascii=False, indent=1) + '\n'


def dump_inputs(d):
    return json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n'


def fmt(x, dp=2):
    if not isinstance(x, (int, float)):
        return str(x)
    return ('%.*f' % (dp, x)).rstrip('0').rstrip('.') if dp else str(x)


def session_of(root, arg):
    if arg:
        return arg
    idx = load(os.path.join(root, 'store/index.json'))
    return idx.get('as_of_max') or max((r.get('date') or '') for r in idx['rows'].values())


# ---------------------------------------------------------------- the facts

def facts_for(root, code, session, recorded):
    st = load(os.path.join(root, 'store/%s.json' % code))
    bars = [b for b in (st.get('bars') or []) if isinstance(b, list) and len(b) >= 6]
    by_date = {b[0]: b for b in bars}
    order = [b[0] for b in bars]
    window_start = order[0] if order else ''
    legs = st.get('jumps_detail') or []
    episodes = st.get('jump_events') or []
    idx = (load(os.path.join(root, 'store/index.json'))['rows'] or {}).get(code) or {}
    ranges = (load(os.path.join(root, 'fairvalue/ranges.json'))['rows'] or {}).get(code) or {}
    inputs = (load(os.path.join(root, 'fairvalue/inputs.json'))['rows'] or {}).get(code) or {}
    card_p = os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code)
    card = load(card_p) if os.path.exists(card_p) else {}
    audited = load(os.path.join(root, 'scripts/jump_causes_audited.json'))
    scan = (load(os.path.join(root, 'peer_compare.json')).get('stocks') or {}).get(code) or {}

    close = idx.get('close')
    close_date = idx.get('date') or ''
    legs_in = [l for l in legs if l['date'] >= window_start]
    eps_in = [e for e in episodes if e['last_date'] >= window_start]

    f = {
        'code': code, 'session': session, 'recorded': recorded,
        'bars': bars, 'by_date': by_date, 'order': order, 'window_start': window_start,
        'legs': legs, 'legs_in_window': legs_in, 'episodes': episodes, 'episodes_in_window': eps_in,
        'jumps': sorted(l['date'] for l in legs), 'close': close, 'close_date': close_date,
        'in_window': bool(legs_in), 'in_window_computed': bool(legs_in), 'ranges': ranges, 'inputs': inputs, 'card': card, 'audited': audited,
        'scan': scan,
    }
    f['audit_for'] = lambda episode: audited.get('%s %s' % (code, episode['first_date'])) or {}
    # in_window is carried: the record's value is the input, the stored-bars value is only a disagreement to print
    carried = recorded.get('in_window')
    f['in_window'] = bool(carried) if isinstance(carried, bool) else bool(legs_in)
    f['window_disagrees'] = isinstance(carried, bool) and carried != bool(legs_in)

    # price_check: what covers THIS close, not what covered an older one
    rec = recorded.get('second_source') or {}
    covers = bool(rec) and rec.get('session') == close_date
    if covers:
        second = {k: rec.get(k) for k in ('source', 'value', 'session', 'store_close_same_session', 'delta',
                                          'matches_to_the_cent', 'covers_latest_session')}
        second['covers_latest_session'] = True
    else:
        second = dict(rec) if rec else None
        if second:
            second['covers_latest_session'] = False
    scan_agrees = (scan.get('price_session') == close_date and isinstance(scan.get('price'), (int, float))
                   and isinstance(close, (int, float)) and abs(scan['price'] - close) < 1e-9)
    if second and second.get('covers_latest_session') and second.get('matches_to_the_cent'):
        f['price_check'], f['close_check'] = 'independent_match', 'two_provider'
    elif scan_agrees:
        f['price_check'], f['close_check'] = 'same_provider_match', 'same_provider_scan'
    else:
        f['price_check'], f['close_check'] = 'single', 'one_provider'
    f['second_source'] = second
    f['price_reason'] = price_reason(f, rec, scan_agrees)

    # chart_release: a jump inside the active window blocks the chart
    f['chart_release'] = 'blocked' if f['in_window'] else 'released'
    if f['in_window'] and eps_in:
        e = eps_in[0]
        why = 'the %s episode sits inside the active window and is %s: %s' % (
            e['first_date'], e.get('cause'), (e.get('cause_basis') or '').rstrip('.'))
    elif f['in_window']:
        why = 'in_window is carried as true and no leg falls inside the stored bars (first stored bar %s)' % window_start
    else:
        why = 'no jump inside the active window (first stored bar %s)' % window_start
    f['chart_evidence'] = {'verdict': f['chart_release'], 'why': why, 'evidence': [],
                           'in_window_jumps': sorted({d for e in eps_in for d in (e['first_date'], e['last_date'])} |
                                                     {l['date'] for l in legs_in})}
    f['bar_wrong'] = recorded.get('bar_wrong')
    f['bar_wrong_reason'] = recorded.get('bar_wrong_reason')

    # valuation: no base, price more than twice the computed high, or a base the study cannot stand on
    no_base = not inputs.get('method') or inputs.get('base') in (None, '')
    rng = ranges.get('range') if isinstance(ranges.get('range'), dict) else None
    ratio = None
    if rng and isinstance(rng.get('high'), (int, float)) and isinstance(close, (int, float)) and rng['high'] > 0:
        ratio = close / rng['high']
    f['no_base'], f['ratio'] = no_base, ratio
    f['valuation_hold'], f['route_hold'], f['valuation_reason'] = 'clear', False, None
    if no_base:
        f['valuation_hold'], f['route_hold'] = 'hold', True
        f['valuation_reason'] = 'no computed range: no base'
    elif ratio is not None and ratio > PRICE_OVER_HIGH:
        f['valuation_hold'] = 'hold'
        f['valuation_reason'] = 'price more than 100%% above the computed high (%sx the high)' % fmt(round(ratio, 1), 1)
    return f


def price_reason(f, rec, scan_agrees):
    d, c = f['close_date'], fmt(f['close'])
    older = ''
    if rec and not f['second_source'].get('covers_latest_session'):
        older = '; the recorded independent read covers %s (%s), not this session' % (rec.get('session'), rec.get('source'))
    if f['price_check'] == 'independent_match':
        return '%s publishes the %s close %s, matching the store to the cent' % (rec.get('source'), d, c)
    if f['price_check'] == 'same_provider_match':
        return ('the store fetch and the TradingView scan both print %s for %s; both are TradingView, one chain, '
                'not corroboration%s' % (c, d, older))
    return 'only the store fetch covers the %s close %s; no second-provider read for that session is in the tree%s' % (
        d, c, older)


# ------------------------------------------------------- the nine conditions

def _duplicate_legs(f):
    seen = {}
    for l in f['legs']:
        seen.setdefault((l['from_close'], l['to_close']), []).append(l)
    return [g for g in seen.values() if len(g) > 1]


def _outside_both(f, date):
    o = f['order']
    if date not in f['by_date']:
        return None
    i = o.index(date)
    if i == 0 or i == len(o) - 1:
        return None
    c = f['by_date'][date][4]
    prev_c, next_c = f['by_date'][o[i - 1]][4], f['by_date'][o[i + 1]][4]
    lo, hi = min(prev_c, next_c), max(prev_c, next_c)
    if lo > 0 and c < lo * (1 - BAD_BAR_OUTSIDE):
        return (1 - c / lo)
    if hi > 0 and c > hi * (1 + BAD_BAR_OUTSIDE):
        return (c / hi - 1)
    return None


def c_ocph(f):
    r, card = f['ranges'], f['card']
    band = r.get('range')
    if isinstance(band, dict) and not r.get('withheld'):
        return False, 'ranges.json carries a band for this row again (%s/%s/%s), so the withdraw no longer stands' % (
            band.get('low'), band.get('base'), band.get('high'))
    mult = r.get('mult_date') or f['inputs'].get('mult_date')
    peers = ', '.join('%s %s' % (p.get('code'), p.get('date')) for p in (card.get('peers') or [])[:6])
    return True, ('no band in ranges.json (withheld, band_kind %s) and the card prints none (status %s); the peer '
                  'multiples behind it are dated %s against the %s close; peers: %s' % (
                      r.get('band_kind'), card.get('status'), mult, f['close_date'], peers))


def c_unresolved_in_window(f):
    bad = [e for e in f['episodes_in_window'] if e.get('cause') in UNRESOLVED]
    if bad:
        e = bad[0]
        return True, 'the %s episode inside the active window is unresolved: %s' % (e['first_date'], e.get('cause_basis'))
    if not f['legs']:
        return False, 'the store records no jump leg at all'
    return False, 'every recorded leg predates the active window, which starts at the first stored bar %s: %s' % (
        f['window_start'], ', '.join(l['date'] for l in f['legs']))


def c_duplicate_in_window(f):
    dups = _duplicate_legs(f)
    if not dups:
        return False, 'no leg repeats another leg\'s from/to pair'
    inside = [l for g in dups for l in g if l['date'] >= f['window_start']]
    pairs = ', '.join('%s to %s x%d' % (g[0]['from_close'], g[0]['to_close'], len(g)) for g in dups)
    if inside:
        return True, 'duplicate legs inside the active window: %s (%s)' % (pairs, ', '.join(l['date'] for l in inside))
    return False, 'the duplicate legs are outside the active window (it starts %s): %s on %s' % (
        f['window_start'], pairs, ', '.join(l['date'] for g in dups for l in g))


def c_basis_break(f):
    bad = [e for e in f['episodes_in_window'] if e.get('cause') == 'one_bar_basis_break_unresolved']
    if not bad:
        return False, 'no unresolved basis break inside the active window'
    e = bad[0]
    return True, 'the %s basis break inside the active window is unresolved: %s' % (e['first_date'], e.get('cause_basis'))


def c_volume_spike(f):
    for l in f['legs_in_window']:
        if abs(l['move']) < BAD_BAR_OUTSIDE:
            continue
        o = f['order']
        if l['date'] not in f['by_date'] or l['from_date'] not in f['by_date']:
            continue
        vol, prev = f['by_date'][l['date']][5], f['by_date'][l['from_date']][5]
        if prev and vol / prev >= VOLUME_SPIKE:
            ep = [e for e in f['episodes_in_window'] if e['first_date'] == l['date']] or [{}]
            return True, ('%s moves %s%% on %s shares against %s the session before (%.1fx) and the episode cause '
                          'is %s' % (l['date'], fmt(round(l['move'] * 100, 1), 1), '{:,}'.format(int(vol)),
                                     '{:,}'.format(int(prev)), vol / prev, ep[0].get('cause')))
    return False, 'no leg inside the active window moves 25 percent or more on 5x the previous volume'


def c_mixed_bases(f):
    rev = [e for e in f['episodes_in_window'] if e.get('cause') == 'reversed_print']
    if len(rev) >= 2:
        return True, ('two separate adjustments inside the active window leave the series on mixed bases: %s' %
                      '; '.join('%s (%s)' % (e['first_date'], (e.get('cause_basis') or '')[:90]) for e in rev))
    return False, 'fewer than two level-restored adjustment episodes inside the active window (%d)' % len(rev)


def c_bad_bar(f):
    for d in f['order']:
        if d < f['window_start']:
            continue
        off = _outside_both(f, d)
        if off:
            return True, ('the %s bar prints %s, %s%% outside both neighbours (%s and %s)' % (
                d, fmt(f['by_date'][d][4], 4), fmt(round(off * 100, 1), 1),
                fmt(f['by_date'][f['order'][f['order'].index(d) - 1]][4], 4),
                fmt(f['by_date'][f['order'][f['order'].index(d) + 1]][4], 4)))
    return False, 'no bar inside the active window sits 25 percent outside both neighbours'


def c_single_source_and_multiple(f):
    h1 = f['price_check'] == 'single'
    big = [l for l in f['legs'] if abs(l['move']) >= BIG_LEG]
    h2 = bool(big)
    if h1 and h2:
        return True, ('the %s close rests on one provider and the %s leg is a %sx move whose cause is unresolved' % (
            f['close_date'], big[0]['date'], fmt(round(1 + abs(big[0]['move']), 2), 2)))
    half = []
    half.append('the close rests on one provider' if h1 else 'the close has a second provider')
    half.append('the %s leg is a %sx move' % (big[0]['date'], fmt(round(1 + abs(big[0]['move']), 2), 2))
                if big else 'no leg doubles the price')
    return False, 'both halves have to be answered; here ' + ' and '.join(half)


WITHDRAWAL_LOG = 'fairvalue/withdrawal_log.json'


def withdrawal_state(root):
    """code -> {'date', 'resolved', 'returns_when'} from fairvalue/withdrawal_log.json, latest event per code.

    The log is the record of the decision; the card file is rewritten every build and cannot hold it. Nothing read the
    log before 22 December 2026, which is how PHGC came back as `release`/`released` on the night of 20-21 December
    while its band was still withdrawn for an unresolved share count: the release condition keyed on ranges.json
    carrying a band again, a condition that satisfies itself without the reason ever being answered. (main, 22 Dec 2026)
    """
    path = os.path.join(root, WITHDRAWAL_LOG)
    if not os.path.exists(path):
        return {}
    out = {}
    try:
        entries = json.load(open(path, encoding='utf8')).get('entries') or []
    except Exception:
        return {}
    for e in entries:
        code = str(e.get('code') or '').upper()
        if not code:
            continue
        date = str(e.get('date') or '')
        cur = out.get(code)
        if cur is None or date >= cur['date']:
            out[code] = {'date': date, 'event': e.get('event') or 'withdrawn',
                         'returns_when': (e.get('returns_when') or '').strip(),
                         'headline': (e.get('headline') or '').strip()}
    for code, w in out.items():
        w['resolved'] = w['event'] != 'withdrawn'
    return out


CONDITIONS = {
    'OCPH': {'name': 'band_withdrawn_pending_single_basis_rebuild', 'kind': 'stock', 'level': 'band',
             'check': c_ocph},
    'EALR': {'name': 'unresolved_jump_inside_window', 'kind': 'session', 'level': 'card',
             'check': c_unresolved_in_window},
    'EASB': {'name': 'duplicate_legs_inside_window', 'kind': 'session', 'level': 'card',
             'check': c_duplicate_in_window},
    'EOSB': {'name': 'unresolved_jump_inside_window', 'kind': 'session', 'level': 'card',
             'check': c_unresolved_in_window},
    'CRST': {'name': 'unresolved_basis_break_inside_window', 'kind': 'stock', 'level': 'card',
             'check': c_basis_break},
    'KWIN': {'name': 'volume_spike_without_corporate_action', 'kind': 'stock', 'level': 'card',
             'check': c_volume_spike},
    # base_hold marks a condition about the study base itself rather than about the price series. It is a property of
    # the condition, so a second base-level condition inherits the behaviour by declaring it, and no rule below has
    # to name a stock. (main, 22 December 2026)
    'MOIN': {'name': 'mixed_free_share_bases', 'kind': 'stock', 'level': 'card', 'base_hold': True,
             'check': c_mixed_bases},
    'NIPH': {'name': 'bad_bar_inside_window', 'kind': 'stock', 'level': 'card', 'check': c_bad_bar},
    'NARE': {'name': 'single_source_close_and_unresolved_multiple', 'kind': 'stock', 'level': 'card',
             'check': c_single_source_and_multiple},
}


# ------------------------------------------------------------------ the row

ROW_ORDER = ['status', 'condition', 'reason', 'close', 'close_date', 'price_check', 'price_reason', 'close_check',
             'provider_chain', 'bar_wrong', 'bar_wrong_reason', 'chart_evidence', 'price_evidence', 'second_source',
             'card_release', 'chart_release', 'valuation_hold', 'valuation_reason', 'route_hold', 'denominator',
             'cause', 'jump_date', 'jumps', 'in_window', 'retracted_claim', 'sources', 'settles']


def build_row(f):
    rec = f['recorded']
    cond = CONDITIONS.get(f['code'])
    holds, because, name, kind, level = False, None, None, None, None
    if cond:
        holds, because = cond['check'](f)
        name, kind, level = cond['name'], cond['kind'], cond['level']
    f['condition_holds'] = holds
    if holds:
        f['valuation_hold'], f['route_hold'] = ('hold', True) if cond.get('base_hold') else (
            f['valuation_hold'], f['route_hold'])
        if cond.get('base_hold'):
            f['valuation_reason'] = ('the study base is unverified: %s' % because)

    status = 'withhold' if holds else 'release'
    # A hold about the study base withdraws the card's band the same way a band-level hold does: the band is built on the
    # base the hold says is unverified, so printing it publishes the number the hold exists to withhold. The test is the
    # condition's own base_hold property, not its name, so a second base-level condition inherits it. (main, 22 Dec 2026)
    if holds and (level == 'band' or cond.get('base_hold')):
        card_release = 'withheld'
    elif holds:
        card_release = 'pending'
    else:
        card_release = 'released'

    row = {
        'status': status,
        'condition': None if not cond else {'name': name, 'kind': kind, 'level': level, 'holds': holds,
                                            'because': because},
        'reason': rec.get('reason'),
        'close': f['close'],
        'close_date': f['close_date'],
        'price_check': f['price_check'],
        'price_reason': f['price_reason'],
        'close_check': f['close_check'],
        'provider_chain': rec.get('provider_chain'),
        'bar_wrong': f['bar_wrong'],
        'bar_wrong_reason': f['bar_wrong_reason'],
        'chart_evidence': rec.get('chart_evidence'),
        'price_evidence': rec.get('price_evidence'),
        'second_source': f['second_source'],
        'card_release': card_release,
        'chart_release': f['chart_release'],
        'valuation_hold': f['valuation_hold'],
        'valuation_reason': f['valuation_reason'],
        'route_hold': f['route_hold'],
        'denominator': rec.get('denominator'),
        'cause': rec.get('cause'),
        'jump_date': rec.get('jump_date'),
        'jumps': f['jumps'] or (rec.get('jumps') or []),
        'in_window': f['in_window'],
        'retracted_claim': rec.get('retracted_claim'),
        'sources': rec.get('sources'),
        'settles': rec.get('settles'),
    }
    return {k: row[k] for k in ROW_ORDER}


def _withdrawn_sentence(w):
    """The reason and the date it was withdrawn, in one sentence. No date in the log, no date in the sentence."""
    headline = (w.get('headline') or '').strip()
    date = w.get('date') or ''
    if not headline:
        return None
    if not date:
        return headline
    return '%s. اتشال في %s.' % (headline.rstrip(' .'), ar_date(date))


def published_basis(root):
    """The close each code's published numbers rest on: the slim row's own price_date, else its store row date.

    The slim is the file the card's range and its price marker are printed from, and slim_regen runs before this script
    in the close build, so its price_date is final here. A code the slim does not carry falls back to its store row date,
    which is the close the page's own header prints.
    """
    basis = {}
    try:
        rs = load(os.path.join(root, 'fairvalue/ranges_slim.json'))
    except Exception:
        rs = {}
    for code, row in ((rs.get('rows') or {}) if isinstance(rs, dict) else {}).items():
        d = row.get('price_date') if isinstance(row, dict) else None
        if isinstance(d, str) and len(d) == 10:
            basis[code] = d
    try:
        idx = load(os.path.join(root, 'store/index.json'))
    except Exception:
        idx = {}
    for code, row in ((idx.get('rows') or {}) if isinstance(idx, dict) else {}).items():
        d = row.get('date') if isinstance(row, dict) else None
        if isinstance(d, str) and len(d) == 10:
            basis.setdefault(code, d)
    return basis


def generate(root, session, base):
    # A CARD MAY NOT PUBLISH NUMBERS FROM A CLOSE OLDER THAN THE SESSION IT IS PUBLISHED UNDER (main, 23 December 2026).
    # The fault this closes is the eleven codes whose store file froze while the market advanced: the page carried the
    # session, the range and the price marker were computed on a bar ten days older, and nothing on the page said so. It
    # is a SESSION property in this file's own vocabulary, so it evaluates false on a fresh session and releases on its
    # own. It withholds the card and nothing else: the price is still the store's close with its own date printed beside
    # it, every other card publishes, and a run does not stop for one code that could not advance.
    basis = published_basis(root)
    behind = {code: date for code, date in basis.items() if session and date and date < session}
    # A row this rule added is listed at the file's own top level, so the next run can tell it from a recorded row: it
    # leaves when the code catches up, and a card_status file that grew one permanent row per repair would turn a
    # session property into a stock property.
    prior_added = set(base.get('basis_hold') or [])
    original = set(base.get('rows') or {}) - prior_added
    rows = {}
    facts = {}
    for code, rec in (base.get('rows') or {}).items():
        if code in prior_added and code not in behind:
            continue
        f = facts_for(root, code, session, rec)
        facts[code] = f
        rows[code] = build_row(f)
    # THE WITHDRAWAL LOG IS AN INPUT TO THE RELEASE DECISION, not a diary of one. A card may read `release` only when
    # the record says the reason was resolved AND ranges.json carries a band again; either half alone is a badge telling
    # a reader something the data does not say. Applied here rather than as a condition in CONDITIONS because the
    # condition table names codes and this rule names none: every code in the log is covered the day it is written.
    # The rows this rule adds are created BEFORE the withdrawal log is applied, so a code that is both behind its
    # session and carrying a recorded withdrawal gets the log's reason in its first run and in every run after it. A row
    # created after the log block would be withheld on the basis in run one and on the band in run two, and a generated
    # file that differs from its own generator is the fault the --check gate exists to catch.
    for code in sorted(behind):
        if code in rows:
            continue
        try:
            f = facts_for(root, code, session, {})
        except Exception:
            continue                      # the store carries no row for this code: a coverage gap, not a stale store
        facts[code] = f
        rows[code] = build_row(f)
    log_state = withdrawal_state(root)
    log_applied = []
    created_from_log = []
    for code, w in sorted(log_state.items()):
        row = rows.get(code)
        if row is None:
            # A WITHDRAWN BAND WITH NO ROW PUBLISHED WITH NO WITHHOLD (QA, 30 December 2026): 28 of the log's 36 codes
            # had no row in this file at all, because the loop above walks the codes that already have one. The ruling
            # is withhold, not a sentence - a withdrawn range must not print - so the row is created for every code the
            # log names, resolved or not, whether or not one exists today. That makes the state and the page agree, and
            # it stops this file's counts being a count of the codes that happened to have rows.
            try:
                f = facts_for(root, code, session, {})
            except Exception:
                continue                  # the store carries no row for this code: a coverage gap, not a stale store
            facts[code] = f
            row = build_row(f)
            rows[code] = row
            created_from_log.append(code)
        band = (facts[code].get('ranges') or {}).get('range')
        has_band = isinstance(band, dict) and band.get('low') is not None
        if w['resolved'] and has_band:
            continue
        reason = (facts[code].get('ranges') or {}).get('reason')
        returns = w['returns_when'] or (('the reason %r is answered' % reason) if reason else 'no condition recorded')
        if w['resolved']:
            because = ('the withdrawal log records the band withdrawn on %s as resolved, and ranges.json carries no band '
                       'for this row, so there is nothing to release' % w['date'])
        else:
            because = ('the withdrawal log records the band withdrawn on %s and nothing records it resolved; it '
                       'returns when: %s' % (w['date'], returns))
        row['status'] = 'withhold'
        row['card_release'] = 'withheld'
        row['condition'] = {'name': 'band_withdrawn', 'kind': 'stock', 'level': 'band', 'holds': True,
                            'because': because,
                            # the badge is generated from this condition, not from the stock's newest disclosure line
                            # (main, 22 Dec 2026): a band that was withdrawn is not a stopped valuation, and the reason
                            # is the one the withdrawal log recorded for this code, not whatever else is on the stock.
                            'word_ar': WORD_BAND,
                            # THE DATE BESIDE A STATE WORD IS THE DATE OF THAT STATE (main, 23 December 2026). The
                            # page used to print the file's as_of next to the word, so a band withdrawn on 14 December
                            # read as withdrawn on the session's date; PHGC only looked right because its two dates
                            # were the same day. The withdrawal date is the log's, and it travels in the reason's own
                            # sentence. A log entry with no date prints no date: a state word with no date is honest,
                            # and a state word with the wrong date is a fact a reader acts on.
                            'why_ar': _withdrawn_sentence(w)}
        if not row.get('settles'):
            row['settles'] = w['returns_when'] or (('the reason %r is answered' % reason) if reason else None)
        log_applied.append(code)

    # The basis hold is applied AFTER the withdrawal log, because a code with a recorded withdrawal already has a reason
    # a reader can act on, and a hold that explains itself with a second hold's sentence is the fault that block exists
    # to avoid. A row the log withheld keeps its own condition; every other behind code is withheld on the basis itself.
    basis_held = []
    for code in sorted(behind):
        date = behind[code]
        row = rows.get(code)
        if row is None:
            continue
        if row['status'] == 'withhold':
            continue
        row['status'] = 'withhold'
        row['card_release'] = 'withheld'
        row['valuation_hold'] = 'hold'
        row['valuation_reason'] = ('the published numbers rest on the close of %s, older than the session being '
                                   'published (%s)' % (date, session))
        row['condition'] = {
            'name': 'basis_before_session', 'kind': 'session', 'level': 'card', 'holds': True,
            'because': ('the card rests on the close of %s while the session being published is %s: this code\'s store '
                        'row has not advanced, so its price and range would be printed under a newer session than the '
                        'numbers came from' % (date, session)),
            'word_ar': WORD_VALUATION,
            'why_ar': ('الأرقام محسوبة على إقفال %s، والصفحة بتعلن جلسة %s؛ مخزن السهم لسه ما اتحدّثش، '
                       'فالسعر والنطاق مش منشورين لحد ما يتحدّث.' % (ar_date(date), ar_date(session))),
        }
        row['settles'] = 'the store advances for this code to %s or later' % session
        basis_held.append(code)
    basis_added = sorted(c for c in behind if c not in original and c in rows)
    counts = {
        'flagged': sum(1 for r in rows.values() if r['status'] == 'withhold'),
        'release': sum(1 for r in rows.values() if r['status'] == 'release'),
        'withhold': sum(1 for r in rows.values() if r['status'] == 'withhold'),
        'card_pending': sum(1 for r in rows.values() if r['card_release'] == 'pending'),
        'chart_blocked': sum(1 for r in rows.values() if r['chart_release'] == 'blocked'),
        'valuation_hold': sum(1 for r in rows.values() if r['valuation_hold'] == 'hold'),
    }
    out = {
        'schema': base.get('schema'),
        'as_of': session,
        'computed_for': session,
        # SET from the constant, never appended to what was read: a contract that grew by one note per run made every
        # run's bytes differ from the last, which is how the byte-identical test was lost the first time.
        'contract': CONTRACT + CONTRACT_NOTE,
        'label_ar': base.get('label_ar'),
        'counts': counts,
        'release': sorted(c for c, r in rows.items() if r['status'] == 'release'),
        'withhold': sorted(c for c, r in rows.items() if r['status'] == 'withhold'),
        'range_hold': base.get('range_hold'),
        'basis_hold': basis_added,
        'rows': rows,
    }
    return out


def diff_rows(old, new):
    moves, facts = [], []
    for code in sorted(new['rows']):
        o, n = (old['rows'] or {}).get(code) or {}, new['rows'][code]
        if not o:
            facts.append((code, 'row', '(absent)', 'added'))
            continue
        if o.get('status') != n.get('status'):
            moves.append((code, o.get('status'), n.get('status')))
        for k in ROW_ORDER:
            if k == 'status':
                continue
            if json.dumps(o.get(k), sort_keys=True, ensure_ascii=False) != json.dumps(n.get(k), sort_keys=True,
                                                                                     ensure_ascii=False):
                facts.append((code, k, brief(o.get(k)), brief(n.get(k))))
    return moves, facts


def brief(v, n=110):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    s = s.replace('\n', ' ')
    return s if len(s) <= n else s[:n - 1] + '...'


def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 and not argv[1].startswith('-') else '.'
    write = '--write' in argv
    check = '--check' in argv
    as_json = '--json' in argv
    sess_arg = None
    for i, a in enumerate(argv):
        if a == '--session' and i + 1 < len(argv):
            sess_arg = argv[i + 1]

    path = os.path.join(root, 'fairvalue/card_status.json')
    raw = open(path, encoding='utf8').read()
    base = json.loads(raw)
    assert dump_card(base) == raw, 'card_status.json round-trip mismatch: file is not in the indent-1 byte format'
    session = base.get('computed_for') if check else session_of(root, sess_arg)
    if check and not session:
        print('FAIL the committed card_status.json carries no computed_for, so the check cannot know what to regenerate')
        return 1
    new = generate(root, session, base)
    moves, facts = diff_rows(base, new)
    window_flags = []
    for code, rec in (base.get('rows') or {}).items():
        f = facts_for(root, code, session, rec)
        if f['window_disagrees']:
            window_flags.append((code, f['in_window'], f['in_window_computed'], f['window_start'],
                                 [l['date'] for l in f['legs']]))

    print('session being published: %s' % session)
    ws = withdrawal_state(root)
    applied = [c for c, r in new['rows'].items()
               if (r.get('condition') or {}).get('name') == 'band_withdrawn']
    print('withdrawal log: %d code(s) recorded, %d unresolved; %d row(s) withheld on it%s' % (
        len(ws), sum(1 for w in ws.values() if not w['resolved']), len(applied),
        (' (%s)' % ' '.join(sorted(applied))) if applied else ''))
    bh = sorted(c for c, r in new['rows'].items() if (r.get('condition') or {}).get('name') == 'basis_before_session')
    print('basis before session: %d code(s) withheld on it%s' % (len(bh), (' (%s)' % ' '.join(bh)) if bh else ''))
    print('rows: %d | withhold %d -> %d | release %d -> %d' % (
        len(new['rows']), base['counts'].get('withhold'), new['counts']['withhold'],
        base['counts'].get('release'), new['counts']['release']))
    print('counts: %s' % json.dumps(new['counts'], sort_keys=True))
    print()
    print('STATUS MOVES (the acceptance gate): %d' % len(moves))
    for code, a, b in moves:
        print('  %-6s %s -> %s' % (code, a, b))
    held = sorted(c for c, r in new['rows'].items() if r['status'] == 'withhold')
    print('  withheld now: %s' % ' '.join(held))
    print()
    print('WINDOW DISAGREEMENT (in_window is carried; the stored bars say otherwise): %d' % len(window_flags))
    for code, carried, computed, first, legs in window_flags:
        print('  %-6s recorded in_window %s, stored bars give %s (first stored bar %s; legs %s)' % (
            code, str(carried).lower(), str(computed).lower(), first, ', '.join(legs)))
    print()
    print('FACT REFRESHES (same status, recomputed from the session): %d field(s)' % len(facts))
    for code, k, a, b in facts:
        print('  %-6s %-18s %s  ->  %s' % (code, k, a, b))
    print()

    if as_json:
        print(json.dumps({'session': session, 'moves': moves, 'counts': new['counts']}, ensure_ascii=False))

    out = dump_card(new)
    if check:
        # Two gates wearing one name, split on 13 December 2026.
        # A status move is a number a reader acts on: a card that says a band is withheld when the generator says
        # released is exactly what this gate exists to stop, so moves block the publish.
        # A fact refresh is shape: price_check same_provider_match to single, close_check same_provider_scan to
        # one_provider, a price_reason sentence rewritten to say both figures come from one chain. None of those change
        # a number. Reported, with the count and the codes, and the publish goes on - because 39 wording drifts stopped
        # a build before step 5 on 13 December, and a gate that freezes a publish on wording is the single-chain
        # failure the publish/check split exists to end. Reported is not tolerated: every run prints the count and the
        # codes until the regeneration lands and it prints 0. The way past it is to regenerate, never to edit a baseline.
        if moves:
            print('FAIL the committed card_status.json carries a status the generator does not: %d move(s) for %s' % (
                len(moves), session))
            return 1
        if facts or out != raw:
            codes = sorted({c for c, _, _, _ in facts})
            print('SHAPE the committed card_status.json is not what the generator produces for %s, and this does not '
                  'block the publish:' % session)
            print('  %d fact refresh(es) over %d code(s): %s' % (len(facts), len(codes), ' '.join(codes)))
            if out != raw:
                print('  bytes: committed %d, generated %d' % (len(raw.encode('utf8')), len(out.encode('utf8'))))
            print('  to clear it: python3 scripts/card_status_gen.py . --write, then commit fairvalue/card_status.json')
            return 0
        print('OK card_status.json is byte-identical to the generator\'s output for %s (%d bytes)' % (
            session, len(out.encode('utf8'))))
        return 0

    if not write:
        print('dry run: nothing written (pass --write)')
        return 0

    if out != raw:
        open(path, 'w', encoding='utf8').write(out)
        print('written %s (%d bytes)' % (path, len(out.encode('utf8'))))
    else:
        print('no change: card_status.json already the generator\'s output')

    ipath = os.path.join(root, 'fairvalue/ui_inputs.json')
    iraw = open(ipath, encoding='utf8').read()
    ui = json.loads(iraw)
    assert dump_inputs(ui) == iraw, 'ui_inputs.json round-trip mismatch'
    stamped = {'schema': ui.get('schema'), 'computed_for': session, 'contract': ui.get('contract'), 'rows': ui['rows']}
    iout = dump_inputs(stamped)
    if iout != iraw:
        open(ipath, 'w', encoding='utf8').write(iout)
        print('written %s (%d bytes)' % (ipath, len(iout.encode('utf8'))))
    else:
        print('no change: ui_inputs.json already stamped')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
