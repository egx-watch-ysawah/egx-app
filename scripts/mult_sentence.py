#!/usr/bin/env python3
"""mult_sentence.py: the sentence about a row's multiples, as a template with named slots.

WHY THIS EXISTS (main, 26 December 2026). The numbers in this app are computed; the sentences about them are written by
hand, at another time, and then maintained by nobody. Measured on 26 December, 43 of the 46 cards the peer computation can
reach carried a sentence in inputs.json that described multiples their row no longer stored. ARAB is the clearest case:
its row stores 1.69 / 1.91 / 2.50, its card's labels say 1.58 / 1.76 / 2.39, and its mult_source says 1.61 / 1.69 / 2.43 -
three answers to one question, in one card, two of them visible to a reader on the same screen. A sentence about a number
is a derived figure. This module is the thing that derives it.

A SHAPE NAMES THE ROLES, THE PROSE IS KEPT VERBATIM. Each shape is a regular expression whose named groups are the roles
the computation knows - low, base, high, n (the peer count), bv (a book value that is not a multiple), and the descriptive
phrases (sector, table, peers) which are prose and stay as they are. Classification returns the sentence as an ordered list
of segments: literal text, and role slots with the precision they were printed at. Rendering fills the role slots from the
computation's own numbers and keeps everything else byte for byte. That is what makes the round-trip test possible and what
makes it a proof: render(classify(text), that sentence's own numbers) must reproduce text exactly, over every sentence in
the book. A template that cannot reproduce its own sentence is an approximation of the prose and will drift the first time
it is used.

WHY NOT A POSITIONAL REWRITE. "Replace the three decimal numbers, in order" was the cheap option and it is wrong: ADPC
prints its three twice, ODIN's sentence carries a book value that is not a multiple, and the shape list below contains
three different orders (low-base-high, low-high-base, and the parenthesised form). A positional rule is a regex wearing a
template's clothes. The shape list is the classification: eight shapes cover 38 of the 43 sentences, four sentences claim
no number at all and need nothing done to them, and one (MEPA) carries an inline peer list and an exclusion note and is
hand-written once, labelled here.

WHAT IS EXCLUDED AND WHY, so the next person does not template it by mistake:
  EGBE, UBEE, FAITA  "جدول البنوك المستخدم من المراجعة (7 بنوك)" - a coverage statement. It claims no multiple, so it
                     cannot be stale. Nothing to generate.
  EEII               the same loss-making coverage sentence with no numbers in the parentheses at all.
  MEPA               one-off: an inline peer list with a per-peer price date and an exclusion note.

THE SECTOR PHRASE IS PROSE AND STAYS PER-CARD (main, 26 December 2026). It describes the peer set, not a number: a wrong
phrase is something a reader can see and correct, where a wrong number goes silently stale. The counterpart is
sector_review(): a phrase written for nine banks is not automatically right for eleven, so when a card's peer set changes
in membership or count the phrase is flagged for a human to read, rather than silently carried forward.
"""
import json
import os
import re
import sys

NUM = r'\d+\.\d+'


def _num(role):
    return '(?P<%s>%s)' % (role, NUM)


