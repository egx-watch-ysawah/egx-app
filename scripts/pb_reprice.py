"""Re-price pb/CODE.json from fairvalue/ranges.json (price, date, marker, flags) and re-render templated text at that price."""
import json, glob, os, re, sys, importlib.util
# --selftest runs the hold_only fixture and exits before this script touches the tree; the root is the first argument
# that is not a flag, so `pb_reprice.py . --selftest` and `pb_reprice.py --selftest .` both work.
_SELFTEST = '--selftest' in sys.argv
root = os.path.abspath(next((a for a in sys.argv[1:] if not a.startswith('-')), '.')); sys.path.insert(0, f'{root}/scripts')
import card_templates as ct
import price_sync as ps   # the price-derived pass: same pass as the price move, one rule for every card
from price_only_sync import dump_like as _dump_like   # keep a band-only card in the JSON style it already has
import range_width as RW   # the ONE computation of a band's width, shared with pilot_peer_reprice (27 December 2026)

# A withdrawn headline is a decision, not a card state. fairvalue/headline_withdrawn.json is the record, and the render
# must not put a sentence back on a code whose sentence was withdrawn: that is exactly how the 10 December upload restored
# eight of the ten withdrawals from 9 December. A code in this set keeps whatever its card holds - which is nothing.
def _withdrawn_headlines(r):
    try:
        j = json.load(open(os.path.join(r, 'fairvalue/headline_withdrawn.json'), encoding='utf-8'))
        return {str(x.get('code') or '').upper() for x in (j.get('withdrawn') or [])}
    except Exception:
        return set()
_WD_HEADS = _withdrawn_headlines(root)
# BRIDGE, deleted in pass 2: three card sentences printed a typed multiple beside a live price slot (MEPA's
# price-to-book, DTPP's earnings and book multiples, AIDC's sensitivity band). They are rewritten to slots here,
# before the templates are read, so every one of those numbers is computed at draw time from the card's own
# price, bases and band multiples and can never print a stored figure. Idempotent. The right shape is the
# template carrying the slot plus one generic recompute check replacing the per-card assertions; that is pass 2.
_BRIDGE_ROWS = {
    'MEPA': [('"السعر {price:2} (3 ديسمبر 2026) يعني 3.77 على القيمة الدفترية',
              '"السعر {price:2} ({price_date:0}) يعني {pb:2} على القيمة الدفترية'),
             ('هو طبعة TradingView ليوم 3 ديسمبر 2026.', 'هو طبعة TradingView ليوم {price_date:0}.')],
    'DTPP': [('"السعر {price:2} (3 ديسمبر 2026) يعني حوالي 8.0 على الربح المحوّل لسنة، وحوالي 4.3 على القيمة الدفترية 13.48."',
              '"السعر {price:2} ({price_date:0}) يعني حوالي {pe:1} على الربح المحوّل لسنة، وحوالي {x_vs:1:13.48} على القيمة الدفترية 13.48."'),
             ('والسعر {price:2} (3 ديسمبر 2026) أقل من الطرف الأدنى',
              'والسعر {price:2} ({price_date:0}) أقل من الطرف الأدنى')],
    'AIDC': [],   # rewritten below by shape, not by an exact string
}
# AIDC's band sentence is matched by its shape, not by the numbers it happens to print: pilot_peer_reprice runs
# before this and rewrites the sentence to the new band, so an exact-string match misses on any session where the
# band moved and leaves a typed band beside the card's stored multiples (that is how 3.14 printed against 1.115).
_AIDC_BAND = re.compile(r'قيمة دفترية ([\d.]+) والنطاق [\d.]+ / [\d.]+ / [\d.]+\.')
def _slot_bridge(root):
    p = f'{root}/fairvalue/card_templates.json'
    raw = open(p, encoding='utf-8').read(); before = raw
    for code, edits in _BRIDGE_ROWS.items():
        i = raw.find('"%s": {' % code)
        if i < 0: continue
        win = raw[i:i + 9000]
        for old, new in edits:
            if new not in win and old in win: win = win.replace(old, new, 1)
        if code == 'AIDC':
            m = _AIDC_BAND.search(win)
            if m:
                base = re.search(r'قيمة دفترية ([\d.]+)', m.group(0)).group(1)
                win = win.replace(m.group(0), 'قيمة دفترية %s والنطاق {band:2:%s:low} / {band:2:%s:base} / {band:2:%s:high}.' % (base, base, base, base), 1)
        raw = raw[:i] + win + raw[i + 9000:]
    if raw != before:
        json.loads(raw)   # never write a broken file
        open(p, 'w', encoding='utf-8').write(raw)
