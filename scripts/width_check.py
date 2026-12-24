#!/usr/bin/env python3
"""width_check.py ROOT [--fix]: one number, one value - width, base and band, on every surface that carries them.

EVERY COMPARISON HERE IS INTERNAL TO ONE READ. A card's width is measured against the range in the same object, and a
ranges row's against the range in its own row; the base is compared to inputs.json, which is a different file but a
different question. Nothing compares two reads taken a second apart, which is why the width comparison can be exact
rather than tolerant and why a band that moves mid-write cannot make this cry wolf. Do not "improve" it into two reads
of one surface: that would reintroduce the race and force a tolerance, and a tolerant gate is one somebody loosens.

THE PUBLISH-PATH GATE for the defect found on 24 December 2026. 23 cards printed a band width their own range
contradicted - AMII 254.8 where its own range gives 200.93, ADPC 146.8 against 129.27, ECAP 147.3 against 130.08,
ADRI 146.7 against 130.3 - because the number was computed in two places with two roundings and neither was recomputed
when another writer moved the range. `range_width.py` is now the only computation; this reads the stored value back
against the range beside it, for every card and every ranges.json row, and exits 1 on any disagreement.

`--fix` rewrites the stored number from the range, editing only that value so the file's formatting is untouched.
The card and the range row are both measured, because two surfaces of one app disagreeing is what the suite caught and
no gate was watching.

Usage: python3 scripts/width_check.py . [--fix]
"""
import argparse, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from range_width import width_pct, DP

# EXACT: the stored value must BE the function's output, not merely close to it. A two-decimal form that rounds to
# the same one-decimal number is still a second rounding, and two roundings of one number is the defect.
TOL = 0.0
# The stored form is a float (repr), so `296` and `296.0` cannot differ as JSON text and be read as a disagreement by
# a check that compares serialised values: that is what left 22 fields looking different after the first rewrite.