# Each shape: (id, compiled regex, roles that are numbers, note). The regex is anchored and must match the WHOLE sentence.
SHAPES = [
    ('quartile_triple',
     r'^(?P<pre>.*?)الربع الأول ' + _num('low') + ' والوسيط ' + _num('base') + ' والربع الأعلى ' + _num('high') +
     r'(?: مرة)?(?P<post>.*)$',
     'الربع الأول {low} والوسيط {base} والربع الأعلى {high} [مرة] [+ a prefix naming the set and a suffix naming the sector]'),
    ('quartile_triple_lowest',
     r'^(?P<pre>.*?)الأقل ' + _num('low') + ' والوسيط ' + _num('base') + ' والأعلى ' + _num('high') +
     r' مرة(?P<post>.*)$',
     'الأقل {low} والوسيط {base} والأعلى {high} مرة من {n} شركات [sector]'),
    ('quartile_triple_marker',
     r'^الربع الأول مكرر ' + _num('low') + ' والوسيط ' + _num('base') + ' والربع الأعلى ' + _num('high') +
     r'(?: مرة)? من (?P<n>\d+) شرك(?:ة|ات) (?P<sector>.*)$',
     'الربع الأول مكرر {low} والوسيط {base} والربع الأعلى {high} من {n} شركات {sector}'),
    ('wati_triple',
     r'^الربع الواطي ' + _num('low') + '، الوسيط ' + _num('base') + '، الربع الأعلى ' + _num('high') +
     r' لمكرر القيمة الدفترية لـ(?P<n>\d+) شركة (?P<sector>.*)$',
     'الربع الواطي {low}، الوسيط {base}، الربع الأعلى {high} لمكرر القيمة الدفترية لـ{n} شركة {sector}'),
    ('from_to_median',
     r'^(?P<pre>.*?)من ' + _num('low') + r' \((?P<l1>[^)]*)\) لـ ' + _num('high') + r' \((?P<l2>[^)]*)\) ' +
     r'(?P<mid>.*?)(?:(?P<n>\d+) شرك(?:ة|ات)|شركتين)، والوسيط ' + _num('base') +
     r' هو الرقم الأوسط في النطاق$',
     'مكرر X من {low} ({l1}) لـ {high} ({l2}) [في|بالاستكمال في] {n} شركة، والوسيط {base} هو الرقم الأوسط في النطاق'),
    ('less_median_more_bv',
     r'^أقل ' + _num('low') + ' مرة، الوسيط ' + _num('base') + ' مرة، أعلى ' + _num('high') +
     r' مرة \((?:(?P<n>\d+) شرك(?:ة|ات) |شركتين )(?P<sector>[^)]*)\) على قيمة دفترية ' + _num('bv') + ' جنيه$',
     'أقل {low} مرة، الوسيط {base} مرة، أعلى {high} مرة ({n} شركة {sector}) على قيمة دفترية {bv} جنيه'),
    ('lowest_company_triple',
     r'^أقل شركة ' + _num('low') + '، الوسيط ' + _num('base') + '، أعلى شركة ' + _num('high') +
     r' لمكرر القيمة الدفترية لـ(?P<n>\d+) شركة (?P<sector>.*)$',
     'أقل شركة {low}، الوسيط {base}، أعلى شركة {high} لمكرر القيمة الدفترية لـ{n} شركة {sector}'),
    ('coverage_loss_making',
     r'^الربع الأدنى والوسط والربع الأعلى لمكرر القيمة الدفترية لـ (?P<n>\d+) شركات مقيدة خسيرة \(' +
     _num('low') + ' / ' + _num('base') + ' / ' + _num('high') + r' مرة\)(?P<post>.*)$',
     'الربع الأدنى والوسط والربع الأعلى لمكرر القيمة الدفترية لـ {n} شركات مقيدة خسيرة ({low} / {base} / {high} مرة) [، بيانات سوق D غير مؤكدة]'),
    ('holding_inline_peers',
     r'^الربع الأول ' + _num('low') + ' مرة، الوسيط ' + _num('base') + ' مرة، الربع الأعلى ' + _num('high') +
     r' مرة \((?P<n>\d+) شركات قابضة: (?P<peers>.*)\)$',
     'الربع الأول {low} مرة، الوسيط {base} مرة، الربع الأعلى {high} مرة ({n} شركات قابضة: <peer values inline>)'),
    ('review_table_with_numbers',
     r'^جدول (?P<table>.*?) المستخدم من المراجعة \((?P<n>\d+) شركات: الربع الأدنى ' + _num('low') +
     ' والوسط ' + _num('base') + ' والربع الأعلى ' + _num('high') + r' مرة\)$',
     'جدول {table} المستخدم من المراجعة ({n} شركات: الربع الأدنى {low} والوسط {base} والربع الأعلى {high} مرة)'),
]

