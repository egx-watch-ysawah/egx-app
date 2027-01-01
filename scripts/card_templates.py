#!/usr/bin/env python3
"""Writes fairvalue/card_templates.json (schema 2): price-dependent numbers in the pb card strings
replaced by slots. Study files are NOT edited; wording is unchanged, only a number becomes a slot.
Slot grammar: {name:D} / {name:Dc} (D decimals, c thousands comma) and {pct_vs:D:REF} / {x_vs:D:REF}.
 price     = store close                         pe = close / bases.eps_base      pb = close / bases.bvps_base
 above_pct = (close / range.high - 1) x 100      below_pct = (1 - close / range.low) x 100
 pct_vs    = abs(close / REF - 1) x 100          x_vs = close / REF
 band      = BASE x multiples[low|base|high]     (BASE is a number written in the sentence, times the card's band multiples)
 REF is low | base | high (the card's range), eps | bvps (bases), or a number written in the sentence.
Conditions: a sentence whose truth depends on where the price sits is wrapped {{if:C1,C2}}...{{/if}} and shown
only when every condition holds at draw time:
 marker=above|below|inside      price vs range.high / range.low
 gt:REF | lt:REF                 close > REF / close < REF
 edge=high|low                   marker above|below and gap% < width_pct (the card's own wording "smaller than the width")
 near=high|low|base              marker inside and abs(close - ref) <= NEAR_PCT % of (high - low)
NEAR_PCT is defined once, here.
A number becomes a slot only when it equals the card's value computed from the study's own price within its printed
rounding, in a sentence that mentions the price, and is not next to a month/company/share count, a "from X to Y"
multiple range, a fraction or a nominal value."""
import json, glob, re, os
from decimal import Decimal as D, ROUND_CEILING, ROUND_FLOOR
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEAR_PCT = 10
EDGE_PCT = 5  # a sentence that says the price is at a limit is shown only when the live price is within EDGE_PCT % of that limit
FIELDS = ['headline_ar', 'method_ar', 'lines_ar', 'confidence_ar', 'no_range_reason_ar', 'band_edge_ar']
NUM = re.compile(r'(?<![\d.,])\d[\d,]*(?:\.\d+)?(?![\d])')
KEY = r'السعر|سعر|السهم عند|السهم|القيمة السوقية|price'
BAD_AFTER = re.compile(r'^\s*(شهر|شهرا|شهرًا|شهور|أشهر|سنة|سنين|يوم|شركات|شركة|مليون|مليار|ألف|سهم|أسهم|يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر|/|x\b|لـ|إلى|ل\d|و\d)')
BAD_BEFORE = re.compile(r'(?:^|[\s(])(?:مسجل|إقفال|الرقم|من|إلى|و|/|x|اسمية|اسمي|الاسمية|طرح|الطرح|الشركات|المقارنة|شركات)\s*$|لـ\s*$|/\s*$')
TAG = re.compile(r'\{\{if:([^}]*)\}\}(.*?)\{\{/if\}\}', re.S)
SLOT = re.compile(r'\{(\w+):(\d)(c?)(?::([\w.]+))?(?::([\w.]+))?\}')
def sents(s): return re.split(r'(?<=[.!؟])\s+|\n', s)
def dp(lit): return len(lit.split('.')[1]) if '.' in lit else 0
def close(x, lit, d):
    v = float(lit.replace(',', ''))
    if abs(x - v) <= 0.5 * 10 ** (-d) * 1.001 + 1e-9: return True
    if d == 0 and v >= 100 and v % 10 == 0 and abs(x - v) <= 5.0001: ROUNDED.append(lit); return True
    return False
def _num(x):
    if isinstance(x, dict): x = x.get('main')
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 else None
def bases(d, inp):
    m = (inp or {}).get('method'); b = (inp or {}).get('base')
    e = b if m == 'pe' else _num(d.get('eps')); v = b if m == 'pb' else _num(d.get('bvps'))
    return {'eps_base': e, 'eps_source': 'inputs' if m == 'pe' and e else ('study:eps' if e else None),
            'bvps_base': v, 'bvps_source': 'inputs' if m == 'pb' and v else ('study:bvps' if v else None)}
# Allow-list (reviewer ruling 1 Dec 2026): a sentence that names a price with a digit but prints a dated or
# source figure, not a live price claim. Recorded per sentence, with the code and the reason, so the detector
# keeps its strictness and every exemption is visible. SVCE is deliberately absent: its copy needs a rewrite.
ALLOW_PRICE_SENTENCES = {
 'UNIP':  [('السعر 0.325 (30 نوفمبر 2026) يعني', 'price dated in the sentence: TradingView print of 30 Nov 2026'), ('شركات التغليف (قيمة دفترية للسهم من الدراسة، سعر 30 نوفمبر 2026', 'peer list header: study prices, dated 30 Nov 2026 in the sentence, other dates printed per peer')],
 'MEPA':  [('السعر 1.41 (30 نوفمبر 2026) يعني', 'price dated in the sentence: TradingView print of 30 Nov 2026'), ('شركات التغليف (قيمة دفترية للسهم من الدراسة، سعر 30 نوفمبر 2026', 'peer list header: study prices, dated 30 Nov 2026 in the sentence, other dates printed per peer')],
 'DTPP':  [('السعر 59.22 (30 نوفمبر 2026) يعني', 'price dated in the sentence'), ('والسعر 59.22 (30 نوفمبر 2026) أقل', 'price dated in the sentence'), ('شركات التغليف (قيمة دفترية للسهم من الدراسة، سعر 30 نوفمبر 2026', 'peer list header: study prices, dated 30 Nov 2026 in the sentence, other dates printed per peer')],
 'BIOC':  [('الشركات المشابهة (أدوية، سعر 26 نوفمبر 2026)', 'peer prices at the 26 Nov 2026 session, dated in the sentence')],
 'ELNA':  [('يعني مضاعف القيمة الدفترية للسعر', 'book-value multiple at the study price, a ratio not a price claim')],
 'ELWA':  [('يعني مضاعف القيمة الدفترية للسعر', 'book-value multiple at the study price, a ratio not a price claim')],
 'GTWL':  [('دراسة المستشار المالي المستقل BDO', 'the independent adviser study value 111.61, dated 24 Nov 2026')],
 'IEEC':  [('CRST بتتداول عادي', 'a peer last price at the 26 Nov 2026 session'),
           ('رقم GGCC في بيانات السوق بيتأكد', 'nominal value and share count, no price')],
 'INEG':  [('ولو الزيادة اتنفذت بسعر', 'a rights-issue scenario price, already conditioned')],
 'INFI':  [('الشركات المشابهة (أغذية، سعر 26 نوفمبر 2026)', 'peer prices at the 26 Nov 2026 session, dated in the sentence')],
 'MBEG':  [('لو اتطبق مكرر السويدي لوحده', 'a sensitivity figure, labelled as such')],
 'MPCI':  [('الكوبون الأخير 17.5 جنيه للسهم', 'the coupon and its yield at the dated 26 Nov 2026 price')],
 'VLMRA': [('ربح السهم 3.59 محسوب', 'EPS and the FX rate used, no market price'),
           ('التحويل من الدولار بسعر', 'the FX rate and a sensitivity on it, no market price')],
}
def allowed_price_sentence(code, sent):
    for frag, why in ALLOW_PRICE_SENTENCES.get(code, ()):
        if frag in sent: return why
    return None


def ctx_of(d, inp, price=None, date=None):
    p = d.get('price') if price is None else price
    if isinstance(p, str):
        try: p = float(p.replace(',', ''))
        except ValueError: p = None
    r = d.get('range') or {}
    b = bases(d, inp)
    c = {'price': p, 'low': r.get('low'), 'base': r.get('base'), 'high': r.get('high'), 'eps': b['eps_base'], 'bvps': b['bvps_base'],
         'width_pct': d.get('width_pct'), 'price_date': date or d.get('price_date'), 'multiples': d.get('multiples') or {}}
    md = str(((inp or {}).get('mult_date') if isinstance(inp, dict) else '') or '')
    mm = re.match(r'^(\d{4})-(\d{2})-(\d{2})$', md)
    c['peer_date'] = ('بيانات الأقران بتاريخ %s/%s/%s.' % (mm.group(3), mm.group(2), mm.group(1))) if mm else PEER_DATE_NULL_AR
    return c
def values(c):
    p = c['price']; out = {}
    if p is None: return out
    out['price'] = p
    if c['eps']: out['pe'] = p / c['eps']
    if c['bvps']: out['pb'] = p / c['bvps']
    # the same four slots multiples.ts carries, so the build's renderer and the browser's agree:
    # width = 100 x (high/low - 1); pe_pct / pb_pct = 100 x price / base, only when the base is positive
    if c.get('high') and c.get('low'): out['width'] = 100 * (c['high'] / c['low'] - 1)
    if c['eps'] and c['eps'] > 0: out['pe_pct'] = 100 * p / c['eps']
    if c['bvps'] and c['bvps'] > 0: out['pb_pct'] = 100 * p / c['bvps']
    if c['high'] and p > c['high']: out['above_pct'] = (p / c['high'] - 1) * 100
    # below_pct is a fraction OF THE LOW, so it is bounded by 100 and can never exceed it.
    # A rule written as "below_pct > 100" (the mirror of the above-side "above_pct > 100") is
    # DEAD on this scale and would silently never fire. The symmetric condition is
    # low / price - 1 > 1, i.e. price < low / 2.
    # The below side IS checked, in the app and not here: ui2026/DecisionCard.tsx holds
    # BELOW_RATIO_GUARD = 3 and stops drawing a band whose low bound is three times the market price,
    # with a sentence that names the ratio. This file only computes the measure, and the build does not
    # withhold a band on it; withholding is a row decision (BONY, 13 December 2026, reason
    # peer_band_far_below). Do not read the absence of a guard here as an absence of a guard.
    if c['low'] and p < c['low']: out['below_pct'] = (1 - p / c['low']) * 100
    return out
def marker(c):
    p = c['price']
    if p is None or not c['high'] or not c['low']: return None
    return 'above' if p > c['high'] else 'below' if p < c['low'] else 'inside'
