#!/usr/bin/env python3
"""band_shape_census.py ROOT: the cards band_drift_check reports, grouped by the SHAPE of their band sentence.

WHY IT EXISTS. band_drift_check says which cards disagree with ranges.json. It does not say what kind of work each one
is, and the kinds are not interchangeable: a sentence that prints a percentage derived from the band cannot be repaired
by substituting a new band (move the band and the percentage is wrong), while a sentence that prints the band alone can.
So before anything is written, this groups the population by shape and prints the biggest group first.

THE CLASSES, decided from the sentence alone:
  PAIR+PCT    the sentence prints a band pair AND a percentage. Regeneration: the percentage has to be recomputed from
              the new band and the price, so this is a generator job, one shape at a time.
  PAIR-ONLY   the sentence prints a band pair and no percentage, and the pair matches the card's own range field.
              Safe to substitute: the field and the sentence move together.
  THIRD       the sentence prints a band pair that matches neither the card's range field nor ranges.json. Two numbers
              are wrong, not one, and which source the sentence was written from is unknown - read the card.
  SINGLE      the sentence prints one endpoint (a floor or a ceiling) and a percentage off it. No pair to substitute.
  NO-BAND     the sentence prints no band number at all; the field is the only place the band lives.

and, separately, one class for cards whose FIELD is right:
  STALE-SENTENCE  the field agrees with ranges.json and the sentence prints a band the field does not carry.
              band_drift_check reads the field only and calls these clean, and since band_text_sync refuses to rewrite a
              sentence that prints a percentage, a band move leaves some of them behind. This is where they are listed.

Templates are the sentence with every number replaced by N, so two cards printed from the same generator land in the same
bucket. That is the unit the regeneration job works in: the biggest bucket is the one most readers see.

Usage: python3 scripts/band_shape_census.py <root> [-v]
"""
import glob, json, os, re, sys, collections

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv
TOL = 0.005 + 1e-9                      # same rule as band_drift_check.py: half a piastre on every endpoint
PAIR = re.compile(r'([\d,]+(?:\.\d+)?)\s*(?:إلى|لـ|ل|الى|-|–|حتى)\s*([\d,]+(?:\.\d+)?)')
SINGLE = re.compile(r'\(([\d,]+(?:\.\d+)?)\)')
NUM = re.compile(r'\d[\d,]*(?:\.\d+)?')
AR = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')

def num(s):
    return float(s.translate(AR).replace(',', ''))

def close(a, b):
    return a is not None and b is not None and abs(a - b) <= TOL

def band_of(row):
    b = row.get('base'); m = row.get('mult') or {}
    if not isinstance(b, (int, float)):
        return None
    if not all(isinstance(m.get(k), (int, float)) for k in ('low', 'base', 'high')):
        return None
    return (b * m['low'], b * m['base'], b * m['high'])

def template(s):
    return NUM.sub('N', s.translate(AR))

def main():
    rows = json.load(open(os.path.join(ROOT, 'fairvalue/ranges.json'), encoding='utf8')).get('rows') or {}
    groups = collections.defaultdict(list)
    disagree = 0
    for p in sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(p, encoding='utf8'))
        code = d.get('code') or os.path.basename(p)[:-5]
        rng = d.get('range') or {}
        want = band_of(rows.get(code))
        if want is None or rng.get('low') is None:
            continue
        have = (float(rng['low']), float(rng['base']), float(rng['high']))
        agrees = max(abs(have[i] - want[i]) for i in range(3)) <= TOL
        hl = d.get('headline_ar') or ''
        pct = '%' in hl or '٪' in hl
        m = PAIR.search(hl)
        pair = (num(m.group(1)), num(m.group(2))) if m else None
        single = None
        if pair is None:
            sm = SINGLE.search(hl)
            single = num(sm.group(1)) if sm else None
        if pair:
            on_field = close(pair[0], have[0]) and close(pair[1], have[2])
            on_want = close(pair[0], want[0]) and close(pair[1], want[2])
        else:
            on_field = on_want = False
        if single is not None:
            on_field = close(single, have[0]) or close(single, have[2])
            on_want = close(single, want[0]) or close(single, want[2])

        if agrees:
            # THE OTHER POPULATION, and the one a refusal creates: the field is right and the sentence prints a band the
            # field does not carry. band_drift_check reads the field only, so it calls such a card clean, and since
            # band_text_sync now refuses to touch a sentence that prints a percentage, a band move leaves some of these
            # behind. A sentence that prints no band at all is not in here: there is nothing to compare.
            if (pair or single is not None) and not on_field:
                groups['STALE-SENTENCE'].append((code, template(hl)))
            continue
        disagree += 1
        if pair:
            if on_field or on_want:
                kind = 'PAIR+PCT' if pct else 'PAIR-ONLY'
            else:
                kind = 'THIRD'
        elif single is not None:
            kind = 'SINGLE'
        else:
            kind = 'NO-BAND'
        groups[kind].append((code, template(hl)))

    stale = groups.get('STALE-SENTENCE') or []
    print('shape census: %d cards disagree with ranges.json; %d more print a band their own field does not carry'
          % (disagree, len(stale)))
    for kind in ('PAIR+PCT', 'THIRD', 'SINGLE', 'NO-BAND', 'PAIR-ONLY', 'STALE-SENTENCE'):
        items = groups.get(kind) or []
        if not items:
            continue
        print('\n%s: %d cards' % (kind, len(items)))
        buckets = collections.OrderedDict()
        for code, t in items:
            buckets.setdefault(t, []).append(code)
        for t, codes in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
            print('  %2d  %s' % (len(codes), ' '.join(codes)))
            if VERBOSE or len(codes) > 1:
                print('      shape: %s' % t[:170])
    return 0

if __name__ == '__main__':
    sys.exit(main())