if _SELFTEST:
    R, inp, T = {}, {}, {}
else:
    _slot_bridge(root)
    R = json.load(open(f'{root}/fairvalue/ranges.json'))['rows']
    inp = json.load(open(f'{root}/fairvalue/inputs.json'))['rows']
    T = json.load(open(f'{root}/fairvalue/card_templates.json'))['rows']
HOLD_ONLY_FIX = ('AALR', 'AMPI', 'AFMC', 'LUTS')
PRICE_TEXT_FIX = ('MASR', 'COPR', 'ELKA', 'TANM', 'OBRI', 'BONY', 'ZMID', 'ORHD', 'UNIT', 'NARE', 'SAUD', 'PHDC', 'UEGC', 'RMDA', 'SKPC', 'ASPI', 'LUTS', 'MHOT', 'AMER')   # BRIDGE, deleted in pass 2

_render_err = None
def _render(tpl, c, k, log, code):
    """Render one field; a template the renderer cannot fill skips that card's text instead of killing the run."""
    global _render_err
    _render_err = None
    try:
        return ct.render_field(tpl, c, k)
    except Exception as e:
        _render_err = type(e).__name__
        log.setdefault('template_skip', []).append([code, k, type(e).__name__, str(e)])
        return None

def _skip(log, code, k, i, reason, text, would_have=None, outcome='kept'):
    """One line the reprice could not author: the card, the field, the line it sits on, why it was kept, and the text
    that stayed. The reason is part of the record, never dropped: 'the template no longer reproduces this text' and
    'this card is held on purpose' are a defect and a decision, and a count that merges them sends somebody chasing a
    deliberate hold.

    would_have is what this session's template renders for the same line, so 'did the number a reader sees move' is a
    diff of two strings instead of a guess at which digits in a sentence are a price.

    outcome is what actually happened to the card, and it is three things, not one:
      written - the template's text replaced the card's text; the line is not frozen at all.
      kept    - the card's text is still on the card, untouched.
      blocked - a guard stopped the write: the card has no range and the template would have printed a range claim.
    A count that calls all three 'kept' says the card is frozen when it was rewritten, which is how a wrong number
    gets believed."""
    log['skipped_roundtrip'].append({'code': code, 'field': k, 'index': i, 'reason': reason, 'text': text,
                                     'would_have': would_have, 'outcome': outcome})
_RANGE_CLAIM = re.compile(r'النطاق|نطاق')
_RANGE_PAIR = re.compile(r'\d[\d,.]*\s*(?:لـ|إلى|الي|-|–)\s*\d[\d,.]*')


def _withdrawn_range(d):
    """A card whose range was taken away: it carries no range of its own, or it says so in its status."""
    return (d.get('status') == 'no_range') or not d.get('range')


def _quotes_range(text):
    """Does this sentence put a range in front of a reader: two numbers joined as a span, or a claim that the price
    sits inside, under or over one. A withdrawal note names the range it is withdrawing, so the caller only ever asks
    this about the text it is about to WRITE, never about the text it is keeping."""
    if not text: return False
    return bool(_RANGE_CLAIM.search(text) and _RANGE_PAIR.search(text)) or bool(
        re.search(r'(?:جوه|تحت|فوق)\s*النطاق|النطاق\s*التقريبي', text))


