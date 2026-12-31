#!/usr/bin/env python3
"""pilot_peer_reprice.py: recompute the peer multiples behind a fair-value range from the store close after each final close, and rebuild the band.
Book value (P/B cards) or earnings per share (P/E cards) never moves: the card's own base stays on its filing date, and each peer's factor is frozen in
fairvalue/pilot_peer_bvps.json (made once, from the peer's own stored base when it reproduces the printed multiple, else from the peer's close on the multiple's date / printed multiple).
Per run and per enabled card: peer multiple = peer's store close / frozen factor (rounded to the card's printed precision); band = the rule the card already uses
(interpolated quartiles at p x (n-1), or lowest / median / highest), checked to reproduce the printed band before anything is changed; range = card base x band multiple.
A peer with no newer close keeps its last multiple and its own date. A peer flagged price_unconfirmed keeps its last multiple.
A card whose marker (below / inside / above) would change with the new band is skipped for that run and says so. A card is only touched when every number in its text can be matched to a
known value in a known context (see eligibility); otherwise it is listed, with the reason, and left on its last band.
Runs BEFORE ranges_reprice / pb_reprice in close-build step 5, so those re-render price, marker and templated text from the new band.
Enabled cards: fairvalue/peer_reprice_codes.json {"codes": [...]}.   Usage: python3 scripts/pilot_peer_reprice.py [root] [--dry] [--survey]  (stdout: one JSON summary)"""
import json, os, re, sys
from decimal import Decimal, ROUND_HALF_UP
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the module sits beside this file, and a harness that execs a copy of it has not put that directory on the path
import range_width as RW
import mult_sentence as MULTS

CODES_FILE = 'fairvalue/peer_reprice_codes.json'
_ADOPT_CACHE = {}
def band_adopt_codes(root):
    """The codes whose printed band the pilot may ADOPT, from the `band_adopt` list in CODES_FILE. Deliberately not the
    `codes` list: that is the pilot's ordinary scope (174 codes), and the named-band branch must move one card because one
    code was named, not fifty because they happened to be enabled. A code absent from `band_adopt` is refused exactly as
    before, and adding one is a deliberate edit to a file under review."""
    p = os.path.join(root, CODES_FILE)
    if p not in _ADOPT_CACHE:
        try: _ADOPT_CACHE[p] = set(json.load(open(p, encoding='utf-8')).get('band_adopt') or [])
        except Exception: _ADOPT_CACHE[p] = set()
    return _ADOPT_CACHE[p]
SBASE = {}
GUARD_EXEMPT = set()
BVPS_FILE = 'fairvalue/pilot_peer_bvps.json'
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
CUE = re.compile(r'\bq[13]\b|median|quartile|interpolat|\bmin\b|\bmax\b|مرة|مرات|لـ|إلى|الى|من |النطاق|الطرف|الربع|الوسيط|الوسط|الأدنى|الأعلى|الحد|المقارنة|مضاعف|مكرر|%|الأقل|الأكبر|الواطي|أقل|أعلى|عرض')
NUMR = re.compile(r'(?<![\d.,])\d+\.\d+(?![\d])')
SKIPK = {'code', 'name_ar', 'review_status', 'url', 'peers', 'price_date', 'as_of', 'date', 'status', 'method', 'basis', 'tier', 'confidence_level', 'price_marker', 'width_definition'}

# A row whose card values on a different method is not the peer-multiple refresh's to rewrite: peer multiples are not a
# range for the bank required-return model, and a P/B band is not the range for a card that values on a P/E band. The row
# keeps its own range and its own multiples; the price-derived marker and gap below still follow the new close. Every skip
# is printed with the run so a row that stops moving is visible instead of silent.
RANGE_KEPT = []

def card_method(pb):
    """The card's own multiple label decides the family; prose never does.

    THE CLASSIFIER WAS READING A SENTENCE THAT SAID "NO P/E HERE" AS EVIDENCE OF A P/E (main, 24 December 2026). It took
    the first phrase it found in method_ar and returned pe on مكرر الربحية - and a P/B card explains itself by saying
    these companies' earnings give no P/E multiple: «9 شركات أرباحها مش بتدي مكرر ربحية». Six P/B cards were measured as
    P/E that way, which is how their bands came to be refused as "card range is not base x printed band".

    So: the label decides, and a label is present on 44 cards. Prose is read only when there is no label, and a mention
    inside a negation is not evidence - a sentence saying there is no P/E cannot make a card a P/E card. Where both
    families survive negation, the one named first is the basis of the band.
    """
    lab = str((pb.get('multiples') or {}).get('labels') or '').strip()
    if lab:
        if 'دفترية' in lab or 'P/B' in lab or 'BVPS' in lab: return 'pb'
        if 'ربحية' in lab or 'P/E' in lab or 'EPS' in lab: return 'pe'
    s = pb.get('method_ar') or ''
    if 'العائد المطلوب' in s: return 'bank_model'
    NEG = ('مش بتدي', 'مش بيدي', 'مفيش', 'مش', 'من غير', 'بدون', 'لا ', 'غير ')
    def live(pat):
        return [m.start() for m in re.finditer(pat, s) if not any(n in s[max(0, m.start() - 28):m.start()] for n in NEG)]
    pe, bk = live(r'مكرر (?:ال)?ربحية'), live(r'دفترية')
    if pe and not bk: return 'pe'
    if bk and not pe: return 'pb'
    # BOTH FAMILIES SURVIVE NEGATION AND THERE IS NO LABEL: that is a decision, not a string match (main, 24 December
    # 2026). A card that genuinely uses two multiples is a different thing from one that mentions a multiple to dismiss
    # it, and no substring rule can tell them apart. Named 'ambiguous' so the caller refuses with a reason instead of
    # picking whichever phrase came first in the sentence.
    if pe and bk: return 'ambiguous'
    return None


def fmt_of(raw):
    lines = raw.split('\n'); ind = None
    if len(lines) > 3:
        m = re.match(r'^( +)\S', lines[1]); ind = len(m.group(1)) if m else None
    return {'indent': ind, 'nl': raw.endswith('\n'), 'ascii': not re.search(r'[^\x00-\x7f]', raw)}


def load(p):
    raw = open(p, encoding='utf-8').read(); return json.loads(raw), fmt_of(raw)


def dump(p, o, f):
    s = json.dumps(o, ensure_ascii=f['ascii'], indent=f['indent'], separators=None if f['indent'] else (',', ':'))
    open(p, 'w', encoding='utf-8').write(s + ('\n' if f['nl'] else ''))


def dec(x):
    s = repr(float(x)); return len(s.split('.')[1]) if '.' in s and not s.endswith('.0') else 0


def quart(v, p):
    v = sorted(v); i = p * (len(v) - 1); lo = int(i); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def rnd(x, d): return round(x + 1e-12, d)
def rhu(v, d):
    """half-up rounding to d decimals as a float (QA ruling, 2 Dec: stored peer multiples, band and range are half-up)."""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(round(v, 8))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def lit(x):
    s = repr(round(x, 4)); return s[:-2] if s.endswith('.0') else s


def mark(price, lo, hi):
    return 'below' if price < lo else 'above' if price > hi else 'inside'


def rules(vals):
    n = len(vals); s = sorted(vals)
    return {'quartile': (quart(vals, .25), quart(vals, .5), quart(vals, .75)), 'minmedmax': (s[0], quart(vals, .5), s[-1])}


def mv(p, key):
    return p[key] if isinstance(p.get(key), (int, float)) else p.get('value')


def bars_of(root, code):
    try: return {b[0]: b[4] for b in json.load(open(os.path.join(root, 'store', code + '.json'), encoding='utf-8'))['bars']}
    except Exception: return {}


class No(Exception): pass


