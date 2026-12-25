#!/usr/bin/env python3
"""band_rewrite_test.py ROOT: does band_text_sync actually write the new band into a sentence, and is it safe to let it?

THE REASON THIS TEST IS WRITTEN THIS WAY, in the terms the mistake was found in (25 December 2026):

    A ROUND TRIP PROVES NOTHING ABOUT A DERIVED FIGURE. The test run first moved a band to a new value and then moved it
    back, and every card passed. It passed because the second move restores the input, and any figure derived from the
    input is restored by the same move that broke it. A round trip cannot see what it never changes: the sentence's
    percentage was stale before the move and stale after it, and the test reported green twice.

    So this test moves the band to a WRONG value - one no card carries by accident - and requires the text to come back
    carrying the NEW value. A sentence still carrying the old band after a rewrite has not been rewritten, whatever the
    rewriter returned.

AND THE SECOND THING IT ASSERTS, which is what makes a write safe: a sentence that prints a percentage off the band must
not be written by substitution at all. The rewriter moves the pair and leaves the percentage, so the card would publish a
band that agrees and a percentage that does not. Every changed sentence that still carries a percentage is therefore a
FAILURE of the write rule, not a pass of the rewrite. Those cards belong to the sentence-regeneration job instead.

It runs the shipping script, not a copy of its logic: the cards are copied to a scratch root, every range is moved by
WRONG, the old ranges are left in a scratch "before" directory, and band_text_sync.py is invoked exactly as the build
invokes it. Nothing in the repo is touched. Exit 0 when every changed sentence carries the new band and none carries a
percentage; exit 1 otherwise, naming the cards.
Usage: python3 scripts/band_rewrite_test.py <root> [-v]
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv
WRONG = 1.37                                    # added to every endpoint: no band carries this by accident
PCT = re.compile(r'\d+(?:\.\d+)?\s*%')
PAIR = re.compile(r'([\d,]+(?:\.\d+)?)\s*(?:لـ|إلى|الى|الي|/|-|–)\s*([\d,]+(?:\.\d+)?)')

def lit_tol(lit):
    """Half a unit of the literal's last printed place - the same rule band_drift_check and band_text_sync use. A
    writer that prints 36.17 as 36.2 in a sentence whose numbers carry one decimal has not lost the value, so a test
    comparing strings instead of numbers reports a defect that is its own blind spot."""
    d = len(lit.split('.')[1]) if '.' in lit else 0
    return 0.5 * 10 ** -d + 1e-9

def prints_band(s, band):
    for m in PAIR.finditer(s):
        if (abs(float(m.group(1).replace(',', '')) - band['low']) <= lit_tol(m.group(1))
                and abs(float(m.group(2).replace(',', '')) - band['high']) <= lit_tol(m.group(2))):
            return True
    return False
SUB = os.path.join('studies_rest', 'studies_rest', 'pb')

def texts(d):
    return {k: v for k, v in d.items() if isinstance(v, str)} | {
        k: v for k, v in d.items() if isinstance(v, list) and all(isinstance(x, str) for x in v)}

def main():
    tmp = tempfile.mkdtemp(prefix='band_rewrite_test.')
    try:
        # band_text_sync reads its "before" cards from a FLAT directory of the pb files, not from a tree that mirrors
        # the repo; getting that wrong makes every card look unchanged, which is a green test that tested nothing.
        os.makedirs(os.path.join(tmp, 'root', SUB))
        os.makedirs(os.path.join(tmp, 'before'))
        cards = {}
        for p in sorted(glob.glob(os.path.join(ROOT, SUB, '*.json'))):
            name = os.path.basename(p)
            d = json.load(open(p, encoding='utf8'))
            rng = d.get('range') or {}
            if not all(isinstance(rng.get(k), (int, float)) for k in ('low', 'base', 'high')):
                continue
            old = {k: float(rng[k]) for k in ('low', 'base', 'high')}
            new = {k: round(old[k] + WRONG, 2) for k in ('low', 'base', 'high')}
            before = dict(d); before['range'] = old
            moved = dict(d); moved['range'] = new
            json.dump(before, open(os.path.join(tmp, 'before', name), 'w', encoding='utf8'), ensure_ascii=False)
            json.dump(moved, open(os.path.join(tmp, 'root', SUB, name), 'w', encoding='utf8'), ensure_ascii=False)
            cards[name] = (d.get('code') or name[:-5], texts(d), new, old)
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'band_text_sync.py'),
                            os.path.join(tmp, 'root'), os.path.join(tmp, 'before')],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout[-2000:]); print(r.stderr[-2000:])
            return 1
        changed = failed = with_pct = 0
        for name, (code, orig, new, old) in cards.items():
            after = texts(json.load(open(os.path.join(tmp, 'root', SUB, name), encoding='utf8')))
            for k, s in orig.items():
                a = after.get(k)
                if not isinstance(a, str) or a == s:
                    continue                             # this field was not claimed by the rewriter
                changed += 1
                carries_new = prints_band(a, new)
                carries_old = prints_band(a, old)
                has_pct = bool(PCT.search(s))
                if has_pct:
                    with_pct += 1
                if carries_old or not carries_new or has_pct:
                    failed += 1
                    why = ('kept the OLD endpoint' if carries_old else
                           'did not print the new band' if not carries_new else
                           'carries a percentage the substitution does not recompute')
                    print('FAIL %-6s %-11s %s' % (code, k, why))
                elif VERBOSE:
                    print('ok   %-6s %-11s %s' % (code, k, a[:90]))
        print('rewrite test: %d field(s) changed, %d of them quote a percentage, %d failed'
              % (changed, with_pct, failed))
        print('  a changed field must carry the NEW band (moved to a wrong value, never round-tripped) and no percentage')
        if with_pct:
            print('  %d changed field(s) quote a band and a percentage: those cards are the regeneration job, not a '
                  'substitution' % with_pct)
        return 1 if failed else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    sys.exit(main())