def hold_only_headline(d, code, p, v, log):
    """A hold_only card's headline: its price and its one distance claim, recomputed from the card's own numbers.

    A hold_only card can legitimately carry a headline with no price in it. AMPI and LUTS say «مفيش نطاق لسهم ...» since
    the withheld-band pass on 20 December 2026, and AFMC was created that way by the same day's data refresh. There is
    nothing to reprice then, and throwing on it stopped the whole close-build at step 5 that evening, which kept the
    store on 17 December. The skip is logged where every other kept line is logged: a card that cannot be repriced is a
    fact about the card, not an absence."""
    h = d.get('headline_ar') or ''
    m = re.search(r'السعر ([\d.]+)', h)
    if not m:
        _skip(log, code, 'headline_ar', None, 'no_price_in_headline', h, h, 'kept')
        return h
    po = m.group(1); dec = len(po.split('.')[1]) if '.' in po else 0
    h = re.sub(r'السعر [\d.]+', 'السعر ' + format(p, '.%df' % dec).rstrip('0').rstrip('.') if dec == 0 else 'السعر ' + format(p, '.%df' % dec), h, count=1)
    # One distance claim in the headline: rewrite it wherever it sits, not only the first match.
    # count=1 here left a second percentage frozen beside a live price if a headline ever carried
    # two, which is the same fault as the page sentences. A headline with more than one is now
    # reported instead of half-rewritten.
    _pcts = re.findall(r'بحوالي ([\d.]+)%', h)
    if len(_pcts) == 1:
        h = re.sub(r'(بحوالي )[\d.]+%', lambda mm: mm.group(1) + '%.1f%%' % v['above_pct'], h)
    elif _pcts:
        log.setdefault('headline_pcts_unresolved', []).append([code, _pcts])
    return h


def _selftest():
    """The state is constructed, never waited for: a no_range card sitting in HOLD_ONLY_FIX, which is the shape that
    stopped the build on 20 December 2026, and a card that does carry a price, which must still be repriced. Three of
    the four codes in HOLD_ONLY_FIX are no_range in the tree today, so the fixture is the live state and not an
    invented one."""
    ok = []
    for code in HOLD_ONLY_FIX:
        log = {'skipped_roundtrip': []}
        d = {'headline_ar': 'مفيش نطاق لسهم %s دلوقتي: الحد الأعلى للنطاق كان بعيد عن سعر السوق بفارق كبير.' % code}
        try:
            h = hold_only_headline(d, code, 12.5, {'above_pct': 10.0}, log); threw = None
        except Exception as e:
            h = None; threw = e
        ok.append(('a no_range card in HOLD_ONLY_FIX does not throw (%s)' % code, threw is None))
        ok.append(('  it keeps its own sentence (%s)' % code, threw is None and h == d['headline_ar']))
        ok.append(('  and the skip is logged with its reason (%s)' % code,
                   any(e.get('reason') == 'no_price_in_headline' and e.get('code') == code for e in log['skipped_roundtrip'])))
    log = {'skipped_roundtrip': []}
    d = {'headline_ar': 'السعر 0.761 فوق النطاق التقريبي (0.153 لـ 0.230) بحوالي 192.7%.'}
    h = hold_only_headline(d, 'AMPI', 2.72, {'above_pct': 294.8}, log)
    ok.append(('a card that carries a price is still repriced', h.startswith('السعر 2.72')))
    ok.append(('  and nothing is logged as skipped', log['skipped_roundtrip'] == []))
    bad = [n for n, v in ok if not v]
    for n, v in ok:
        print(('PASS ' if v else 'FAIL ') + n)
    print('selftest: %d cases, %d failed' % (len(ok), len(bad)))
    return 1 if bad else 0


if '--selftest' in sys.argv:
    sys.exit(_selftest())