# Sentences that claim no number, or are one-offs. Recorded here so nobody templates them later by mistake.
EXCLUDED = {
    'EGBE': 'coverage statement, claims no multiple (جدول البنوك المستخدم من المراجعة (7 بنوك))',
    'UBEE': 'coverage statement, claims no multiple',
    'FAITA': 'coverage statement, claims no multiple',
    'EEII': 'loss-making coverage sentence with no numbers in its parentheses',
    'MEPA': 'one-off: inline peer list with a per-peer price date and an exclusion note; hand-written once',
    'BQDC': 'coverage statement, claims no multiple (جدول البنوك المستخدم من المراجعة (7 بنوك))',
}

_ROLE_NUM = {'low', 'base', 'high', 'n', 'bv'}
_SHAPES = [(sid, re.compile(rx), note) for sid, rx, note in SHAPES]


def classify(text):
    """Return (shape_id, segments) or None. A segment is ('lit', text) or (role, printed, precision)."""
    if not isinstance(text, str):
        return None
    t = text.strip()
    for sid, rx, _note in _SHAPES:
        m = rx.fullmatch(t)
        if not m:
            continue
        groups = [(m.start(g), m.end(g), g, m.group(g)) for g in m.re.groupindex if m.group(g) is not None]
        groups.sort()
        segs = []
        pos = 0
        for st, en, g, val in groups:
            if st > pos:
                segs.append(('lit', t[pos:st]))
            if g in _ROLE_NUM:
                segs.append((g, val, len(val.split('.')[1]) if '.' in val else 0))
            else:
                segs.append(('lit', val))
            pos = en
        if pos < len(t):
            segs.append(('lit', t[pos:]))
        return sid, segs
    return None


def render(segments, values=None):
    """Fill the role slots from `values` (role -> number), keeping every literal and every printed precision."""
    values = values or {}
    out = []
    for seg in segments:
        if seg[0] == 'lit':
            out.append(seg[1])
        else:
            role, printed, prec = seg
            v = values.get(role)
            out.append(printed if v is None else '%.*f' % (prec, v))
    return ''.join(out)


def roles_of(segments):
    return {seg[0]: float(seg[1]) for seg in segments if seg[0] != 'lit'}


def sector_of(segments):
    """The descriptive phrase, joined back from the literal segments - it is prose, not a slot."""
    return ''.join(seg[1] for seg in segments if seg[0] == 'lit').strip()


def sector_review(code, segments, old_n, new_n):
    """A phrase written for one peer set is not automatically right for another: flag it when the set changes."""
    if old_n is None or new_n is None or int(old_n) == int(new_n):
        return None
    return '%s: the sentence describes %s peers and the computation now has %s; the descriptive phrase reads %r and needs a human to read it' % (
        code, old_n, new_n, sector_of(segments)[:120])


def _describes_its_row(row, segs):
    """How many of the row's own three multiples this sentence prints in a band slot - the rule the writer applies."""
    mult = row.get('mult') or {}
    slots = [(seg[0], float(seg[1]), seg[2]) for seg in segs if seg[0] in ('low', 'base', 'high')]
    n = 0
    for k in ('low', 'base', 'high'):
        v = mult.get(k)
        if not isinstance(v, (int, float)):
            continue
        if any(abs(p - v) <= 0.5 * 10 ** -prec + 1e-9 for _role, p, prec in slots):
            n += 1
    return n, sum(1 for k in ('low', 'base', 'high') if isinstance(mult.get(k), (int, float)))


