#!/usr/bin/env python3
"""verdict_rule.py: the verdict word, derived from the record, or a refusal that names what is missing.

The rule is not written here. It is written in the record, verbatim, in `verdict_rule_ar` on ALCN, TALM and MCQE:

  «الحكم مبيبقاش أقوى من الدليل: الجودة تفشل = متدخلش مهما كان النطاق. الجودة تعدّي والسعر برّه النطاق بثقة
   متوسطة أو أعلى = متدخلش. الجودة تعدّي والسعر برّه النطاق بثقة ضعيفة = استنى و«النطاق ضعيف» مطبوع.
   الجودة تعدّي والسعر جوه النطاق = ادخل. الجودة تعدّي ومفيش نطاق = استنى.»

and the quality bar is in every `bar_ar`: 15% a year on capital employed, pro-rated to the period the statements cover
(9 months = 11.25%), with positive free cash flow and no warning. This script implements that and nothing else.

WHAT "POSITIVE FREE CASH FLOW" REQUIRES (main, 31 December 2026). A bare fcf value cannot answer whether free cash flow
is positive; it can only assert it. ORHD is the proof: its field held the OPERATING cash, 1,456,754,167, while its own
drawer note said the free cash flow was minus 589.9 million, and the quality gate passed a company with negative free
cash flow. So a value is accepted only when the record also carries the arithmetic that reproduces it - ocf and capex
beside the value (capex stored negative, so value = ocf + capex), or a build note inside the value, or a drawer note
that spells the subtraction out and reproduces to the value. Anything else is REFUSED by name, and the figure stays on
the card: this refuses the WORD, never the number.

  python3 scripts/verdict_rule.py                 # counts, refusals by reason, and the words
  python3 scripts/verdict_rule.py --write         # writes fairvalue/verdicts.json
  python3 scripts/verdict_rule.py --check         # fails if a stored word disagrees with the rule (exit 1)

A RECORD THAT CARRIES A WORD THE RULE DOES NOT PRODUCE IS A FAILURE, not a warning: the point of deriving the word is
that a face cannot obey a rule only when someone remembers to.
"""
import json
import os
import re
import sys

AR = '٠١٢٣٤٥٦٧٨٩'
UNIT = {'مليار': 1e9, 'مليون': 1e6, 'ألف': 1e3, 'الف': 1e3}
STRONG = ('medium', 'strong', 'very_strong', 'high')


def norm(s):
    return str(s).translate(str.maketrans(AR, '0123456789')).replace('٬', '').replace('٫', '.').replace(',', '')


def num(v):
    while isinstance(v, dict):
        v = v.get('value')
    return v if isinstance(v, (int, float)) else None


def months(r):
    m = r.get('period_months')
    if isinstance(m, (int, float)) and m > 0:
        return int(m)
    p = str(r.get('period') or '')
    mm = re.match(r'^(\d+)M', p)
    if mm:
        return int(mm.group(1))
    if re.match(r'^(FY|12M)', p):
        return 12
    return None


def fcf_proof(r):
    """True when the record carries arithmetic that reproduces its fcf; else (False, why)."""
    f = r.get('fcf') or {}
    v = num(f)
    if v is None:
        return False, 'no fcf'
    ocf, capex = f.get('ocf'), f.get('capex')
    if isinstance(ocf, (int, float)) and isinstance(capex, (int, float)):
        s = ocf + capex if capex < 0 else ocf - capex
        if abs(s - v) <= max(abs(v) * 0.005, 1):
            return True, 'fields'
        return False, 'ocf/capex do not reproduce the value'
    if isinstance(f.get('value'), dict):
        bn = norm(f['value'].get('build_note') or '')
        m = re.search(r'([0-9][0-9,\.]*)\s*(?:\([^)]*\))?\s*[-−]\s*([0-9][0-9,\.]*)', bn)
        if m:
            a = float(m.group(1).replace(',', ''))
            b = float(m.group(2).replace(',', ''))
            if abs((a - b) - v) <= max(abs(v) * 0.01, 1):
                return True, 'build note'
    for x in (r.get('drawer_notes') or []):
        s = norm(x)
        if 'التدفق الحر' not in s:
            continue
        m = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(مليار|مليون|ألف)?[^\d]{0,60}?(?:ناقص|−)[^\d]{0,25}?([0-9]+(?:\.[0-9]+)?)\s*(مليار|مليون|ألف)?', s)
        if not m:
            continue
        ua = UNIT.get(m.group(2) or m.group(4) or '', 1)
        ub = UNIT.get(m.group(4) or m.group(2) or '', 1)
        a = float(m.group(1)) * ua
        b = float(m.group(3)) * ub
        if abs((a - b) - v) <= max(abs(v) * 0.02, abs(v) * 0.02 + 1):
            return True, 'drawer note'
    return False, 'bare fcf'


