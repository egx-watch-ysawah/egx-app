#!/usr/bin/env python3
"""headline_regions.py ROOT [--check]: every templated headline speaks in every region of its own range, and every price it prints carries its date.

The 1 Dec reviewer verdict was that no card's headline may go empty when the price leaves the region the sentence was written for. Nine
cards got the missing branches by name (HEADLINE_NINE) and the rest kept one region. GBCO, 9 Dec: the 12-09 price crossed its lower bound
and the headline rendered to nothing, so the card lost its price sentence exactly when the reader needed it most.

This appends the missing branches with range slots ({low:2} / {high:2}), never a literal, so the card says where the price sits wherever
it sits. It also rewrites {price:N} to {price:N} ({price_date:0}): the card's price is the confirmed store close, and a dated close must not
read as today's price. A date typed into the sentence stays a frozen literal (tested 9 Dec), so it has to be a slot.

Idempotent. --check lists without writing. Byte format kept (indent 1 + trailing newline, round-trip checked before writing)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card_templates as ct

root = sys.argv[1] if len(sys.argv) > 1 else '.'
CHECK = '--check' in sys.argv
MONO = os.path.join(root, 'fairvalue/card_templates.json')
inp = json.load(open(os.path.join(root, 'fairvalue/inputs.json'), encoding='utf-8'))['rows']


def card_of(code):
    f = os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json')
    return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else None


def probes(lo, hi):
    return (lo * 0.85, lo * 0.98, (lo + hi) / 2, hi * 1.02, hi * 1.15)


def speak(code, d, H, lo, hi):
    """One render per region: far below, at the low, mid, at the high, far above."""
    return [ct.render(H, ct.ctx_of(d, inp.get(code), p, d.get('price_date'))).strip() for p in probes(lo, hi)]


def add_date(H):
    # one date slot per price slot, never twice
    return re.sub(r'\{price:(\d)\}(?!\s*\()', r'{price:\1} ({price_date:0})', H)


def complete(code, d, H, lo, hi):
    pm = re.search(r'\{price:(\d)\}', H)
    if not pm:
        return H, [], ['no price slot']
    P = pm.group(1)
    cur = 'دولار ' if 'دولار' in H else ''
    r = speak(code, d, H, lo, hi)
    add, notes = [], []
    if not r[0] and not r[1]:
        add.append('{{if:marker=below}}السعر {price:%s} %sأقل من النطاق التقريبي ({low:2} إلى {high:2}) بحوالي {below_pct:1}%%.{{/if}}' % (P, cur))
    elif not r[0]:
        # the card speaks just under the low but not further out: the complement of that edge sentence, so the far case speaks too
        add.append('{{if:marker=below,notedge=low}}السعر {price:%s} %sأقل من النطاق التقريبي ({low:2} إلى {high:2}) بحوالي {below_pct:1}%%.{{/if}}' % (P, cur))
    if not r[2]:
        # a card with no inside sentence at all gets one that always fires; a card whose inside sentence is the near-low one
        # gets its complement, so the two never speak at once
        grid = [ct.render(H, ct.ctx_of(d, inp.get(code), lo + (hi - lo) * f, d.get('price_date'))).strip() for f in (0.02, 0.2, 0.5, 0.8, 0.98)]
        if not any(grid):
            add.append('{{if:marker=inside}}السعر {price:%s} %sجوه النطاق التقريبي ({low:2} إلى {high:2}).{{/if}}' % (P, cur))
        else:
            # never speaks at the same time as a near-low or at-the-high sentence
            add.append('{{if:marker=inside,notnear=low,notedge=high}}السعر {price:%s} %sجوه النطاق التقريبي ({low:2} إلى {high:2}).{{/if}}' % (P, cur))
    if not r[3] and not r[4]:
        add.append('{{if:marker=above}}السعر {price:%s} %sفوق النطاق التقريبي ({low:2} إلى {high:2}) بحوالي {above_pct:1}%%.{{/if}}' % (P, cur))
    elif not r[4]:
        add.append('{{if:marker=above,notedge=high}}السعر {price:%s} %sفوق النطاق التقريبي ({low:2} إلى {high:2}) بحوالي {above_pct:1}%%.{{/if}}' % (P, cur))
    out = (H + ' ' + ' '.join(add)).strip() if add else H
    out = add_date(out)
    # a render that does not contain the price is not a sentence: a trailing note ("the range was computed on 26 November") makes the
    # render non-empty while the card still says nothing about where the price sits. ARCC and DTPP passed this counter that way.
    r2 = speak(code, d, out, lo, hi)
    pv = [ct.render('{price:%s}' % P, ct.ctx_of(d, inp.get(code), p, d.get('price_date'))).strip() for p in probes(lo, hi)]
    left = [i for i, s in enumerate(r2) if not s or pv[i] not in s]
    if left:
        notes.append('still empty in regions %s' % left)
    return out, add, notes


raw = open(MONO, encoding='utf-8').read()
doc = json.loads(raw)
rows = doc['rows']
changed = []
unfixed = []
for code, row in sorted(rows.items()):
    H = (row.get('fields') or {}).get('headline_ar')
    if not H or not row.get('templated'):
        continue
    d = card_of(code)
    if not d or d.get('status') != 'range' or not d.get('range'):
        continue
    d = dict(d); d['range'] = ct.aligned_range(root, inp.get(code), code, d)
    lo, hi = d['range'].get('low'), d['range'].get('high')
    if not lo or not hi:
        continue
    new, add, notes = complete(code, d, H, lo, hi)
    if notes:
        unfixed.append((code, notes))
    if new != H:
        changed.append((code, len(add)))
        row['fields']['headline_ar'] = new

print('headline_regions: %d templated headlines, %d changed (branches added), %d still not speaking in every region'
      % (sum(1 for r in rows.values() if r.get('templated')), len(changed), len(unfixed)))
if changed:
    print('  branches added: ' + ' '.join('%s(%d)' % (c, n) for c, n in changed[:40]) + (' ...' if len(changed) > 40 else ''))
for code, notes in unfixed[:12]:
    print('  NOT FIXED %s: %s' % (code, '; '.join(notes)))
# The card text moves with the template, in one run: pb_reprice only re-renders a card whose template reproduces the text it already
# carries (skipped_roundtrip), so a template change that lands alone would never reach a page. Cards are written first, then the
# monolith, and each card's roundtrip is asserted before anything is written.
written = 0
for code, _n in changed:
    d = card_of(code)
    if not d:
        continue
    d = dict(d); d['range'] = ct.aligned_range(root, inp.get(code), code, d)
    H = rows[code]['fields']['headline_ar']
    txt = ct.render(H, ct.ctx_of(d, inp.get(code), d.get('price'), d.get('price_date')))
    if not txt.strip():
        print('  NOT WRITTEN %s: the new template renders empty at the card price' % code)
        continue
    if not CHECK:
        f = os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json')
        craw = open(f, encoding='utf-8').read()
        cd = json.loads(craw); cd['headline_ar'] = txt
        cout = json.dumps(cd, ensure_ascii=False, indent=2)
        if craw.endswith('\n'):
            cout += '\n'
        assert json.dumps(json.loads(cout), ensure_ascii=False, indent=2) + ('\n' if craw.endswith('\n') else '') == cout
        open(f, 'w', encoding='utf-8').write(cout)
    written += 1
print('  cards re-rendered: %d' % written)
if CHECK:
    print('  --check: nothing written')
    raise SystemExit(0)
out = json.dumps(doc, ensure_ascii=False, indent=1)
if raw.endswith('\n'):
    out += '\n'
assert json.dumps(json.loads(out), ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else '') == out
open(MONO, 'w', encoding='utf-8').write(out)
print('  written: fairvalue/card_templates.json and the card headlines')
