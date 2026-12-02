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

CODES_FILE = 'fairvalue/peer_reprice_codes.json'
SBASE = {}
GUARD_EXEMPT = set()
BVPS_FILE = 'fairvalue/pilot_peer_bvps.json'
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
CUE = re.compile(r'\bq[13]\b|median|quartile|interpolat|\bmin\b|\bmax\b|مرة|مرات|لـ|إلى|الى|من |النطاق|الطرف|الربع|الوسيط|الوسط|الأدنى|الأعلى|الحد|المقارنة|مضاعف|مكرر|%|الأقل|الأكبر|الواطي|أقل|أعلى|عرض')
NUMR = re.compile(r'(?<![\d.,])\d+\.\d+(?![\d])')
SKIPK = {'code', 'name_ar', 'review_status', 'url', 'peers', 'price_date', 'as_of', 'date', 'status', 'method', 'basis', 'tier', 'confidence_level', 'price_marker', 'width_definition'}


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
    base = None; dp = rR.get('dp', 2)
    cands = [rR.get('base')]
    m = re.search(r'(\d+\.\d{3,})', pb.get('method_ar') or ''); 
    if m: cands.append(float(m.group(1)))
    for m in re.finditer(r'للسهم (\d+\.\d+)', pb.get('method_ar') or ''): cands.append(float(m.group(1)))
    for cb in [c for c in cands if c]:
        if all(abs(rnd(cb * mu[mk[w]], 2 if dp < 3 else dp) - pb['range'][w]) < 0.0051 for w in ('low', 'high')): base = cb; break
    if base is None and isinstance(iR, dict) and isinstance(iR.get('base'), (int, float)) and iR['base'] > 0 and iR.get('method') == key:   # range was built from unrounded peer multiples: accept the inputs base when every range edge is within 0.15% of base x printed band
        if all(abs(iR['base'] * mu[mk[w]] - pb['range'][w]) <= max(0.0051, 0.0015 * pb['range'][w]) for w in ('low', 'base', 'high')): base = iR['base']
    if base is None: raise No('card range is not base x printed band')
    pdp = max(2, max(dec(v) for v in vals)); pdp = min(pdp, 3)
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
        if isinstance(close, (int, float)) and d and c not in unc and d >= (p.get('date') or ''): newp.append((c, rnd(close / fv, pdp), d, close))
        else: newp.append((c, mv(p, key), p.get('date'), p.get('price')))
    ms = [x[1] for x in newp]; tri = rules(ms)[rule]
    nb = {mk['low']: rnd(tri[0], old_dec[mk['low']]), mk['base']: rnd(tri[1], old_dec[mk['base']]), mk['high']: rnd(tri[2], old_dec[mk['high']])}
    if rule == 'minmedmax': pass
    cdp = max(dec(pb['range'][w]) for w in ('low', 'base', 'high'))   # the card prints its range with the decimals it already has
    cdp = max(cdp, 2)
    nr = {w: rnd(base * nb[mk[w]], cdp) for w in ('low', 'base', 'high')}
    price = rR.get('price')
    if price is None: raise No('no price')
    if mark(price, pb['range']['low'], pb['range']['high']) != mark(price, nr['low'], nr['high']): raise No('SKIP marker would change (%s -> %s) with the new band' % (mark(price, pb['range']['low'], pb['range']['high']), mark(price, nr['low'], nr['high'])))
    _nd = {x[2] for x in newp}; _od = {p.get('date') for p in app if p.get('date')}
    return dict(old_dates=_od, mixed=len(_nd) > 1, as_of=max(_nd), pb=pb, pbp=pbp, key=key, app=app, newp=newp, newfac=newfac, rule=rule, code=code, mk=mk, nb=nb, nr=nr, base=base, ms=ms, mu=mu, price=price, rR=rR, iR=iR)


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
    def conv(s, field):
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
                _e = nr['low'] if m.group(1) == 'تحت' else nr['high']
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
                d_ = len(t.split('.')[1]) if '.' in t else 0; nv = '%.*f' % (d_, rnd(bv * _bn[i], d_))
                edits.append((m.start(g), m.end(g), nv)); pspans.append((m.start(g), m.end(g))); rep.append((field, t, nv, 'alt-base %s' % bv))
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
            if round(oldp[c_][0], dt_) != float(t_): continue
            nvv = oldp[c_][1]; nv = '%.*f' % (dt_, nvv)
            edits.append((m.start(2), m.end(2), nv)); pspans.append((m.start(2), m.end(2))); rep.append((field, t_, nv, 'peer by name ' + c_))
        def inpeer(st): return any(a <= st < b for a, b in pspans)
        for m in NUMR.finditer(src):
            if inpeer(m.start()): continue
            tok = m.group(0); v = float(tok); dt = len(tok.split('.')[1])
            pre = src[max(0, m.start() - 12):m.start()]; ctxw = src[max(0, m.start() - 25):m.end() + 25]
            if re.match(r'\s*(مليون|مليار|ألف|جنيه|دولار)', src[m.end():m.end() + 8]): continue   # an amount, not a multiple
            hit, kinds, exact = band_new(v, dt)
            if hit is not None and dt >= 2 and pb.get('code') not in GUARD_EXEMPT:   # the same printed number is a band value and a peer's value: they must move to the same new number, else the card is skipped
                _pn = {round(n_, dt) for o_, n_ in oldp.values() if round(o_, dt) == v}
                if _pn and round(hit, dt) not in _pn: raise No('number %s is both a band value and a peer multiple with different new values' % tok)
            if hit is None:
                if dt >= 2 and any(round(o, dt) == v for o, _ in oldp.values()) and re.search(r'[\u0600-\u06ff]', ctxw) and (CUE.search(ctxw) or _nuniq(src) >= 2):
                    # a peer multiple written without its code: it is that peer's only if exactly one peer has that old value AND the text reads as a list of peer
                    # multiples (the number is followed by مرة, or at least two numbers in the text each match a different peer). Anything else: skip the card.
                    own = [c_ for c_, (o_, n_) in oldp.items() if round(o_, dt) == v]
                    if len(own) != 1 and not CUE.search(ctxw): continue   # no cue and no single owner: not a peer-multiple context we can tell
                    def _uniq(t_): return len([c_ for c_, (o_, n_) in oldp.items() if round(o_, len(t_.split('.')[1])) == float(t_)]) == 1
                    listy = re.match(r'\s*مرة', src[m.end():m.end() + 6]) or len({c_ for t_ in NUMR.findall(src) if _uniq(t_) for c_, (o_, n_) in oldp.items() if round(o_, len(t_.split('.')[1])) == float(t_)}) >= 2
                    if len(own) != 1 or not listy or re.search(r'(السعر|سعر|بسعر|الإقفال|إقفال|للسهم|جنيه للسهم|بيساوي|يساوي|يعني)\s*$', pre): raise No('peer multiple %s in the text without its code' % tok)
                    nvv = oldp[own[0]][1]; d_ = dt if round(nvv, dt) == nvv else max(dt, min(dec(nvv), 4)); nv = '%.*f' % (d_, nvv)
                    edits.append((m.start(), m.end(), nv)); rep.append((field, tok, nv, 'peer value ' + own[0]))
                continue
            if re.search(r'(السعر|سعر|بسعر|الإقفال|إقفال|للسهم|جنيه للسهم|بيساوي|يساوي|يعني)\s*$', pre): continue   # a price or a price-multiple, not a band value
            if not CUE.search(ctxw): raise No('number %s equals a band value but its context is not a band context' % tok)
            nv = ('%.1f' % hit) if 'width' in kinds else (hup(exact, max(dt, CDP) if any(k.startswith('range_') for k in kinds) and round(hit, dt) != hit else dt) if any(k.startswith('range_') for k in kinds) else bandfmt(exact, dt)); edits.append((m.start(), m.end(), nv)); rep.append((field, tok, nv, '/'.join(kinds)))
        out = src
        for a_, b_, nv in sorted(edits, reverse=True): out = out[:a_] + nv + out[b_:]
        if edits and P['old_dates']:
            for od in sorted(P['old_dates']):
                for fmt_ in (lambda d: '%d %s %d' % (int(d[8:]), MONTHS[int(d[5:7]) - 1], int(d[:4])), lambda d: '%d %s' % (int(d[8:]), MONTHS[int(d[5:7]) - 1])):
                    a_old = fmt_(od)
                    if a_old in out:
                        if P['mixed']:
                            # approved wording (option B): the header date becomes the new date, and each peer still on an older date gets "(سعر D)" after its multiple. Needs every such peer written as "(CODE) number".
                            _str = {x[0]: x[2] for x in P['newp'] if x[2] != P['as_of']}
                            _full = lambda d_: '%d %s %d' % (int(d_[8:]), MONTHS[int(d_[5:7]) - 1], int(d_[:4]))
                            for c_, d_ in _str.items():
                                if not re.search(r'\(' + re.escape(str(c_)) + r'\)\s*\d+(?:\.\d+)?', out):
                                    if re.search(r'(?<![A-Za-z0-9])' + re.escape(str(c_)) + r'\s+\d+(?:\.\d+)?\s*\(سعر ', out): continue   # marker sweep (2 Dec): the peer already carries its "(سعر D)" label in bare-code form
                                    raise No('a peer date (%s) is written in the text and the peers now carry different dates' % a_old)
                            def _rep(mm_):
                                return mm_.group(0) if out[max(0, mm_.start() - 5):mm_.start()] == '(سعر ' else fmt_(P['as_of'])
                            _before = out
                            out = re.sub(re.escape(a_old), _rep, out) if od not in _str.values() or True else out
                            for c_, d_ in _str.items():
                                if not re.search(r'\(' + re.escape(str(c_)) + r'\)\s*\d+(?:\.\d+)?\s*\(سعر ', out):
                                    out = re.sub(r'(\(' + re.escape(str(c_)) + r'\)\s*\d+(?:\.\d+)?)', lambda mm_: mm_.group(1) + ' (سعر ' + _full(d_) + ')', out, count=1)
                            if out != _before: rep.append((field, a_old, fmt_(P['as_of']), 'date (mixed, annotated)'))
                            continue
                        out = out.replace(a_old, fmt_(P['as_of'])); rep.append((field, a_old, fmt_(P['as_of']), 'date'))
        out = re.sub(r'(quartile convention.*?\(q3 )\d+\.\d+(\))', lambda m: m.group(1) + shortest(P['nb'][mk['high']], 2) + m.group(2), out)   # the caveat names the upper quartile: always the current one
        for i, mm in enumerate(mask):
            h = re.match(r'\{\{if:([^}]*)\}\}', mm)
            if h:
                def th(x):
                    t = x.group(2); v = float(t)
                    for w in ('low', 'base', 'high'):
                        if abs(orr[w] - v) < 1e-9: return x.group(1) + lit(nr[w])
                    # a threshold that is the high edge of a coverage-sensitivity range (base x a multiple printed in the same text, not from the repriced peers) does not move
                    if any(abs(P['base'] * float(m_) - v) <= 0.006 + 0.0005 * v for m_ in re.findall(r'(?<![\d.])(\d+\.\d)(?![\d.])', src)): return x.group(0)
                    raise No('condition threshold %s is not a range edge' % t)
                mm = '{{if:' + re.sub(r'((?:gt|lt|ge|le):)(\d+(?:\.\d+)?)', th, h.group(1)) + '}}'
            out = out.replace('\x00%d\x00' % i, mm)
        return out
    return conv, rep