def why_ar(word, rec, band, bar):
    """The sentence a reader gets on the chip's tooltip, composed from the same numbers the word was derived from."""
    ro = num(rec.get('roce'))
    fc = num(rec.get('fcf'))
    b = band.get(code_of(rec, band)) or {}
    conf = str(b.get('confidence_level') or '')
    weak = conf in ('very_weak_to_weak', 'weak', 'very_weak')
    head = 'العائد %.2f٪ مقابل عتبة %.2f٪ للفترة' % (ro, bar)
    if word == 'متدخلش' and fc is not None and fc <= 0:
        return head + '، والتدفق الحر سالب'
    if word == 'متدخلش' and ro is not None and ro < bar:
        return head
    if word == 'متدخلش':
        return head + '، والتدفق الحر موجب، والسعر برّه النطاق بثقة متوسطة أو أعلى'
    if word == 'ادخل':
        return head + '، والتدفق الحر موجب، والسعر جوه النطاق' + ('، والنطاق ثقته ضعيفة' if weak else '')
    if word == 'استنى' and b.get('status') != 'range':
        return head + '، والتدفق الحر موجب، ومفيش نطاق نحكم بيه'
    return head + '، والتدفق الحر موجب، والسعر برّه النطاق بثقة ضعيفة'


def code_of(rec, band):
    return rec.get('code') or ''


def verdict_for(code, rec, band):
    """(word, why) or (None, refusal). The refusal names the field the record is missing."""
    if rec.get('refusal_ar'):
        return None, 'the record refuses itself (refusal_ar)'
    ro = num(rec.get('roce'))
    mo = months(rec)
    if ro is None:
        return None, 'no roce'
    if mo is None:
        return None, 'no period'
    bar = 15.0 * mo / 12.0
    if ro < bar:
        return 'متدخلش', 'quality: roce %.2f below the %.2f bar for %d months' % (ro, bar, mo)
    ok, why = fcf_proof(rec)
    if not ok:
        return None, 'fcf: ' + why
    fc = num(rec.get('fcf'))
    if fc <= 0:
        return 'متدخلش', 'quality: free cash flow %.0f is not positive' % fc
    b = band.get(code) or {}
    conf = str(b.get('confidence_level') or '')
    mk = b.get('price_marker')
    if b.get('status') != 'range':
        return 'استنى', 'quality passed, no band to judge the price against'
    if mk == 'inside':
        return 'ادخل', 'quality passed, price inside the band'
    if mk in ('above', 'below'):
        if conf in STRONG:
            return 'متدخلش', 'quality passed, price %s the band, confidence %s' % (mk, conf)
        return 'استنى', 'quality passed, price %s the band, confidence %s' % (mk, conf)
    return None, 'band has no price marker'


def load(root):
    cr = json.load(open(os.path.join(root, 'fairvalue/capital_returns.json'), encoding='utf-8'))
    rg = json.load(open(os.path.join(root, 'fairvalue/ranges_slim.json'), encoding='utf-8'))
    return cr, rg.get('rows') or {}


def check(cr, words, why):
    """(disagreements, typed) - a stored word the rule does not produce, unless the record marks it typed."""
    bad, typed = [], []
    for c in sorted(k for k in cr if not k.startswith('_')):
        v = ((cr[c] or {}).get('verdict') or {})
        stored = v.get('decision')
        derived = words.get(c)
        if stored and stored != derived:
            if v.get('typed') is True:
                typed.append((c, stored, v.get('typed_from') or 'no reason recorded'))
            else:
                bad.append((c, stored, derived, why.get(c)))
    return bad, typed


def main():
    root = '.'
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    if args:
        root = args[0]
    cr, band = load(root)
    codes = sorted(k for k in cr if not k.startswith('_'))
    words, refusals, why, wsay = {}, {}, {}, {}
    for c in codes:
        rec = cr[c] or {}
        rec.setdefault('code', c)
        w, note = verdict_for(c, rec, band)
        why[c] = note
        if w:
            words[c] = w
            mo = months(rec) or 12
            wsay[c] = why_ar(w, rec, band, 15.0 * mo / 12.0)
        else:
            refusals[c] = note
    counts = {}
    for w in words.values():
        counts[w] = counts.get(w, 0) + 1
    reasons = {}
    for n in refusals.values():
        key = n.split(':')[0]
        reasons[key] = reasons.get(key, 0) + 1
    print('records: %d' % len(codes))
    print('words: %s (total %d)' % (', '.join('%s %d' % (k, v) for k, v in sorted(counts.items(), key=lambda x: -x[1])), sum(counts.values())))
    print('refused: %d - %s' % (len(refusals), ', '.join('%s %d' % (k, v) for k, v in sorted(reasons.items(), key=lambda x: -x[1]))))
    if '--write' in sys.argv:
        out = {'source': 'scripts/verdict_rule.py', 'rule': 'verdict_rule_ar in the record; bar from bar_ar (15%/yr pro-rated)',
               'count': len(words), 'words': words, 'why_ar': wsay, 'refused': refusals, 'why': why}
        with open(os.path.join(root, 'fairvalue/verdicts.json'), 'w', encoding='utf-8') as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1, sort_keys=True)
        print('written: fairvalue/verdicts.json')
    if '--check' in sys.argv:
        bad, typed = check(cr, words, why)
        for c, s, frm in typed:
            print('TYPED %s: the record says %s and the rule does not derive it - %s' % (c, s, frm))
        for c, s, d, n in bad:
            print('DISAGREES %s: record says %s, the rule says %s (%s)' % (c, s, d or 'refused', n))
        if bad:
            print('%d record(s) carry a word the rule does not produce' % len(bad))
            return 1
        print('check: every stored word matches the rule')
    return 0


if __name__ == '__main__':
    sys.exit(main())
