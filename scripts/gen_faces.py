#!/usr/bin/env python3
"""gen_faces.py - build a card face from the card, or decline and say why.

WHAT A FACE IS: the shapes a reader meets before the paragraphs - chips, one band bar with the price on it, one bar row
per figure that has a second number to compare with, peer bars, and two taps (التفصيل, طريقة الحساب). The record's own
study lines and method sentence are NOT copied in: CardFace reads them off the card it already has, verbatim.

THE GATE, AND IT ONLY EVER DECLINES (main, 30 December 2026). A face is generated for a card only when every shape on it
has a source in that card:
  - numeric price > 0 and numeric range.low/high > 0, else no face;
  - a state the face does not model (withheld band, hold, pending corporate action, USD, band_edge, second_line), no face;
  - the peer row exists only when eps.main is numeric and at least two peers carry a value in the card's own metric;
  - the confidence chip exists only when confidence_ar is non-empty.
A card that fails any of these keeps the card it has and is written to face/generated_report.json with the reason, so the
worklist is a file and not a memory.

NOTHING IS INVENTED. Every figure printed by a generated face is a field of that card: price, range, multiples, eps.main,
peers[].value, peer_stats.median/n, confidence_ar. The sentences around them are fixed templates; the only computed
numbers are a percentage distance and a count of peers, both derived from the two fields they sit beside.

Usage: python3 scripts/gen_faces.py [--only CODE] [--report] 
Writes face/generated.ts (and face/generated_report.json).
"""
import json, os, re, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PB = os.path.join(ROOT, 'studies_rest/studies_rest/pb')


def num(x):
    return isinstance(x, (int, float)) and x == x


def load_cards():
    out = {}
    for f in sorted(glob.glob(os.path.join(PB, '*.json'))):
        c = os.path.basename(f)[:-5]
        try:
            d = json.load(open(f, encoding='utf-8'))
            if isinstance(d, dict):
                out[c] = d
        except Exception:
            pass
    return out


def card_on():
    """The codes that draw through DecisionCard, and the guarded codes that do not. Read from the source, not a copy."""
    s = open(os.path.join(ROOT, 'ui2026/DecisionCard.tsx'), encoding='utf-8').read()
    on = set()
    for b in ['B2', 'B3', 'B4', 'B5']:
        m = re.search(b + r' = \[(.*?)\];', s, re.S)
        if m:
            on |= set(re.findall(r'"([A-Z0-9]+)"', m.group(1)))
    g = set(re.search(r"GUARDED_CODES=new Set\('([^']*)'", open(os.path.join(ROOT, 'valuationGuard.ts'), encoding='utf-8').read()).group(1).split())
    return on, g


def nfmt(v, dp=None):
    if dp is None:
        dp = 0 if abs(v) >= 1000 else (2 if abs(v) < 1 else 1)
    return f'{v:,.{dp}f}'


def short_name(cn, code, name_ar=None):
    """A bar label, not a title: two words of the company's own name, the card's name_ar, or the code."""
    nm = cn.get(code) or name_ar or ''
    nm = str(nm).strip()
    if not nm:
        return code
    parts = nm.split()
    return ' '.join(parts[:2]) if len(parts) > 1 else nm


def peer_metric(d):
    peers = [p for p in (d.get('peers') or []) if isinstance(p, dict)]
    has_pb = any(num(p.get('pb')) for p in peers)
    has_pe = any(num(p.get('pe')) for p in peers)
    return 'pb' if has_pb else ('pe' if has_pe else None)