def apply_text(P, conv, tR, tpl_on=True):
    pb = P['pb']
    def walk(o, path):
        if isinstance(o, str): return conv(o, path)
        if isinstance(o, list): return [walk(x, path) for x in o]
        if isinstance(o, dict): return {k: (v if k in SKIPK else walk(v, path + '.' + k)) for k, v in o.items()}
        return o
    for k in list(pb.keys()):
        if k == 'basis' and isinstance(pb[k], str) and re.search(r'[\u0600-\u06ff]', pb[k]): pb[k] = walk(pb[k], k); continue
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
        try:
            bvc = json.loads(json.dumps(bv['rows'].get(code) or {}))
            Pl = plan(root, code, ctx)
            tR = tpl['rows'].get(code)
            conv, rep = mapper(Pl)
            pb = Pl['pb']; rR, iR, newp, nr, nb, mk = Pl['rR'], Pl['iR'], Pl['newp'], Pl['nr'], Pl['nb'], Pl['mk']
            before = {'mult': dict((w, pb['multiples'][mk[w]]) for w in ('low', 'base', 'high')), 'range': dict(pb['range']), 'as_of': pb.get('as_of'), 'marker': pb.get('price_marker'), 'peers': {p['code']: [mv(p, Pl['key']), p.get('date')] for p in Pl['app']}}
            dates = {}
            for x in newp: dates[x[2]] = dates.get(x[2], 0) + 1
            as_of = max(dates); old_asof = pb.get('as_of'); oldp_dates = {p.get('date') for p in Pl['app']}
            # text first (uses old values), then structure
            apply_text(Pl, conv, tR)
            if isinstance(iR.get('mult_source'), str) and re.search(r'[\u0600-\u06ff]', iR['mult_source']): iR['mult_source'] = conv(iR['mult_source'], 'inputs.mult_source')   # the same text the card shows
            byc = {x[0]: x for x in newp}
            for k in mk.values(): pb['multiples'][k] = nb[k]
            pb['multiples']['min'] = min(Pl['ms']) if 'min' in pb['multiples'] else pb['multiples'].get('min')
            if 'min' not in pb['multiples'] or pb['multiples']['min'] is None: pb['multiples'].pop('min', None)
            if 'max' in pb['multiples']: pb['multiples']['max'] = max(Pl['ms'])
            for k, nv in (('q1', nb[mk['low']]), ('median', nb[mk['base']]), ('q3', nb[mk['high']])):
                if k in pb['multiples']: pb['multiples'][k] = nv
                if k in (pb.get('peer_stats') or {}): pb['peer_stats'][k] = nv
            if 'min' in (pb.get('peer_stats') or {}): pb['peer_stats']['min'] = min(Pl['ms'])
            if 'max' in (pb.get('peer_stats') or {}): pb['peer_stats']['max'] = max(Pl['ms'])
            pb['range'] = {'low': nr['low'], 'base': nr['base'], 'high': nr['high']}
            if isinstance(pb.get('width_pct'), (int, float)): pb['width_pct'] = round((nr['high'] / nr['low'] - 1) * 100, 1)
            pb['as_of'] = as_of
            for p in pb['peers']:
                if p.get('code') in byc and p.get('applied') is not False:
                    if isinstance(p.get(Pl['key']), (int, float)): p[Pl['key']] = byc[p['code']][1]
                    p['date'] = byc[p['code']][2]
                    if isinstance(p.get('price'), (int, float)) and byc[p['code']][3] is not None: p['price'] = byc[p['code']][3]
                    if isinstance(p.get('value'), (int, float)): p['value'] = byc[p['code']][1]
            for sc in pb.get('sources') or []:
                if sc.get('date') in oldp_dates | {old_asof} and sc.get('date') != as_of:
                    od = sc['date']; ar_old = '%d %s %d' % (int(od[8:]), MONTHS[int(od[5:7]) - 1], int(od[:4])); ar_new = '%d %s %d' % (int(as_of[8:]), MONTHS[int(as_of[5:7]) - 1], int(as_of[:4]))
                    if 'ومضاعفات' in (sc.get('label') or '') or ar_old in (sc.get('label') or ''):
                        sc['label'] = (sc.get('label') or '').replace(ar_old, ar_new); sc['date'] = as_of
            rR['mult'] = {'low': nb[mk['low']], 'base': nb[mk['base']], 'high': nb[mk['high']]}; rR['mult_date'] = as_of; rR['mult_dates'] = dict(sorted(dates.items()))
            rR['range'] = {'low': rnd(rR['base'] * nb[mk['low']], rR.get('dp', 2)), 'base': rnd(rR['base'] * nb[mk['base']], rR.get('dp', 2)), 'high': rnd(rR['base'] * nb[mk['high']], rR.get('dp', 2))}
            rR['width_pct'] = round((rR['range']['high'] / rR['range']['low'] - 1) * 100, 2)
            rR['marker'] = mark(Pl['price'], rR['range']['low'], rR['range']['high'])
            if rR['marker'] == 'below': rR['gap_pct'] = round((Pl['price'] / rR['range']['low'] - 1) * 100, 2)
            elif rR['marker'] == 'above': rR['gap_pct'] = round((Pl['price'] / rR['range']['high'] - 1) * 100, 2)
            iR['mult'] = dict(rR['mult']); iR['mult_date'] = as_of; iR['as_of'] = as_of
            iR['stored_range'] = dict(pb['range']); iR['stored_width_pct'] = pb.get('width_pct', iR.get('stored_width_pct'))
            for p in iR.get('peers') or []:
                if p.get('code') in byc: p['multiple'] = byc[p['code']][1]; p['date'] = byc[p['code']][2]
            for c, f in Pl['newfac'].items(): bv['rows'].setdefault(code, {})[c] = f
            out[code] = {'before': before, 'after': {'mult': dict(rR['mult']), 'mult_date': as_of, 'mult_dates': rR['mult_dates'], 'range': dict(pb['range']), 'marker': rR['marker'], 'price': Pl['price'], 'rule': Pl['rule'], 'peers': {x[0]: [x[1], x[2]] for x in newp}, 'text_swaps': len(rep)}, 'swaps': rep}
            if not dry and not survey:
                for _p in pb.get('peers') or []:
                    if _p.pop('_attached', None): _p.pop('code', None)
                dump(Pl['pbp'], pb, fmt_of(open(Pl['pbp'], encoding='utf-8').read())); updated = True
            elif survey:
                pass
        except No as e:
            bv['rows'][code] = bvc if bvc else bv['rows'].get(code, {}) ; 
            if not bv['rows'][code]: bv['rows'].pop(code, None)
            out[code] = {'skipped': str(e)}
    if survey:
        return out
    if not dry and updated:
        dump(P('fairvalue/inputs.json'), inp_top, fi); dump(P('fairvalue/ranges.json'), rng, fr); dump(P('fairvalue/card_templates.json'), tpl, ft)
        if json.dumps(bv, sort_keys=True) != bv_before: open(bvp_path, 'w', encoding='utf-8').write(json.dumps(bv, ensure_ascii=False, indent=1) + '\n')
    return out


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    r = run(os.path.abspath(a[0] if a else '.'), '--dry' in sys.argv, '--survey' in sys.argv)
    if '--survey' in sys.argv:
        import collections
        ok = [c for c, v in r.items() if 'skipped' not in v]; why = collections.Counter(re.sub(r'peer \w+', 'peer X', re.sub(r'[\d.]+', 'N', v['skipped']))[:90] for v in r.values() if 'skipped' in v)
        print(json.dumps({'eligible': ok, 'n': len(ok), 'reasons': why.most_common()}, ensure_ascii=False, indent=1))
    else: print(json.dumps({c: {k: v for k, v in x.items() if k != 'swaps'} for c, x in r.items()}, ensure_ascii=False, indent=1))
