#!/usr/bin/env python3
"""spark_threshold_test.py ROOT [--win 20] [--move 0.05]: read-only. How each شرارة threshold behaves over the history
the store already holds, beside the same outcome for every stock-session.

WHY IT EXISTS. The three rules fire on 60 sessions, 300 per cent of the 20-session average volume, and RSI14 below 30.
Nothing in the repo, the commit history or the app states where those three numbers came from, and main's question on
25 December 2026 was whether they came from a study of EGX history or from general practice. This does not answer that
- only the record can - but it makes the answer matter less: the same rule at several thresholds over the same history,
each with its firing count beside its rate, and the unconditional rate underneath, so a threshold is chosen on numbers
rather than on how familiar it looks.

THE DEFINITIONS ARE THE LIVE ONES, copied rather than improved: a breakout fires when the close is above the highest
close of the previous L sessions and the session before was not above its own L-session high; a volume spike when the
session's volume is X times the mean of the previous 20 and the close rose; RSI14 crossing below the level. An outcome
is the app's: worked = a close at or above +5 per cent from the fire close before a close at or below -5 per cent,
within WIN sessions; failed = the other side first, or neither; pending = the window is still open. The baseline is the
same measurement taken from every stock-session, which is what "any ordinary stock" means on the sparks page.

A threshold with few firings is printed with its count, never hidden: a rate on 4 firings is not evidence and this
script does not pretend otherwise. Stdlib only.
Usage: python3 scripts/spark_threshold_test.py <root> [--win 20] [--move 0.05]"""
import glob, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
WIN = 20
MOVE = 0.05
for i, a in enumerate(sys.argv):
    if a == '--win' and i + 1 < len(sys.argv): WIN = int(sys.argv[i + 1])
    if a == '--move' and i + 1 < len(sys.argv):
        MOVE = float(sys.argv[i + 1])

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
    bars = [b for b in bars if isinstance(b, list) and len(b) >= 6]
    if len(bars) < 130: continue
    series.append((code, [float(b[4]) for b in bars], [float(b[5]) for b in bars]))

base_w = base_f = 0
for code, c, v in series:
    for i in range(1, len(c) - 1):
        o = outcome(c, i)
        if o == 'worked': base_w += 1
        elif o == 'failed': base_f += 1
base_rate = base_w / (base_w + base_f) if base_w + base_f else None
print('history: %d codes, %d stock-sessions; baseline worked %d of %d = %.1f%% (window %d sessions, move %.0f%%)'
      % (len(series), base_w + base_f, base_w, base_w + base_f, base_rate * 100 if base_rate else 0, WIN, MOVE * 100))
print()

def run(label, fire):
    print(label)
    for thr in fire[0]:
        w = f = pend = 0
        for code, c, v in series:
            for i in fire[1](c, v, thr):
                o = outcome(c, i)
                if o == 'worked': w += 1
                elif o == 'failed': f += 1
                else: pend += 1
        res = w + f
        rate = w / res * 100 if res else 0
        lift = rate - base_rate * 100 if base_rate else 0
        print('  %-14s firings %5d | resolved %5d | worked %4d | %.1f%% | vs baseline %+.1f | pending %d'
              % (str(thr), w + f + pend, res, w, rate, lift, pend))
    print()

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

run('breakout: close above the highest close of the previous L sessions', ([40, 60, 80, 100], breakout))
run('volume spike: volume X times the previous 20-session mean, close up', ([2.0, 2.5, 3.0, 4.0], volspike))
run('oversold: RSI14 crossing below the level', ([20, 25, 30, 35], rsi_cross))