def split_conds(conds):
    """Conditions are comma separated; near=REF,N carries its percent after a comma, so a bare number attaches to the token before it."""
    out = []
    for q in conds.split(','):
        q = q.strip()
        if out and out[-1].startswith('near=') and ',' not in out[-1] and re.fullmatch(r'\d+(\.\d+)?', q): out[-1] += ',' + q
        else: out.append(q)
    return out
def conds_true(conds, c):
    p = c['price']; mk = marker(c)
    for q in split_conds(conds):
        if q.startswith('marker='):
            if mk != q[7:]: return False
        elif q.startswith('gt:') or q.startswith('lt:'):
            ref = c.get(q[3:]) if q[3:] in c else float(q[3:])
            if ref is None or not ((p > ref) if q[0] == 'g' else (p < ref)): return False
        elif q.startswith('edge='):
            ref = c['high'] if q[5:] == 'high' else c['low']
            if not ref or abs(p / ref - 1) * 100 > EDGE_PCT: return False
        elif q.startswith('notedge='):
            ref = c['high'] if q[8:] == 'high' else c['low']
            if not ref or abs(p / ref - 1) * 100 <= EDGE_PCT: return False
        elif q.startswith('far=') or q.startswith('mid=') or q.startswith('noedge='):
            # Gap = distance outside that limit, as a percent of the limit: above high (close/high - 1) x 100, below low (1 - close/low) x 100.
            # edge=  gap <= EDGE_PCT (5).   mid=  EDGE_PCT < gap < width_pct.   far=  gap >= width_pct (the card's band width, high/low - 1).
            # The three never fire together. noedge=high|low: not within EDGE_PCT % of that limit (used for the inside sentence).
            side = q.split('=')[1]; ref = c['high'] if side == 'high' else c['low']
            if not ref: return False
            gap = abs(p / ref - 1) * 100
            wd = c.get('width_pct')
            outside = (p < ref) if side == 'low' else (p > ref)
            if q.startswith('far='):
                if not outside or wd is None or gap < wd: return False
            elif q.startswith('mid='):
                if not outside or wd is None or gap <= EDGE_PCT or gap >= wd: return False
            elif gap <= EDGE_PCT: return False
        elif q.startswith('near:'):
            ref = float(q[5:])
            if abs(p / ref - 1) * 100 > NEAR_PCT: return False
        elif q.startswith('notnear='):
            # the complement of near=REF: the inside sentence that carries no "قريب من" qualifier. Same shape as notedge=.
            ref = {'high': c['high'], 'low': c['low'], 'base': c['base']}[q[8:]]
            if ref is not None and abs(p / ref - 1) * 100 <= NEAR_PCT: return False
        elif q.startswith('near='):
            name, _, pct = q[5:].partition(',')   # near=REF or near=REF,N (N = percent measured against that edge)
            ref = {'high': c['high'], 'low': c['low'], 'base': c['base']}[name]
            lim = float(pct) if pct else NEAR_PCT
            if ref is None or abs(p / ref - 1) * 100 > lim: return False
    return True
GATE_PCT = 20   # a band-edge line shows only while the live price is within GATE_PCT % past its own limit
def width_guard(t, c):
    """A band-edge sentence says the gap is smaller than the band width. It is gated to GATE_PCT % past its own limit,
    far below the narrowest width (124.7%), so the claim is true wherever the line shows; the gate can hide a true
    line, never show a false one. Written as gt:high,near=high,20 or lt:low,near=low,20: no price is baked into the template."""
    def f(m):
        side = m.group(1)
        return 'gt:high,near=high,%d' % GATE_PCT if side == 'high' else 'lt:low,near=low,%d' % GATE_PCT
    return re.sub(r'edge=(high|low)', f, t)
def be_slots(t):
    """band_edge_ar prints its price at 2 decimals; the trailing .00 is dropped at render (render_field), so a study
    price of 330 still reads 330 and a live 335.99 reads 335.99."""
    return re.sub(r'\{price:0\}', '{price:2}', t)
def render_field(t, c, field):
    s = render(t, c)
    if field == 'band_edge_ar': s = re.sub(r'(?<=\d)\.00(?=\s|$|،|\))', '', s)
    return s
PEER_DATE_NULL_AR = 'تاريخ مضاعفات الأقران مش مسجل عندنا.'
MONTHS_AR = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def date_ar(iso):
    y, m, d = str(iso).split('-')[:3]; return '%d %s %s' % (int(d), MONTHS_AR[int(m) - 1], y)
def price_decimals(x, d):
    x = float(x)
    s = repr(round(x, 4)); real = len(s.split('.')[1]) if '.' in s else 0
    return 2 if x >= 1 else max(2, min(real, 4))
def render(t, c):
    v = values(c)
    def tag(m): return m.group(2) if conds_true(m.group(1), c) else ''
    t = TAG.sub(tag, t)
    def slot(m):
        k, d, cm, ref, leg = m.group(1), int(m.group(2)), m.group(3), m.group(4), m.group(5)
        if k == 'price_date': return date_ar(c.get('price_date'))
        if k == 'band':
            b_ = c.get(ref) if ref in c else float(ref)
            x = b_ * (c.get('multiples') or {})[leg]
        elif k in ('pct_vs', 'x_vs', 'mcap'):
            r = c.get(ref) if ref in c else float(ref)
            x = abs((c['price'] / r - 1) * 100) if k == 'pct_vs' else c['price'] * r if k == 'mcap' else c['price'] / r
        elif k in ('low', 'high', 'base', 'mlow', 'mhigh', 'mbase'):
            src = c.get(k) if k in ('low', 'high', 'base') else (c.get('multiples') or {}).get(k[1:])
            if src is None: return ''
            return _rng(src, 2 if k in ('low', 'high', 'base') else 1)
        elif k in ('pb_pct', 'pe_pct'):
            # multiples.ts: const bs = r ? ref(r) : (k==='pb_pct' ? bvps_base : eps_base); throw unless bs > 0
            if ref:
                bs = c.get(ref) if ref in c else (float(ref) if re.match(r'^\d+(\.\d+)?$', str(ref)) else None)
            else:
                bs = c['bvps'] if k == 'pb_pct' else c['eps']
            if bs is None or not (bs > 0): raise ValueError('slot ' + k)
            x = 100 * c['price'] / bs
        elif k == 'peer_date': return c.get('peer_date') or PEER_DATE_NULL_AR
        else:
            if k not in v: raise ValueError('slot ' + k)
            x = v[k]
        if k == 'price': d = price_decimals(x, d)   # owner rule 2 Dec 2026: price shows as stored: 2 decimals from 1 up, real tick decimals (2 to 4) below 1
        return format(x, (',.' if cm else '.') + str(d) + 'f')
    return re.sub(r'\s{2,}', ' ', SLOT.sub(slot, t)).strip()
# Nine cards had a headline only inside the near-edge band, so the headline went empty everywhere else (reviewer verdict 1 Dec).
# Every region now has a sentence: far below / near below (existing wording kept) / inside / near above (existing wording kept) / far above.
# Eight cards printed the study price as text while the store close had already moved to the 30 Nov session, so the
# price never became a slot and the card showed a stale figure next to live numbers. Decision relayed by the parent
# on 1 Dec: force the slot; the studies are not re-priced. Each forced sentence is recorded in the output under forced_price_slots.
# The set is empty on purpose. The eight cards that still print a 26 Nov figure do it in a sentence that says
# "آخر سعر مسجل ... بتاريخ 26 نوفمبر" - a dated recorded price, not a live price claim - so slotting it would turn a
# dated figure into a live one. F18's guard is right; the machinery stays so a real live-price sentence can be forced.
FORCE_PRICE_SLOT = set()

HEADLINE_NINE = ['ACGC', 'CIRA', 'GGCC', 'HRHO', 'ISMA', 'KRDI', 'MPCO']   # was nine; SEIGA left the universe (1 Dec 2026); DTPP left on 1 Dec 2026 because its price is 8.1% below the low, a mid gap by the card's own rule (edge is 5% or less), so its single sentence is templated as the mid case
def _band_width(code):
    f = os.path.join(ROOT, 'studies_rest/studies_rest/pb', code + '.json')
    try: return json.load(open(f, encoding='utf-8')).get('width_pct')
    except Exception: return None
def _rng(x, floor=2):
    """A range bound or a peer multiple, printed with its own decimals and a floor (QA 7 Dec 2026): 0.4 -> 0.40, 0.112 -> 0.112, 6.6 -> 6.6."""
    s = ('%.6f' % float(x)).rstrip('0'); nat = len(s.split('.')[1]) if '.' in s else 0
    return format(float(x), '.%df' % max(floor, nat))
def _two_dp(lit):
    return lit if ('.' in lit and len(lit.split('.')[1]) >= 2) else (lit + '0' if '.' in lit else lit + '.00')
def complete_headline(code, h):
    m = re.search(r'\{\{if:([^}]*)\}\}(.*?)\{\{/if\}\}', h, re.S)
    pm = re.search(r'\{price:(\d)\}', h); rg = re.search(r'\(([\d.,]+) (?:إلى|لـ) ([\d.,]+)\)', h)
    if not (m and pm and rg): return h, False
    conds, pd, lo, hi = m.group(1), pm.group(1), _two_dp(rg.group(1)), _two_dp(rg.group(2))
    wd = _band_width(code)
    wtxt = ('%.1f' % wd) if wd is not None else None
    cur = 'دولار ' if 'دولار' in h else ''
    pr = '{price:%s} %s' % (pd, cur)
    has_low = 'marker=below' in conds and 'edge=low' in conds; has_high = 'marker=above' in conds and 'edge=high' in conds
    inside_edge = 'lt:high' in conds and 'edge=high' in conds
    qual = (' والفرق أصغر من عرض النطاق %s%% فمش اتجاه.' % wtxt) if wtxt else ''
    out = [h]
    if has_low:
        out.append('{{if:marker=below,mid=low}}السعر %sأقل من الطرف الأدنى (%s) بحوالي {below_pct:1}%%،%s{{/if}}' % (pr, lo, qual or '.'))
        out.append('{{if:marker=below,far=low}}السعر %sأقل من الطرف الأدنى (%s) بحوالي {below_pct:1}%%.{{/if}}' % (pr, lo))
    else: out.append('{{if:marker=below}}السعر %sأقل من الطرف الأدنى (%s) بحوالي {below_pct:1}%%.{{/if}}' % (pr, lo))
    out.append('{{if:marker=inside%s}}السعر %sجوه النطاق التقريبي (%s إلى %s).{{/if}}' % (',notedge=high' if inside_edge else '', pr, lo, hi))
    if has_high:
        out.append('{{if:marker=above,mid=high}}السعر %sأعلى من الطرف الأعلى (%s) بحوالي {above_pct:1}%%،%s{{/if}}' % (pr, hi, qual or '.'))
        out.append('{{if:marker=above,far=high}}السعر %sأعلى من الطرف الأعلى (%s) بحوالي {above_pct:1}%%.{{/if}}' % (pr, hi))
    else: out.append('{{if:marker=above}}السعر %sأعلى من الطرف الأعلى (%s) بحوالي {above_pct:1}%%.{{/if}}' % (pr, hi))
    return ' '.join(out).replace('  ', ' '), True