def plan(root, code, ctx):
    """Returns the full recompute plan for one card, or raises No(reason)."""
    inp, rng, idx, bv = ctx['inp'], ctx['rng'], ctx['idx'], ctx['bv']
    rR = rng['rows'].get(code); iR = inp.get(code)
    pbp = os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json')
    if not rR or not iR or not os.path.exists(pbp): raise No('no row')
    pb = json.load(open(pbp, encoding='utf-8'))
    if rR.get('withheld') or not rR.get('computed'): raise No('withheld or not computed')
    if iR.get('card_route') == 'market_multiples' or rR.get('method') not in ('pb', 'pe'): raise No('not a peer-multiple card (method %s)' % rR.get('method'))
    if pb.get('status') != 'range' or not pb.get('range') or not pb.get('multiples'): raise No('no range card')
    key = rR['method']; peers = pb.get('peers') or []
    _nm = ctx.get('names') or {}
    for p in peers:
        if not p.get('code'): p['code'] = _nm.get(p.get('name')) or '~' + str(p.get('name')); p['_attached'] = True
    app = [p for p in peers if p.get('applied') is not False]
    if len(app) < 2 or any(p.get('applied') is False for p in peers if False): raise No('fewer than 2 peers')
    for p in app:
        if not isinstance(p.get(key), (int, float)) and isinstance(p.get('value'), (int, float)) and p.get(key) is None: p = p   # 'value' peers: see below
    if any(not isinstance(p.get(key), (int, float)) and not isinstance(p.get('value'), (int, float)) for p in app): raise No('a peer has no %s multiple' % key)
    mu = pb['multiples']; mk = {'low': 'low', 'high': 'high', 'base': 'base' if 'base' in mu else 'median'}
    if any(not isinstance(mu.get(k), (int, float)) for k in mk.values()): raise No('band keys missing')
    vals = [mv(p, key) for p in app]
    rule = None
    for nm, tri in rules(vals).items():
        if all(abs(tri[i] - mu[k]) <= 0.51 * 10 ** -max(2, dec(mu[k])) for i, k in enumerate((mk['low'], mk['base'], mk['high']))): rule = nm; break
    if not rule and app and all(p.get('code') and not str(p['code']).startswith('~') for p in app):   # a 3-4 decimal band built from unrounded peer multiples: peers are printed at 2 decimals, so each may be off by 0.005
        for nm, tri in rules(vals).items():
            if all(abs(tri[i] - mu[k]) <= 0.0051 for i, k in enumerate((mk['low'], mk['base'], mk['high']))): rule = nm; break
    if not rule: raise No('printed band does not reproduce from the applied peers (quartile or lowest/median/highest)')
    _d = 2 if max(dec(mu[k]) for k in mk.values()) <= 2 else 4; old_dec = {k: _d for k in mk.values()}
    # The base is the quotient, not the quotient rounded to what the method line prints: a range that inherits a rounded
    # input prints edges the reader cannot reproduce from the base the card shows (GBCO 2.34 against 2.3431 and ARCC
    # 10.96 against 10.9636, both 9 Dec 2026). Wherever the base is printed, print it at the precision it is used at, or
    # say that it is rounded.
    base = None; dp = rR.get('dp', 2)
    cands = [rR.get('base')]
    m = re.search(r'(\d+\.\d{3,})', pb.get('method_ar') or ''); 
    if m: cands.append(float(m.group(1)))
    for m in re.finditer(r'للسهم (\d+\.\d+)', pb.get('method_ar') or ''): cands.append(float(m.group(1)))
    for cb in [c for c in cands if c]:
        if all(abs(rnd(cb * mu[mk[w]], 2 if dp < 3 else dp) - pb['range'][w]) < 0.0051 for w in ('low', 'high')): base = cb; break
    if base is None and isinstance(iR, dict) and isinstance(iR.get('base'), (int, float)) and iR['base'] > 0 and iR.get('method') == key:   # range was built from unrounded peer multiples: accept the inputs base when every range edge is within 0.15% of base x printed band
        if all(abs(iR['base'] * mu[mk[w]] - pb['range'][w]) <= max(0.0051, 0.0015 * pb['range'][w]) for w in ('low', 'base', 'high')): base = iR['base']
    adopted = None; _stale_band = False
    if base is None and code in band_adopt_codes(root):
        # THE NAMED-BAND BRANCH (main, 21 Dec 2026; issue #107). Every card whose stored range does not equal base x the
        # band it prints fails the gate above, and that gate is the only writer of ranges.json's mult - so the rows that
        # need repricing are exactly the rows the writer refuses, and 51 of them have sat still while their bands moved.
        # For a code NAMED in fairvalue/peer_reprice_codes.json, and only those, the row's own base is taken and the
        # printed band is adopted, so the range is recomputed as base x band and the row records that it was.
        # This is not a general "trust the card" door: a printed band that does not reproduce from its peers is refused
        # above, before this line, and stays refused. A code that is not named never reaches this branch at all.
        cand_b = [c for c in cands if isinstance(c, (int, float)) and c > 0]
        if not cand_b:
            raise No('card range is not base x printed band and the row carries no base to adopt the band with')
        base = cand_b[0]
        adopted = {'band': {k: mu[mk[k]] for k in ('low', 'base', 'high')}, 'base': base,
                   'printed_range': dict(pb['range']),
                   'why': 'the stored range did not equal base x printed band, so the printed band was adopted'}
    # THE BAND IS STALE, THE BASE IS NOT (main, 24 December 2026). The card's printed band reproduces from the row's own
    # stored multiples - base, band and mult were one consistent computation - and it is the card's printed multiples
    # that moved since, because a peer set was re-chosen without any peer price moving, so the pass above refused the
    # row every time and left the old band on the page. Eight cards carried a band built on multiples their card no
    # longer prints. Recompute instead: the base is not in question here, only the band is. A row whose band does not
    # reproduce from its own multiples keeps the refusal below, because there the base is what is in question and a
    # recompute would make a wrong number permanent (ADIB, FAIT, QNBE and SAUD are that shape).
    if base is None:
        _rm = rR.get('mult') or {}
        _rb = iR.get('base') if isinstance(iR.get('base'), (int, float)) else rR.get('base')
        if isinstance(_rb, (int, float)) and _rb > 0 and all(isinstance(_rm.get(mk[w]), (int, float)) for w in ('low', 'high')):
            if all(abs(rnd(float(_rb) * float(_rm[mk[w]]), 2 if dp < 3 else dp) - pb['range'][w]) < 0.0051 for w in ('low', 'high')):
                base = float(_rb); _stale_band = True
    if base is None: raise No('card range is not base x printed band')
    pdp = min(max(2, max(dec(mv(p, key)) for p in app)), 4)   # QA ruling (2 Dec): peers stored at the card's own old precision (4dp for the packaging group), never reduced to the 3dp print precision; the band is computed from these stored values and the prints keep their own precision
    facs = bv['rows'].setdefault(code, {}); newfac = {}; frozen = set()
    for p in app:
        c = p['code']; d0 = p.get('date'); bars = bars_of(root, c); row = idx.get(c)
        if c.startswith('~') or not row or not bars or (c not in facs and d0 not in bars): frozen.add(c); continue   # no ticker, no store prices or no bar on its date: the peer keeps its printed multiple and date
        if c in facs: continue
        close0 = bars[d0]
        if isinstance(p.get('price'), (int, float)) and abs(close0 / p['price'] - 1) > 0.005: raise No('peer %s printed price differs from the store close on %s' % (c, d0))
        ip = inp.get(c) or {}; tol = 0.505 * 10 ** -max(2, dec(mv(p, key)))
        kf = 'bvps' if key == 'pb' else 'eps'
        if ip.get('method') == key and isinstance(ip.get('base'), (int, float)) and ip['base'] > 0 and (ip.get('base_date') or '9') <= d0 and abs(close0 / ip['base'] - mv(p, key)) <= tol:
            newfac[c] = {kf: ip['base'], 'source': 'inputs.json %s base (%s)' % (c, ip.get('base_source')), 'base_date': ip.get('base_date')}
        else:
            if mv(p, key) <= 0: raise No('peer %s multiple not positive' % c)
            bound = 0.5 * 10 ** -max(2, dec(mv(p, key))) / mv(p, key)
            if bound > 0.01: raise No('peer %s factor cannot be derived within 1%% (printed multiple %s)' % (c, mv(p, key)))
            newfac[c] = {kf: close0 / mv(p, key), 'source': 'store close %s on %s / printed multiple %s (error up to +-%.2f%%)' % (close0, d0, mv(p, key), bound * 100), 'base_date': d0}
    unc = {c for c in rng['rows'] if (rng['rows'][c] or {}).get('price_unconfirmed')}
    newp = []
    if len(app) - len(frozen) < 2: raise No('fewer than 2 peers can be repriced (%d of %d have a ticker and store prices)' % (len(app) - len(frozen), len(app)))
    for p in app:
        c = p['code']
        if c in frozen: newp.append((c, mv(p, key), p.get('date'), p.get('price'))); continue
        f = (facs.get(c) or newfac.get(c)); fv = f.get('bvps') or f.get('eps') or f.get('factor'); row = idx.get(c) or {}
        close, d = row.get('close'), row.get('date')
        if isinstance(close, (int, float)) and d and c not in unc and d >= (p.get('date') or ''): newp.append((c, rhu(close / fv, pdp), d, close))
        else: newp.append((c, mv(p, key), p.get('date'), p.get('price')))
    ms = [x[1] for x in newp]; tri = rules(ms)[rule]
    nb = {mk['low']: rhu(tri[0], old_dec[mk['low']]), mk['base']: rhu(tri[1], old_dec[mk['base']]), mk['high']: rhu(tri[2], old_dec[mk['high']])}
    if rule == 'minmedmax': pass
    cdp = max(dec(pb['range'][w]) for w in ('low', 'base', 'high'))   # the card prints its range with the decimals it already has
    cdp = max(cdp, 2)
    # THE PRINTED BAND WINS ON AN ADOPTED ROW (main, 28 December 2026). A named code's printed band was chosen
    # deliberately, and the row records that it was adopted; the peer reprice must not then walk the range away from it.
    # Before this line the row said "the printed band was adopted" and wrote base x the RECOMPUTED band, so the record and
    # the number disagreed and a reader who multiplied could catch it (MASR: low 9.81 against 9.88). An adopted row's
    # range now moves only with its base.
    nr = {w: rhu(base * (adopted['band'][w] if adopted else nb[mk[w]]), cdp) for w in ('low', 'base', 'high')}
    price = rR.get('price')
    if price is None: raise No('no price')
    # A marker change is refused only when the band was already right. When the band itself was stale, the marker moves
    # because the old band was the wrong statement: ECAP told a reader it sits below a range that its own peers put it
    # inside. Correcting a wrong statement is the job, so the guard does not preserve it (main, 24 December 2026).
    if not _stale_band and mark(price, pb['range']['low'], pb['range']['high']) != mark(price, nr['low'], nr['high']): raise No('SKIP marker would change (%s -> %s) with the new band' % (mark(price, pb['range']['low'], pb['range']['high']), mark(price, nr['low'], nr['high'])))
    _nd = {x[2] for x in newp}; _od = {p.get('date') for p in app if p.get('date')}
    _ogd = max(_od) if _od else None; _obars = bars_of(root, code) if _ogd else {}
    _own_old = (_obars[_ogd] / base) if (_ogd and _ogd in _obars and isinstance(base, (int, float)) and base > 0) else None   # the card's own multiple printed in the peer list (QA defect 2, 2 Dec)
    _own_new = (price / base) if isinstance(base, (int, float)) and base > 0 else None
    return dict(names={x['code']: x.get('name') for x in app}, labelled=set(), old_dates=_od, mixed=len(_nd) > 1, as_of=max(_nd), own_old=_own_old, own_new=_own_new, pb=pb, pbp=pbp, key=key, app=app, newp=newp, newfac=newfac, rule=rule, code=code, mk=mk, nb=nb, nr=nr, base=base, ms=ms, mu=mu, price=price, rR=rR, iR=iR, adopted=adopted, stale_band=_stale_band, tri_old=rules(vals)[rule], tri_new=list(tri))


