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
    # THE GUARD DEREFERENCED WHAT IT HAD JUST TESTED (1 January 2027). One expression tested `not isinstance(r, dict)` and
    # then read r.get('reason_ar') in its body, so a record whose roce is null raised AttributeError instead of being
    # skipped - and a crash is read by whoever runs this next as "the rule ran and moved nothing", which is the false pass
    # this whole week has been about. The two cases are now separate and each says which one it is.
    if not isinstance(r, dict):
        return False, 'the record carries no ROCE at all (the key is absent or null)'
    if r.get('refused') is True:
        return False, 'the ROCE is refused on the record: %s' % (r.get('reason_ar') or 'no reason given')
    # THE INPUTS HAVE TWO NAMES AND THIS READ ONE (1 January 2027). The records carry the pair as operating_profit and
    # capital_employed on the older ones and as numerator and base on the ones pod10 writes - the same two numbers, named
    # for what they are. Reading only the first pair refused 62 of 156 records with «the inputs are not on the record»
    # when they were on the record under the other name, which is the fault the card was fixed for an hour earlier.
    # CapitalReturns.tsx lines 349-366 hold the same tolerance for the same reason: THE TWO LISTS MUST MOVE TOGETHER, and
    # test_roce_names_agree.py fails when they do not.
    NUM_NAMES = ('operating_profit', 'numerator')
    DEN_NAMES = ('capital_employed', 'base')
    v = r.get('value')
    op = next((r.get(k) for k in NUM_NAMES if isinstance(r.get(k), (int, float))), None)
    ce = next((r.get(k) for k in DEN_NAMES if isinstance(r.get(k), (int, float))), None)
    if not isinstance(v, (int, float)):
        return False, 'the ROCE has no value on the record'
    if op is None or ce is None or ce == 0:
        return False, 'the ROCE inputs (operating profit, capital employed - also recorded as numerator and base) are not on the record'
    if abs((op / ce) * 100 - v) > 0.06:
        return False, 'the ROCE does not reproduce: %.2f over %.2f is %.2f%%, the record says %.2f%%' % (op, ce, op / ce * 100, v)
    return True, ''


def fcf_reproduces(f):
    # the same shape as roce_reproduces, and it had the same fault: a null fcf would have dereferenced too.
    if not isinstance(f, dict):
        return False, 'the record carries no free cash flow at all (the key is absent or null)'
    if f.get('refused') is True:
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
    words, refused, skipped, crashed = {}, {}, {}, []
    for code, rec in sorted(recs.items()):
        # A NON-RECORD KEY IS NAMED, NOT COUNTED AS A RECORD (1 January 2027). _source_rule sits at the top level of
        # capital_returns.json as a string: one tally counted it as a 90th record and this script would have called it
        # "the record is empty". Both readings are wrong in the same direction - a note about the file presented as a
        # stock - so it is printed by name as skipped, and the record count excludes it.
        if not isinstance(rec, dict):
            skipped[code] = type(rec).__name__
            continue
        if not rec:
            refused[code] = 'the record is empty'
            continue
        try:
            w, why, bar = decide(rec, slim.get(code))
        except Exception as e:  # noqa: BLE001 - named below, never swallowed
            crashed.append((code, '%s: %s' % (type(e).__name__, e)))
            continue
        if w:
            words[code] = {'decision': w, 'why_ar': why, 'bar_ar': bar}
        else:
            refused[code] = why
    print('records: %d, non-record keys skipped: %d, verdicts derivable: %d, refused: %d'
          % (len(recs) - len(skipped), len(skipped), len(words), len(refused)))
    for key, kind in sorted(skipped.items()):
        print('  SKIPPED KEY %-14s not a record (%s), so it is not a stock and carries no verdict' % (key, kind))
    for code, why in sorted(crashed):
        print('  CRASHED  %-6s %s' % (code, why))
    for code in sorted(words):
        print('  WORD     %-6s %s' % (code, words[code]['decision']))
    for code in sorted(refused):
        print('  REFUSED  %-6s %s' % (code, refused[code]))
    no_roce = sorted(c for c, r in refused.items() if 'carries no ROCE at all' in r)
    print('records with no ROCE at all: %d%s' % (len(no_roce), (' - ' + ', '.join(no_roce)) if no_roce else ''))
    # A CRASH IS NOT A NO-OP (1 January 2027). If any record threw, the run ends non-zero and says so: a script that
    # prints a summary and exits 0 after failing to judge a record reads as "the rule ran and moved nothing", which is
    # how a false pass gets generated.
    if crashed:
        print('STOP: %d record(s) could not be judged at all (%s). Nothing was written and this run is not a pass.'
              % (len(crashed), ', '.join(c for c, _ in crashed)))
        return 1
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
