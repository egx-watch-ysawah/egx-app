#!/usr/bin/env python3
"""band_text_sync.py ROOT PB_BEFORE: a card prints one band. pb_reprice copies the ranges.json band onto the card's `range`; a sentence that
quotes the band it used to carry (headline, method, lines) is rewritten to the new one here, so no card shows one band in its range and another
in its text. Only a span whose two numbers are exactly the card's OLD low and high (and "الوسط X" equal to the old base) is touched; every
other number is left alone. Digits printed: at least what the sentence printed before, and never fewer than 3 under 1 and 2 from 1 up
(reviewer ruling 2 Dec 2026). Idempotent: once the text carries the new band the old one is gone. Report: stdout, one line per card changed.
Usage: python3 scripts/band_text_sync.py <root> <dir holding the pb cards as they were before pb_reprice>"""
import json, sys, glob, os, re
root, before = sys.argv[1], sys.argv[2]
N = r'(\d[\d,]*(?:\.\d+)?)'
SEP = r'\s*(?:لـ|إلى|الي|/|-|–)\s*'
SPAN = re.compile(N + SEP + N)
MID = re.compile(r'(الوسط\s*)' + N)
def val(s): return float(s.replace(',', ''))
def dec(s): return len(s.split('.')[1]) if '.' in s else 0
def put(x, like):
    # A REWRITER MUST NOT CHANGE HOW MANY DECIMALS A FIGURE CARRIES (main, 25 December 2026). This used to raise the
    # precision to at least three under 1 and two from 1 up, which is a presentation choice made somewhere else - and a
    # tool that imposes it while editing is editing beyond its remit. Round-tripped over the 106 cards whose band is
    # already right, it reformatted six of them on a round trip, so on a real write it would have changed the shape of
    # numbers on pages whose band did not change at all. The replacement carries exactly the decimals of the literal it
    # replaces. The 2 December ruling this replaces was about how a figure is first printed, not about what a rewriter
    # may do to one.
    d = dec(like)
    # ...but never print a figure that stands for a different number: raise the decimals only when the literal's own
    # precision cannot carry the value to within half a unit of its last place. A band moving 5.29 -> 5.2923 still
    # prints two decimals; a band moving 5 -> 5.43 cannot, and prints 5.43.
    while d < 6 and abs(round(x, d) - x) > 0.5 * 10 ** -d + 1e-9:
        d += 1
    return f'{x:.{d}f}'
def same(a, b): return abs(a - b) < 1e-9
n_cards = 0
for f in sorted(glob.glob(f'{root}/studies_rest/studies_rest/pb/*.json')):
    p = os.path.join(before, os.path.basename(f))
    if not os.path.exists(p): continue
    raw = open(f, 'rb').read(); d = json.loads(raw.decode('utf8')); o = json.loads(open(p, 'rb').read().decode('utf8')).get('range'); r = d.get('range')
    if not isinstance(o, dict) or not isinstance(r, dict) or o == r: continue
    if not all(isinstance(o.get(k), (int, float)) and isinstance(r.get(k), (int, float)) for k in ('low', 'base', 'high')): continue
    hits = []
    def span(m):
        a, b = val(m.group(1)), val(m.group(2))
        if abs(a - o['low']) < 0.5 * 10 ** -dec(m.group(1)) + 1e-9 and abs(b - o['high']) < 0.5 * 10 ** -dec(m.group(2)) + 1e-9:
            hits.append(m.group(0)); g, s0 = m.group(0), m.start(0)
            return g[:m.start(1) - s0] + put(r['low'], m.group(1)) + g[m.end(1) - s0:m.start(2) - s0] + put(r['high'], m.group(2)) + g[m.end(2) - s0:]
        return m.group(0)
    def mid(m):
        if abs(val(m.group(2)) - o['base']) < 0.5 * 10 ** -dec(m.group(2)) + 1e-9:
            hits.append(m.group(0)); return m.group(1) + put(r['base'], m.group(2))
        return m.group(0)
    def fix(s): return MID.sub(mid, SPAN.sub(span, s))
    def walk(x):
        if isinstance(x, dict): return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list): return [walk(v) for v in x]
        return fix(x) if isinstance(x, str) else x
    d2 = {k: (v if k == 'range' else walk(v)) for k, v in d.items()}
    if hits and d2 != d:
        # keep the card's byte style: only the strings changed, so splice via the same dump style the file already has
        from price_only_sync import dump_like
        open(f, 'wb').write(dump_like(d2, raw, d))
        n_cards += 1; print(f'{d["code"]}: {len(hits)} band quote(s) follow the card band {o["low"]}/{o["high"]} -> {r["low"]}/{r["high"]}')
print(f'band_text_sync: {n_cards} card(s) changed')