def hup(v, d):
    """v rounded half up to d decimals (13.325 -> 13.33), as text."""
    from decimal import Decimal, ROUND_HALF_UP
    return str(Decimal(repr(round(v, 8))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


def bandfmt(v, dt):
    """A band multiple (quartile, median, minimum, maximum) as text: at least 2 decimals, at least the decimals it was printed with when it needs them,
    half-up, and no padding zeros past the 2nd decimal (1.7 -> 1.70, 2.035 stays 2.035 when it was printed with 3 or more, 2.035 -> 2.04 when printed with 1 or 2)."""
    d = max(dt, 2); t = hup(v, d)
    while '.' in t and len(t.split('.')[1]) > 2 and t.endswith('0'): t = t[:-1]
    return t


def shortest(v, lo):
    """v with the fewest decimals (at least lo, at most 4) that still show it exactly to 4 places: 1.7 -> 1.70, 2.035 -> 2.035."""
    d = next((d for d in range(lo, 5) if abs(round(v, d) - v) < 5e-5), 4)
    return '%.*f' % (d, v)


def mapper(P):
    """old -> new text swaps. Returns (function, report). Raises No when a number cannot be matched with certainty."""
    pb, mu, mk = P['pb'], P['mu'], P['mk']; key = P['key']
    old_w = pb.get('width_pct'); nr, orr = P['nr'], pb['range']
    new_w = round((nr['high'] / nr['low'] - 1) * 100, 1)
    CDP = max(dec(orr[w]) for w in ('low', 'base', 'high'))
    ents = []   # (kind, old, new)
    for w in ('low', 'base', 'high'):
        ents.append(('band_' + w, mu[mk[w]], P['nb'][mk[w]])); ents.append(('range_' + w, orr[w], nr[w]))
    for k in ('min', 'max', 'q1', 'q3', 'median'):
        if isinstance(mu.get(k), (int, float)) or isinstance((pb.get('peer_stats') or {}).get(k), (int, float)):
            v = mu.get(k) if isinstance(mu.get(k), (int, float)) else pb['peer_stats'][k]
            nv = {'min': min(P['ms']), 'max': max(P['ms']), 'q1': P['nb'][mk['low']], 'q3': P['nb'][mk['high']], 'median': P['nb'][mk['base']]}[k]
            ents.append((k, v, nv))
    if isinstance(old_w, (int, float)): ents.append(('width', old_w, new_w))
    oldp = {x['code']: (mv(x, key), dict((n[0], n) for n in P['newp'])[x['code']][1]) for x in P['app']}
    rep = []
    def band_new(tokv, dpt):
        hits = {(k, round(n, max(dpt, CDP) if k.startswith('range_') and round(o, CDP) == round(o, dpt) else dpt), n) for k, o, n in ents if round(o, dpt) == tokv or abs(o - tokv) <= 0.5 * 10 ** -dpt + 1e-9}   # (a value half-way between two printed numbers, 2.935, may be printed either way) a range limit written with a stripped trailing zero (1574.4 for 1574.40) is rewritten at the card's own precision
        news = {h[1] for h in hits}
        if len(news) > 1: raise No('ambiguous number %s matches several tracked values with different new values' % tokv)
        return (list(news)[0], [h[0] for h in hits], sorted(h[2] for h in hits)[0]) if news else (None, [], None)
    def _nuniq(src_):   # how many different peers have their old multiple written in this text (each number matching exactly one peer)
        return len({c_ for t_ in NUMR.findall(src_) if len([1 for c2, (o2, n2) in oldp.items() if round(o2, len(t_.split('.')[1])) == float(t_)]) == 1 for c_, (o_, n_) in oldp.items() if round(o_, len(t_.split('.')[1])) == float(t_)})
    def conv(s, field, ownmult=None):
        mask = []
        def hide(m): mask.append(m.group(0)); return '\x00%d\x00' % (len(mask) - 1)
        src = re.sub(r'\{\{/?if[^}]*\}\}|\{\w+:\d[^}]*\}', hide, s)
        edits = []; pspans = []
        # leave-one-out sentence: "لو شيلنا X من المقارنة ... النطاق يبقى A لـ B": the range from the peers without X (same rule, same base).
        # Checked against the OLD peer multiples first: if the printed A and B do not reproduce, the card is skipped, never guessed.
        for m in list(re.finditer(r'لو شيلنا ([A-Z][A-Z0-9]{2,5}) من المقارنة[^.]*?النطاق يبقى (\d+(?:\.\d+)?) لـ (\d+(?:\.\d+)?)', src)):
            xc = m.group(1)
            if xc not in oldp: raise No('leave-one-out peer %s is not a peer of this card' % xc)
            rest_old = [v[0] for c_, v in oldp.items() if c_ != xc]; rest_new = [v[1] for c_, v in oldp.items() if c_ != xc]
            if len(rest_old) < 2: raise No('leave-one-out sentence leaves fewer than 2 peers')
            toks = [(m.group(g), i, g) for g, i in ((2, 0), (3, 2))]
            _sbs = [P['base']] + ([SBASE[P['code']]] if P.get('code') in SBASE else [])
            def _ok(rn, sb=None):
                o_ = rules(rest_old)[rn]
                return all(abs((sb or P['base']) * o_[i] - float(t)) <= max(0.5 * 10 ** -(len(t.split('.')[1]) if '.' in t else 0) + 1e-9, 0.002 * float(t)) for t, i, g in toks)
            good = []
            for _sb in _sbs:
                good = [rn for rn in (P['rule'], 'quartile', 'minmedmax') if _ok(rn, _sb)]
                if good: break   # the sentence may use min-max when few peers are left
            if not good: raise No('leave-one-out range %s does not reproduce from the old peer multiples' % m.group(2))
            def _new(rn): return [rnd(P['base'] * rules(rest_new)[rn][i], len(t.split('.')[1]) if '.' in t else 0) for t, i, g in toks]
            if len({tuple(_new(rn)) for rn in good}) > 1: raise No('leave-one-out sentence fits two rules with different new values')
            for (tok, i, g), nvv in zip(toks, _new(good[0])):
                d_ = len(tok.split('.')[1]) if '.' in tok else 0
                nv = '%.*f' % (d_, nvv); edits.append((m.start(g), m.end(g), nv)); pspans.append((m.start(g), m.end(g))); rep.append((field, tok, nv, 'leave-one-out ' + xc))

        # "السعر تحت|فوق النطاق بحوالي X%" and "عند Y مرة الدفترية" written in caveat text: both are derived from the card price, so they follow the new range and base (computed, not matched to an old value).
        _px = P['price']
        if isinstance(_px, (int, float)):
            for m in list(re.finditer(r'السعر (تحت|فوق) النطاق بحوالي (\d+(?:\.\d+)?)%', src)):
                _e = rnd(nr['low'], CDP) if m.group(1) == 'تحت' else rnd(nr['high'], CDP)   # the edge the card prints (PP6, 22 Dec): the unrounded product is not a number the reader can see, and it moves the printed percentage across a tenth between two runs of the same card
                _v = (1 - _px / _e) * 100 if m.group(1) == 'تحت' else (_px / _e - 1) * 100
                if _v <= 0: raise No('"%s النطاق" is written but the price is not on that side of the new range' % m.group(1))
                _nv = hup(_v, 1); edits.append((m.start(2), m.end(2), _nv)); pspans.append((m.start(2), m.end(2))); rep.append((field, m.group(2), _nv, 'price vs range edge'))
            if key == 'pb':
                for m in list(re.finditer(r'عند (\d+(?:\.\d+)?) مرة الدفترية', src)):
                    _nv = hup(_px / P['base'], 2); edits.append((m.start(1), m.end(1), _nv)); pspans.append((m.start(1), m.end(1))); rep.append((field, m.group(1), _nv, 'price / base'))
        # peer worked example "(CODE) M مرة ... (P على B)": P is the peer's close and B its book value / EPS; P follows the new close of that peer (B stays).
        _npd = {n_[0]: n_ for n_ in P['newp']}
        for m in list(re.finditer(r'\(([A-Z][A-Z0-9]{2,5})\)\s*(\d+\.\d+) مرة[^()]*\((\d+(?:\.\d+)?) على (\d+(?:\.\d+)?)\)', src)):
            xc = m.group(1)
            if xc not in oldp: continue
            pv, bv_ = float(m.group(3)), float(m.group(4))
            if abs(pv / bv_ - oldp[xc][0]) > 0.5 * 10 ** -len(m.group(2).split('.')[1]) + 0.002 * oldp[xc][0]: raise No('worked example (%s على %s) of %s does not reproduce the old multiple %s' % (m.group(3), m.group(4), xc, m.group(2)))
            npr = _npd[xc][3]
            if not isinstance(npr, (int, float)): continue
            if abs(npr / bv_ - _npd[xc][1]) > 0.6 * 10 ** -len(m.group(2).split('.')[1]) + 0.002 * _npd[xc][1]: raise No('worked example of %s: the new price %s over %s does not give the new multiple %s' % (xc, npr, m.group(4), _npd[xc][1]))
            _dp = len(m.group(3).split('.')[1]) if '.' in m.group(3) else 0
            nv = '%.*f' % (_dp, npr); edits.append((m.start(3), m.end(3), nv)); pspans.append((m.start(3), m.end(3))); rep.append((field, m.group(3), nv, 'peer price ' + xc))
        # peer close written as "(CODE) M (إقفال D P على ربح السهم E محوّل لسنة)": P is the peer's close, E its earnings per share; P follows the peer's new close (E stays). Checked against the old multiple first.
        for m in list(re.finditer(r'\(([A-Z][A-Z0-9]{2,5})\)\s*(\d+\.\d+)\s*\(إقفال \d+ [\u0621-\u064a]+ (\d+(?:\.\d+)?) على ربح السهم (\d+(?:\.\d+)?)', src)):
            xc = m.group(1)
            if xc not in oldp: continue
            pv, ev = float(m.group(3)), float(m.group(4))
            if abs(pv / ev - oldp[xc][0]) > 0.5 * 10 ** -len(m.group(2).split('.')[1]) + 0.002 * oldp[xc][0]: raise No('peer close (%s على %s) of %s does not reproduce the old multiple %s' % (m.group(3), m.group(4), xc, m.group(2)))
            npr = _npd[xc][3]
            if not isinstance(npr, (int, float)): continue
            if abs(npr / ev - _npd[xc][1]) > 0.6 * 10 ** -len(m.group(2).split('.')[1]) + 0.002 * _npd[xc][1]: raise No('peer close of %s: the new price %s over %s does not give the new multiple %s' % (xc, npr, m.group(4), _npd[xc][1]))
            _dp = len(m.group(3).split('.')[1]) if '.' in m.group(3) else 0
            nv = '%.*f' % (_dp, npr); edits.append((m.start(3), m.end(3), nv)); pspans.append((m.start(3), m.end(3))); rep.append((field, m.group(3), nv, 'peer close ' + xc))

        for m in re.finditer(r'(?<![A-Za-z])([A-Z][A-Z0-9]{2,5})\)?\s*:?\s*(\d+\.\d+)(?![\d])', src):
            c, v = m.group(1), m.group(2); dv = len(v.split('.')[1])
            pspans.append((m.start(), m.end()))
            if c in oldp and round(oldp[c][0], dv) == float(v):
                _nvv = oldp[c][1]; _d = next((d for d in range(max(dv, 2), 4) if round(_nvv, d) == round(_nvv, 3)), 3)
                nv = '%.*f' % (_d, _nvv); edits.append((m.start(2), m.end(2), nv)); rep.append((field, v, nv, 'peer ' + c))
            elif c == P['code'] and P.get('own_old') is not None and P.get('own_new') is not None and round(P['own_old'], dv) == float(v):
                # QA defect 2 (2 Dec): the card's OWN multiple printed in the peer list ("UNIP 1.507") follows its new price/base, code-adjacent only - the own value never enters the general peer map, so unmatched own-multiple mentions elsewhere stay untouched.
                _nvv = P['own_new']; _d = next((d for d in range(max(dv, 2), 4) if round(_nvv, d) == round(_nvv, 3)), 3)
                nv = '%.*f' % (_d, _nvv); edits.append((m.start(2), m.end(2), nv)); rep.append((field, v, nv, 'peer ' + c + ' (own)'))
        # alternative-base sentence: "... <base B> ... النطاق يبقى L لـ H" (or "L / M / H"): the limits are B x the band multiples.
        # B is the one earlier number in the sentence that reproduces every printed limit from the OLD band multiples (within the printed rounding).
        # No such B -> the sentence is left to the other rules; two different B fit -> skip the card.
        _bm = [mu[mk[w]] for w in ('low', 'base', 'high')]; _bn = [P['nb'][mk[w]] for w in ('low', 'base', 'high')]
        for m in list(re.finditer(r'(?:النطاق يبقى|النطاق على ده|والنطاق|النطاق)\s+(\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?)\s*/\s*|\s+(?:إلى|لـ)\s+)(\d+(?:\.\d+)?)', src)):
            if any(a_ <= m.start(1) < b_ for a_, b_ in pspans): continue
            toks = [(m.group(g), g) for g in (1, 2, 3) if m.group(g)]
            idx_ = (0, 1, 2) if len(toks) == 3 else (0, 2)
            if any(abs(float(t) - orr[w]) < 1e-9 for (t, g), w in zip(toks, [('low', 'base', 'high')[i] for i in idx_])): continue   # the card's own range: the other rules own it
            cands = {}
            for bm_ in re.finditer(r'(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])', src[max(0, m.start() - 260):m.start()]):
                bv = float(bm_.group(1))
                if bv <= 0: continue
                if all(abs(bv * _bm[i] - float(t)) <= max(0.5 * 10 ** -(len(t.split('.')[1]) if '.' in t else 0) + 1e-9, 0.002 * float(t)) for (t, g), i in zip(toks, idx_)): cands[bv] = 1
            if not cands: continue
            if len(cands) > 1: raise No('alternative-base sentence: several earlier numbers fit as the base (%s)' % sorted(cands))
            bv = list(cands)[0]
            for (t, g), i in zip(toks, idx_):
                d_ = len(t.split('.')[1]) if '.' in t else 0; nv = hup(bv * _bn[i], d_)   # the sentence's own printed base x the NEW multiple at full precision. The per-limit ratio this replaces (printed limit x new/old) carried the printed limit's rounding into the new leg: AIDC printed 3.15 x 1.1125/1.1225 = 3.1219 -> 3.12 while 2.81 x 1.1125 = 3.1261 -> 3.13, one piaster off on a number the reader multiplies himself (PP27, 9 Dec)
                edits.append((m.start(g), m.end(g), nv)); pspans.append((m.start(g), m.end(g))); rep.append((field, t, nv, 'alt-base %s (ratio)' % bv))
        # "... = B للسهم، والسعر عليها X مرة": X is price / B, so it follows the price. It must already be within 0.03 of price / B (else skip the card).
        for m in list(re.finditer(r'= (\d+(?:\.\d+)?) للسهم، والسعر عليها (\d+\.\d+) مرة', src)):
            bv = float(m.group(1)); xv = float(m.group(2))
            if bv <= 0 or abs(P['price'] / bv - xv) > 0.03: raise No('price multiple %s does not match price / %s' % (m.group(2), m.group(1)))
            nv = '%.2f' % (P['price'] / bv)
            edits.append((m.start(2), m.end(2), nv)); pspans.append((m.start(2), m.end(2))); rep.append((field, m.group(2), nv, 'price / alt base'))
        # "الرقم الأوسط ... على القيمة الدفترية B جنيه بيدي Y جنيه": Y is B x the median multiple. Checked against the old median first, else the card is skipped.
        for m in list(re.finditer(r'على (?:القيمة الدفترية|ربح السهم) (\d+(?:\.\d+)?) جنيه بيدي (\d+(?:\.\d+)?) جنيه', src)):
            bv, yv = float(m.group(1)), float(m.group(2)); dy = len(m.group(2).split('.')[1]) if '.' in m.group(2) else 0
            if abs(bv * _bm[1] - yv) > max(0.6 * 10 ** -dy, 0.002 * yv): raise No('"%s جنيه" does not reproduce from %s x the old median %s' % (m.group(2), m.group(1), _bm[1]))
            nv = hup(bv * _bn[1], dy); edits.append((m.start(2), m.end(2), nv)); pspans.append((m.start(2), m.end(2))); rep.append((field, m.group(2), nv, 'median x base'))
        # a peer written by a short Arabic name before its multiple ("موبكو 2.23، ..."): the name must sit inside exactly one peer's full name, and the printed number must be that peer's OLD multiple at the printed decimals; it becomes the peer's new multiple.
        _pfull = {x['code']: str(x.get('name') or '') for x in P['app']}
        for m in list(re.finditer(r'(?:^|[،:؛(]|\s)([\u0621-\u064a][\u0621-\u064a \-]{2,40}?)\s+(\d+\.\d+)(?![\d.])(?!\s*(?:مليون|مليار|ألف|جنيه))', src)):
            if inpeer_chk(m.start(2), pspans): continue
            nm_ = m.group(1).strip(); nm_ = nm_.split('،')[-1].strip(); t_ = m.group(2); dt_ = len(t_.split('.')[1])
            if len(nm_) < 4: continue
            own_ = [c_ for c_, fn_ in _pfull.items() if c_ in oldp and nm_ in fn_]
            if len(own_) != 1: continue
            c_ = own_[0]
            if abs(oldp[c_][0] - float(t_)) > 0.5 * 10 ** -dt_ + 1e-9: continue
            nvv = oldp[c_][1]; nv = '%.*f' % (dt_, nvv)
            edits.append((m.start(2), m.end(2), nv)); pspans.append((m.start(2), m.end(2))); rep.append((field, t_, nv, 'peer by name ' + c_))
        # exact computed band edges printed with more decimals than the JSON band (e.g. CCRS "من 1.6045 لـ 1.9215"): move to the exact new edges at the same printed precision (QA ruling 5). Only when the edge actually moved.
        _to, _tn = P.get('tri_old'), P.get('tri_new')
        if _to and _tn:
            for m in list(re.finditer(r'(?<![\d.,])(\d+\.\d+)(?![\d])', src)):
                if inpeer_chk(m.start(1), pspans): continue
                tok = m.group(1); v = float(tok); dt_ = len(tok.split('.')[1])
                for i, w in enumerate(('low', 'base', 'high')):
                    if dt_ <= dec(mu[mk[w]]): continue
                    if abs(mu[mk[w]] - v) <= 0.5 * 10 ** -dt_ + 1e-9: continue   # the stored band value printed with a trailing zero: the general pass owns it
                    if abs(_to[i] - _tn[i]) < 1e-12: continue
                    if abs(_to[i] - v) <= 0.5 * 10 ** -dt_ + 1e-9:
                        if any(round(o_, dt_) == v for o_, n_ in oldp.values()): raise No('number %s is both an exact band edge and a peer multiple' % tok)
                        nv = bandfmt(_tn[i], dt_)
                        if nv != tok:
                            edits.append((m.start(1), m.end(1), nv)); pspans.append((m.start(1), m.end(1))); rep.append((field, tok, nv, 'exact band edge ' + w + ' at printed precision'))
                        break
        def inpeer(st): return any(a <= st < b for a, b in pspans)
        for m in NUMR.finditer(src):
            if inpeer(m.start()): continue
            tok = m.group(0); v = float(tok); dt = len(tok.split('.')[1])
            pre = src[max(0, m.start() - 12):m.start()]; ctxw = src[max(0, m.start() - 25):m.end() + 25]
            if re.match(r'\s*(مليون|مليار|ألف|جنيه|دولار)', src[m.end():m.end() + 8]): continue   # an amount, not a multiple
            if src[m.end():m.end() + 1] == '%' and band_new(v, dt)[1] != ['width']: continue   # a percentage is not a band value (PP6, 22 Dec): ATQA's 'بحوالي 8.4%' sat within half a printed unit of the 8.45 high, so the band pass rewrote a correct percentage to the new high at one decimal and the card printed 8.5% on its second run. The width percentage is the one percentage that IS a tracked value and still moves.
            # A NUMBER THAT IS THIS FILE'S OWN MULTIPLE IS JUDGED AGAINST THIS FILE (main, 26 December 2026). The mapper is
            # called on two files' text with ONE file's multiples as the reference: the card's sentences are read against the
            # card's multiples, and then inputs.mult_source - which describes the INPUTS ROW's multiples - was read against the
            # card's too. NARE's card holds 1.7225 / 1.84 / 1.965 and its row holds 1.71 / 1.84 / 1.955; each sentence is right
            # about its own file, and the mapper compared the row's 1.71 to the card's 1.7225, found no match, saw that 1.71 is
            # also ELSH's peer multiple, and refused the card. Three cards (NARE, ODIN, TANM) were blamed for a defect in the
            # reading. The caller passes the row's own multiples here, with the values they are about to become, so a sentence
            # about its own file is rewritten from its own file and never attributed to a peer.
            if ownmult:   # named ownmult, not own: conv already rebinds a local 'own' to the list of peer codes below, and a parameter of that name is silently overwritten by it after the first number
                _oh = [(abs(o_ - v), n_) for o_, n_ in ownmult if abs(o_ - v) <= 0.5 * 10 ** -dt + 1e-9]
                if _oh:
                    nv = bandfmt(sorted(_oh)[0][1], dt)
                    if nv != tok:
                        edits.append((m.start(), m.end(), nv)); pspans.append((m.start(), m.end())); rep.append((field, tok, nv, 'this file\'s own multiple'))
                    continue
            hit, kinds, exact = band_new(v, dt)
            if hit is not None and dt >= 2 and pb.get('code') not in GUARD_EXEMPT:   # the same printed number is a band value and a peer's value: they must move to the same new number, else the card is skipped
                _pn = {round(n_, dt) for o_, n_ in oldp.values() if round(o_, dt) == v}
                if _pn and round(hit, dt) not in _pn:
                    _near = src[max(0, m.start() - 60):m.end() + 60]
                    _named = [c_ for c_, (o_, n_) in oldp.items() if round(o_, dt) == v and (re.search(r'(?<![A-Za-z0-9])' + re.escape(str(c_)) + r'(?![A-Za-z0-9])', _near) or any(len(part.strip()) >= 4 and part.strip() in _near for part in str(_pfull.get(c_) or '').split('،')))]
                    if len(_named) == 1:
                        nvv = oldp[_named[0]][1]; nv = bandfmt(nvv, dt)
                        if nv != tok:
                            edits.append((m.start(), m.end(), nv)); pspans.append((m.start(), m.end())); rep.append((field, tok, nv, 'dual-meaning resolved to peer ' + str(_named[0]) + ' (peer code/name printed nearby)'))
                        continue
                    if not _named and CUE.search(ctxw):
                        rep.append((field, tok, 'band', 'dual-meaning resolved to band: no peer of that value named nearby'))
                    else:
                        raise No('number %s is both a band value and a peer multiple with different new values' % tok)
            if hit is not None and dt < 2 and pb.get('code') not in GUARD_EXEMPT:
                _pn = {round(n_, dt) for o_, n_ in oldp.values() if abs(o_ - v) <= 0.5 * 10 ** -dt + 1e-9}
                if _pn and round(hit, dt) not in _pn:
                    _near = src[max(0, m.start() - 120):m.end() + 120]
                    _named = [c_ for c_, (o_, n_) in oldp.items() if abs(o_ - v) <= 0.5 * 10 ** -dt + 1e-9 and (re.search(r'(?<![A-Za-z0-9])' + re.escape(str(c_)) + r'(?![A-Za-z0-9])', _near) or any(len(part.strip()) >= 4 and part.strip() in _near for part in str(_pfull.get(c_) or '').split('\u060c')))]
                    if len(_named) == 1:
                        nvv = oldp[_named[0]][1]; nv = bandfmt(nvv, dt)
                        if nv != tok:
                            edits.append((m.start(), m.end(), nv)); pspans.append((m.start(), m.end())); rep.append((field, tok, nv, 'low-precision peer print resolved to peer ' + str(_named[0]) + ' (peer code/name printed nearby), not the band edge'))
                        continue
            if hit is None:
                # A NUMBER THAT IS THE ROW'S OWN MULTIPLE IS A BAND MULTIPLE, WHATEVER PEER HAPPENS TO SHARE ITS VALUE (main,
                # 26 December 2026). Without this, a quartile that coincides with one peer's own multiple was read as "a peer
                # multiple in the text without its code" - NARE's q1 1.71 is also ELSH's multiple, and the message sent a
                # careful person to fix eighteen sentences that were fine. The row's own multiples are checked first because
                # they are the row's subject; a peer is the fallback, not the default.
                if any(isinstance(mu.get(mk[w]), (int, float)) and abs(v - float(mu[mk[w]])) <= 0.5 * 10 ** -dt + 1e-9
                       for w in ('low', 'base', 'high')):
                    continue
                if dt >= 2 and any(round(o, dt) == v for o, _ in oldp.values()) and re.search(r'[\u0600-\u06ff]', ctxw) and (CUE.search(ctxw) or _nuniq(src) >= 2):
                    # a peer multiple written without its code: it is that peer's only if exactly one peer has that old value AND the text reads as a list of peer
                    # multiples (the number is followed by مرة, or at least two numbers in the text each match a different peer). Anything else: skip the card.
                    own = [c_ for c_, (o_, n_) in oldp.items() if round(o_, dt) == v]
                    if len(own) != 1 and not CUE.search(ctxw): continue   # no cue and no single owner: not a peer-multiple context we can tell
                    def _uniq(t_): return len([c_ for c_, (o_, n_) in oldp.items() if round(o_, len(t_.split('.')[1])) == float(t_)]) == 1
                    listy = re.match(r'\s*مرة', src[m.end():m.end() + 6]) or len({c_ for t_ in NUMR.findall(src) if _uniq(t_) for c_, (o_, n_) in oldp.items() if round(o_, len(t_.split('.')[1])) == float(t_)}) >= 2
                    if len(own) != 1 or not listy or re.search(r'(السعر|سعر|بسعر|الإقفال|إقفال|للسهم|جنيه للسهم|بيساوي|يساوي|يعني)\s*$', pre): raise No('number %s matches one peer and the sentence does not read as a list of peer multiples, so it cannot be attributed to exactly one peer' % tok)
                    nvv = oldp[own[0]][1]; d_ = dt if round(nvv, dt) == nvv else max(dt, min(dec(nvv), 4)); nv = '%.*f' % (d_, nvv)
                    edits.append((m.start(), m.end(), nv)); rep.append((field, tok, nv, 'peer value ' + own[0]))
                continue
            if re.search(r'(السعر|سعر|بسعر|الإقفال|إقفال|للسهم|جنيه للسهم|بيساوي|يساوي|يعني)\s*$', pre): continue   # a price or a price-multiple, not a band value
            if not CUE.search(ctxw):
                _pc = re.search(r'\(([A-Z][A-Z0-9]{2,5})\)\s*$', pre)
                _own = bool(_pc and _pc.group(1) in oldp)   # "(CODE) number": a peer print, owned by the peer pass (MCRO: CPCI's print equals the new band high)
                if not _own:
                    for c_ in oldp:
                        for _part in str(_pfull.get(c_) or '').split('\u060c'):
                            _part = _part.strip()
                            if len(_part) >= 4 and pre.rstrip().endswith(_part): _own = True
                if not _own:
                    _byn = [c_ for c_, (o_, n_) in oldp.items() if round(o_, dt) == v or round(n_, dt) == v]
                    if len(_byn) == 1 and re.search(r'\u0628\u064a\u0646\s+\d+(?:\.\d+)?\s+\u0648\s*$', pre): _own = True   # a "between X and Y" bound that is exactly one peer's multiple (MCRO)
                if not _own:
                    _eqpeers = [c_ for c_, (o_, n_) in oldp.items() if round(o_, dt) == v and hit is not None and round(n_, dt) == round(hit, dt)]
                    _nearwin = src[max(0, m.start() - 60):m.end() + 60]
                    _codenamed = [c_ for c_ in _eqpeers if re.search(r'(?<![A-Za-z0-9])' + re.escape(str(c_)) + r'(?![A-Za-z0-9])', _nearwin)]
                    if len(_codenamed) == 1:
                        # UNIP case (QA ruling, 2 Dec): the new value is simultaneously the band's new base
                        # (MEPA is the median peer of UNIP's 3-company quartile-midpoint band, so UNIP's new
                        # band base 3.803 IS MEPA's new multiple) and MEPA's printed peer multiple. With
                        # band-new == peer-new, a sentence naming exactly one peer of the old value by code
                        # within 60 chars is a peer print, not a band context: resolve to the peer's new value.
                        _pcode = _codenamed[0]; _pnewv = bandfmt(oldp[_pcode][1], dt)
                        if _pnewv != tok:
                            edits.append((m.start(), m.end(), _pnewv)); pspans.append((m.start(), m.end()))
                            rep.append((field, tok, _pnewv, 'dual-meaning equal-new-values resolved to peer ' + str(_pcode) + ' (peer code printed nearby)'))
                        continue
                    raise No('number %s equals a band value but its context is not a band context' % tok)
                # owned: fall through to the band edit; the dual-meaning check above already proved band-new == peer-new
            nv = ('%.1f' % hit) if 'width' in kinds else (hup(exact, max(dt, CDP) if any(k.startswith('range_') for k in kinds) and round(hit, dt) != hit else dt) if any(k.startswith('range_') for k in kinds) else bandfmt(exact, dt)); edits.append((m.start(), m.end(), nv)); rep.append((field, tok, nv, '/'.join(kinds)))
        out = src
        for a_, b_, nv in sorted(edits, reverse=True): out = out[:a_] + nv + out[b_:]
        if edits and P['old_dates']:
            for od in sorted(P['old_dates']):
                for fmt_ in (lambda d: '%d %s %d' % (int(d[8:]), MONTHS[int(d[5:7]) - 1], int(d[:4])), lambda d: '%d %s' % (int(d[8:]), MONTHS[int(d[5:7]) - 1])):
                    a_old = fmt_(od)
                    if a_old in out:
                        if P['mixed']:
                            # approved wording (option B): the header date becomes the new date, and each peer still on an older date gets "(سعر D)" after its multiple, written "(CODE) number" or "name number" (QA ruling 2).
                            _str = {x[0]: x[2] for x in P['newp'] if x[2] != P['as_of']}
                            _byp = {x[0]: x[1] for x in P['newp']}
                            for c_, d_ in _str.items():
                                # UNIP case (QA ruling, 2 Dec): a peer already carrying its marker card-level (P['labelled']),
                                # or whose multiple is not printed in this field at all, needs no marker here - the date being
                                # moved belongs to a peer that moved (e.g. MEPA's print date in lines_ar[2]; MEGM's own marker
                                # lives in lines_ar[1]). The card-level pass below still labels any peer this misses.
                                # UNIP case (QA ruling, 2 Dec): a peer already carrying its marker card-level (P['labelled']),
                                # or whose multiple is not printed in this field at all, needs no marker here - the date being
                                # moved in this field belongs to a peer that moved (e.g. MEPA's print date in lines_ar[2];
                                # MEGM's own marker lives in lines_ar[1]). The card-level pass below still labels what applies.
                                if c_ in P['labelled']: continue
                                out, _fd, _al = _peer_label(out, c_, d_, P['names'], _byp.get(c_))
                                if not _fd:
                                    _mult = _byp.get(c_)
                                    _infield = isinstance(_mult, (int, float)) and any(abs(float(_t_.group(0)) - _mult) <= 0.5 * 10 ** -(len(_t_.group(0).split('.')[1]) if '.' in _t_.group(0) else 0) + 1e-9 for _t_ in re.finditer(r'\d+(?:\.\d+)?', out))
                                    if not _infield: continue
                                    raise No('a peer date (%s) is written in the text and the peers now carry different dates' % a_old)
                                P['labelled'].add(c_)
                            def _rep(mm_):
                                return mm_.group(0) if out[max(0, mm_.start() - 5):mm_.start()] == '(سعر ' else fmt_(P['as_of'])
                            _before = out
                            out = re.sub(re.escape(a_old), _rep, out) if od not in _str.values() or True else out
                            if out != _before: rep.append((field, a_old, fmt_(P['as_of']), 'date (mixed, annotated)'))
                            continue
                        out = out.replace(a_old, fmt_(P['as_of'])); rep.append((field, a_old, fmt_(P['as_of']), 'date'))
        if edits and any(r_[1] != r_[2] for r_ in rep) and P['mixed']:   # real edits only (card level): an idempotent re-run of a shipped card must not gain markers
            # option B when the old date is not written in this field (QA ruling 2): a peer still on an older date under the new heading still carries "(سعر D)" after its printed multiple.
            for c_, d_ in {x[0]: x[2] for x in P['newp'] if x[2] != P['as_of']}.items():
                if c_ in P['labelled']: continue
                out, _fd, _al = _peer_label(out, c_, d_, P['names'], {x[0]: x[1] for x in P['newp']}.get(c_))
                if _fd:
                    P['labelled'].add(c_)
                    if not _al: rep.append((field, str(c_), '(سعر %d %s %d)' % (int(d_[8:]), MONTHS[int(d_[5:7]) - 1], int(d_[:4])), 'date (mixed, peer marker)'))
        out = re.sub(r'(quartile convention.*?\(q3 )\d+\.\d+(\))', lambda m: m.group(1) + shortest(P['nb'][mk['high']], 2) + m.group(2), out)   # the caveat names the upper quartile: always the current one
        def thnum(t, field):
            # QA ruling: threshold moves print half-up on the exact value (Decimal hup), never float formatting
            nonlocal out
            v = float(t); _dp = len(t.split('.')[1]) if '.' in t else 0
            for w in ('low', 'base', 'high'):
                # The threshold is printed at its own precision, the range is stored at the card's: a 259.0 threshold against a 258.95 edge IS that
                # edge, and the exact test missed it on the second run and sent a threshold that had not moved into the alternative-base branch, which
                # printed 258.9 (PP6, 22 Dec). Match at the threshold's printed precision and print the new edge at the same precision.
                if abs(orr[w] - v) < 1e-9 or abs(orr[w] - v) <= 0.5 * 10 ** -_dp + 1e-9: return hup(nr[w], _dp)
            _om = {w: P['pb']['multiples'].get(mk[w]) for w in ('low', 'base', 'high')}
            _nums = [float(q) for q in re.findall(r'(?<![\d.])(\d+\.\d+)(?![\d.])', src)]
            _anums = [(float(q.group(1)), len(q.group(1).split('.')[1])) for q in re.finditer(r'(?<![\d.])(\d+\.\d+)(?![\d.])', P.get('_alltext') or src)]
            # a threshold equal to an old band multiple moves with the band
            for w in ('low', 'base', 'high'):
                if _om[w] is not None and abs(_om[w] - v) < 1e-9:
                    rep.append((field, t, hup(P['nb'][mk[w]], _dp), 'threshold = band ' + w))
                    return hup(P['nb'][mk[w]], _dp)
            # a threshold that is alt-base x an old band edge moves with the band. Anchor: the alt range legs or a matching printed base appear in the card. A printed leg owned by a peer aborts the move (QA ruling 2); owned legs move together.
            # The new leg is the base x the new edge, the same arithmetic the alternative-base sentence uses since PP27. The quotient threshold / old edge this replaces (QA ruling 1) carries the printed threshold's rounding into every leg it moves: OLFI prints 2.06 x 6.93 / 11.98 / 13.53 = 14.28 / 24.68 / 27.87, while 14.28 / 6.93 = 2.0606 and 2.0606 x 11.98 = 24.69, which is not the number the card prints next to it.
            # Pick the edge by how much of the card the fit explains, not by loop order (PP34, 22 Dec): ADCI's threshold 159.14 is the
            # HIGH edge of its alternative base (9.40 x 16.93) with both legs printed beside it, but the BASE edge was tried first, where
            # 159.14 / 13.71 = 11.6076 lands within a printed unit of a number elsewhere in the card: the card was repriced to
            # 9.40 x 14.55 = 168.89 and the reader got a threshold that is not the edge printed next to it. A fit that explains the
            # printed legs outranks one that only finds a lookalike base, and a fit anchored on a number the card labels as a base
            # (ربح السهم / قيمة دفترية) outranks one that is not. Two fits of the same rank that disagree -> skip the card.
            def _cands_for(val, om=None):
                """Every alternative base this threshold could be read against, with what each fit explains. No side effects."""
                _out = []
                _omv = om or _om
                for _i2, w in enumerate(('low', 'base', 'high')):
                    if not _omv[w]: continue
                    alt = val / _omv[w]
                    _legs = {w2: alt * _omv[w2] for w2 in ('low', 'base', 'high') if w2 != w and _omv[w2]}
                    _range_printed = bool(_legs) and all(any(abs(num - lv) <= 0.5 * 10 ** -nd + 1e-9 for num, nd in _anums) for lv in _legs.values())   # tight: half a printed unit of a number actually printed
                    _base_printed = any(abs(num - alt) <= 0.5 * 10 ** -nd + 1e-9 for num, nd in _anums)
                    if not (_range_printed or _base_printed): continue
                    _leghits = []
                    _abort = False
                    for w2, lv in _legs.items():
                        for mm_ in re.finditer(r'(?<![\d.,])(\d+\.\d+)(?![\d])', src):
                            tv = float(mm_.group(1)); dt2 = len(mm_.group(1).split('.')[1])
                            if abs(tv - lv) > 0.5 * 10 ** -dt2 + 1e-9: continue
                            if any(a <= mm_.start(1) < b for a, b in pspans): continue   # owned by an earlier rule
                            if any(round(o_, dt2) == tv for o_, n_ in oldp.values()): _abort = True   # the leg prints as a peer's multiple: not ours (QA ruling 2)
                            elif not any(h[0] == mm_.group(1) for h in _leghits): _leghits.append((mm_.group(1), w2, dt2))
                    _btxt = P.get('_alltext') or src
                    _bcan = []
                    for _m in re.finditer(r'(?:ربح السهم|ربح سهم|قيمة دفترية|القيمة الدفترية|للسهم)\s*\(?\s*(\d+(?:\.\d+)?)', _btxt):
                        _tk = _m.group(1); _bcan.append((float(_tk), len(_tk.split('.')[1]) if '.' in _tk else 0))
                    _bc = [(num, nd) for num, nd in _bcan if abs(num - alt) <= 0.5 * 10 ** -nd + 1e-9]
                    _bs = min(_bc, key=lambda c: abs(c[0] - alt))[0] if _bc else alt
                    _out.append({'i': _i2, 'w': w, 'alt': alt, 'hits': _leghits, 'abort': _abort, 'bs': _bs, 'dp': _dp,
                                 'rank': (1 if _range_printed else 0, 1 if _bc else 0), 'res': hup(_bs * P['nb'][mk[w]], _dp)})
                return _out
            def _pick(val):
                _ok = [c for c in _cands_for(val) if not c['abort']]
                if not _ok: return None
                _b = max(_ok, key=lambda c: (c['rank'], -c['i']))
                if len({c['res'] for c in _ok if c['rank'] == _b['rank']}) > 1:
                    raise No('threshold %s fits two alternative bases of the same rank' % (val,))
                return _b
            # A threshold may only move to a value that does not move again (PP6, 22 Dec). EDFM's 274.0 is not an edge of the range printed in its
            # own sentence (210.4 .. 280.7): read as base x the median it becomes 259.0, and 259.0 read against the high edge becomes 258.9, so the
            # card printed a different number on every run. A move that is not a fixed point of the same arithmetic is refused and the number is left
            # as it was, which is the same outcome on every run. ADCI's 159.14 is already the printed high edge, so it is a fixed point and stands.
            _p1 = _pick(v)
            if _p1 is not None:
                # The next run reads the card this one writes: the multiples are then the NEW ones, so the same number is read against them. A move
                # that would read as a different number there is not a move, it is a drift, and the card would print something else every night.
                _om_next = {w: P['nb'][mk[w]] for w in ('low', 'base', 'high')}
                _ok2 = [c for c in _cands_for(float(_p1['res']), om=_om_next) if not c['abort']]
                _p2 = None
                if _ok2:
                    _b2 = max(_ok2, key=lambda c: (c['rank'], -c['i']))
                    if len({c['res'] for c in _ok2 if c['rank'] == _b2['rank']}) > 1: raise No('threshold %s fits two alternative bases of the same rank on the next run' % (_p1['res'],))
                    _p2 = _b2
                if _p2 is not None and _p2['res'] != _p1['res']:
                    rep.append((field, t, t, 'threshold left alone: %s would read as %s on the next run' % (_p1['res'], _p2['res'])))
                    return t
                w = _p1['w']; _bs = _p1['bs']
                for tok2, w2, dt2 in _p1['hits']:
                    nv2 = hup(_bs * P['nb'][mk[w2]], dt2)
                    if tok2 == nv2: continue
                    _pat = r'(?<![\d.,])' + re.escape(tok2) + r'(?![\d])'
                    if len(re.findall(_pat, out)) != 1: raise No('alt-base leg %s is not unique in its field' % tok2)
                    out = re.sub(_pat, lambda _: nv2, out, count=1)
                    rep.append((field, tok2, nv2, 'alt-base leg ' + w2 + ' (moves with threshold ' + t + ')'))
                rep.append((field, t, _p1['res'], 'threshold = alt-base x band ' + w + (' (base %s)' % _bs if _bs != _p1['alt'] else ' (quotient)')))
                return _p1['res']
            # a threshold that is the high edge of a coverage-sensitivity range (base x a multiple printed in the same text, not from the repriced peers) does not move
            if any(abs(P['base'] * float(m_) - v) <= 0.006 + 0.0005 * v for m_ in re.findall(r'(?<![\d.])(\d+\.\d)(?![\d.])', src)): return t
            # a threshold tied to a non-reprinted reference set (coverage group or an independently described panel) does not move
            if 'تغطية' in src and any(abs(b_ * m_ - v) <= 0.006 + 0.0005 * v for b_ in _nums for m_ in (8.9, 13.7, 20.0)): return t
            if any(abs(b_ - v) < 0.005 + 0.0005 * v for b_ in _nums for m_ in (8.9, 13.7, 20.0) if abs(m_ - v) < 1e-9) or ('تغطية' in src and any(abs(m_ - v) < 1e-9 for m_ in (8.9, 13.7, 20.0))): return t
            _mr = re.search(r'النطاق يبقى (\d+(?:\.\d+)?) لـ (\d+(?:\.\d+)?)', src)
            if _mr and abs(float(_mr.group(2)) - v) < 0.005 + 0.0005 * v: return t
            raise No('condition threshold %s is not a range edge' % t)
        for i, mm in enumerate(mask):
            h = re.match(r'\{\{if:([^}]*)\}\}', mm)
            if h:
                mm = '{{if:' + re.sub(r'((?:gt|lt|ge|le):)(\d+(?:\.\d+)?)', lambda x: x.group(1) + thnum(x.group(2), field), h.group(1)) + '}}'
            else:
                pv = re.match(r'\{(\w+):(\d+):(\d+(?:\.\d+)?)\}$', mm)
                if pv:
                    try: mm = '{%s:%s:%s}' % (pv.group(1), pv.group(2), thnum(pv.group(3), field))
                    except No: pass   # not a threshold placeholder: restore unchanged (current behaviour)
            out = out.replace('\x00%d\x00' % i, mm)
        return out
    return conv, rep


def _peer_label(out, code_, date_, names, mult):
    # option B marker (QA ruling 2): a peer still on an older date gets "(سعر D)" right after its printed multiple, written "(CODE) number" or "name number". The number must match the peer's multiple within half a printed unit. Returns (out, found, already_labelled).
    _full = '%d %s %d' % (int(date_[8:]), MONTHS[int(date_[5:7]) - 1], int(date_[:4]))
    _pats = [r'(\(' + re.escape(str(code_)) + r'\)\s*\d+(?:\.\d+)?)']
    _nm = str(names.get(code_) or '')
    if len(_nm) >= 4: _pats.append(r'(' + re.escape(_nm) + r'\s+\d+(?:\.\d+)?)')
    _pats.append(r'(?<![A-Za-z0-9])(' + re.escape(str(code_)) + r'\s+\d+(?:\.\d+)?)(?!\d|\.\d)')   # bare-code list like OBRI 2.37 (NARE); same marker wording
    def _numok(m_):
        _n = re.search(r'\d+(?:\.\d+)?', m_.group(1))
        if not _n or not isinstance(mult, (int, float)): return False
        _t = _n.group(0); _dp = len(_t.split('.')[1]) if '.' in _t else 0
        return abs(float(_t) - mult) <= 0.5 * 10 ** -_dp + 1e-9
    for _p in _pats:
        if any(_numok(m_) for m_ in re.finditer(_p + r'\s*\(سعر ', out)): return out, True, True
    for _p in _pats:
        _ms = [m_ for m_ in re.finditer(_p, out) if _numok(m_)]
        if _ms: return re.sub(_p, lambda mm_: mm_.group(1) + ' (سعر ' + _full + ')' if _numok(mm_) else mm_.group(1), out, count=1), True, False
    return out, False, False


def conv_basis_en(P, text, rep):
    # English provenance string ("P/E, TTM EPS ..., q1 a / median b / q3 c; ... band x/y/z, price p% above"): update the numbers that have a known role - quartiles next to their labels, peer multiples next to their codes, the run-rate band (EPS x quartile), and the price-vs-band pct. A number with no known role stays; a role whose value did not move is not rewritten.
    mk, mu, nb = P['mk'], P['mu'], P['nb']
    _byp = {x[0]: x[1] for x in P['newp']}
    oldp = {p['code']: (mv(p, P['key']), _byp.get(p['code'])) for p in P['app']}
    edits = []
    claimed = []
    def _dp(t_): return len(t_.split('.')[1]) if '.' in t_ else 0
    mb = re.search(r'\bband (\d+\.\d+)/(\d+\.\d+)/(\d+\.\d+)', text)
    me = None
    if mb:
        for _cand in re.finditer(r'\bEPS (\d+\.\d+)\b', text):
            _e = float(_cand.group(1))
            if all(abs(float(mb.group(i + 1)) - _e * mu[mk[w]]) <= 0.5 * 10 ** -len(mb.group(i + 1).split('.')[1]) + 1e-9 for i, w in enumerate(('low', 'base', 'high'))):
                me = _cand; break
    if me and mb:
        e = float(me.group(1)); ok = True; vals = []
        for i, w in enumerate(('low', 'base', 'high')):
            t_ = mb.group(i + 1); d_ = _dp(t_)
            if abs(nb[mk[w]] - mu[mk[w]]) < 1e-12: ok = False; break
            if abs(float(t_) - e * mu[mk[w]]) > 0.5 * 10 ** -d_ + 1e-9: ok = False; break
            vals.append((mb.start(i + 1), mb.end(i + 1), t_, hup(e * nb[mk[w]], d_)))
        if ok:
            for a_, b_, t_, nv in vals:
                if nv != t_:
                    edits.append((a_, b_, nv)); claimed.append((a_, b_)); rep.append(('basis', t_, nv, 'basis run-rate band edge (printed EPS x new quartile)'))
            mpct = re.search(r'\bprice (\d+\.\d+)% (above|below)\b', text)
            if mpct:
                edge = e * nb[mk['high' if mpct.group(2) == 'above' else 'low']]
                nv = hup(abs(P['price'] / edge - 1) * 100, 1)
                if nv != mpct.group(1):
                    edits.append((mpct.start(1), mpct.end(1), nv)); claimed.append((mpct.start(1), mpct.end(1))); rep.append(('basis', mpct.group(1), nv, 'basis price-vs-band pct recomputed on the new edge'))
    for m in list(re.finditer(r'(?<![\d.,])(\d+\.\d+)(?![\d])', text)):
        if any(a <= m.start(1) < b for a, b in claimed): continue
        t_ = m.group(1); v_ = float(t_); d_ = _dp(t_)
        pre = text[max(0, m.start() - 30):m.start()]
        qm = re.search(r'(?i)(q1|median|q3|min|max)\s*$', pre)
        if qm:
            w = {'q1': 'low', 'min': 'low', 'median': 'base', 'q3': 'high', 'max': 'high'}[qm.group(1).lower()]
            if abs(nb[mk[w]] - mu[mk[w]]) < 1e-12: continue
            if abs(v_ - mu[mk[w]]) > 0.5 * 10 ** -d_ + 1e-9: continue
            nv = json.dumps(nb[mk[w]])
            if nv != t_:
                edits.append((m.start(1), m.end(1), nv)); rep.append(('basis', t_, nv, 'basis quartile ' + w + ' (JSON print form)'))
            continue
        pm = re.search(r'\(?\s*([A-Z][A-Z0-9]{2,4})\s*$', pre)
        if pm and pm.group(1) in oldp:
            c_ = pm.group(1); o_, n_ = oldp[c_]
            if n_ is None or abs(n_ - o_) < 1e-12: continue
            if abs(o_ - v_) > 0.5 * 10 ** -d_ + 1e-9: continue
            nv = bandfmt(n_, d_)
            if nv != t_:
                edits.append((m.start(1), m.end(1), nv)); rep.append(('basis', t_, nv, 'basis peer ' + c_ + ' multiple'))
            continue
    for a_, b_, nv in sorted(edits, key=lambda x: -x[0]):
        text = text[:a_] + nv + text[b_:]
    return text


def apply_text(P, conv, tR, tpl_on=True, rep=None):
    pb = P['pb']
    def walk(o, path):
        if isinstance(o, str): return conv(o, path)
        if isinstance(o, list): return [walk(x, path) for x in o]
        if isinstance(o, dict): return {k: (v if k in SKIPK else walk(v, path + '.' + k)) for k, v in o.items()}
        return o
    for k in list(pb.keys()):
        if k == 'basis' and isinstance(pb[k], str):
            if re.search(r'[\u0600-\u06ff]', pb[k]): pb[k] = walk(pb[k], k); continue
            pb[k] = conv_basis_en(P, pb[k], rep); continue
        if k in SKIPK or k in ('range', 'price', 'price_marker', 'width_pct'): continue
        if k == 'sources': continue
        pb[k] = walk(pb[k], k)
    if tR and tR.get('fields'):
        for k, v in tR['fields'].items(): tR['fields'][k] = walk(v, 'tpl.' + k)
        # a price multiple printed as a literal next to a price slot goes stale with the next price: make it a slot (P/B cards with a recorded book value)
        if P['key'] == 'pb' and (tR.get('bases') or {}).get('bvps_base'):
            _pat = re.compile(r'(\{price:\d\}\s*يعني حوالي )\d+\.\d+( على القيمة الدفترية)'); _n = [0]
            def _fx(o):
                if isinstance(o, str): return _pat.sub(lambda m: (_n.__setitem__(0, _n[0] + 1), m.group(1) + '{pb:2}' + m.group(2))[1], o)
                if isinstance(o, list): return [_fx(x) for x in o]
                return o
            for k, v in tR['fields'].items(): tR['fields'][k] = _fx(v)
            if _n[0]: tR['slots_used']['pb'] = tR['slots_used'].get('pb', 0) + _n[0]


def resort(P, text_before, text_after):
    return True


def inpeer_chk(st, spans): return any(a <= st < b for a, b in spans)


def run(root, dry=False, survey=False):
    P = lambda *a: os.path.join(root, *a)
    inp_top, fi = load(P('fairvalue/inputs.json')); rng, fr = load(P('fairvalue/ranges.json')); tpl, ft = load(P('fairvalue/card_templates.json'))
    idx = json.load(open(P('store/index.json'), encoding='utf-8'))['rows']
    bvp_path = P(BVPS_FILE)
    bv = json.load(open(bvp_path, encoding='utf-8')) if os.path.exists(bvp_path) else {'schema': 1, 'contract': 'Frozen factor of each peer (book value per share for P/B cards, earnings per share for P/E cards). Never changes with the price.', 'rows': {}}
    codes = json.load(open(P(CODES_FILE), encoding='utf-8'))['codes'] if os.path.exists(P(CODES_FILE)) else ['MASR']
    SBASE.clear(); SBASE.update(json.load(open(P(CODES_FILE), encoding='utf-8')).get('sentence_base_old', {}) if os.path.exists(P(CODES_FILE)) else {})   # codes whose sensitivity sentences were printed on an older EPS than the card base (one-time correction)
    GUARD_EXEMPT.clear(); GUARD_EXEMPT.update(json.load(open(P(CODES_FILE), encoding='utf-8')).get('guard_exempt', []) if os.path.exists(P(CODES_FILE)) else [])   # cards enabled before the collision guard existed (their text was reviewed)
    if survey:
        import glob
        codes = [os.path.basename(f)[:-5] for f in sorted(glob.glob(P('studies_rest/studies_rest/pb/*.json')))]
    _nmf = os.path.join(root, 'fairvalue/peer_name_map.json')
    _names = {k: v['code'] for k, v in json.load(open(_nmf, encoding='utf-8'))['names'].items()} if os.path.exists(_nmf) else {}
    ctx = {'inp': inp_top['rows'], 'rng': rng, 'idx': idx, 'bv': bv, 'names': _names}
    out = {}; updated = False; bv_before = json.dumps(bv, sort_keys=True)
    for code in codes:
        tR_orig = None
        try:
            bvc = json.loads(json.dumps(bv['rows'].get(code) or {}))
            Pl = plan(root, code, ctx)
            tR = tpl['rows'].get(code)
            tR_orig = json.loads(json.dumps(tR, ensure_ascii=False)) if tR is not None else None
            Pl['_alltext'] = json.dumps(tR or {}, ensure_ascii=False) + json.dumps({k: (Pl['pb'] or {}).get(k) for k in ('headline_ar', 'method_ar', 'lines_ar', 'confidence_ar')}, ensure_ascii=False)  # card-level number pool: the alt range may print in another field (MILS)
            conv, rep = mapper(Pl)
            pb = Pl['pb']; rR, iR, newp, nr, nb, mk = Pl['rR'], Pl['iR'], Pl['newp'], Pl['nr'], Pl['nb'], Pl['mk']
            rR_orig = json.loads(json.dumps(rR, ensure_ascii=False)); iR_orig = json.loads(json.dumps(iR, ensure_ascii=False))
            before = {'mult': dict((w, pb['multiples'][mk[w]]) for w in ('low', 'base', 'high')), 'range': dict(pb['range']), 'as_of': pb.get('as_of'), 'marker': pb.get('price_marker'), 'peers': {p['code']: [mv(p, Pl['key']), p.get('date')] for p in Pl['app']}}
            dates = {}
            for x in newp: dates[x[2]] = dates.get(x[2], 0) + 1
            as_of = max(dates); old_asof = pb.get('as_of'); oldp_dates = {p.get('date') for p in Pl['app']}
            # text first (uses old values), then structure
            apply_text(Pl, conv, tR, rep=rep)
            if Pl['mixed'] and any(s[1] != s[2] for s in rep):   # only a card being repriced now must label its older-date peers; an idempotent re-run keeps the shipped (already reviewed) text
                _pool = json.dumps(tR or {}, ensure_ascii=False) + json.dumps({k: (Pl['pb'] or {}).get(k) for k in ('headline_ar', 'method_ar', 'lines_ar', 'confidence_ar')}, ensure_ascii=False)
                _miss = []
                for x in newp:
                    if x[2] == as_of or x[0] in Pl['labelled']: continue
                    _id = str(x[0]).lstrip('~'); _nm = str((Pl['names'] or {}).get(x[0]) or '')
                    if re.search(r'(?<![A-Za-z0-9~])' + re.escape(_id) + r'(?![A-Za-z0-9])', _pool) or (len(_nm) >= 4 and _nm in _pool): _miss.append(_id)
                if _miss: raise No('mixed dates but no (سعر D) marker fits peer(s) %s' % ','.join(_miss))
            def _regen_sentence(text):
                """The sentence rebuilt from the numbers this run computed, or None when it has no shape."""
                got = MULTS.classify(text)
                if not got:
                    return None, None
                sid, segs = got
                vals = {'low': nb[mk['low']], 'base': nb[mk['base']], 'high': nb[mk['high']]}
                if any(sg[0] == 'n' for sg in segs) and Pl['app']:
                    vals['n'] = len(Pl['app'])   # the peer count the sentence names is the set it is applied to
                if any(sg[0] == 'bv' for sg in segs) and isinstance(Pl.get('base'), (int, float)):
                    vals['bv'] = Pl['base']
                return MULTS.render(segs, vals), sid

            def _count_present(text):
                _om = iR.get('mult') if isinstance(iR.get('mult'), dict) else {}
                _oml = [(_om[w], nb[mk[w]]) for w in ('low', 'base', 'high') if isinstance(_om.get(w), (int, float))]
                return sum(1 for o_, _n in _oml if any(abs(float(t_) - o_) <= 0.5 * 10 ** -len(t_.split('.')[1]) + 1e-9
                                                       for t_ in NUMR.findall(text)))

            # THE SENTENCE ABOUT THE MULTIPLES IS GENERATED, NOT PATCHED (main, 26 December 2026). It used to be mapped
            # number by number against the card's multiples, which is how 43 of 46 sentences came to describe multiples
            # their row no longer stored - and how three cards came to be refused for a defect in the reading. It is now
            # regenerated from the same nb that goes into the card's multiples and the row's mult, through the shape that
            # says which number is which (mult_sentence.py). The prose - the sector phrase, the inline peer list, the
            # coverage note - is kept byte for byte; only the roles the computation owns move.
            # It is written to EVERY place that prints it: the row's mult_source and the card's labels are the same
            # sentence, and a generator that fills one of them leaves the card printing the other.
            _ms = iR.get('mult_source')
            if isinstance(_ms, str) and re.search(r'[\u0600-\u06ff]', _ms):
                _new, _sid = _regen_sentence(_ms)
                if _new is None:
                    # No shape: prose this writer cannot generate. Counted, never guessed at.
                    print('MULT_SOURCE_NO_SHAPE %s present=%d of 3' % (code, _count_present(_ms)), file=sys.stderr)
                elif _new != _ms:
                    iR['mult_source'] = _new
                    rep.append(('inputs.mult_source', _ms, _new, 'generated from the computed multiples, shape ' + _sid))
            _lb = (pb.get('multiples') or {}).get('labels')
            if isinstance(_lb, str) and re.search(r'[\u0600-\u06ff]', _lb):
                _new, _sid = _regen_sentence(_lb)
                if _new is None:
                    print('MULT_LABELS_NO_SHAPE %s' % code, file=sys.stderr)
                elif _new != _lb:
                    pb['multiples']['labels'] = _new
                    rep.append(('multiples.labels', _lb, _new, 'generated from the computed multiples, shape ' + _sid))
            byc = {x[0]: x for x in newp}
            for k in mk.values(): pb['multiples'][k] = nb[k]
            # ONE QUANTITY, ONE COMPUTATION, BOTH PLACES (main, 26 December 2026). The card's multiples above are set from
            # nb and this row's were left as loaded, so the two files held different multiples under the same mult_date -
            # and measured on 26 December, ranges.json's set reproduced for ZERO of the 91 cards this script computes,
            # while the card's reproduced for 39. A field no computation produces is not a reference, it is a rumour, and
            # the drift check had been pointed at it. From here the same nb writes both, in one operation, so they cannot
            # diverge: the card keeps its own decimals, the row keeps the printed band's.
            rR['mult'] = {'low': nb[mk['low']], 'base': nb[mk['base']], 'high': nb[mk['high']]}   # the row's keys are low/base/high whatever the card calls its middle
            rR['mult_date'] = as_of
            # AND THE ROW'S OWN RANGE, WHICH NOTHING WROTE (main, 26 December 2026). The row's mult moved to nb above and its
            # range stayed at the previous multiples, so ranges.json carried a range that was not its own base times its own
            # band - PP16c's identity - and it fails on every formula row this writer touches. That is the fifth field that
            # quotes the band, and the only one a reader never sees directly but every check reads. It is set here from the
            # row's own base and the same nb, at the ROW's own decimals, because that is the precision PP16c asserts the
            # identity at: the card keeps the decimals it prints, the row keeps its own, and both come from one computation.
            _rdp = rR.get('dp') if isinstance(rR.get('dp'), int) else (
                4 if any(isinstance((rR.get('range') or {}).get(k), (int, float)) and abs(rR['range'][k]) < 1 for k in ('low', 'base', 'high')) else 2)
            _rb = rR.get('base') if isinstance(rR.get('base'), (int, float)) else Pl.get('base')
            if isinstance(_rb, (int, float)):
                _q = Decimal(1).scaleb(-_rdp)
                rR['range'] = {k: float((Decimal(str(_rb)) * Decimal(str(nb[mk[k]]))).quantize(_q, rounding=ROUND_HALF_UP))
                               for k in ('low', 'base', 'high')}
                # THE WIDTH MOVES WITH THE BAND, IN THE SAME BREATH (main, 27 December 2026). It used to be set further down,
                # after the peer loop and the two method refusals, and either of those can raise: AMII raised there on the
                # night of 27 December, so the row kept the band written here and the width of the band before it - 0.86 /
                # 2.13 / 3.03 with width_pct 200.9, which width_check refuses at step 6 and which a hand-set value cannot
                # cure because the next reprice moves the band again. A band and its width are one number's two surfaces:
                # nothing may be able to write the first without the second, and no refusal below may be able to leave them
                # apart. The line further down stays as the same computation of the same value.
                rR['width_pct'] = RW.width_pct(rR['range'])
            pb['multiples']['min'] = min(Pl['ms']) if 'min' in pb['multiples'] else pb['multiples'].get('min')
            if 'min' not in pb['multiples'] or pb['multiples']['min'] is None: pb['multiples'].pop('min', None)
            if 'max' in pb['multiples']: pb['multiples']['max'] = max(Pl['ms'])
            for k, nv in (('q1', nb[mk['low']]), ('median', nb[mk['base']]), ('q3', nb[mk['high']])):
                if k in pb['multiples']: pb['multiples'][k] = nv
                if k in (pb.get('peer_stats') or {}): pb['peer_stats'][k] = nv
            if 'min' in (pb.get('peer_stats') or {}): pb['peer_stats']['min'] = min(Pl['ms'])
            if 'max' in (pb.get('peer_stats') or {}): pb['peer_stats']['max'] = max(Pl['ms'])
            pb['range'] = {'low': nr['low'], 'base': nr['base'], 'high': nr['high']}
            if isinstance(pb.get('width_pct'), (int, float)): pb['width_pct'] = RW.width_pct(nr)   # one computation, one rounding (range_width.py)
            pb['as_of'] = as_of; pb['mult_date'] = as_of; pb['base_date'] = rR.get('base_date') or pb.get('base_date')
            for p in pb['peers']:
                if p.get('code') in byc and p.get('applied') is not False:
                    if isinstance(p.get(Pl['key']), (int, float)): p[Pl['key']] = byc[p['code']][1]
                    p['date'] = byc[p['code']][2]
                    if isinstance(p.get('price'), (int, float)) and byc[p['code']][3] is not None: p['price'] = byc[p['code']][3]
                    if isinstance(p.get('value'), (int, float)): p['value'] = byc[p['code']][1]
            own_moved = pb.get('price_date') == as_of   # date guard (2 Dec): the sources date follows the card's OWN price session - a pinned-price card whose peers moved keeps its older date+label
            for sc in pb.get('sources') or []:
                if own_moved and sc.get('date') in oldp_dates | {old_asof} and sc.get('date') != as_of:
                    od = sc['date']; ar_old = '%d %s %d' % (int(od[8:]), MONTHS[int(od[5:7]) - 1], int(od[:4])); ar_new = '%d %s %d' % (int(as_of[8:]), MONTHS[int(as_of[5:7]) - 1], int(as_of[:4]))
                    if 'ومضاعفات' in (sc.get('label') or '') or ar_old in (sc.get('label') or ''):
                        sc['label'] = (sc.get('label') or '').replace(ar_old, ar_new); sc['date'] = as_of
            _cm = card_method(pb)
            if _cm == 'ambiguous':
                raise No('card names both a P/E and a book multiple in its prose and carries no label: the family is a decision')
            if _cm == 'bank_model' or (_cm in ('pe', 'pb') and _cm != rR.get('method') and not Pl.get('stale_band')):
                RANGE_KEPT.append([code, _cm, rR.get('method')])
            elif Pl.get('stale_band') and _cm in ('pe', 'pb') and _cm != rR.get('method'):
                # A HALF WRITE IS WORSE THAN A REFUSAL (main, 24 December 2026). The card's method and the row's method
                # disagree - ADPC and five neighbours are cards whose multiples are read as pe while the row that carries
                # their band says pb - so the pass below keeps the row's band and writes the card's. That is how a card
                # and its row come apart, and it is the one thing this whole change exists to stop. Refuse instead, and
                # say which two methods disagree: the fix is a decision about the row's method, not a recompute.
                raise No('card method %s, row method %s: the row and its card disagree about what this band is' % (_cm, rR.get('method')))

            rR['width_pct'] = RW.width_pct(rR['range'])   # the same function the card reads: a 2-decimal form here was a second rounding
            rR['marker'] = mark(Pl['price'], rR['range']['low'], rR['range']['high'])
            if rR['marker'] == 'below': rR['gap_pct'] = round((Pl['price'] / rR['range']['low'] - 1) * 100, 2)
            elif rR['marker'] == 'above': rR['gap_pct'] = round((Pl['price'] / rR['range']['high'] - 1) * 100, 2)
            # stored-percentage consistency (QA 2 Dec): the stored pct follows the moved range, so the raw JSON never lags it
            if rR['marker'] in ('above', 'below') and isinstance(pb.get('above_range_pct'), (int, float)) and any(s[1] != s[2] for s in rep):
                _edge = rR['range']['high'] if rR['marker'] == 'above' else rR['range']['low']
                _pctn = float(hup((Pl['price'] / _edge - 1) * 100, 1))
                _pcto = pb['above_range_pct']
                if abs(_pctn - _pcto) > 1e-9:
                    _ot, _nt = str(_pcto), str(_pctn)
                    _pat = re.compile('(\u0628\u062d\u0648\u0627\u0644\u064a|\u0628\u0646\u0633\u0628\u0629) ' + re.escape(_ot) + '%')
                    for _f, _v in list(pb.items()):
                        if isinstance(_v, str) and _pat.search(_v):
                            pb[_f] = _pat.sub(lambda _m: _m.group(1) + ' ' + _nt + '%', _v); rep.append((_f, _ot, _nt, 'stored pct follows the moved range'))
                        elif isinstance(_v, list):
                            for _i, _l in enumerate(_v):
                                if isinstance(_l, str) and _pat.search(_l):
                                    _v[_i] = _pat.sub(lambda _m: _m.group(1) + ' ' + _nt + '%', _l); rep.append((_f, _ot, _nt, 'stored pct follows the moved range'))
                    pb['above_range_pct'] = _pctn; rep.append(('above_range_pct', _ot, _nt, 'stored pct follows the moved range'))
            # below side + prose pct vs the moved references (QA 2 Dec, second review)
            if any(s[1] != s[2] for s in rep) and isinstance(Pl.get('price'), (int, float)):
                if rR['marker'] == 'below' and isinstance(pb.get('below_range_pct'), (int, float)):
                    _pctn = float(hup((Pl['price'] / rR['range']['low'] - 1) * 100, 1))
                    if abs(_pctn - pb['below_range_pct']) > 1e-9:
                        rep.append(('below_range_pct', str(pb['below_range_pct']), str(_pctn), 'stored pct follows the moved range')); pb['below_range_pct'] = _pctn
                _pairs = []
                _ob = (before.get('range') or {})
                for _w in ('low', 'high'):
                    if isinstance(_ob.get(_w), (int, float)) and isinstance(rR['range'].get(_w), (int, float)) and abs(rR['range'][_w] - _ob[_w]) > 1e-12:
                        _pairs.append((_ob[_w], rR['range'][_w]))
                for _s in rep:
                    if isinstance(_s[1], str) and isinstance(_s[2], str) and re.fullmatch(r'\d+\.\d+', _s[1]) and re.fullmatch(r'\d+\.\d+', _s[2]):
                        _pairs.append((float(_s[1]), float(_s[2])))
                _seen = set()
                for _oe, _ne in _pairs:
                    if _oe <= 0 or _ne <= 0 or (_oe, _ne) in _seen: continue
                    _seen.add((_oe, _ne))
                    _ot = str(float(hup(abs(Pl['price'] / _oe - 1) * 100, 1)))
                    _nt = str(float(hup(abs(Pl['price'] / _ne - 1) * 100, 1)))
                    if _ot == _nt: continue
                    _pat = re.compile('(\u0628\u062d\u0648\u0627\u0644\u064a|\u0628\u0646\u0633\u0628\u0629) ' + re.escape(_ot) + '%')
                    for _f, _v in list(pb.items()):
                        if isinstance(_v, str) and _pat.search(_v):
                            pb[_f] = _pat.sub(lambda _m: _m.group(1) + ' ' + _nt + '%', _v); rep.append((_f, _ot, _nt, 'prose pct follows the moved reference'))
                        elif isinstance(_v, list):
                            for _i, _l in enumerate(_v):
                                if isinstance(_l, str) and _pat.search(_l):
                                    _v[_i] = _pat.sub(lambda _m: _m.group(1) + ' ' + _nt + '%', _l); rep.append((_f, _ot, _nt, 'prose pct follows the moved reference'))
            iR['mult'] = dict(rR['mult']); iR['mult_date'] = as_of; iR['as_of'] = as_of
            iR['stored_range'] = dict(pb['range']); iR['stored_width_pct'] = pb.get('width_pct', iR.get('stored_width_pct'))
            for p in iR.get('peers') or []:
                if p.get('code') in byc: p['multiple'] = byc[p['code']][1]; p['date'] = byc[p['code']][2]
            for c, f in Pl['newfac'].items(): bv['rows'].setdefault(code, {})[c] = f
            out[code] = {'before': before, 'after': {'mult': dict(rR['mult']), 'mult_date': as_of, 'mult_dates': rR.get('mult_dates'), 'range': dict(pb['range']), 'marker': rR['marker'], 'price': Pl['price'], 'rule': Pl['rule'], 'peers': {x[0]: [x[1], x[2]] for x in newp}, 'text_swaps': len(rep), 'nb': {'low': nb[mk['low']], 'base': nb[mk['base']], 'high': nb[mk['high']]}}, 'swaps': rep}
            _same = (not any(s[1] != s[2] for s in rep)) and {'mult': dict((w, pb['multiples'][mk[w]]) for w in ('low', 'base', 'high')), 'range': dict(pb['range']), 'as_of': pb.get('as_of'), 'marker': pb.get('price_marker'), 'peers': {p['code']: [mv(p, Pl['key']), p.get('date')] for p in Pl['app']}} == before
            out[code]['changed'] = not _same   # a row this run would rewrite, as against one it read and left alone
            if _same:
                # THE ROW'S NUMBERS FOLLOW THE COMPUTATION ALWAYS; ONLY THE CARD'S OWN GAP KEEPS THE CARD-CHANGED RULE
                # (main, 26 December 2026). This used to restore the whole row, so a row whose mult and range were stale -
                # ABUK carried mult 2.138 and range 45.41 while the card carried 2.203 and 46.79, both from the same
                # computation on the same base - stayed stale on every run, and PP4 failed on it for that reason. The rule
                # existed so gap_pct would not refresh on an unchanged card, and that reason applies to gap_pct and to
                # nothing else: mult, mult_date, range, width_pct and marker are the band, not the card's gap.
                _rkeep = json.loads(json.dumps(rR_orig)) if isinstance(rR_orig, dict) else {}
                for _f in ('mult', 'mult_date', 'range', 'width_pct', 'marker'):
                    if _f in rR: _rkeep[_f] = json.loads(json.dumps(rR[_f]))
                    else: _rkeep.pop(_f, None)
                # gap_pct is the card's price against its own band: it follows the band when the band moved (a corrected
                # range with an old gap would contradict itself), and otherwise keeps the card-changed rule exactly.
                _rmoved = json.dumps(_rkeep.get('range'), sort_keys=True) != json.dumps((rR_orig or {}).get('range'), sort_keys=True)
                if not _rmoved and isinstance(rR_orig, dict) and 'gap_pct' in rR_orig:
                    _rkeep['gap_pct'] = rR_orig['gap_pct']
                rng['rows'][code] = _rkeep
                _ikeep = json.loads(json.dumps(iR_orig)) if isinstance(iR_orig, dict) else {}
                for _f in ('mult', 'mult_date', 'as_of', 'stored_range', 'stored_width_pct'):
                    if _f in iR: _ikeep[_f] = json.loads(json.dumps(iR[_f]))
                inp_top['rows'][code] = _ikeep
            if not dry and not survey:
                for _p in pb.get('peers') or []:
                    if _p.pop('_attached', None): _p.pop('code', None)
                dump(Pl['pbp'], pb, fmt_of(open(Pl['pbp'], encoding='utf-8').read())); updated = True
            elif survey:
                pass
        except No as e:
            if tR_orig is not None: tpl['rows'][code] = tR_orig   # a skipped card must not leak half-converted template fields into the shared tpl dump
            bv['rows'][code] = bvc if bvc else bv['rows'].get(code, {}) ; 
            if not bv['rows'][code]: bv['rows'].pop(code, None)
            out[code] = {'skipped': str(e)}
    if survey:
        return out
    if not dry and updated:
        # THE FILE SAYS WHEN IT WAS WRITTEN AND BY WHOM (main, 30 December 2026). This script is the writer that ships
        # fairvalue/card_templates.json - card_templates.py refuses to write it and is not called by any workflow - and
        # until now the file carried nothing that said so. A reader could not tell a card repriced to last night's close
        # from one repriced to a session a week old, and neither could a build. written_for is the session the cards were
        # repriced to, taken from the rows themselves so it cannot go stale against them; writer names the program, so
        # the next person knows which script to open. No wall-clock stamp: that would rewrite the file on every run and
        # break the byte-identical assertions that compare two runs over the same tree.
        # WHAT THIS RUN DID IS NOT A FIELD OF THE FILE IT WRITES (main, 30 December 2026). written_rows was the list of
        # rows this run changed, written into fairvalue/card_templates.json. The file is asserted byte-identical across
        # two runs over the same tree (test_close_build.py PP6, close-build step 7), and a per-run list inside it makes
        # that assertion false by construction: the first run has work to do and the second does not, so the list moves
        # even when every card row in the file is identical - which is what it does today, for the five codes whose
        # labels are regenerated from their source and re-swapped on every pass. The run already says which rows it
        # changed on stderr ('reprice: N changed, ...') and in the per-code 'changed' flag it prints, so nothing is lost
        # by keeping the file to the facts that do not move: written_for and writer.
        _dates = []
        for _v in out.values():
            if isinstance(_v, dict):
                _d = str((_v.get('after') or {}).get('mult_date') or '')
                if len(_d) == 10 and _d[4] == '-' and _d[7] == '-':
                    _dates.append(_d)
        tpl['written_for'] = max(_dates) if _dates else None
        tpl['writer'] = 'scripts/pilot_peer_reprice.py'
        # THE PROVENANCE IS ASSERTED BEFORE THE WRITE, NOT AFTER IT (main, 30 December 2026). A field that appears only
        # when someone remembers to add it is missing on the night it matters, so the file is not written unless all
        # three are present and the date is a date. The store's own session is the fallback when no row carried one -
        # a card layer a session behind still says which session it IS at, which is the fact a reader needs.
        if not isinstance(tpl.get('written_for'), str) or len(tpl['written_for']) != 10 or tpl['written_for'][4] != '-':
            try:
                tpl['written_for'] = str(json.load(open(os.path.join(root, 'store', 'index.json'), encoding='utf8')).get('as_of_max') or '')
            except Exception:
                tpl['written_for'] = ''
        _bad = []
        if not (isinstance(tpl.get('written_for'), str) and len(tpl['written_for']) == 10 and tpl['written_for'][4] == '-' and tpl['written_for'][7] == '-'):
            _bad.append('written_for %r is not a date' % (tpl.get('written_for'),))
        if tpl.get('writer') != 'scripts/pilot_peer_reprice.py':
            _bad.append('writer is %r' % (tpl.get('writer'),))
        # AND IT MAY NOT CLAIM MORE FRESHNESS THAN THE STORE HAS. A card priced to a session the store does not carry is
        # the one way this field could lie in the direction that matters: it would tell a reader the prose is newer than
        # the price beside it. The comparison is against the store's own as_of_max, so it needs no list of sessions.
        try:
            _smax = str(json.load(open(os.path.join(root, 'store', 'index.json'), encoding='utf8')).get('as_of_max') or '')
        except Exception:
            _smax = ''
        if len(_smax) == 10 and isinstance(tpl.get('written_for'), str) and tpl['written_for'] > _smax:
            _bad.append('written_for %s is later than the store session %s' % (tpl['written_for'], _smax))
        if _bad:
            print('::error:: card_templates.json NOT written: %s' % '; '.join(_bad))
            raise SystemExit(1)
        # EVERY ROW SAYS WHICH SESSION IT WAS WRITTEN FOR (main, 30 December 2026). One date at the top of the file spoke
        # for 225 rows, and the rows are not written to the same session: a card whose band was adopted on an older close
        # sits beside one repriced last night, and the single date told a reader neither. Each row takes its own
        # mult_date where it has one and the file-level date where it does not; the file-level field stays as the
        # fallback for anything that reads the file as a whole. Nothing here moves between two runs over one tree - the
        # dates come from the rows' own mult_date, never from a clock - so the byte-identical assertion still holds.
        _rowdates = {}
        for _code, _row in (tpl.get('rows') or {}).items():
            if not isinstance(_row, dict):
                continue
            _d = ''
            _o = out.get(_code)
            if isinstance(_o, dict):
                _d = str((_o.get('after') or {}).get('mult_date') or '')
            if not (len(_d) == 10 and _d[4] == '-' and _d[7] == '-'):
                _d = tpl['written_for']
            _row['written_for'] = _d
            _rowdates[_d] = _rowdates.get(_d, 0) + 1
        if _rowdates:
            print('row dates: %s' % ', '.join('%s x%d' % (k, v) for k, v in sorted(_rowdates.items())), file=sys.stderr)
        dump(P('fairvalue/inputs.json'), inp_top, fi); dump(P('fairvalue/ranges.json'), rng, fr); dump(P('fairvalue/card_templates.json'), tpl, ft)
        if json.dumps(bv, sort_keys=True) != bv_before: open(bvp_path, 'w', encoding='utf-8').write(json.dumps(bv, ensure_ascii=False, indent=1) + '\n')
        # THE CEILING IS WRITTEN BY THE WRITER NOW, NOT BY HAND (main, 30 December 2026). fairvalue/card_number_baseline.json
        # was last touched on 28 December, two days before the data it grandfathers, because updating it was a hand
        # commit: the cards moved and the ceiling did not. It is produced in the same pass that rewrites
        # card_templates.json, so the two cannot drift apart again, and it names the run that wrote it.
        # IT ONLY GOES DOWN. An entry stays while the sentence behind it still prints a figure the card cannot account
        # for; a finding the ceiling does not already hold is never added - it is reported, and the check fails on it,
        # which is what a ceiling is for. The file is rewritten only when the set of entries moves, so a quiet night
        # leaves no diff and the run it names is the run that last changed it.
        try:
            import importlib.util as _ilu
            _spec = _ilu.spec_from_file_location(
                'card_number_basis_check',
                os.path.join(os.path.dirname(os.path.abspath(__file__)), 'card_number_basis_check.py'))
            _cnb = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_cnb)
            _find = (_cnb.run(root) or {}).get('findings') or []
            _now = {'%s|%s|%s' % (f.get('code'), f.get('where'), f.get('literal')) for f in _find}
            _bp = os.path.join(root, 'fairvalue/card_number_baseline.json')
            _prev = {}
            if os.path.exists(_bp):
                try:
                    _prev = json.load(open(_bp, encoding='utf8'))
                except Exception:
                    _prev = {}
            if not isinstance(_prev, dict):
                _prev = {}
            _old = [e for e in (_prev.get('entries') or [])]
            _kept = [e for e in _old if e in _now]
            _dropped = [e for e in _old if e not in _now]
            _seen = set(_old)
            _new = sorted(e for e in _now if e not in _seen)
            if _kept != _old:
                import datetime as _dt
                _rec = dict(_prev)
                _rec.update({
                    'schema': 1,
                    'what': ('Card sentences that print a figure the card does not carry. Written by '
                             'scripts/pilot_peer_reprice.py in the same pass that rewrites fairvalue/card_templates.json, '
                             'so the ceiling and the cards cannot drift apart. A ceiling that only goes down: an entry '
                             'leaves when the sentence behind it stops printing the figure, and a finding this file does '
                             'not already hold is never added - the check fails on it instead.'),
                    'empty_by': _prev.get('empty_by') or '2027-01-31',
                    'count': len(_kept),
                    'cards': len({e.split('|')[0] for e in _kept}),
                    'entries': _kept,
                    'written_by': 'scripts/pilot_peer_reprice.py',
                    'written_for': tpl.get('written_for'),
                    'written_run': os.environ.get('GITHUB_RUN_ID') or 'local',
                    'written_at': _dt.datetime.now(_dt.timezone.utc).astimezone().isoformat(timespec='seconds'),
                    'dropped_this_write': len(_dropped),
                    'dropped_sample': _dropped[:25],
                    'findings_not_added': len(_new),
                    'findings_not_added_sample': _new[:25],
                })
                with open(_bp, 'w', encoding='utf8') as _bh:
                    json.dump(_rec, _bh, ensure_ascii=False, indent=1)
                    _bh.write('\n')
                print('card number ceiling: %d -> %d entries, %d dropped, %d new finding(s) not added'
                      % (len(_old), len(_kept), len(_dropped), len(_new)), file=sys.stderr)
            else:
                print('card number ceiling unchanged at %d entries, %d new finding(s) not added'
                      % (len(_kept), len(_new)), file=sys.stderr)
        except Exception as _e:
            print('::warning:: could not update fairvalue/card_number_baseline.json: %s' % _e)
    return out


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    r = run(os.path.abspath(a[0] if a else '.'), '--dry' in sys.argv, '--survey' in sys.argv)
    if '--survey' in sys.argv:
        import collections
        ok = [c for c, v in r.items() if 'skipped' not in v]; why = collections.Counter(re.sub(r'peer \w+', 'peer X', re.sub(r'[\d.]+', 'N', v['skipped']))[:90] for v in r.values() if 'skipped' in v)
        print(json.dumps({'eligible': ok, 'n': len(ok), 'reasons': why.most_common()}, ensure_ascii=False, indent=1))
    else:
        # REFUSALS ARE COUNTED BESIDE THE ROWS WRITTEN (main, 24 December 2026). Every `No(...)` is a decision to do
        # nothing, and doing nothing is the one action that leaves no trace: a pass that wrote 12 rows and refused 40 is
        # a different pass from one that wrote 12 and refused none, and before this line the log could not tell them
        # apart. Not a gate - visible first, so the refusals that are right can be told from the ones that are a dead end.
        import collections
        _ok = {c: v for c, v in r.items() if 'skipped' not in v}
        _chg = [c for c, v in _ok.items() if v.get('changed')]
        _ref = {c: v['skipped'] for c, v in r.items() if 'skipped' in v}
        _why = collections.Counter(re.sub(r'[\d.]+', 'N', x)[:80] for x in _ref.values())
        print('reprice: %d changed, %d read and left alone, %d refused%s'
              % (len(_chg), len(_ok) - len(_chg), len(_ref),
                 (' | ' + '; '.join('%s (%d)' % (k, n) for k, n in _why.most_common(6))) if _why else ''), file=sys.stderr)
        print(json.dumps({c: {k: v for k, v in x.items() if k != 'swaps'} for c, x in r.items()}, ensure_ascii=False, indent=1))
    if RANGE_KEPT: print(json.dumps({'range_kept_method': RANGE_KEPT}, ensure_ascii=False), file=sys.stderr)
