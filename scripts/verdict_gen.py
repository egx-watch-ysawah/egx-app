#!/usr/bin/env python3
"""verdict_gen.py: the decision word on a card, derived from the record and the range, or refused.

THE RULE IS NOT WRITTEN HERE YET, AND THAT IS DELIBERATE. Youssef has not confirmed how a good company becomes
«ادخل» rather than «استنى», and a word invented at 7pm is a guess with a number on it. So this file holds the
MACHINERY and one candidate rule, and it writes nothing until --write is passed with --rule confirmed.

Quality comes from the accounts, price comes from the range (main's proposal, 28 December 2026):
  good       the record's own bar: ROCE at or above 15% and free cash flow positive, with no warning_ar
  position   the card's price against its own printed range: below the low, inside it, above the high
  word       below -> ادخل, inside -> استنى, above -> متدخلش

WHAT MAKES A WORD REAL: it has to reproduce from the record it sits on. The ROCE must be the record's own
operating profit over its own capital employed, the FCF its own ocf minus its own capex, within the same tolerance the
page uses (ui2026/CapitalReturns.tsx: 0.06 on the ratio, max(0.11, 0.1% of value) on the flow). A record whose numbers
do not reproduce gets NO word and a stated reason - the same refusal discipline as the ROCE chip, because a verdict on
a stock is the last thing on this site that may be a guess.

The reason travels with the word: why_ar says what the accounts showed and where the price sat, in one sentence, and
bar_ar states the bar it was judged against, so a reader can check the judgement rather than trust it.

Usage:
  python3 scripts/verdict_gen.py . --check              # report only, the default
  python3 scripts/verdict_gen.py . --write --rule confirmed
Stdlib only.
"""
import argparse, json, os, sys

ROCE_MIN = 15.0            # BONY's own bar_ar: «عائد على رأس المال المستخدم ١٥٪ أو أكتر»
WARNING_BLOCKS = True      # a record carrying warning_ar cannot be a clean good


def load(path):
    with open(path, encoding='utf8') as fh:
        return json.load(fh)


def roce_reproduces(r):
    if not isinstance(r, dict) or r.get('refused') is True:
        return False, 'the ROCE is refused on the record: %s' % (r.get('reason_ar') or 'no reason given')
    v, op, ce = r.get('value'), r.get('operating_profit'), r.get('capital_employed')
    if not isinstance(v, (int, float)):
        return False, 'the ROCE has no value on the record'
    if not isinstance(op, (int, float)) or not isinstance(ce, (int, float)) or ce == 0:
        return False, 'the ROCE inputs (operating profit, capital employed) are not on the record'
    if abs((op / ce) * 100 - v) > 0.06:
        return False, 'the ROCE does not reproduce: %.2f over %.2f is %.2f%%, the record says %.2f%%' % (op, ce, op / ce * 100, v)
    return True, ''


def fcf_reproduces(f):
    if not isinstance(f, dict) or f.get('refused') is True:
        return False, 'the free cash flow is refused on the record: %s' % (f.get('reason_ar') or 'no reason given')
    v, ocf, capex = f.get('value'), f.get('ocf'), f.get('capex')
    if not isinstance(v, (int, float)):
        return False, 'the free cash flow has no value on the record'
    if not isinstance(ocf, (int, float)) or not isinstance(capex, (int, float)):
        return False, 'the free cash flow inputs (operating cash flow, capex) are not on the record'
    if abs(ocf - capex - v) > max(0.11, abs(v) * 1e-6):
        return False, 'the free cash flow does not reproduce: %.1f minus %.1f is %.1f, the record says %.1f' % (ocf, capex, ocf - capex, v)
    return True, ''


def position(price, band):
    """below / inside / above, from the card's own printed band. No band, no position."""
    if not isinstance(band, dict):
        return None, 'the card prints no range'
    lo, hi = band.get('low'), band.get('high')
    if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)) or not isinstance(price, (int, float)):
        return None, 'the card has no usable price or band'
    if price < lo:
        return 'below', ''
    if price > hi:
        return 'above', ''
    return 'inside', ''


def decide(rec, row):
    """(word, why_ar, bar_ar) or (None, reason, '') - one of the two, never both."""
    ok_r, why_r = roce_reproduces(rec.get('roce'))
    if not ok_r:
        return None, why_r, ''
    ok_f, why_f = fcf_reproduces(rec.get('fcf'))
    if not ok_f:
        return None, why_f, ''
    roce = rec['roce']['value']
    fcf = rec['fcf']['value']
    warn = str(rec.get('warning_ar') or '').strip()
    good = roce >= ROCE_MIN and fcf > 0 and not (WARNING_BLOCKS and warn)
    pos, why_p = position((row or {}).get('price'), (row or {}).get('range'))
    if pos is None:
        return None, why_p, ''
    word = 'ادخل' if pos == 'below' else ('استنى' if pos == 'inside' else 'متدخلش')
    if not good and word == 'ادخل':
        # quality and price disagree, and the reader gets the cautious side plus the reason, never a silent override
        word = 'استنى'
    why = ('العائد على رأس المال المستخدم %.1f%% والتدفق الحر %.1f مليون، والسعر %s النطاق اللي بنحسبه.'
           % (roce, fcf / 1000.0, {'below': 'تحت', 'inside': 'جوه', 'above': 'فوق'}[pos]))
    if warn:
        why += ' وفيه تحفظ: ' + warn
    bar = ('العتبة: عائد على رأس المال المستخدم %.0f%% أو أكتر وتدفق حر موجب من غير تحفظ، والسعر تحت النطاق '
           '(%s) أو جواه (%s) أو فوقه (%s).' % (ROCE_MIN, 'ادخل', 'استنى', 'متدخلش'))
    return word, why, bar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--check', action='store_true', help='report only (the default)')
    ap.add_argument('--write', action='store_true', help='write the words (requires --rule confirmed)')
    ap.add_argument('--rule', default='', help='the confirmed rule; nothing is written without it')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    recs = load(os.path.join(root, 'fairvalue/capital_returns.json'))
    slim = (load(os.path.join(root, 'fairvalue/ranges_slim.json')) or {}).get('rows') or {}
    words, refused = {}, {}
    for code, rec in sorted(recs.items()):
        if not isinstance(rec, dict) or not rec:
            refused[code] = 'the record is empty'
            continue
        w, why, bar = decide(rec, slim.get(code))
        if w:
            words[code] = {'decision': w, 'why_ar': why, 'bar_ar': bar}
        else:
            refused[code] = why
    print('verdicts derivable: %d, refused: %d, records: %d' % (len(words), len(refused), len(recs)))
    for code in sorted(words):
        print('  WORD     %-6s %s' % (code, words[code]['decision']))
    for code in sorted(refused):
        print('  REFUSED  %-6s %s' % (code, refused[code]))
    if not a.write:
        print('dry run: nothing written (pass --write --rule confirmed)')
        return 0
    if a.rule != 'confirmed':
        print('STOP: no confirmed rule named. A verdict written under an unconfirmed rule is a guess with a number on it.')
        return 2
    for code, v in words.items():
        recs[code]['verdict'] = v
    p = os.path.join(root, 'fairvalue/capital_returns.json')
    raw = open(p, encoding='utf8').read()
    tail = '\n' if raw.endswith('\n') else ''
    out = json.dumps(recs, ensure_ascii=False, indent=1, sort_keys=False) + tail
    open(p, 'w', encoding='utf8').write(out)
    print('wrote %d verdict(s) into fairvalue/capital_returns.json' % len(words))
    return 0


if __name__ == '__main__':
    sys.exit(main())
