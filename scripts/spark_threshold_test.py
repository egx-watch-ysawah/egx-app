#!/usr/bin/env python3
"""spark_threshold_test.py ROOT [--win 20] [--move 0.05] [--min-firings 30] [--json OUT]: read-only. How each شرارة
threshold behaves over the history the store already holds, beside the same outcome for every stock-session.

WHY IT EXISTS. The three rules fire on 60 sessions, 300 per cent of the 20-session average volume, and RSI14 below 30.
Nothing in the repo, the commit history or the app states where those three numbers came from, and main's question on
25 December 2026 was whether they came from a study of EGX history or from general practice. This does not answer that
- only the record can - but it makes the answer matter less: the same rule at several thresholds over the same history,
each with its firing count beside its rate, and the unconditional rate underneath, so a threshold is chosen on numbers
rather than on how familiar it looks.

THE TIME SPLIT (main, 26 December 2026). The history is cut once, at a calendar date, and the two halves never share a
session. Every threshold is CHOSEN on the first half only - the one with the best rate among those that fired enough
times to mean anything - and then REPORTED on the second half untouched. A rule that holds on both halves is a rule; one
that holds only on the half it was tuned on is a fit.

NO WINDOW STRADDLES THE CUT. A fire whose 20-session outcome window is not finished inside its own half is not counted
in that half: an outcome read across the cut is the second half telling the first half how it turned out, which is the
leak the split exists to prevent. Those fires are counted and printed as "cut out" rather than silently dropped.

THE WINDOWS OVERLAP, SO THE OBSERVATION COUNT IS NOT THE EVIDENCE COUNT. Consecutive 20-session windows on one series
share 19 sessions, so 88,740 stock-sessions is nowhere near 88,740 independent trials. Each half prints how many
non-overlapping windows it actually carries (resolved sessions / WIN), and that is the number to weigh a rate against.

THE DEFINITIONS ARE THE LIVE ONES, copied rather than improved: a breakout fires when the close is above the highest
close of the previous L sessions and the session before was not above its own L-session high; a volume spike when the
session's volume is X times the mean of the previous 20 and the close rose; RSI14 crossing below the level. An outcome
is the app's: worked = a close at or above +5 per cent from the fire close before a close at or below -5 per cent,
within WIN sessions; failed = the other side first, or neither; pending = the window is still open. The baseline is the
same measurement taken from every stock-session in the same half, which is what "any ordinary stock" means on the sparks
page - and it is computed per half, because a rising second half lifts every rate in it and a baseline from the first
half would flatter the rules that fire there.

A threshold with few firings is printed with its count, never hidden: a rate on 4 firings is not evidence and this
script does not pretend otherwise. Stdlib only.
Usage: python3 scripts/spark_threshold_test.py <root> [--win 20] [--move 0.05] [--min-firings 30] [--json OUT]"""
import glob, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
WIN = 20
MOVE = 0.05
MIN_FIRINGS = 30
JSON_OUT = ''
for i, a in enumerate(sys.argv):
    if a == '--win' and i + 1 < len(sys.argv): WIN = int(sys.argv[i + 1])
    if a == '--move' and i + 1 < len(sys.argv):
        MOVE = float(sys.argv[i + 1])
    if a == '--min-firings' and i + 1 < len(sys.argv): MIN_FIRINGS = int(sys.argv[i + 1])
    if a == '--json' and i + 1 < len(sys.argv): JSON_OUT = sys.argv[i + 1]

def outcome(closes, i):
    """(result, sessions) from the close at i: worked / failed / pending, over the app's own rule"""
    c0 = closes[i]
    for k in range(i + 1, min(i + 1 + WIN, len(closes))):
        r = closes[k] / c0 - 1
        if r >= MOVE: return 'worked'
        if r <= -MOVE: return 'failed'
    if i + WIN >= len(closes): return 'pending'
    return 'failed'

def rsi(closes, n=14):
    out = [None] * len(closes)
    if len(closes) <= n: return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        g += max(d, 0.0); l += max(-d, 0.0)
    ag, al = g / n, l / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0.0)) / n
        al = (al * (n - 1) + max(-d, 0.0)) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out

series = []
for p in sorted(glob.glob(os.path.join(ROOT, 'store/*.json'))):
    code = os.path.basename(p)[:-5]
    try:
        bars = json.load(open(p, encoding='utf8')).get('bars') or []
    except Exception:
        continue
    bars = [b for b in bars if isinstance(b, list) and len(b) >= 6 and isinstance(b[0], str)]
    if len(bars) < 130: continue
    series.append((code, [str(b[0])[:10] for b in bars], [float(b[4]) for b in bars], [float(b[5]) for b in bars]))

