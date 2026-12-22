#!/usr/bin/env python3
"""gate_run.py: run one build gate and say what its exit meant.

A run has two outcomes that can differ: DATA PUBLISHED and RUN GREEN. A gate that proves a number wrong may stop the
publish. A gate that reports wording, layout, generated-file hygiene or a shape it cannot interpret must fail loudly and
let the data publish. And a gate that CRASHES belongs to neither: a program falling over proves nothing about the data,
so treating its silence as a verdict is the worst possible reading (20 December 2026: close_build_check.py crashed with
KeyError 'after' on o1['MASR']['after'] because pilot_peer_reprice skips MASR with a stated reason, the build died with
exit 1 and no list, and two hours went into hunting an assertion that was never printed).

Three outcomes, three codes, and the wrapper never confuses them:
  0  pass
  2  a verdict on a number (only a gate declared --class numbers can return this)
  3  anything else: a report, or a crash. Named, loud, and the data publishes.

Usage:
  python3 scripts/gate_run.py --class numbers|reports --name "publish guard" -- python3 scripts/publish_guard.py .
  python3 scripts/gate_run.py --verdict numbers    # exit 1 when any numbers gate returned a verdict, else 0
  python3 scripts/gate_run.py --verdict any        # exit 1 when anything failed, else 0 (the red-run step)

Every run appends one JSON line to $GATE_LEDGER (default gate_ledger.jsonl) so the verdict steps read the same record the
gate wrote, not a second interpretation of it. A crash is recognised two ways: a child exit code that is neither 0 nor 1,
or a Python traceback on its output. Both are reported with the gate's own name and the last line of its output.
"""
import argparse, json, os, subprocess, sys

LEDGER = os.environ.get('GATE_LEDGER', 'gate_ledger.jsonl')


def append(rec):
    with open(LEDGER, 'a', encoding='utf8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def run_one(klass, name, cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or '') + (p.stderr or '')
    crash = p.returncode not in (0, 1) or 'Traceback (most recent call last)' in out
    if p.returncode == 0:
        verdict = 'pass'
    elif crash:
        verdict = 'crash'
    elif klass == 'numbers':
        verdict = 'verdict'
    else:
        verdict = 'report'
    last = next((l.strip() for l in reversed(out.splitlines()) if l.strip()), '')
    rec = {'gate': name, 'class': klass, 'exit': p.returncode, 'verdict': verdict, 'last': last[:400]}
    append(rec)
    if verdict == 'pass':
        print('GATE %s: pass' % name)
        return 0
    code = 2 if verdict == 'verdict' else 3
    tag = 'error' if verdict == 'verdict' else 'warning'
    print('::%s title=gate %s (%s)::%s %s: %s' % (tag, name, klass, verdict, name, last))
    print('GATE %s: %s (child exit %d)' % (name, verdict, p.returncode))
    return code


def verdict(kind):
    if not os.path.exists(LEDGER):
        print('gate ledger: no gates ran')
        return 0
    recs = [json.loads(l) for l in open(LEDGER, encoding='utf8') if l.strip()]
    bad = [r for r in recs if r['verdict'] == 'verdict'] if kind == 'numbers' else [r for r in recs if r['verdict'] != 'pass']
    for r in bad:
        print('  %-10s %-34s %s' % (r['verdict'], r['gate'], r['last'][:120]))
    print('gate verdict (%s): %d gate(s) ran, %d failed' % (kind, len(recs), len(bad)))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--class', dest='klass', choices=['numbers', 'reports'])
    ap.add_argument('--name')
    ap.add_argument('--verdict', choices=['numbers', 'any'])
    ap.add_argument('cmd', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.verdict:
        return verdict(a.verdict)
    if not a.klass or not a.name or not a.cmd:
        ap.error('--class, --name and a command are required')
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == '--' else a.cmd
    return run_one(a.klass, a.name, cmd)


if __name__ == '__main__':
    sys.exit(main())