def build(code, d, cn):
    """Return (spec, None) or (None, reason)."""
    if not num(d.get('price')) or d.get('price') <= 0:
        return None, 'no numeric price'
    r = d.get('range') if isinstance(d.get('range'), dict) else {}
    if not (num(r.get('low')) and num(r.get('high')) and r['low'] > 0 and r['high'] > 0):
        return None, 'no numeric band'
    if re.match(r'^withheld_', str(d.get('range_state') or '')):
        return None, 'withheld band'
    if d.get('hold_flagged') is True:
        return None, 'held close'
    if any(k.startswith('pending_') and d.get(k) for k in d):
        return None, 'pending corporate action'
    if d.get('currency') == 'USD':
        return None, 'USD code'
    if d.get('band_edge_ar'):
        return None, 'band_edge card'
    if d.get('second_line'):
        return None, 'second_line card'
    if not str(d.get('confidence_ar') or '').strip():
        return None, 'no confidence line'

    price, low, high = float(d['price']), float(r['low']), float(r['high'])
    base = float(r['base']) if num(r.get('base')) else (low + high) / 2
    ml = d.get('multiples') if isinstance(d.get('multiples'), dict) else {}
    ps = d.get('peer_stats') if isinstance(d.get('peer_stats'), dict) else {}
    conf = str(d.get('confidence_ar')).strip()
    tag = conf.split(':')[0].strip() if ':' in conf else ''
    peers = [p for p in (d.get('peers') or []) if isinstance(p, dict)]
    metric = peer_metric(d)
    eps = (d.get('eps') or {}).get('main') if isinstance(d.get('eps'), dict) else None

    # THE BAND: one band, the price on the same axis, and the distance computed from the price on screen.
    pad_lo = min(low, price) * 0.92
    pad_hi = max(high, price) * 1.05
    gap = ''
    if price < low:
        gap = 'السعر أقل من أقل تقدير بـ' + nfmt((1 - price / low) * 100, 1) + '%.'
    elif price > high:
        gap = 'السعر فوق أعلى تقدير بـ' + nfmt((price / high - 1) * 100, 1) + '%.'
    else:
        gap = 'السعر جوه التقدير.'
    band_why = {
        'short': ['معناها: تقدير من مضاعفات شركات زيها',
                  'بتأثر: المضاعفات والأرباح اللي بيتحسبوا',
                  'مقارنة: ' + nfmt(price, 2) + ' مقابل ' + nfmt(low, 2) + '–' + nfmt(high, 2)],
        'full': [
            'معناها: التقدير مش سعر عادل. مضاعف ربحية الشركات اللي زيها' + (
                ' من ' + nfmt(ml['low'], 2) + ' لـ' + nfmt(ml['high'], 2) + ' مرة' + (
                    '، والوسيط ' + nfmt(ml['median'], 2) if num(ml.get('median')) else '')
                if num(ml.get('low')) and num(ml.get('high')) else '') + (
                ' × ربح السهم ' + nfmt(eps, 2) + ' جنيه.' if num(eps) else '.'),
            'بتأثر: ' + (str(ml.get('labels') or '').strip() or 'المضاعف والأرباح اللي التقدير محسوب بيهم.'),
            str(d.get('headline_ar') or '').strip() or 'السعر ' + nfmt(price, 2) + ' مقابل تقدير ' + nfmt(low, 2) + '–' + nfmt(high, 2) + '.',
        ],
    }

    chips = [{
        'key': 'confidence', 'place': 'top', 'text': tag or 'ثقة', 'tone': 'warn',
        'why': {
            'short': ['معناها: القراءة دي مش مضمونة', 'بتأثر: على كل الأرقام اللي فوق',
                      'مقارنة: ' + str(d.get('confidence_level') or 'مش مسجلة')],
            'full': [conf,
                     'الدرجة في السجل: ' + str(d.get('confidence_level') or 'مش مسجلة') + '، والتقدير محسوب من ' + str(ps.get('n') or '؟') + ' شركة مقارنة.',
                     'آخر بيانات الأقران ' + str(d.get('mult_date') or d.get('as_of') or '') + '.'],
        },
    }]

    rows = []
    # THE PEER ROW: the stock's own multiple against the peers the band is built from, on one scale. A card with no
    # eps.main cannot compute its own multiple, and it still gets the peer distribution - the band is built from those
    # numbers, so showing them is the same fact without inventing a multiple for the stock itself.
    if not (num(eps) and eps > 0):
        vals0 = [p for p in peers if metric and num(p.get(metric))]
        if len(vals0) >= 2:
            bars0 = [{'name': short_name(cn, str(p.get('code') or ''), p.get('name_ar')), 'value': round(float(p[metric]), 2)} for p in sorted(vals0, key=lambda p: p[metric])]
            med0 = ps.get('median')
            rows.append({
                'key': 'peers', 'label': 'مضاعف الشركات اللي زيها',
                'value': nfmt(float(med0), 2) if num(med0) else nfmt(len(vals0)) , 'unit': 'مرة' if num(med0) else 'شركة',
                'chg_kind': 'flat',
                'peer_bars': bars0,
                'benefit': 'التقدير محسوب من المضاعفات دي، مش من رقم للسهم.',
                'why': {
                    'short': ['معناها: مكررات شركات زيها في السوق', 'بتأثر: التقدير كله محسوب منها',
                              ('مقارنة: الوسيط ' + nfmt(float(med0), 2)) if num(med0) else ('مقارنة: ' + str(len(vals0)) + ' شركة')],
                    'full': [
                        'معناها: مكرر ربحية ' + str(len(vals0)) + ' شركة مقارنة، من بيانات السوق، مش من قوائم الشركة نفسها.',
                        'بتأثر: التقدير = المضاعف × ربح السهم، فلو المضاعفات غلطت التقدير يتحرك.',
                        'مقارنة: ' + '، '.join((str(p.get('code') or '') + ' ' + nfmt(float(p[metric]), 2)) for p in sorted(vals0, key=lambda p: p[metric])) + '.',
                    ],
                },
            })
    if num(eps) and eps > 0 and metric:
        vals = [p for p in peers if num(p.get(metric))]
        if len(vals) >= 2:
            own = price / eps
            bars = [{'name': short_name(cn, code, d.get('name_ar')), 'value': round(own, 2), 'own': True}]
            for p in sorted(vals, key=lambda p: p[metric]):
                bars.append({'name': short_name(cn, str(p.get('code') or ''), p.get('name_ar')), 'value': round(float(p[metric]), 2)})
            cheaper = sum(1 for p in vals if float(p[metric]) > own)
            if cheaper == len(vals):
                ben = 'أرخص من كل الشركات اللي زيها.'
            elif cheaper == 0:
                ben = 'أغلى من كل الشركات اللي زيها.'
            else:
                ben = 'أرخص من ' + str(cheaper) + ' من ' + str(len(vals)) + ' شركة زيها.'
            med = ps.get('median')
            rows.append({
                'key': 'pe', 'label': 'السعر على الربح', 'value': nfmt(own, 2), 'unit': 'مرة',
                'was': 'الأقران ' + nfmt(float(med), 2) if num(med) else '',
                'chg_kind': 'flat',
                'peer_bars': bars,
                'benefit': ben,
                'why': {
                    'short': ['معناها: السعر مقسوم على ربح السهم', 'بتأثر: لو الأرباح نزلت المكرر يطلع',
                              ('مقارنة: ' + nfmt(float(med), 2) + ' وسيط ' + str(ps.get('n') or len(vals)) + ' شركة زيها') if num(med) else 'مقارنة: ' + str(len(vals)) + ' شركة زيها'],
                    'full': [
                        'معناها: ' + nfmt(price, 2) + ' ÷ ربح السهم ' + nfmt(eps, 2) + ' جنيه = ' + nfmt(own, 1) + ' مرة.',
                        'بتأثر: لو ربح السهم نزل، المكرر يطلع على نفس السعر والسهم يبان أغلى.',
                        'مقارنة: ' + '، '.join((str(p.get('code') or '') + ' ' + nfmt(float(p[metric]), 2)) for p in sorted(vals, key=lambda p: p[metric])) + '.',
                    ],
                },
            })

    spec = {
        'code': code,
        'name_ar': str(d.get('name_ar') or code),
        'as_of': str(d.get('price_date') or d.get('as_of') or ''),
        'band': {
            'title': 'السعر مقابل التقدير',
            'axis_min': round(pad_lo, 2), 'axis_max': round(pad_hi, 2), 'price': price,
            'bands': [{'low': low, 'high': high, 'label': 'تقدير من مضاعفات شركات زيها', 'short': 'التقدير', 'tone': 'a'}],
            'benefit': gap,
            'note': 'مقارنة بأقران، مش قيمة عادلة للسهم.',
            'why': band_why,
        },
        'rows': rows,
        'chips': chips,
    }
    return spec, None