def ok_ctx(sent, m):
    a = sent[:m.start()]; b = sent[m.end():]
    return not BAD_BEFORE.search(a) and not BAD_AFTER.match(b)
def templ_sentence(sent, c, vals, prev=''):
    used = {}
    if not re.search(KEY, sent, re.I): return sent, used, []
    lits = list(NUM.finditer(sent)); out = []; last = 0; conds = []
    nums = [float(m.group(0).replace(',', '')) for m in lits]
    def put(m, txt):
        nonlocal last
        out.append(sent[last:m.start()]); out.append(txt); last = m.end()
    for m in lits:
        lit = m.group(0); d = dp(lit); a = sent[m.end():]; ok = ok_ctx(sent, m)
        fol_mult = re.match(r'\s*(مرة|x)', a) or re.search(r'مكرر (?:دفترية|ربحية)\s+(حوالي\s+)?$', sent[max(0, m.start() - 20):m.start()]); fol_pct = re.match(r'\s*%', a)
        k = None
        if ok:
            order = ['pe', 'pb'] if fol_mult else ['above_pct', 'below_pct'] if fol_pct else ['price']
            for q in order:
                if q in vals and close(vals[q], lit, d):
                    if q in ('pe', 'pb') and d == 0 and not fol_mult: continue
                    if q == 'price' and re.match(r'\s*(جنيه|دولار)', a) and not re.search(r'(السعر|سعر|عند|السهم)\s*(المعروض|الحالي)?\s*$', sent[max(0, m.start() - 16):m.start()]): continue
                    if q in ('pe', 'pb', 'above_pct', 'below_pct') and re.match(r'\s*(جنيه|دولار)', a): continue
                    if q == 'price' and d == 0 and not re.search(r'(السعر|سعر|عند|السهم)\s*$', sent[max(0, m.start() - 14):m.start()]): continue
                    k = q; break
        if k:
            used[k] = used.get(k, 0) + 1; put(m, '{%s:%d%s}' % (k, d, 'c' if ',' in lit else ''))
            if k in ('above_pct', 'below_pct'): conds.append('marker=' + k.split('_')[0])
    # second pass: other price-derived percent / multiple in a sentence that now has a price slot
    if vals.get('price') is not None:
        text = ''.join(out) + sent[last:]
        res = []; pos = 0
        for m in NUM.finditer(text):
            lit = m.group(0); d = dp(lit); a = text[m.end():]
            if '{' in text[max(0, m.start() - 1):m.start()] or text[m.end():m.end() + 1] == ':' : continue
            isp = re.match(r'\s*%', a); ism = re.match(r'\s*(مرة|x)', a) or re.search(r'مكرر (?:دفترية|ربحية)\s+(حوالي\s+)?$', text[max(0, m.start() - 20):m.start()])
            if re.match(r'\s*مليار\s+جنيه', a):
                for sh in re.finditer(r'(\d[\d,]*(?:\.\d+)?)\s*مليون\s+سهم', text):
                    rv = float(sh.group(1).replace(',', '')) / 1000
                    if close(vals['price'] * rv, lit, d):
                        res.append((m, '{mcap:%d%s:%s}' % (d, 'c' if ',' in lit else '', ('%g' % rv)))); used['mcap'] = used.get('mcap', 0) + 1; break
                continue
            if re.match(r'\s*مليون\s+جنيه', a):
                for sh in re.finditer(r'(\d[\d,]*(?:\.\d+)?)\s*مليون\s+سهم', text):
                    rv = float(sh.group(1).replace(',', ''))
                    if close(vals['price'] * rv, lit, d):
                        res.append((m, '{mcap:%d%s:%s}' % (d, 'c' if ',' in lit else '', sh.group(1).replace(',', '')))); used['mcap'] = used.get('mcap', 0) + 1; break
                continue
            if not ok_ctx(text, m): continue
            if not (isp or ism): continue
            if not used and not re.search(r'السعر', text): continue
            ref = None
            cand = [(n, c[n]) for n in ('base', 'high', 'low', 'eps', 'bvps') if c.get(n)]
            allnums = [y.group(0) for y in NUM.finditer(text + ' ' + prev)]
            cand += [(q_, float(q_.replace(',', ''))) for q_ in allnums if q_ != lit]
            for name, rv in cand:
                if not rv: continue
                x = abs((vals['price'] / rv - 1) * 100) if isp else vals['price'] / rv
                if close(x, lit, d): ref = name; refv = rv; break
            if ref is None: continue
            kind = 'pct_vs' if isp else 'x_vs'
            res.append((m, '{%s:%d%s:%s}' % (kind, d, 'c' if ',' in lit else '', ref)))
            if isp: conds.append(('gt:' if vals['price'] > refv else 'lt:') + ref)
            used[kind] = used.get(kind, 0) + 1
        if res:
            o2 = []; q = 0
            for m, t in res: o2.append(text[q:m.start()]); o2.append(t); q = m.end()
            o2.append(text[q:]); return finish(''.join(o2), conds, c, used)
    return finish(''.join(out) + sent[last:], conds, c, used)

def has_band(c):
    """Does this card print a band at all? The same question the page asks before it prints one, and the only question that
    decides whether a literal may become a slot: a card with a low and a high has a band, so a literal that is that band can
    be resolved from the card's own data at render; a card with no band has nothing to resolve a slot from and its numbers
    stay text. A tuple of proved codes was the same object as the fifteen-code range list it replaced - a population kept by
    hand, which cannot grow when a band arrives and cannot shrink when one goes (main, 29 December 2026)."""
    mp = c.get('multiples') or {}
    return ((c.get('low') is not None and c.get('high') is not None)
            or (mp.get('low') is not None and mp.get('high') is not None))
CUR_CODE = None
RANGE_PAREN = re.compile(r'\(([\d.,]+)\s*(?:إلى|لـ)\s*([\d.,]+)\)')
MULT_PICK = re.compile(r'(النطاق المختار\s*(?:من\s*)?)([\d.,]+)\s*(?:إلى|لـ)\s*([\d.,]+)')
MULT_PE = re.compile(r'(مكرر[^.]{0,30}?من\s+)([\d.,]+)(\s+إلى\s+)([\d.,]+)(\s+مرة)')
# A guard that reads a module global nobody sets is always true: CUR_CODE was never assigned anywhere, so every code
# fell out of the hand-kept list and the placeholders below were never written - every range on every card stayed literal
# text wearing a template. build() now sets CUR_CODE per card (9 Dec 2026). The list itself is gone: has_band() asks the
# card the question the page asks before printing a band (29 Dec 2026).
def range_slots(t, c, code=None):
    """A sentence that prints the card's own range or peer multiples as a literal keeps the old number when the range
    moves (QA 7 Dec 2026: AMER printed 1.15 to 1.62 against a 1.2 to 1.44 range). In a listed code the literal becomes
    a slot resolved from the card's own data at render: {low}/{high} for the range, {mlow}/{mhigh} for the multiples.
    The peers' own full range in the same sentence is left alone: only the picked band and the method's multiple move."""
    code = code if code is not None else CUR_CODE
    if not has_band(c): return t
    mp = c.get('multiples') or {}
    if mp.get('low') is not None and mp.get('high') is not None:
        t = MULT_PE.sub(lambda m: (m.group(1) + '{mlow:1}' + m.group(3) + '{mhigh:1}' + m.group(5))
                        if pair_is_band(m, 2, 4, mp['low'], mp['high']) else m.group(0), t)
        t = MULT_PICK.sub(lambda m: (m.group(1) + '{mlow:1} إلى {mhigh:1}')
                          if pair_is_band(m, 2, 3, mp['low'], mp['high']) else m.group(0), t)
    if c.get('low') is not None and c.get('high') is not None:
        t = RANGE_PAREN.sub(lambda m: ('({low:2} إلى {high:2})')
                            if pair_is_band(m, 1, 2, c['low'], c['high']) else m.group(0), t)
    return t
def _num(x):
    try: return float(str(x).replace(',', ''))
    except Exception: return None
def _near(a, b):
    return a is not None and b is not None and abs(a - b) <= max(0.011, abs(float(b)) * 0.006)
def pair_is_band(m, i, j, lo, hi):
    """The literal must BE the card's own band before it may become a slot. has_band() says a card has a band; this says
    the number the sentence printed is that band. Three cards print somebody else's range in parentheses - NARE prints
    32.36 to 36.91 against a 30.29 to 35.46 band, ORHD 9.15 to 11.17 against 8.67 to 10.47, TANM 3.20 to 3.65 against
    2.99 to 3.51 - and rewriting those would print the card's band in place of a number the sentence chose. A rewrite-site
    log of all 288 printed pairs found exactly those three and nothing else (29 December 2026)."""
    return _near(_num(m.group(i)), lo) and _near(_num(m.group(j)), hi)