def main(root, fix=False):
    bad, changed, files, warn = [], [], 0, []
    cards = sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')))
    for p in cards:
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            bad.append('%s: unreadable (%s)' % (os.path.basename(p), e)); continue
        want = width_pct(d.get('range'))
        have = d.get('width_pct')
        if want is None or have is None:
            continue   # no band to measure, or a card that deliberately carries no width
        if float(have) != want:
            bad.append('%s width_pct %s, its own range gives %s' % (d.get('code') or os.path.basename(p), have, want))
            if fix:
                raw = open(p, encoding='utf-8').read()
                new, n = re.subn(r'("width_pct":\s*)(-?[\d.]+)', lambda m: m.group(1) + repr(float(want)), raw, count=1)
                if n:
                    open(p, 'w', encoding='utf-8').write(new); changed.append(d.get('code')); files += 1
    # A BASE IS NOT A BAR, SO THE STORE CANNOT SEE IT (24 December 2026). store/CODE.json holds bars and nothing else:
    # no BVPS, no EPS, no base. So a base lives in two files - fairvalue/inputs.json and fairvalue/ranges.json - and
    # until now nothing compared them. EXPA carried 15.82 in the row against 15.43 in inputs, the same equity over an
    # older share count, and its band was 2.5% high for as long as nobody read the two side by side. One row in 228 is
    # a history, not a promise: the check is cheap and it is here, in the publish path, next to the width.
    ip = os.path.join(root, 'fairvalue/inputs.json')
    if os.path.exists(ip):
        I = json.load(open(ip, encoding='utf-8')).get('rows') or {}
        _I = I
        _rp = os.path.join(root, 'fairvalue/ranges.json')
        _R = (json.load(open(_rp, encoding='utf-8')).get('rows') or {}) if os.path.exists(_rp) else {}
        for code, row in _R.items():
            i = I.get(code) or {}
            rb, ib = row.get('base'), i.get('base')
            if isinstance(rb, (int, float)) and isinstance(ib, (int, float)) and abs(float(rb) - float(ib)) > 0.005:
                warn.append('ranges.json %s base %s, inputs.json says %s' % (code, rb, ib))
            m = row.get('mult') or {}
            rng = row.get('range') or {}
            if all(isinstance(x, (int, float)) for x in (rb, m.get('low'), m.get('high'))) and isinstance(rng.get('low'), (int, float)):
                dp = row.get('dp', 2)
                for k in ('low', 'high'):
                    # THE BASE IS COMPARED AS STORED, WHICH MAY BE ROUNDED FOR DISPLAY (main, 24 December 2026). ASPI's
                    # EPS is 0.02944 and inputs.json stores 0.029, so base x mult gives 0.2581 where the band says 0.262 -
                    # a 1.5% gap that is the rounding, not a different peer set. The tolerance is 3%, wide enough for a
                    # display-rounded base and far narrower than a band from another peer set (ASPI's own was 15% off).
                    want_k = round(float(rb) * float(m[k]), dp)
                    if abs(float(rng[k]) - want_k) > max(10 ** -dp, 0.03 * abs(want_k)):
                        warn.append('ranges.json %s range.%s %s is not base x mult (%s)' % (code, k, rng[k], want_k))
                        break
    # THE MULTIPLES MUST BE THE CARD'S OWN (main, 24 December 2026). A card shows its peers and then shows multiples; a
    # reader who multiplies the peers he can see must get the multiples he can see, or the card asks him to trust a number
    # he cannot check against anything on the page. ASPI and TAQA stored a mult from a peer set the card does not carry.
    # Compared against the card's own `multiples`, not recomputed from its peer list: a card may curate its peers (FWRY
    # drops outliers, EFIH takes the median as its floor) and a check that recomputed quartiles would fail those correct
    # cards forever. WARN while rows are open, naming every code, because 31 are and that is a number, not a two-code fix.
    _mc = []
    for p_ in cards:
        try:
            d_ = json.load(open(p_, encoding='utf-8'))
        except Exception:
            continue
        c_ = d_.get('code') or os.path.basename(p_)[:-5]
        m_ = d_.get('multiples') or {}
        try:
            cm = (float(m_['low']), float(m_['base']), float(m_['high']))
        except Exception:
            continue
        _R2 = (json.load(open(os.path.join(root, 'fairvalue/ranges.json'), encoding='utf-8')).get('rows') or {}) if os.path.exists(os.path.join(root, 'fairvalue/ranges.json')) else {}
        for src, name in ((_I if os.path.exists(ip) else {}, 'inputs'), (_R2, 'ranges')):
            mm = (src.get(c_) or {}).get('mult') or {}
            try:
                sm = (float(mm['low']), float(mm['base']), float(mm['high']))
            except Exception:
                continue
            if max(abs(a - b) for a, b in zip(cm, sm)) / max(1e-9, abs(cm[1])) > 0.01:
                _mc.append('%s %s mult %s is not the card\'s multiples %s' % (c_, name, sm, tuple(round(x, 3) for x in cm)))
                break
    if _mc:
        print('WARN %d row(s) carry multiples the card does not print: %s' % (len(_mc), ', '.join(sorted({x.split()[0] for x in _mc}))))
        for x in _mc[:40]:
            print('  WARN ' + x)
    rp = os.path.join(root, 'fairvalue/ranges.json')
    if os.path.exists(rp):
        raw = open(rp, encoding='utf-8').read(); R = json.loads(raw); rows = R.get('rows') or {}
        for code, row in rows.items():
            want = width_pct(row.get('range')); have = row.get('width_pct')
            if want is None or have is None:
                continue
            if float(have) != want:
                bad.append('ranges.json %s width_pct %s, its own range gives %s' % (code, have, want))
        if fix and bad:
            # one surgical rewrite of the rows that disagree, leaving every other byte alone
            for code, row in rows.items():
                want = width_pct(row.get('range')); have = row.get('width_pct')
                if want is None or have is None or float(have) == want:
                    continue
                pat = re.compile(r'("%s":\s*\{.*?"width_pct":\s*)(-?[\d.]+)' % re.escape(code), re.S)
                raw, n = pat.subn(lambda m: m.group(1) + repr(float(want)), raw, count=1)
                if n: changed.append(code + ' (ranges)')
            open(rp, 'w', encoding='utf-8').write(raw); files += 1
    if fix and files:
        print('fixed %d card(s) and the ranges rows that disagreed: %s' % (len(changed), ', '.join(changed[:30])))
    # A BAND ITS OWN INPUTS DO NOT REPRODUCE IS REPORTED, NOT GATED, WHILE ANY ROW IS IN THAT STATE (24 December 2026).
    # Two are open - ASPI and TAQA - and neither can be closed by a guess about which side moved. A red that cannot go
    # green stops meaning broken, so this warns and names them until they are resolved, and then it becomes a failure.
    for w in warn[:30]:
        print('WARN ' + w)
    if warn:
        print('WARN %d band(s) its own inputs do not reproduce: reported, not gating yet' % len(warn))
    if bad:
        print('FAIL %d value(s) disagree with their own range' % len(bad))
        for b in bad[:30]: print('  ' + b)
        return 1
    print('width check: %d cards and %d ranges rows, every width_pct is its own range by the one function'
          % (len(cards), len(rows) if os.path.exists(rp) else 0))
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('root'); ap.add_argument('--fix', action='store_true')
    a = ap.parse_args(); sys.exit(main(os.path.abspath(a.root), a.fix))