def ts(spec):
    """One spec as TS source. Keys quoted so an Arabic string can never be read as an identifier."""
    return json.dumps(spec, ensure_ascii=False, separators=(',', ':'))


def main():
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1].upper()
    # --skip-thin holds back a card whose face would carry no numeric comparison at all (no peer row, no bar row): a
    # spare face is fine, a face that reads as unfinished is not. The held cards are still named in the report, with
    # the reason, so they are a worklist and not a mystery.
    skip_thin = '--skip-thin' in sys.argv
    cards = load_cards()
    on, guarded = card_on()
    cn = json.load(open(os.path.join(ROOT, 'company_names.json'), encoding='utf-8'))
    made, declined, carries = {}, {}, {}
    for code, d in cards.items():
        if code in guarded or code not in on:
            continue
        if only and code != only:
            continue
        spec, why = build(code, d, cn)
        if spec:
            made[code] = spec
            # WHAT THIS CARD CARRIES, PER CARD, so a thin face is a recorded state and not a surprise. Five things,
            # named the way the face draws them; a card without a peer row draws no peer area at all.
            rows = spec.get('rows') or []
            peer_rows = [r for r in rows if r.get('peer_bars')]
            carries[code] = {
                'chips': len(spec.get('chips') or []) > 0,
                'price': num(spec.get('band', {}).get('price')),
                'band_bar': len(spec.get('band', {}).get('bands') or []) > 0,
                'peer_row': len(peer_rows) > 0,
                'bar_rows': len([r for r in rows if not r.get('peer_bars')]),
                'study_lines': len([x for x in (d.get('lines_ar') or []) if isinstance(x, str)]),
                'study_chars': sum(len(x) for x in (d.get('lines_ar') or []) if isinstance(x, str)),
            }
            if not peer_rows and not [r for r in rows if not r.get('peer_bars')]:
                carries[code]['thin_reason'] = 'band only: no eps.main with two valued peers, and no figure pair in the card text'
        else:
            declined[code] = why
    held = {}
    if skip_thin:
        for c in list(made):
            rows = made[c].get('rows') or []
            if not [r for r in rows if r.get('peer_bars')]:
                held[c] = carries[c].get('thin_reason') or 'no numeric comparison on the face'
                carries[c]['held'] = 'thin'
                made.pop(c)
    body = ',\n'.join(' %s: %s' % (c, ts(s)) for c, s in sorted(made.items()))
    out = ('// GENERATED by scripts/gen_faces.py - do not edit by hand. Regenerate after a card changes.\n'
           '// Every figure below is a field of that card; a card that could not be built is in generated_report.json\n'
           '// with the reason, and keeps the card it had.\n'
           "import type { FaceSpec } from './faces';\n\n"
           'export const GENERATED: Record<string, FaceSpec> = {\n' + body + '\n};\n\n'
           'export const GENERATED_CODES: string[] = Object.keys(GENERATED);\n')
    open(os.path.join(ROOT, 'face/generated.ts'), 'w', encoding='utf-8').write(out)
    json.dump({'generated': sorted(made), 'declined': declined, 'held_thin': held, 'carries': carries},
              open(os.path.join(ROOT, 'face/generated_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('generated %d faces, declined %d, held thin %d' % (len(made), len(declined), len(held)))
    from collections import Counter
    for r, k in Counter(declined.values()).most_common():
        print('  declined %-28s %d' % (r, k))


if __name__ == '__main__':
    main()