# THE CUT IS A CALENDAR DATE, so no code's first half can contain a session that another code's second half contains.
ALL_DATES = sorted({d for _, ds, _, _ in series for d in ds})
CUT = ALL_DATES[len(ALL_DATES) // 2] if ALL_DATES else ''

def half_of(date):
    return 'first' if date <= CUT else 'second'

def in_half(ds, i, half):
    """Is this fire's OUTCOME WINDOW wholly inside `half`? A window that runs past the cut belongs to neither."""
    if i + WIN >= len(ds):
        return False                      # the window is still open at the end of the data
    return half_of(ds[i]) == half and half_of(ds[i + WIN]) == half

def measure(fires_fn, thr, half, want_dates=False):
    w = f = pend = cut_out = 0
    dates = []
    for code, ds, c, v in series:
        for i in fires_fn(c, v, thr):
            if in_half(ds, i, half):
                o = outcome(c, i)
                if o == 'worked': w += 1
                elif o == 'failed': f += 1
                else: pend += 1
                if want_dates: dates.append(ds[i])
            elif half_of(ds[i]) == half:
                cut_out += 1
    return {'worked': w, 'failed': f, 'pending': pend, 'cut_out': cut_out,
            'resolved': w + f, 'rate': (w / (w + f) * 100 if w + f else 0.0), 'dates': dates}

def baseline(half):
    return measure(lambda c, v, _t: range(1, len(c) - 1), None, half)

def independent(resolved):
    """Overlapping windows are not independent trials: one half carries about resolved/WIN of them."""
    return resolved // WIN

def breakout(c, v, L):
    out = []
    for i in range(L + 1, len(c)):
        if c[i] > max(c[i - L:i]) and c[i - 1] <= max(c[i - 1 - L:i - 1]): out.append(i)
    return out

def volspike(c, v, X):
    out = []
    for i in range(21, len(c)):
        m = sum(v[i - 20:i]) / 20.0
        if m > 0 and v[i] >= X * m and c[i] > c[i - 1]: out.append(i)
    return out

def rsi_cross(c, v, level):
    r = rsi(c)
    return [i for i in range(15, len(c)) if r[i - 1] is not None and r[i] is not None and r[i - 1] >= level and r[i] < level]

RULES = [
    ('breakout', 'close above the highest close of the previous L sessions', breakout, [40, 60, 80, 100]),
    ('volume', 'volume X times the previous 20-session mean, close up', volspike, [2.0, 2.5, 3.0, 4.0]),
    ('oversold', 'RSI14 crossing below the level', rsi_cross, [20, 25, 30, 35]),
]

b_first, b_second = baseline('first'), baseline('second')
# A DISTINCT-SESSION COUNT IS NOT A STOCK-SESSION COUNT, and the two are easy to confuse on this page: 620 is how many
# trading days the store covers, not how many observations. The stock-session totals are the baselines below.
print('history: %d codes, %d distinct sessions; cut at %s (store runs %s to %s)'
      % (len(series), len(ALL_DATES), CUT, ALL_DATES[0], ALL_DATES[-1]))
print('baseline first half: worked %d of %d = %.1f%% | independent windows ~%d'
      % (b_first['worked'], b_first['resolved'], b_first['rate'], independent(b_first['resolved'])))
print('baseline second half: worked %d of %d = %.1f%% | independent windows ~%d'
      % (b_second['worked'], b_second['resolved'], b_second['rate'], independent(b_second['resolved'])))
print()

report = {'cut': CUT, 'win': WIN, 'move': MOVE, 'min_firings': MIN_FIRINGS,
          'baseline': {'first': {k: b_first[k] for k in ('worked', 'resolved', 'rate', 'cut_out')},
                       'second': {k: b_second[k] for k in ('worked', 'resolved', 'rate', 'cut_out')}},
          'rules': {}}

for key, label, fn, thresholds in RULES:
    print(label)
    first = {t: measure(fn, t, 'first') for t in thresholds}
    # THE THRESHOLD IS CHOSEN HERE, ON THE FIRST HALF ONLY, and the second half is not consulted to choose it.
    eligible = [t for t in thresholds if first[t]['resolved'] >= MIN_FIRINGS]
    chosen = max(eligible, key=lambda t: first[t]['rate']) if eligible else max(thresholds, key=lambda t: first[t]['resolved'])
    second = measure(fn, chosen, 'second', want_dates=True)
    for t in thresholds:
        m = first[t]
        print('  first  %-6s firings %5d | resolved %5d | worked %4d | %5.1f%% | vs baseline %+5.1f | cut out %d'
              % (str(t), m['resolved'] + m['pending'], m['resolved'], m['worked'], m['rate'], m['rate'] - b_first['rate'], m['cut_out']))
    lift = second['rate'] - b_second['rate']
    survives = second['resolved'] >= MIN_FIRINGS and lift > 0
    print('  CHOSEN ON THE FIRST HALF: %s (%.1f%% there) -> second half: firings %d | resolved %d | worked %d | %.1f%% '
          '| vs baseline %+.1f | pending %d | cut out %d | independent windows ~%d | %s'
          % (chosen, first[chosen]['rate'], second['resolved'] + second['pending'], second['resolved'], second['worked'],
             second['rate'], lift, second['pending'], second['cut_out'], independent(second['resolved']),
             'SURVIVES' if survives else 'DOES NOT SURVIVE'))
    print()
    report['rules'][key] = {'chosen': chosen, 'first': {str(t): first[t] for t in thresholds},
                            'second': {k: second[k] for k in ('worked', 'failed', 'pending', 'cut_out', 'resolved', 'rate')},
                            'lift': lift, 'survives': survives,
                            'independent_windows': independent(second['resolved']),
                            # THE DATES THE SECOND-HALF FIGURES CAME FROM, so a reader (and the test) can check that
                            # not one of them is on the first half's side of the cut.
                            'second_dates': sorted(second['dates'])[:2000]}

if JSON_OUT:
    json.dump(report, open(JSON_OUT, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