UNRES = []
STATIC_PRICE = re.compile(r'(?:السعر|والسعر|فالسعر)[^.؛،]{0,40}?(?<![\d.])\d+(?:\.\d+)?\s*(?:مرة|مرات|%)')
EXCL = re.compile(r'أسبوع|أسابيع|اسمي|نظري|معدل|الموزع|كوبون|توزيع|عائد|حد أدنى|يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر|مليار|المقدّر')
ROUNDED = []  # literals matched at the study's own 2-significant-digit rounding (e.g. 590% for 587%)
PEERCUE = re.compile(r'الشركات|المقارنة|المقارنين|مجموعة|وسيط|الوسيط|الربع الأول|الربع الأعلى|شركات|ربعهم|وسطهم|المقارنون')
PRICECUE = re.compile(r'يعني|بيساوي|يساوي|حوالي|يبقى|مكرر')
def drop_unbacked(text, field=''):
    """Remove clauses that print a price-derived multiple or percent as a literal next to a live price slot.
    Returns (new_text, removed_text); new_text is '' when the whole sentence goes."""
    if not re.search(r'\{(price|pe|pb|x_vs|pct_vs|above_pct|below_pct|mcap)', text) and not STATIC_PRICE.search(text): return text, ''
    m_end = re.search(r'[.!؟]+\s*$', text); end = m_end.group(0).strip() if m_end else ''
    body = text[:m_end.start()] if m_end else text
    parts = re.split(r'([،؛])', body); clauses = parts[0::2]; seps = parts[1::2]
    keep = []; removed = []; unresolved = []
    for i, cl in enumerate(clauses):
        plain = SLOT.sub('', cl)
        lit = re.search(r'(?<![\d.])\d+(?:\.\d+)?\s*(?:مرة|مرات|%)', plain)
        bad = bool(lit) and PRICECUE.search(plain) and not EXCL.search(plain) and not PEERCUE.search(plain) and not re.search(r'(?:من|لـ|إلى)\s*\d+(?:\.\d+)?\s*(?:مرة|%)?\s*$', plain[:lit.start()] + lit.group(0)) and not re.search(r'المدى|عرض|طلوع|زيادة|زادت|نزل|ارتفع|تراجع|نمو|الأرباح|الربح %', plain)
        if bad and re.search(r'\{(price|pe|pb|x_vs|pct_vs|above_pct|below_pct|mcap)', cl):
            pm = re.search(r'\s*\([^)]*' + re.escape(lit.group(0).split()[0]) + r'[^)]*\)', cl)
            if pm and PRICECUE.search(plain[:pm.start()]):
                removed.append(pm.group(0)); keep.append(cl.replace(pm.group(0), '')); continue
            if field != 'headline_ar': return '', text
            unresolved.append(text); continue
        if bad: removed.append(cl)
        else: keep.append(cl.strip() if not keep else cl)
    if unresolved: UNRES.append(text)
    if not removed: return text, ''
    new = '، '.join(k.strip() for k in keep if k.strip())
    new = re.sub(r'^و(?=\S)', '', new) if not new.startswith('والسعر') else new
    return (new + end) if new else '', text