log = {'changed': [], 'marker_mismatch_vs_pb_range': [], 'text_changed': [], 'no_row': [], 'skipped_roundtrip': []}
for f in sorted(glob.glob(f'{root}/studies_rest/studies_rest/pb/*.json')):
    d = json.load(open(f)); code = d['code']; r = R.get(code)
    if r and r.get('withheld'): log['no_row'].append([code, 'withheld']); continue   # withheld rows (AFMC) keep their own no-range card, on purpose
    if not r or r.get('price') is None:
        # No price today, so nothing to reprice. The band still comes from the ranges row: copying a band needs no price,
        # only moving the marker does. (HALN sat on 17.81 against a row of 17.82 because this line skipped it whole.)
        log['no_row'].append([code, 'no_price'])
        rb = ct.aligned_range(root, inp, code, d)
        if rb and rb != d.get('range'):
            raw0 = open(f, 'rb').read(); d2 = json.loads(raw0.decode('utf8')); d2['range'] = dict(rb)
            open(f, 'wb').write(_dump_like(d2, raw0, d)); log.setdefault('band_only_no_price', []).append(code)
        continue
    t = T.get(code) or {}
    # A card the reprice cannot attempt at all used to leave no trace: it was neither written nor kept, so it appeared
    # nowhere and the report read like a card set with nothing to say about it. A log that carries only failures cannot
    # be told apart from a system with no failures, so the cards that were never attempted are recorded with their own
    # outcome and their own reason - never repaired here, only said. (main, 21-22 Dec 2026)
    if not t:
        _skip(log, code, 'whole_card', None, 'no_template_row', '', '', 'nothing_attempted')
    elif not (t.get('fields') or {}):
        _skip(log, code, 'whole_card', None, 'hold_only' if t.get('state') == 'hold_only' else 'no_fields_in_template',
              '', '', 'nothing_attempted')
    d2 = dict(d); d2['range'] = ct.aligned_range(root, inp, code, d)
    # A CARD THAT AGREES WITH ITS OWN INPUTS ROW IS NOT OVERWRITTEN BY A ranges.json BAND THAT DISAGREES WITH IT
    # (23 December 2026). EXPA's card carried 15.86 / 18.51 / 21.06 straight from its inputs row - base 15.43 times
    # 1.0278 / 1.1997 / 1.3647 - while ranges.json still carried 16.26 / 18.98 / 21.59, because pilot_peer_reprice skips
    # the code (its text parser cannot reproduce that band). This step then pushed the stale band onto a correct card,
    # and the card ended up naming the new low with the old low's percentage in one sentence. The band below is kept and
    # the disagreement is recorded with both bands, so the fault is visible instead of being written over.
    _inp_rng = (inp.get(code) or {}).get('stored_range') if isinstance(inp.get(code), dict) else None
    _own_rng = d.get('range')
    if (_inp_rng and _own_rng and d2['range'] and dict(d2['range']) != dict(_own_rng)
            and all(abs(float(_own_rng.get(k, 0)) - float(_inp_rng.get(k, 0))) < 1e-9 for k in ('low', 'base', 'high'))):
        log.setdefault('band_kept_card_agrees_with_inputs', []).append([code, dict(_own_rng), dict(d2['range'])])
        d2['range'] = dict(_own_rng)
    if d2['range'] and d2['range'] != d.get('range'):
        d['range'] = dict(d2['range'])   # the card prints the ranges.json band, never its own copy
        # AND ITS WIDTH WITH IT (main, 27 December 2026). Copying the band onto the card and leaving the card's width where it
        # was is the same fault one surface further out: the card then prints a band its own percentage contradicts, which is
        # the state width_check refuses at step 6. One function, range_width.width_pct, so the two cannot be computed twice.
        d['width_pct'] = RW.width_pct(d['range'])
    p = r['price']; c = ct.ctx_of(d2, inp.get(code), p, r['price_date'])
    old = (d['price'], d['price_marker'], d['price_date'])
    # The card's own price against its own range decides the marker; ranges.json's marker is the fallback for a card
    # that carries no range (AFMC). A disagreement is still recorded, so an upstream range change is never hidden.
    own_mk = ct.marker(c) if d['range'] else None
    mk = own_mk or r['marker']
    if d['range'] and own_mk != r['marker']: log['marker_mismatch_vs_pb_range'].append([code, own_mk, r['marker']])
    v = ct.values(c)
    d['price'] = p; d['price_date'] = r['price_date']; d['price_marker'] = mk
    d['above_range_flag'] = mk == 'above'
    d['above_range_pct'] = round(v['above_pct'], 1) if mk == 'above' and 'above_pct' in v else None
    d['below_range_pct'] = -round(v['below_pct'], 1) if mk == 'below' and 'below_pct' in v else None
    if mk != 'below' and d.get('below_range_flag'): d['below_range_flag'] = None
    if mk == 'below' and 'below_range_flag' in d and d['below_range_flag'] is not None: d['below_range_flag'] = True
    if t.get('fields') and t.get('templated'):
        c_old = ct.ctx_of(d2, inp.get(code))
        for k, tv in t['fields'].items():
            if k not in d: continue
            if isinstance(d[k], list):
                kept = (t.get('index_map') or {}).get(k)
                if kept is None or len(kept) != len(tv): continue
                m = dict(zip(kept, tv)); out = []
                for i, orig in enumerate(d[k]):
                    s_ = m.get(i)
                    if s_ is None: out.append(orig); continue
                    # BRIDGE, deleted in pass 2: a template field that does not reproduce the line it is mapped to is not
                    # that line's template, so the card's own text is carried through untouched instead of being re-rendered.
                    # An empty render never deletes a line either: a reprice may move numbers, never drop a warning it cannot author.
                    rt = _render(s_, c_old, k, log, code)
                    err_old = _render_err
                    if rt != orig:
                        _skip(log, code, k, i, 'render_raised' if err_old else 'roundtrip_mismatch', orig,
                              _render(s_, c, k, log, code), 'kept')
                        out.append(orig); continue
                    n = _render(s_, c, k, log, code)
                    out.append(n if n else orig)
                if out != d[k]: log['text_changed'].append([code, k]); d[k] = out
            elif isinstance(tv, str):
                if k == 'headline_ar' and code in _WD_HEADS:
                    if d.get(k):
                        log.setdefault('withdrawn_headline_kept_out', []).append([code, str(d[k])[:70]])
                        d[k] = ''
                    continue
                rt = _render(tv, c_old, k, log, code)
                err_old = _render_err
                n = _render(tv, c, k, log, code)
                mismatch = rt != d[k]
                # A card whose range was withdrawn must not be handed a sentence that quotes one. ACAP's card says the
                # range was taken away because no twelve-month figure could be read from its statements; the template
                # still computes a span from the old base and would print 'السعر 6.85 تحت النطاق (7.21 لـ 15.11)', which
                # is the figure the withdrawal itself disqualified.
                blocked = bool(d[k]) and bool(n) and n != d[k] and _withdrawn_range(d) and _quotes_range(n)
                if blocked: outcome = 'blocked'
                elif not n and d[k]: outcome = 'kept'
                elif n != d[k]: outcome = 'written'
                else: outcome = 'kept'
                if mismatch or blocked:
                    _skip(log, code, k, None, 'range_withdrawn' if blocked else ('render_raised' if err_old else 'roundtrip_mismatch'), d[k], n, outcome)
                if outcome == 'blocked':
                    pass
                elif not n and d[k]:
                    log.setdefault('field_kept', []).append([code, k, d[k]])   # an empty render never deletes text either (ROTO and GTWL lost their headline this way)
                elif outcome == 'written': log['text_changed'].append([code, k]); d[k] = n
    if code in HOLD_ONLY_FIX:   # hold_only cards carry no template: headline numbers recomputed by formula, price-multiple clauses removed
        h = hold_only_headline(d, code, p, v, log)
        if h != d['headline_ar']: log['text_changed'].append([code, 'headline_ar']); d['headline_ar'] = h
        new = []
        for x in d.get('lines_ar', []):
            y = re.sub(r'،\s*والسعر بيساوي حوالي [\d.]+ مرة (الأرباح|القيمة الدفترية)(، وده رقم مرتفع جدا لمطحن)?', '', x)
            if re.match(r'^السعر يساوي حوالي [\d.]+ مرة القيمة الدفترية', y): y = ''
            if y != x: log['text_changed'].append([code, 'lines_ar'])
            if y: new.append(y)
        d['lines_ar'] = new
    if code in PRICE_TEXT_FIX:   # BRIDGE, deleted in pass 2: these cards have no template row, so their prose was authored once
        # and the reprice moved the fields around it while the sentence kept the old close - the headline showed the new price
        # and the body the old one, on the same card. Every number below is recomputed from this card's own price field, its own
        # bases and its own band; the wording is untouched. Same shape rule that fixed AIDC, applied to the sentence, not the file.
        pb, pe = v.get('pb'), v.get('pe')
        shm = None
        for _l in (d.get('lines_ar') or []):   # the share count the card itself prints, so the market cap beside it agrees with it
            _m = re.search(r'عدد الأسهم ([\d.,]+) مليون', _l)
            if _m:
                try: shm = float(_m.group(1).replace(',', ''))
                except ValueError: shm = None
                if shm: break
        def _dec(o):
            return len(o.split('.')[1]) if '.' in o else 0
        def _pf(m):   # keep the precision the sentence already prints
            return m.group(1) + format(p, '.%df' % _dec(m.group(2))) + m.group(3)
        def _nf(x, n):
            return lambda m: m.group(1) + format(x + 1e-12, '.%df' % n) + m.group(2)
        def _claim(m):   # any "السعر <n>" that states the current price prints this card's own price
            return m.group(1) + format(p + 1e-12, '.%df' % _dec(m.group(2)))
        CLAIM = re.compile(r'((?:و)?السعر )(\d+(?:\.\d+)?)(?= (?:حوالي|يعني|بيساوي|فوقه|فوقها|يفضل|تحته|تحتها|يبقى|جوه|جواه|فيه|فيها|قريب|أعلى|أقل|كمان|فوق|تحت))')
        new = []
        for x in d.get('lines_ar', []):
            y = x
            if pb:
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( يعني (?:حوالي )?)\d+(?:\.\d+)?( مرة (?:القيمة )?الدفترية)', lambda m: _pf(m) + format(pb + 1e-12, '.2f') + m.group(4), y)
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( بيساوي )\d+(?:\.\d+)?( مرة الدفاتر)', lambda m: _pf(m) + format(pb + 1e-12, '.2f') + m.group(4), y)
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( يعني مكرر دفترية حوالي )\d+(?:\.\d+)?', lambda m: _pf(m) + format(pb + 1e-12, '.2f'), y)
                y = re.sub(r'(مكرر قيمة دفترية حوالي )\d+(?:\.\d+)?', lambda m: m.group(1) + format(pb + 1e-12, '.2f'), y)
            if pe:
                # ONE FIGURE, ONE PRECISION (main, 30 December 2026). This pass rewrote the earnings multiple at one
                # decimal while the face computes the same multiple at two, so TAQA's card printed 12.33 on the face and
                # 12.3 in the sentence beside it. The face's precision is the one the underlying EPS supports: 1.115
                # loses the difference between 12.33 and 12.30 at one decimal, and the peers beside it print 14.41.
                y = re.sub(r'(وحوالي )\d+(?:\.\d+)?( مرة الربح المحوّل لسنة)', _nf(pe, 2), y)
            alt = re.search(r'النطاق يبقى ([\d.]+) /', y)
            if alt and 'below_pct' in v:
                a = float(alt.group(1))
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( يبقى تحت الطرف الأدنى بحوالي )\d+(?:\.\d+)?%', lambda m: _pf(m) + format((1 - p / a) * 100 + 1e-12, '.1f') + '%', y)
            if 'below_pct' in v:
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( تحت الطرف الأدنى بحوالي )\d+(?:\.\d+)?%', lambda m: _pf(m) + format(v['below_pct'] + 1e-12, '.1f') + '%', y)
            if 'above_pct' in v:
                y = re.sub(r'((?:و)?السعر )([\d.,]+)( فوق الطرف الأعلى بحوالي )\d+(?:\.\d+)?%', lambda m: _pf(m) + format(v['above_pct'] + 1e-12, '.1f') + '%', y)
                y = re.sub(r'(والسعر فوق النطاق بحوالي )\d+(?:\.\d+)?%', lambda m: m.group(1) + format(v['above_pct'] + 1e-12, '.1f') + '%', y)
            if pe:
                y = re.sub(r'(والسعر يعني حوالي )\d+(?:\.\d+)?( مرة الأرباح)', lambda m: m.group(1) + format(pe + 1e-12, '.1f') + m.group(2), y)
                y = re.sub(r'(والسعر بيساوي )\d+(?:\.\d+)?( مرة الربح ده)', lambda m: m.group(1) + format(pe + 1e-12, '.1f') + m.group(2), y)
            bv = re.search(r'(القيمة الدفترية للسهم )([0-9.]+)( جنيه والسعر [0-9.,]+ أقل منها \(مكرر قيمة دفترية حوالي )([0-9.]+)(\))', y)
            if bv:   # the multiple printed beside a book value in the same sentence is derived from the price in it
                try:
                    y = y.replace(bv.group(0), bv.group(1) + bv.group(2) + bv.group(3) + format(p / float(bv.group(2)) + 1e-12, '.2f') + bv.group(5), 1)
                except (ValueError, ZeroDivisionError):
                    pass
            bvb = re.search(r'((?:و)?السعر )(\d+(?:\.\d+)?)( مرة القيمة الدفترية للسهم \()([0-9.]+)(\))', y)
            if bvb:   # the multiple printed in front of a book value in the same sentence is derived from the price beside it
                try:
                    y = y.replace(bvb.group(0), bvb.group(1) + format(p / float(bvb.group(4)) + 1e-12, '.%df' % _dec(bvb.group(2))) + bvb.group(3) + bvb.group(4) + bvb.group(5), 1)
                except (ValueError, ZeroDivisionError):
                    pass
            if shm:   # market cap in the same sentence is this card's price times that share count
                y = re.sub(r'(القيمة السوقية )(حوالي )?(\d+(?:\.\d+)?)( مليار)', lambda m: m.group(1) + (m.group(2) or '') + format(p * shm / 1000.0 + 1e-12, '.%df' % _dec(m.group(3))) + m.group(4), y)
            y = CLAIM.sub(_claim, y)
            if y != x: log['text_changed'].append([code, 'lines_ar'])
            new.append(y)
        d['lines_ar'] = new
        if d.get('headline_ar'):
            h = CLAIM.sub(_claim, d['headline_ar'])
            if h != d['headline_ar']: log['text_changed'].append([code, 'headline_ar']); d['headline_ar'] = h
    # The card pass owns every price-derived number and flag: price claims, distance outside the range, book and
    # earnings multiples, book percent, market cap, marker and above/below flags. It runs here, in the same pass that
    # moves the price, for every card with no per-card list, so a repricing cannot update one field and miss another.
    # old[0] is the price this card carried before this move: the price its printed multiples were computed at, so a
    # multiple the pass has never rewritten can still be traced to its base exactly instead of by a window.
    _ch, _pr, _T = ps.sync_card(d, inp.get(code), code, old[0])
    for _c in _ch: log['text_changed'].append([code, '%s:%s' % (_c[0], _c[3])])
    if _pr: log.setdefault('price_sync_hold', []).append([code, _pr])
    if old != (d['price'], d['price_marker'], d['price_date']) or [x for x in log['text_changed'] if x[0] == code]:
        log['changed'].append(code)
    open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
