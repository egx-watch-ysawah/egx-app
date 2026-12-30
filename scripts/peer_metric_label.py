#!/usr/bin/env python3
"""peer_metric_label.py - give a peer row the name of the metric it already carries.

THE FAULT: some cards hold peer rows as {"code","name","value","date","source"} - a number with no field saying
whether it is a P/E or a P/B. The card's own peer table reads `pe`/`pb` and drops such a row, and so does the card
face. BINV is the plain case: its basis line reads «مكرر القيمة الدفترية من 0.68 لـ 1.71», the two numbers are in the
record as `value`, and the card can describe a band it cannot draw.

THE RULE, AND IT NEVER GUESSES:
  1. the card's own basis AND its multiples labels must name exactly one metric - «مكرر الربحية» (P/E) or
     «مكرر القيمة الدفترية» (P/B). A card that names both, or neither, is refused;
  2. the numbers must confirm the metric: the card's own quartiles (q1/median/q3, or the median in peer_stats) must
     reproduce from the sorted values by the method the record says it used (interpolated, index = p*(n-1));
  3. then `pe` or `pb` is written BESIDE the original `value`, which is never removed, and the row's other fields are
     untouched.
A card that fails either test is reported with the reason and left exactly as it is. Idempotent: a row that already
carries pe or pb is skipped.

Usage: python3 scripts/peer_metric_label.py [--write] [--code CODE ...]
Without --write it reports and changes nothing.
"""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PB = os.path.join(ROOT, 'studies_rest/studies_rest/pb')

PE_WORDS = ('مكرر الربحية', 'مكرر ربحية', 'P/E')
PB_WORDS = ('مكرر القيمة الدفترية', 'P/B')


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def metric_named(*texts):
    """Exactly one metric named, or None. Both or neither is a refusal, not a coin toss."""
    blob = ' '.join(str(t or '') for t in texts)
    pe = any(w in blob for w in PE_WORDS)
    pb = any(w in blob for w in PB_WORDS)
    if pe and not pb:
        return 'pe'
    if pb and not pe:
        return 'pb'
    return None


def quantile(sorted_vals, p):
    """The record's own method: interpolated, index = p*(n-1)."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    idx = p * (n - 1)
    lo = int(idx)
    hi = min(lo + 1, n - 1)
    frac = idx - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def reproduces(vals, d):
    """Do the card's own quartiles come out of these numbers? A tolerance, because the card rounds what it prints."""
    s = sorted(vals)
    ml = d.get('multiples') if isinstance(d.get('multiples'), dict) else {}
    ps = d.get('peer_stats') if isinstance(d.get('peer_stats'), dict) else {}
    checks = []
    if num(ml.get('q1')):
        checks.append((quantile(s, 0.25), float(ml['q1'])))
    if num(ml.get('median')):
        checks.append((quantile(s, 0.5), float(ml['median'])))
    elif num(ps.get('median')):
        checks.append((quantile(s, 0.5), float(ps['median'])))
    if num(ml.get('q3')):
        checks.append((quantile(s, 0.75), float(ml['q3'])))
    if not checks:
        return False, 'no quartiles in the record to check the numbers against'
    for got, want in checks:
        tol = max(0.02, abs(want) * 0.005)
        if abs(got - want) > tol:
            return False, 'quartiles do not reproduce from these values (computed %.4f, record %.4f)' % (got, want)
    return True, ''


def main():
    write = '--write' in sys.argv
    only = set(a.upper() for a in sys.argv[1:] if not a.startswith('--')) or None
    labelled, refused, clean = [], [], 0
    for f in sorted(glob.glob(os.path.join(PB, '*.json'))):
        code = os.path.basename(f)[:-5]
        if only and code not in only:
            continue
        d = json.load(open(f, encoding='utf-8'))
        if not isinstance(d, dict):
            continue
        peers = d.get('peers')
        if not isinstance(peers, list):
            continue
        bare = [p for p in peers if isinstance(p, dict) and not (num(p.get('pe')) or num(p.get('pb'))) and num(p.get('value'))]
        if not bare:
            continue
        metric = metric_named(d.get('basis'), (d.get('multiples') or {}).get('labels') if isinstance(d.get('multiples'), dict) else '', d.get('basis_type'))
        if not metric:
            refused.append((code, 'the card names both metrics or neither, so the field cannot be chosen'))
            continue
        vals = [float(p['value']) for p in bare]
        ok, why = reproduces(vals, d)
        if not ok:
            refused.append((code, why))
            continue
        if write:
            # A TEXT SPLICE, NEVER A RE-SERIALIZE (the same rule build.mjs states for card_templates): node rewrites
            # Python's 24.0 as 24 and every byte of the file moves, which turns a twelve-key repair into a 300-line
            # diff nobody can read. The new field goes in beside the old one inside the peers array and nothing else
            # in the file changes.
            raw = open(f, encoding='utf-8').read()
            start = raw.find('"peers"')
            if start < 0:
                refused.append((code, 'peers block not found in the file text'))
                continue
            end = raw.find(']', start)
            block = raw[start:end]
            fixed, n = re.subn(r'"value":\s*(-?[\d.]+)', '"%s": \\1, "value": \\1' % metric, block)
            if n != len(bare):
                refused.append((code, 'text splice found %d value field(s) in the peers block, expected %d' % (n, len(bare))))
                continue
            open(f, 'w', encoding='utf-8').write(raw[:start] + fixed + raw[end:])
        labelled.append((code, metric, len(bare)))
        clean += 1
    for code, metric, n in labelled:
        print('%s %s %d row(s)%s' % (code, metric.upper(), n, '' if write else '  (dry run)'))
    for code, why in refused:
        print('REFUSED %s: %s' % (code, why))
    print('%d card(s) %s, %d refused' % (clean, 'labelled' if write else 'would be labelled', len(refused)))


if __name__ == '__main__':
    main()