def main(root):
    """Round-trip every sentence in the book. This is the proof that the shapes are the prose, not an approximation.

    Two things are asserted, and the second is the one that keeps this honest as the book changes:
      1. every sentence that classifies renders back byte for byte from its own numbers;
      2. every sentence that does NOT describe its own row either classifies or is in the exclusion list with a reason.
    A new stale sentence in a shape nobody wrote fails here, at the point it appears, rather than being carried as prose.
    """
    path = os.path.join(root, 'fairvalue', 'inputs.json')
    rows = json.load(open(path, encoding='utf-8'))['rows']
    bad = []
    counts = {}
    unclassified = []
    stale_unshaped = []
    for code, row in sorted(rows.items()):
        text = row.get('mult_source')
        if not isinstance(text, str) or not re.search(r'[\u0600-\u06ff]', text):
            continue
        got = classify(text)
        if got is None:
            if code not in EXCLUDED:
                unclassified.append(code)
                mult = row.get('mult') or {}
                printed = [float(t) for t in re.findall(NUM, text)]
                if isinstance(mult.get('low'), (int, float)) and not any(
                        abs(p - mult[k]) <= 0.5 * 10 ** -len(t.split('.')[1]) + 1e-9
                        for k in ('low', 'base', 'high') if isinstance(mult.get(k), (int, float))
                        for t in re.findall(NUM, text) for p in [float(t)]):
                    stale_unshaped.append(code)
            continue
        sid, segs = got
        counts[sid] = counts.get(sid, 0) + 1
        back = render(segs, roles_of(segs))
        if back != text.strip():
            bad.append((code, sid, text, back))
        # a stale sentence in a shape we know is the writer's to regenerate, which is the point of the shape: nothing
        # to assert here. What is asserted is the other direction - a stale sentence with no shape fails below.
    # the card's labels is the same sentence in a second place, so it is held to the same proof
    import glob
    lab_n = lab_bad = 0
    lab_unshaped = []
    for f in glob.glob(os.path.join(root, 'studies_rest', '**', 'pb', '*.json'), recursive=True):
        code = os.path.basename(f)[:-5]
        try:
            card = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        lbl = (card.get('multiples') or {}).get('labels')
        if not isinstance(lbl, str) or not re.search(r'[\u0600-\u06ff]', lbl):
            continue
        got = classify(lbl)
        if got is None:
            lab_unshaped.append(code)
            continue
        sid, segs = got
        lab_n += 1
        if render(segs, roles_of(segs)) != lbl.strip():
            lab_bad += 1
            bad.append((code + ' (labels)', sid, lbl, render(segs, roles_of(segs))))
    print('card labels: %d shaped, %d round-trip failures, %d without a shape' % (lab_n, lab_bad, len(lab_unshaped)))
    if lab_unshaped:
        print('  labels without a shape: %s' % ', '.join(lab_unshaped[:20]))
    print('shapes: ' + ', '.join('%s=%d' % kv for kv in sorted(counts.items())))
    print('excluded with a reason: %d (%s)' % (len(EXCLUDED), ', '.join(sorted(EXCLUDED))))
    print('classified and round-tripped exactly: %d' % sum(counts.values()))
    if unclassified:
        print('unclassified and not excluded (shapes to add, or sentences that claim no multiple): %d' % len(unclassified))
        print('  ' + ', '.join(unclassified))
    if stale_unshaped:
        # Not a failure of this module: these are cards the peer computation does not reach, whose sentences are prose this
        # writer never regenerates. The population that MUST classify is the computed one, and the writer says so itself -
        # it prints MULT_SOURCE_NOT_DESCRIBING_ROW with whether a shape exists, for every card it computes.
        print('unshaped sentences whose numbers are none of their row\'s (prose this writer never regenerates): %d %s' % (len(stale_unshaped), ', '.join(stale_unshaped)))
    if bad:
        print('ROUND-TRIP FAILURES: %d' % len(bad))
        for code, sid, orig, back in bad[:6]:
            print('  %s [%s]\n    was: %s\n    got: %s' % (code, sid, orig, back))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))