print({k: len(v) for k, v in log.items()})
_oc = {}
for _e in log['skipped_roundtrip']: _oc[_e.get('outcome') or 'kept'] = _oc.get(_e.get('outcome') or 'kept', 0) + 1
_na = [e for e in log['skipped_roundtrip'] if (e.get('outcome') or 'kept') == 'nothing_attempted']
_fr = [e for e in log['skipped_roundtrip'] if (e.get('outcome') or 'kept') != 'nothing_attempted']
print('pb reprice: %d card line(s) the template does not reproduce: %d written, %d kept, %d blocked, across %d card(s)'
      % (len(_fr), _oc.get('written', 0), _oc.get('kept', 0), _oc.get('blocked', 0),
         len({e['code'] for e in _fr})))
if _na:
    print('   and %d card(s) the reprice never reached, so no line could be written or kept: %s'
          % (len({e['code'] for e in _na}), ' '.join(sorted({e['code'] for e in _na}))))
_rc = {}
for _e in log['skipped_roundtrip']: _rc[_e.get('reason') or 'unknown'] = _rc.get(_e.get('reason') or 'unknown', 0) + 1
if _rc:
    print('   by reason: ' + ', '.join('%s %d' % (k, v) for k, v in sorted(_rc.items(), key=lambda kv: (-kv[1], kv[0]))))
_np = sorted({e['code'] for e in log['skipped_roundtrip'] if e.get('reason') == 'no_price_in_headline'})
if _np:
    print('   no price in the headline, kept exactly as the card has it: ' + ' '.join(_np))
# The sentence beside a share count survives the reprice. fairvalue/shares_witnesses.json is where it lives, and this
# runs after the cards are written so a witness typed once is data from then on. A count that no longer matches its
# witness is printed and left alone: a silent overwrite would hide a reprice that moved a denominator.
try:
    import subprocess as _sp
    _wrc = _sp.run([sys.executable, os.path.join(root, 'scripts/apply_shares_witnesses.py'), root]).returncode
    if _wrc:
        print('shares witnesses: exit %d - a witness has no card to sit on, or the pass failed; see the lines above' % _wrc)
except Exception as _e:
    print('shares witnesses: could not run: %s' % _e)
json.dump(log, open('/tmp/pb_reprice_log.json', 'w'), ensure_ascii=False, indent=1)