STALE_PRICE = re.compile(r'(?:السعر|والسعر|فالسعر)\s*(?:الحالي\s*|المعروض\s*)?([\d,]+(?:\.\d+)?)')
NUMIN = re.compile(r'\d[\d,]*(?:\.\d+)?')
def drop_reason(entry, card, c):
    """Why a clause with no recorded reason was dropped, in words a reader can check.

    Two cases are computable and neither is a judgement: the sentence prints a price the card no longer prints, so the
    line would contradict the price above it; or the figures it printed are still printed by a line that was kept, so
    it was a second copy. Anything else returns None and the caller records that the condition is unrecorded - an
    invented reason is worse than a blank one, and this whole family of defects is a specific reason replaced by a
    generic one.
    """
    orig = str(entry.get('original') or '')
    px = (c or {}).get('price')
    m = STALE_PRICE.search(orig)
    if m and isinstance(px, (int, float)) and px > 0:
        try: v = float(m.group(1).replace(',', ''))
        except ValueError: v = None
        if v is not None and abs(v - px) > 0.005:
            return ('prints the price %g and the card prints %g, so the line was dropped instead of printing a figure '
                    'the price above it contradicts' % (v, px))
    kept = []
    for _v in (card or {}).values():
        if isinstance(_v, str): kept.append(_v)
        elif isinstance(_v, list): kept += [x for x in _v if isinstance(x, str)]
    on = set(NUMIN.findall(orig))
    if on:
        for k in kept:
            kn = set(NUMIN.findall(k))
            if len(on & kn) >= max(2, len(on) // 2):
                return ('its figures (%s) are restated in a line that was kept, so it was a second copy of a figure the '
                        'card already prints' % '، '.join(sorted(on & kn)[:4]))
    return None

EDGE = re.compile(r'عند قاع|عند سقف|عند الطرف|أصغر من عرض|أصغر بكتير من عرض')
NEARLOW = re.compile(r'قريب من (?:أول مدى|أدنى مدى)[^(]*\(\s*(\d+(?:\.\d+)?)')
def near_low_ref(text):
    """A sentence that says the price is near the low of a range it prints: use that low as the reference, times the
    per-share base when the printed range is a multiple of it (x_vs slot)."""
    m = NEARLOW.search(text)
    if not m: return None
    num = float(m.group(1))
    xs = re.search(r'\{x_vs:\d:([\d.]+)\}', text)
    return num * float(xs.group(1)) if xs else num
NEAR = re.compile(r'قريب من (الحد الأعلى|الأعلى|الطرف الأعلى|الحد الأدنى|الأدنى|الطرف الأدنى|الوسط|الوسيط)|قريب من حده (الأعلى|الأدنى)|قريب من حدها (الأعلى|الأدنى)|عند الحد (الأعلى|الأدنى)|قريب من وسط النطاق|قريب من (قاع|سقف)')
INSIDE = re.compile(r'جوه (?:ال)?نطاق|(?=.*\{price).*السعر[^.،]{0,40}في النطاق')
def finish(text, conds, c, used):
    mk = marker(c)
    if EDGE.search(text) and mk:
        conds.append('edge=' + ('low' if re.search(r'قاع|أدنى|الأدنى', text) else 'high' if re.search(r'سقف|أعلى|الأعلى', text) else ('high' if mk == 'above' else 'low')))
    nl = near_low_ref(text)
    if nl: conds.append('near:%g' % nl)
    m = NEAR.search(text)
    if m:
        w = m.group(0)
        ref = 'base' if 'وسط' in w or 'وسيط' in w else ('high' if 'أعلى' in w else 'low')
        conds.append('near=' + ref)
    if re.search(r'\{(?:above|below)_pct', text) and not any(x.startswith('marker=') for x in conds):
        conds.append('marker=' + mk)
    if INSIDE.search(text) and not any(x.startswith('marker=') for x in conds):
        conds.append('marker=inside')
    conds = list(dict.fromkeys(conds))
    if conds and (used or EDGE.search(text) or NEAR.search(text) or INSIDE.search(text) or near_low_ref(text)):
        return '{{if:%s}}%s{{/if}}' % (','.join(conds), text), used, conds
    return text, used, conds
DIRUP = re.compile(r'(?:السعر|والسعر|فالسعر)[^.؛]{0,40}?(فوق|أعلى|اعلى|فوقه|فوقها)')
DIRDN = re.compile(r'(?:السعر|والسعر|فالسعر)[^.؛]{0,40}?(تحت|أقل|تحته|تحتها|أدناه)')
RANGEPAT = re.compile(r'(\d+(?:\.\d+)?)\s*(?:إلى|لـ|لـ |/|-)\s*(\d+(?:\.\d+)?)(?:\s*(?:/|لـ|إلى)\s*(\d+(?:\.\d+)?))?')
def add_dir_cond(t, prev, c):
    """A sentence that says the price is above/below something is wrapped in the matching condition."""
    inner = TAG.search(t); body = inner.group(2) if inner else t
    plain = SLOT.sub('', body)
    if re.search(r'gt:|lt:', inner.group(1) if inner else ''): return t
    up = DIRUP.search(plain); dn = DIRDN.search(plain)
    if not (up or dn) or (up and dn): return t
    if re.search(r'\{(pct_vs|x_vs)', body) or re.search(r'(أعلى|أقل|فوق|تحت)\s+(منها|منه|من)', plain): return t
    if EXCL.search(plain) and re.search(r'أسبوع|اسمي|نظري', plain): return t
    rp = list(RANGEPAT.finditer(body + ' ' + prev))
    rp = [m for m in rp if m.start() < len(body) or True]
    if rp:
        m = rp[0]; nums = [float(x) for x in m.groups() if x]
        cond = ('gt:%s' % ('%g' % max(nums))) if up else ('lt:%s' % ('%g' % min(nums)))
        txt = m.group(0)
        # the range written in the sentence is the reference; the card range is not
    else:
        mk = marker(c)
        if mk is None: return t
        cond = 'marker=' + ('above' if up else 'below')
    if inner:
        cs = split_conds(inner.group(1))
        if cond.split(':')[0] in [x.split(':')[0] for x in cs] or cond in cs: return t
        return '{{if:%s}}%s{{/if}}' % (inner.group(1) + ',' + cond, body)
    return '{{if:%s}}%s{{/if}}' % (cond, body)
LEAD = re.compile(r'^(\{\{if:[^}]*\}\})?و(?=(?:على|لو|في|الفرق|السعر|ده|بالربح|مكرر|حوالي|النطاق|بعد)\b)')
def clean(t):
    """Wording hygiene on a template or an expected string: one space, no minus before a percent slot, a Latin x
    between numbers written as في, and no leading و (a line must read right when the line before it is hidden)."""
    t = re.sub(r'[ \t]{2,}', ' ', t).strip()
    t = re.sub(r'-(\{(?:pct_vs|above_pct|below_pct):)', r'\1', t)
    t = re.sub(r'(?<![A-Za-z])x(?![A-Za-z])(?=\s*[\d{])', 'في', t)
    t = re.sub(r'(\d|\})\s*في', r'\1 في', t)
    return LEAD.sub(r'\1', t)
def templ_string(s, c, vals, field=''):
    outs = []; used = {}; ncond = 0; prev = ''; drops = []; r0 = len(ROUNDED); prev_orig = ''
    for sent in sents(s):
        prev_orig = prev
        t, u, cd = templ_sentence(sent, c, vals, prev); prev = sent
        t = range_slots(t, c)
        if field == 'band_edge_ar': t = be_slots(width_guard(t, c))
        if not t.startswith('{{if'):
            t2, rem = drop_unbacked(t, field)
            if rem: drops.append({'original': sent, 'kept': t2}); t = t2
        else:
            cm = TAG.search(t); t2, rem = drop_unbacked(cm.group(2), field)
            if rem: drops.append({'original': sent, 'kept': t2}); t = ('{{if:%s}}%s{{/if}}' % (cm.group(1), t2)) if t2 else ''
        if t.startswith('{{if'):
            cm0 = TAG.search(t)
            if not conds_true(cm0.group(1), c): drops.append({'original': sent, 'kept': '', 'reason': 'condition false at the template price'})
        if t:
            t3 = add_dir_cond(t, prev_orig, c)
            if t3 != t:
                cm1 = TAG.search(t3)
                if not conds_true(cm1.group(1), c) and not any(x.get('original') == sent for x in drops): drops.append({'original': sent, 'kept': '', 'reason': 'condition false at the template price'})
                t = t3; cd = cd or ['dir']
        outs.append(t); ncond += bool(cd and t.startswith('{{if'))
        for a, b in u.items(): used[a] = used.get(a, 0) + b
    outs = [x for x in outs if x]
    if drops and outs and outs[0] != s:
        o0 = outs[0]; outs[0] = re.sub(r'^(\{\{if:[^}]*\}\})?و(?=[\u0621-\u064A])', r'\1', o0)
        if outs[0] != o0: drops.append({'original': o0, 'kept': outs[0], 'reason': 'leading و removed (first sentence)'})
    return ' '.join(outs), used, ncond, drops, len(ROUNDED) > r0
MOSC_HEADLINE = ('السعر {price} جوه نطاق عريض بسبب شركة واحدة: النصر لتصنيع المحاصيل الزراعية (ELNA) عند 13.38 مرة. '
                 'من غير النصر، أعلى حد في النطاق 64.07، والسعر 283.41 أعلى منه بحوالي 342%.')
REWORD = {
    ('CIRA', 'headline_ar'): [('إلى 34.0)', 'إلى 34.00)')],
    ('HRHO', 'confidence_ar'): [('ومصادره مختلطة، والسهم قريب من قاع مجموعته.', 'ومصادره مختلطة. والسهم قريب من الطرف الأدنى للنطاق.')],
    ('UTOP', 'headline_ar'): [('gt:37.28', 'gt:37.27'), ('(29.23 إلى 37.28)', '(29.23 إلى 37.27)')],
    ('UTOP', 'lines_ar'): [('ربح 9 شهور 8.68 مليون (8,679,131 جنيه) محوّل لسنة 11.57 مليون (x 4/3) على 3 ملايين سهم = 3.8574 جنيه للسهم', 'ربح 9 شهور 8,679,131 جنيه محوّل لسنة (x 4/3) على 3,000,000 سهم = 3.8574 جنيه للسهم')],
    ('MOSC', 'headline_ar'): [('السعر 283.41 جوه نطاق عريض بسبب شركة واحدة عند 13.38 مرة. من غيرها السعر أعلى من الطرف الأعلى بحوالي 342%.',
                               'السعر 283.41 جوه نطاق عريض بسبب شركة واحدة: النصر لتصنيع المحاصيل الزراعية (ELNA) عند 13.38 مرة. '
                               'من غير النصر، أعلى حد في النطاق 64.07، والسعر 283.41 أعلى منه بحوالي 342%.')],
    ('MOSC', 'lines_ar'): [('النطاق 46.15 لـ 328.45', 'النطاق 46.15 لـ 328.46'),
                           ('من غيرها النطاق يبقى 46.15 لـ 64.07، والسعر 283.41 يبقى فوق الطرف الأعلى بحوالي 342%',
                            'من غير النصر، النطاق يبقى 46.15 لـ 64.07، و64.07 هو 2.61 (الدلتا للسكر) في القيمة الدفترية '
                            '24.549، والسعر 283.41 يبقى أعلى من 64.07 بحوالي 342%')],
}
def reworded(code, field, s):
    for a, b in REWORD.get((code, field), []): s = s.replace(a, b)
    return s
REWORDS = []
# Codes whose printed range must follow the derived range in fairvalue/ranges.json instead of the study file's own
# printed points: ACAP (the peer patch moves the upper quartile 13.7625 -> 18.27, so the high moves 11.36 -> 15.09) and
# MOSC (the study prints the 3dp base 24.549; the exact equity/shares pair moves the high 328.45 -> 328.46).
# Every other code keeps the study file's own range: this list is the whole exception, never a silent global shift.
ALIGN_RANGE = ('ACAP', 'MOSC')


def aligned_range(root, inp, code, d):
    # ONE band per stock: ranges.json's row is the source, the card prints it and slim copies it. (ALIGN_RANGE used to name the
    # two codes this applied to; it now applies to every code whose ranges row carries a band. A row with no band leaves the card's own.)
    R = json.load(open(f'{root}/fairvalue/ranges.json'))['rows'].get(code) or {}
    rb = R.get('range')
    if isinstance(rb, dict) and isinstance(rb.get('low'), (int, float)) and not R.get('withheld'):
        return rb
    return d.get('range') or {}


UNCOV_ROWS = []
MONTHS_AR = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
PEER_DATE = ''


def peer_table_date(root):
    """The peer table's own session, from peer_compare.json. The fourth shape is checked against it, not against a list."""
    try:
        return str(json.load(open(os.path.join(root, 'peer_compare.json'), encoding='utf8')).get('price_session') or '')
    except Exception:
        return ''


def sentence_dates(t):
    """Every date a sentence prints, as ISO. Arabic month names and ISO both, because a card writes both."""
    out = set()
    for m in re.finditer(r'\b(20\d{2}-\d{2}-\d{2})\b', t or ''):
        out.add(m.group(1))
    for m in re.finditer(r'(\d{1,2})\s+(' + '|'.join(MONTHS_AR) + r')\s+(20\d{2})', t or ''):
        mm = MONTHS_AR.index(m.group(2)) + 1
        out.add('%s-%02d-%02d' % (m.group(3), mm, int(m.group(1))))
    return sorted(out)


def uncovered_shape(plain):
    """Which shape a sentence that prints its price with no slot is (main, 30 December 2026).

    Four shapes and an explicit unclassified. UNCLASSIFIED IS NOT A REFUSAL: a sentence refused because its data is
    missing and one refused because this vocabulary did not recognise it are two different states with two different
    owners - the first is content somebody must fix, the second is a checker that clears when the vocabulary is right.
    The row carries which one it is, so nobody can read a vocabulary miss as a data finding.
      peer_comparison - prints other companies' figures beside the price; checked against the peer table's own date
      book_base       - the base it prints is the book value
      single_edge     - one edge printed alone, with no band beside it
      band_absent     - a band the sentence does not print at all
      unclassified    - none of the above, and it says so
    """
    t = plain or ''
    if re.search(r'الشركات اللي قارنّا بيها|جدول شركات|جدول .{0,25}المقارن|جدول المقارنة|المقارنة بـ|المقارنة ب|لوحة المطورين|مجموعة .{0,20}في بيانات السوق|بيانات السوق', t):
        return 'peer_comparison'
    # A PRICE THAT IS NOT TODAY'S PRICE (main, 30 December 2026): an offering, a rights issue or a past transaction states
    # the price it happened at. No slot belongs beside it, because it is not a claim about the current price.
    if re.search(r'الطرح|زيادة رأس المال|بسعر\s*[\d,.]', t):
        return 'past_transaction_price'
    # THE PRICE INSIDE A COMPUTATION: a multiple worked out on a price the sentence states as part of the working.
    if re.search(r'(?:على|بـ)\s*سعر\s*[\d,.]+', t):
        return 'price_in_working'
    if re.search(r'دفترية|الدفاتر|حقوق المساهمين|حقوق الملكية', t):
        return 'book_base'
    if re.search(r'الطرف (?:الأدنى|الأعلى)|الحد (?:الأدنى|الأعلى)|أقل من الحد|أعلى من الحد', t):
        return 'single_edge'
    if re.search(r'نطاق|مدى|النطاق|المدى', t):
        return 'band_absent'
    return 'unclassified'


def build(root=ROOT):
    UNRES.clear(); inp = json.load(open(f'{root}/fairvalue/inputs.json'))['rows']
    # THE FILE IS THE AUTHORITY WHERE IT KNOWS MORE. A committed row's headline carries one conditional branch per marker -
    # inside, below, above - so the card keeps a correct sentence whichever side of the range the price lands on, and it
    # carries the date as a slot. Reconstructing that sentence from the card as it stands today yields the single branch
    # that matches today and a literal date, which freezes the sentence at today's position: when the price crosses an edge
    # the card goes on saying what it said before. So a committed template that reproduces the card's own text at the
    # card's own values is kept as it is, and only a template that does not reproduce that text is rebuilt.
    try:
        _prev_rows = (json.load(open(f'{root}/fairvalue/card_templates.json', encoding='utf8')) or {}).get('rows') or {}
    except Exception:
        _prev_rows = {}
    kept_from_file = []
    global KEEP_OUTCOMES
    KEEP_OUTCOMES = []
    ROUNDED.clear(); UNCOV_ROWS.clear(); rounded_ex = []; rows = {}
    global PEER_DATE; PEER_DATE = peer_table_date(root); fail = []; drops_all = []; uncovered = 0; uncovered_codes = set()
    for f in sorted(glob.glob(f'{root}/studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(f)); code = d['code']
        global CUR_CODE
        CUR_CODE = code   # range_slots() reads this; it was never assigned, so the hand-kept list's rewrite never fired
        if (inp.get(code) or {}).get('card_route') == 'market_multiples':
            # QA 23:32: a code routed to the market-multiple record must not keep a template built on the legacy base.
            # The whole card goes, slots and static figures with it, so no forced fallback can reach 0.03, 4.049, 0.1047,
            # 0.00642 or 2.4803 through the template. The reason travels; the numbers do not.
            rows[code] = {'code': code, 'state': 'hold_only', 'marker_at_template': None,
                          'bases': {'eps_base': None, 'eps_source': None, 'bvps_base': None, 'bvps_source': None},
                          'slots_used': {}, 'conditioned_sentences': 0, 'templated': False, 'index_map': {}, 'fields': {},
                          'hold_reason': ((inp.get(code) or {}).get('valuation_hold')
                                          or (inp.get(code) or {}).get('uncertain_why')
                                          or 'routed to the market-multiple record')}
            continue
        d = dict(d); d['range'] = aligned_range(root, inp, code, d)
        c = ctx_of(d, inp.get(code)); vals = values(c)
        card = {}; used = {}; nc = 0; idx_map = {}
        for k in FIELDS:
            v = d.get(k)
            if v is None: continue
            items = v if isinstance(v, list) else [v]; items = [reworded(code, k, s) for s in items]
            res = [templ_string(s, c, vals, k) for s in items]
            res = [(clean(r[0]),) + tuple(r[1:]) for r in res]
            if isinstance(v, list):
                kept_ix = [i_ for i_, r in enumerate(res) if r[0]]; card[k] = [res[i_][0] for i_ in kept_ix]; idx_map[k] = kept_ix
            else: card[k] = res[0][0]
            for (t, u, n, dr, rd), orig in zip(res, items):
                for x_ in dr: drops_all.append({'code': code, 'field': k, 'original': x_['original'], 'kept': x_['kept'], **({'reason': x_['reason']} if 'reason' in x_ else {})})
                nc += n
                for a, b in u.items(): used[a] = used.get(a, 0) + b
                exp = orig
                for x_ in dr: exp = exp.replace(x_['original'], render(x_['kept'], c))
                nr = len(ROUNDED)
                exp = clean(exp)
                if render_field(t, c, k) != re.sub(r'\s{2,}', ' ', exp).strip() and render_field(t, c, k) != exp: rounded_ex.append((code, k)) if rd else fail.append((code, k))
                for sent in sents(t):
                    plain = TAG.sub(lambda m: m.group(2), sent)
                    if re.search(r'(السعر|سعر|السهم عند)\s*(المعروض|الحالي|السوقي)?\s*\d', plain) and not SLOT.search(plain):
                        if not allowed_price_sentence(code, sent):
                            _shape = uncovered_shape(plain)
                            _row = {'code': code, 'field': k, 'shape': _shape,
                                    'sentence': re.sub(r'\s+', ' ', plain)[:200]}
                            if _shape == 'peer_comparison':
                                # THE FOURTH SHAPE'S CHECK (main, 30 December 2026): every company figure it prints must
                                # carry a date that ties to the peer table it came from. Ties -> COVERED, it renders.
                                _ds = sentence_dates(plain)
                                if PEER_DATE and PEER_DATE in _ds:
                                    _row['state'] = 'covered'
                                    UNCOV_ROWS.append(_row)
                                    continue
                                _row['state'] = 'refused'
                                _row['reason'] = ('prints peer figures with no date, and the peer table is dated %s'
                                                  % (PEER_DATE or 'unknown')) if not _ds else \
                                                 ('prints peer figures dated %s against a peer table dated %s'
                                                  % (', '.join(_ds), PEER_DATE or 'unknown'))
                            elif _shape in ('past_transaction_price', 'price_in_working'):
                                _row['state'] = 'covered'
                                _row['reason'] = ('a past transaction price, not a claim about the current price'
                                                  if _shape == 'past_transaction_price' else
                                                  'the price inside a computation the sentence shows its working for')
                                UNCOV_ROWS.append(_row)
                                continue
                            elif _shape == 'unclassified':
                                _row['state'] = 'unclassified'
                                _row['reason'] = ('this vocabulary did not match the sentence; it is not a finding about '
                                                  'the data and nobody should read it as one')
                            else:
                                _row['state'] = 'refused'
                                _row['reason'] = {'book_base': 'the base it prints is the book value, with no slot',
                                                  'single_edge': 'one edge printed alone, with no band beside it',
                                                  'band_absent': 'a band the sentence does not print'}.get(_shape, _shape)
                            UNCOV_ROWS.append(_row)
                            if _row['state'] != 'covered':
                                uncovered += 1; uncovered_codes.add(code)
        _pr = _prev_rows.get(code) or {}
        def _same_claim(_t, _k):
            """Three outcomes and no fourth. Same claim and same numbers: keep. Same claim, numbers that differ only in
            how they print: keep - compared as parsed numbers, exactly, and a side that does not parse falls back to the
            strict string test rather than to a looser one. Anything else: do not keep. A template whose range state does
            not match the card's is never kept, whatever the text says: that is a sentence describing a card that no
            longer exists."""
            _card = str(d.get(_k) or '').strip()
            _has_range = bool(d.get('range') and d['range'].get('low') and d['range'].get('high'))
            _t_range = ('{low:' in _t) or ('{high:' in _t) or ('marker=' in _t)
            _t_norange = ('\u0645\u0641\u064a\u0634 \u0646\u0637\u0627\u0642' in _t) or ('\u0627\u0644\u0646\u0637\u0627\u0642 \u0627\u062a\u0634\u0627\u0644' in _t)
            if (_t_range and not _has_range) or (_t_norange and _has_range):
                return False, 'state'
            try:
                _r = render(_t, c).strip()
            except Exception:
                return False, 'render'
            if _r == _card:
                return True, 'exact'
            _tn = re.findall(r'-?[\d][\d,]*\.?\d*', _r)
            _cn = re.findall(r'-?[\d][\d,]*\.?\d*', _card)
            if len(_tn) != len(_cn) or not _tn:
                return False, 'text'
            _tw = re.sub(r'-?[\d][\d,]*\.?\d*', '#', _r)
            _cw = re.sub(r'-?[\d][\d,]*\.?\d*', '#', _card)
            if _tw != _cw:
                return False, 'text'
            for _a, _b in zip(_tn, _cn):
                try:
                    if float(_a.replace(',', '')) != float(_b.replace(',', '')):
                        return False, 'number'
                except Exception:
                    if _a != _b:
                        return False, 'number'
            return True, 'numbers'
        for _k in ('headline_ar', 'method_ar', 'confidence_ar', 'no_range_reason_ar'):
            _old_t = (_pr.get('fields') or {}).get(_k)
            _new_t = card.get(_k)
            if not isinstance(_old_t, str) or not isinstance(_new_t, str) or _old_t == _new_t:
                continue
            if not SLOT.search(_old_t):
                continue
            _ok, _why = _same_claim(_old_t, _k)
            KEEP_OUTCOMES.append({'code': code, 'field': _k, 'outcome': 'kept-' + _why if _ok else 'refused-' + _why})
            if not _ok:
                continue
            for _m in SLOT.finditer(_new_t):
                used[_m.group(1)] = used.get(_m.group(1), 0) - 1
                if used[_m.group(1)] <= 0:
                    used.pop(_m.group(1), None)
            card[_k] = _old_t
            for _m in SLOT.finditer(_old_t):
                used[_m.group(1)] = used.get(_m.group(1), 0) + 1
            kept_from_file.append({'code': code, 'field': _k})
        if code in HEADLINE_NINE and card.get('headline_ar'):
            card['headline_ar'], _ok9 = complete_headline(code, card['headline_ar'])
            if not _ok9: fail.append((code, 'headline_ar complete'))
        # WHY A LINE WAS DROPPED, WRITTEN DOWN (main, 1 January 2027). drop_unbacked removes a clause that prints a
        # literal multiple or percent next to a live price slot, and until today it left no reason behind: 29 of the 53
        # dropped clauses carried reason: null, so a reader could not tell a decision from a silence. The reason is
        # computable for most of them (see drop_reason), and where it is not, the entry says so instead of guessing.
        for _x in drops_all:
            if _x.get('code') != code or _x.get('reason'): continue
            _why = drop_reason(_x, card, c)
            if _why: _x['reason'] = _why
            else:
                _x['note'] = ('the condition that dropped this clause is not recorded: it printed a literal figure next '
                              'to a live price and nothing left in the card says which figure it came from')
        b = bases(d, inp.get(code))
        rows[code] = {'code': code, 'marker_at_template': marker(c), 'bases': b, 'slots_used': used, 'conditioned_sentences': nc,
                      'templated': bool(used), 'index_map': idx_map, 'fields': card}
    for x_ in drops_all: rows[x_['code']].setdefault('dropped', []).append({k_: v_ for k_, v_ in x_.items() if k_ != 'code'})
    forced = []
    # THE RULE: a card that prints its own price carries a price slot, whether or not it has a range to compare that price
    # with. The engine builds slots out of sentences it can parse whole, so a no_range card - whose headline is a withdrawal
    # sentence full of figures that belong to the reason, not to the price - came out with no slots, and its price stopped
    # following the price. A card with no price slot anywhere has the literal equal to its own price replaced by the slot:
    # the same substitution the named list below performs, except this one asks the card instead of a list.
    for _c, _row in sorted(rows.items()):
        if _row.get('slots_used', {}).get('price'):
            continue
        _f = os.path.join(root, 'studies_rest/studies_rest/pb', _c + '.json')
        if not os.path.exists(_f):
            continue
        _pr = _num(json.load(open(_f, encoding='utf-8')).get('price'))
        if _pr is None:
            continue
        _hits2 = []
        def _rep2(txt, _pr=_pr, _hits2=_hits2):
            out = txt
            for lit in sorted({format(_pr, '.2f'), format(_pr, 'g')}, key=len, reverse=True):
                dd = len(lit.split('.')[1]) if '.' in lit else 0
                nw = re.sub(r'(?<![\d.])' + re.escape(lit) + r'(?![\d])', '{price:%d}' % dd, out)
                if nw != out:
                    _hits2.append((lit, '{price:%d}' % dd)); out = nw
            return out
        for _fld in ('headline_ar', 'no_range_reason_ar', 'lines_ar', 'confidence_ar', 'method_ar'):
            _v = _row['fields'].get(_fld)
            if isinstance(_v, list):
                _row['fields'][_fld] = [_rep2(x) if isinstance(x, str) else x for x in _v]
            elif isinstance(_v, str):
                _row['fields'][_fld] = _rep2(_v)
        if _hits2:
            _row['slots_used']['price'] = len(_hits2)
            _row['templated'] = True
            forced.append({'code': _c, 'study_price': _pr, 'slots': _hits2, 'why': 'the card prints its own price and had no price slot'})
    for _c in sorted(FORCE_PRICE_SLOT & set(rows)):
        _f = os.path.join(root, 'studies_rest/studies_rest/pb', _c + '.json')
        if not os.path.exists(_f):
            continue
        _pr = _num(json.load(open(_f, encoding='utf-8')).get('price'))
        if _pr is None:
            continue
        _hits = []

        def _rep(txt, _pr=_pr, _hits=_hits):
            out = txt
            for lit in sorted({format(_pr, '.2f'), format(_pr, 'g')}, key=len, reverse=True):
                dd = len(lit.split('.')[1]) if '.' in lit else 0
                nw = re.sub(r'(?<![\d.])' + re.escape(lit) + r'(?![\d])', '{price:%d}' % dd, out)
                if nw != out:
                    _hits.append((lit, '{price:%d}' % dd))
                    out = nw
            return out

        for _fld in ('headline_ar', 'no_range_reason_ar', 'lines_ar', 'confidence_ar', 'method_ar'):
            _v = rows[_c]['fields'].get(_fld)
            if isinstance(_v, list):
                rows[_c]['fields'][_fld] = [_rep(x) if isinstance(x, str) else x for x in _v]
            elif isinstance(_v, str):
                rows[_c]['fields'][_fld] = _rep(_v)
        if _hits:
            rows[_c]['slots_used']['price'] = rows[_c]['slots_used'].get('price', 0) + len(_hits)
        forced.append({'code': _c, 'study_price': _pr, 'slots': _hits})
    REWORDS.clear(); REWORDS.extend({'code': c_, 'field': k_, 'original': a_, 'kept': b_} for (c_, k_), pairs in REWORD.items() for a_, b_ in pairs)
    UNRES_OUT = sorted(set(UNRES))
    return {'schema': 2, 'near_pct': NEAR_PCT, 'reworded_sentences': REWORDS,
            'slots': {'price': 'store close', 'pe': 'close / bases.eps_base', 'pb': 'close / bases.bvps_base', 'above_pct': '(close / range.high - 1) x 100', 'below_pct': '(1 - close / range.low) x 100', 'pct_vs': 'abs(close / REF - 1) x 100', 'x_vs': 'close / REF'},
            'refs': 'low|base|high = card range, eps|bvps = bases, or a number written in the sentence',
            'grammar': r'slot regex \{(\w+):(\d)(c?)(?::([\w.]+))?\}; D = decimals, c = thousands comma',
            'edge_pct': EDGE_PCT, 'conditions': 'sentence wrapped {{if:C1,C2}}...{{/if}}, shown only when all hold: marker=above|below|inside; gt:REF; lt:REF; edge=high|low (abs(close/limit - 1) x 100 <= edge_pct = 5); mid=high|low (outside that limit, gap > edge_pct and < width_pct of the card); far=high|low (outside that limit, gap >= width_pct); gap = abs(close/limit - 1) x 100; near=high|low|base (abs(close/ref - 1) x 100 <= near_pct)',
            'forced_price_slots': forced, 'keep_outcomes': KEEP_OUTCOMES,
            'rows': rows, 'dropped_clauses': drops_all, 'unresolved_sentences': UNRES_OUT, 'selfcheck_fail': fail, 'rounded_at_study_price': rounded_ex, 'uncovered_price_sentences': uncovered, 'uncovered_codes': sorted(uncovered_codes)}
def assemble(root):
    """The card templates as text: the split directory wins when it exists, else the monolith.
    A text splice, never a re-dump: the row files and the index are joined at the byte level so the
    number formatting written above survives (24.0 stays 24.0). Readers that want the data can
    json.loads the result; nothing here re-serializes it."""
    d = os.path.join(root, 'fairvalue', 'card_templates')
    if not os.path.isdir(os.path.join(d, 'rows')):
        with open(os.path.join(root, 'fairvalue', 'card_templates.json'), encoding='utf-8') as f:
            return f.read()
    with open(os.path.join(d, 'index.json'), encoding='utf-8') as f:
        idx = f.read()
    codes = sorted(x[:-5] for x in os.listdir(os.path.join(d, 'rows')) if x.endswith('.json'))
    parts = []
    for c in codes:
        with open(os.path.join(d, 'rows', c + '.json'), encoding='utf-8') as f:
            txt = f.read()
        if txt.endswith('\n'):
            txt = txt[:-1]
        L = txt.split('\n')
        head = '  "' + c + '": ' + L[0]
        rest = [('  ' + l) if l else l for l in L[1:]]
        parts.append(head + (('\n' + '\n'.join(rest)) if rest else ''))
    body = ' "rows": {\n' + ',\n'.join(parts) + '\n },'
    if ' "rows": null,' not in idx:
        raise ValueError('index.json has no "rows": null, placeholder')
    return idx.replace(' "rows": null,', body, 1)


def verify(root):
    """Refuse a split directory that no longer reproduces the monolith.

    A split of fairvalue/card_templates.json can be made at any time (build.mjs's comment invites it),
    and once it exists the assemble path reads it instead of the monolith. A split made before a fix
    silently reverts that fix, and nothing fails: the checker goes green on the reverted file because
    the rows are the pre-fix state. So: assemble from the rows and compare to the monolith byte for
    byte, and name the rows that differ rather than the whole file.

    Returns (state, codes): state True when it reproduces, False when it does not, None when there is
    no split directory or no monolith to compare against (nothing to verify)."""
    d = os.path.join(root, 'fairvalue', 'card_templates')
    if not os.path.isdir(os.path.join(d, 'rows')):
        return None, []
    mono_path = os.path.join(root, 'fairvalue', 'card_templates.json')
    if not os.path.exists(mono_path):
        return None, []
    with open(mono_path, encoding='utf-8') as f:
        mono = f.read()
    got = assemble(root)
    if got == mono:
        return True, []
    try:
        a = (json.loads(got) or {}).get('rows') or {}
        b = (json.loads(mono) or {}).get('rows') or {}
    except ValueError:
        return False, ['<the assembled text is not valid JSON>']
    return False, [c for c in sorted(set(a) | set(b)) if a.get(c) != b.get(c)]


def _states_a_band(text):
    """Does this headline put two numbers in a range at all?

    A WITHDRAWN CARD PRINTS ITS REASON WHERE THE BAND USED TO BE and carries no band slots, because there is no band to
    print (main, 24 December 2026). The guard could only name an EMPTY headline, so rows that lost band slots for the
    right reason sat in the refusal list as unexplained. The test is the property - two numbers joined by «إلى», «لـ» or
    «/» - not a list of withdrawal wordings: three of the first twenty-four withdrawal sentences written on 24 December
    already fell outside a prefix list, and a list of phrases goes stale the next time somebody writes a new sentence.
    """
    for sep in ('إلى', 'لـ', '/'):
        i = text.find(sep)
        while i != -1:
            left = text[:i].rstrip()
            right = text[i + len(sep):].lstrip()
            if left and right and left[-1].isdigit() and right[:1].isdigit():
                return True
            i = text.find(sep, i + 1)
    return False


def _printed_as_literal(prev_row, row, key):
    """Did this row lose a {key:N} slot while still printing, as a literal, the number that slot would have rendered?

    THE REGRESSION CLASS (main, 24 December 2026). When a sentence keeps its words and swaps a slot for a typed number,
    the page still reads correctly and the machinery has stopped: nothing a reader sees is wrong, so nothing complains.
    ABUK's «النطاق = {mlow:2} لـ {mhigh:2} مرة» became «النطاق = 2.14 لـ 3.69 مرة» and lost two slots that way. The test
    needs no judgement about which number is right: take the committed sentence, put a number where each slot was, and ask
    whether the new sentence is that. If it is, the slot stopped being computed and the row is refused and counted. If the
    sentence itself changed or went, that is the card and the row passes.
    """
    import re as _re
    token = '{' + key + ':'
    NUM = r'(?:\d[\d.,]*|\{[^}]*\})'
    for field in ('headline_ar', 'lines_ar', 'confidence_ar', 'method_ar'):
        old = (prev_row.get('fields') or {}).get(field)
        new = (row.get('fields') or {}).get(field)
        olds = old if isinstance(old, list) else [old]
        news = new if isinstance(new, list) else [new]
        for o, n in zip(olds, news):
            if not isinstance(o, str) or not isinstance(n, str) or o == n:
                continue
            if token not in o or token in n:
                continue
            # ONLY UP TO THE LAST SLOT: a sentence can keep its words, print the numbers, and then add or change a
            # clause after them (MPRC appended «، وربح السهم المستخدم محوّل…»). Comparing past the last slot would call
            # that a different sentence when the slot had plainly stopped being computed.
            cut = len(o)
            slots = list(_re.finditer(r'\{[a-z_]+:\d+\}', o))
            if slots:
                cut = slots[-1].end()
            o = o[:cut]
            pattern, i = '', 0
            while i < len(o):
                if o[i] == '{' and o.find('}', i) > i:
                    pattern += NUM
                    i = o.find('}', i) + 1
                else:
                    pattern += _re.escape(o[i])
                    i += 1
            # A PREFIX, NOT THE WHOLE SENTENCE: MPRC kept its sentence and appended a clause, and a full match would
            # call that a different sentence when the slot had plainly stopped being computed.
            if _re.match(pattern, n):
                return field
    return None


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default=ROOT); ap.add_argument('--out')
    ap.add_argument('--verify', action='store_true', help='assemble from the split rows and fail unless they reproduce the monolith byte for byte')
    a = ap.parse_args(); root = os.path.abspath(a.root)
    if a.verify:
        state, codes = verify(root)
        if state is None:
            print('verify: no split directory (fairvalue/card_templates/rows/) or no monolith to compare against; nothing to verify')
            raise SystemExit(0)
        if state:
            print('verify: the split rows reproduce fairvalue/card_templates.json byte for byte')
            raise SystemExit(0)
        print('verify: FAILED - the split rows do not reproduce the monolith. Differing rows (%d): %s' % (len(codes), ' '.join(codes[:40])))
        print('verify: assembling from this split would revert every change made to the monolith since the split was taken.')
        raise SystemExit(1)
    out = build(root)
    # A SECOND RUN MUST BE BYTE-IDENTICAL (main, 24 December 2026: the generator comes before the sentence edits). A
    # writer whose output moves between two runs of the same inputs cannot be told apart from one whose inputs moved, so
    # every question asked of this file afterwards - did a row change, did a slot fall, is the committed copy stale -
    # would be answered against noise. Built twice, compared as bytes, and refused if they differ.
    _again = build(root)
    _a, _b = json.dumps(out, ensure_ascii=False, indent=1), json.dumps(_again, ensure_ascii=False, indent=1)
    if _a != _b:
        import difflib
        diff = [l for l in difflib.unified_diff(_a.splitlines(), _b.splitlines(), lineterm='', n=0)][:12]
        print('refusing to write %s: two runs over the same tree are not byte-identical' % (a.out or 'fairvalue/card_templates.json'))
        print('\n'.join(diff))
        raise SystemExit(1)
    # THE FILE IS NOT THE SCRIPT'S TO OVERWRITE WHEN IT KNOWS LESS. A row whose slots_used falls is a price-derived figure
    # that stops following the price, which is the defect this tree spent 11 December removing. So the write is refused,
    # not logged, unless every fall has a named cause the script can point at in the card itself. The one cause known today
    # is a card whose headline_ar is empty: a withdrawn sentence has no slots because there is no sentence.
    tgt = a.out or f'{root}/fairvalue/card_templates.json'
    # The guard always measures against the committed file, never against whatever --out names: a dry run that writes
    # elsewhere must still be told what it would have cost.
    ref = f'{root}/fairvalue/card_templates.json'
    # THE MEASURE IS THE TEMPLATE, NOT THE BRANCH THAT PRINTS TODAY. slots_used counts the slots in the sentence a reader
    # sees now; a template carries one branch per marker, so a row can lose two thirds of what it knows while its printed
    # count barely moves. Every count below is taken from the templates themselves.
    def _tmpl_slots(row):
        n = {}
        for _v in (row.get('fields') or {}).values():
            for _s in (_v if isinstance(_v, list) else [_v]):
                if isinstance(_s, str):
                    for _m in SLOT.finditer(_s):
                        n[_m.group(1)] = n.get(_m.group(1), 0) + 1
        return n

    def _branches(row):
        h = str((row.get('fields') or {}).get('headline_ar') or '')
        return h.count('{{if:')

    falls, explained, unresolved, unexplained, regressed = [], [], [], [], []
    if os.path.exists(ref):
        try:
            prev = (json.load(open(ref, encoding='utf8')) or {}).get('rows') or {}
        except Exception:
            prev = {}
        for code, row in sorted(out['rows'].items()):
            if code not in prev:
                continue
            was, now = _tmpl_slots(prev[code]), _tmpl_slots(row)
            if sum(now.values()) >= sum(was.values()):
                continue
            lost = {k: was[k] - now.get(k, 0) for k in was if was[k] > now.get(k, 0)}
            card = os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code)
            cause = None
            if os.path.exists(card):
                try:
                    cd = json.load(open(card, encoding='utf8'))
                    txt = ' | '.join([str(cd.get(k) or '') for k in ('headline_ar', 'no_range_reason_ar', 'confidence_ar', 'method_ar')]
                                     + [str(x) for x in (cd.get('lines_ar') or [])])
                    pr = cd.get('price')
                    if not str(cd.get('headline_ar') or '').strip():
                        cause = 'the card headline_ar is empty (a withdrawn sentence has no slots)'
                    elif not _states_a_band(str(cd.get('headline_ar') or '')):
                        cause = 'the card states no band (a withdrawal sentence carries no band slots)'
                    elif isinstance(pr, (int, float)) and format(pr, '.2f') not in txt and format(pr, 'g') not in txt:
                        cause = 'the card prints no number equal to its own price, so no price slot can exist'
                except Exception:
                    cause = None
            # CAUSE (b), THE SLOT-LOSS REGRESSION (main, 24 December 2026). The row lost a slot and the sentence in
            # front of the reader still prints that slot's number, typed in. Nothing a reader sees is wrong, so nothing
            # else complains, and that is exactly why it is refused and counted here under its own name instead of
            # disappearing into the unexplained pile.
            if not cause:
                for k in sorted(lost):
                    where = _printed_as_literal(prev[code], row, k)
                    if where:
                        cause = 'the {:%s} slot\'s number is typed into %s, so it stopped being computed' % (k, where)
                        break
            rec = (code, sum(was.values()), sum(now.values()), lost, cause)
            falls.append(rec)
            if cause and 'stopped being computed' in cause:
                regressed.append(rec)
            elif cause:
                explained.append(rec)
            elif _branches(prev[code]) > _branches(row):
                # The row knows branches this script cannot derive from the card in front of it. It stays exactly as
                # committed - a made-up branch is authored text that would print later looking computed - and it is
                # listed rather than blocking the file.
                unresolved.append(rec)
            else:
                unexplained.append(rec)
    for code, a, b, lost, cause in falls:
        tag = ('REGRESSED' if (code, a, b, lost, cause) in regressed else
               'explained' if (code, a, b, lost, cause) in explained else
               'UNRESOLVED' if (code, a, b, lost, cause) in unresolved else 'UNEXPLAINED')
        print('slot fall %-5s %d -> %d  %s%s' % (code, a, b, tag, (' - ' + cause) if cause else ' - missing ' + json.dumps(lost)))
    print('slot guard (template measure): %d row(s) lose slots - %d explained, %d REGRESSED, %d UNRESOLVED, %d UNEXPLAINED'
          % (len(falls), len(explained), len(regressed), len(unresolved), len(unexplained)))
    if regressed:
        print('refused as a regression (the number is still printed, typed into the sentence): %s'
              % ' '.join(r[0] for r in regressed))
    if unresolved:
        print('unresolved rows stay as committed and do not block: %s' % ' '.join(r[0] for r in unresolved))
    if regressed or unexplained:
        # THE UNCOVERED COUNT IS A READING OF THE OUTPUT THIS RUN REFUSES TO WRITE (main, 30 December 2026). Lane 1's
        # 58 sentences live only in this program's own record, and the record is written on success - so while the
        # generator refuses, nobody can say whether the number is 58 today. It is printed here, on the refusal path,
        # so the lane's number is readable from the refusal instead of being a figure from the last time it wrote.
        try:
            print('uncovered before the refusal: %d sentence(s) on %d code(s): %s'
                  % (out.get('uncovered_price_sentences') or 0, len(out.get('uncovered_codes') or []),
                     ' '.join(out.get('uncovered_codes') or [])[:400]))
        except Exception:
            pass
        print('refusing to write %s: %d row(s) lose slots with no cause and no missing branch, %d of them regressions (%s)'
              % (tgt, len(unexplained) + len(regressed), len(regressed),
                 ' '.join(r[0] for r in regressed + unexplained)))
        # A REFUSED WRITE LEAVES NO TRACE ANYWHERE (main, 30 December 2026). The refusal is printed to a CI log, and a
        # log is not a record: nothing in the tree said the generator had refused, for how long, or on what. This file is
        # written by the refusal path and by nothing else, always with its counts and its reason, never empty, so the
        # next reader gets the answer from the repository instead of from a run that has already been discarded.
        try:
            import datetime as _dt
            _rec = {
                'schema': 1,
                'generated_at': _dt.datetime.now(_dt.timezone.utc).astimezone().isoformat(timespec='seconds'),
                'writer': 'scripts/card_templates.py',
                'refused': True,
                'counts': {'explained': len(explained), 'regressed': len(regressed),
                           'unresolved': len(unresolved), 'unexplained': len(unexplained)},
                'rows_losing_slots': len(falls),
                'uncovered_price_sentences': out.get('uncovered_price_sentences'),
                'uncovered_codes': out.get('uncovered_codes'),
                'uncovered_by_shape': {k_: sum(1 for r_ in UNCOV_ROWS if r_['shape'] == k_)
                                       for k_ in sorted({r_['shape'] for r_ in UNCOV_ROWS})},
                'uncovered_by_state': {k_: sum(1 for r_ in UNCOV_ROWS if r_['state'] == k_)
                                       for k_ in sorted({r_['state'] for r_ in UNCOV_ROWS})},
                'uncovered_rows': UNCOV_ROWS,
                'regressed_codes': [r[0] for r in regressed],
                'unexplained_codes': [r[0] for r in unexplained],
                'unresolved_codes': [r[0] for r in unresolved],
                'reason': ('%d row(s) lose slots with no cause and no missing branch, %d of them regressions'
                           % (len(unexplained) + len(regressed), len(regressed))),
                'refused_write_to': tgt,
            }
            try:
                _prev = json.load(open(tgt, encoding='utf8'))
                _rec['last_written_for'] = _prev.get('written_for')
                _rec['last_writer'] = _prev.get('writer')
            except Exception:
                _rec['last_written_for'] = None
                _rec['last_writer'] = None
            _outp = os.path.join(root, 'fairvalue', 'card_templates_refusal.json')
            with open(_outp, 'w', encoding='utf8') as _fh:
                json.dump(_rec, _fh, ensure_ascii=False, indent=1)
                _fh.write('\n')
            print('refusal recorded in %s' % _outp)
        except Exception as _e:
            print('::warning:: could not record the refusal: %s' % _e)
        raise SystemExit(1)
    json.dump(out, open(tgt, 'w'), ensure_ascii=False, indent=1)
    r = out['rows']; sl = {}
    for x in r.values():
        for k, v in x['slots_used'].items(): sl[k] = sl.get(k, 0) + v
    print('cards', len(r), 'templated', sum(1 for x in r.values() if x['templated']), 'conditioned sentences', sum(x['conditioned_sentences'] for x in r.values()), 'slots', sl, 'selfcheck_fail', len(out['selfcheck_fail']), 'dropped', len(out['dropped_clauses']), 'unresolved literal sentences', len(out['unresolved_sentences']), 'uncovered sentences', out['uncovered_price_sentences'], 'on', len(out['uncovered_codes']), 'codes')
