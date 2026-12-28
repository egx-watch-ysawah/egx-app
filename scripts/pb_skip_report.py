"""State every card line the reprice could not author, in the build and in the step summary.

pb_reprice keeps a card's own text when its template no longer reproduces that text, and keeps it when the render
comes back empty. Those lines are not cosmetic: a kept line keeps whatever numbers it was written with, so a card can
print this session's price in the headline and an older one in the body. Until now the only trace was a count of a log
key in the run log, which nobody reads and which dies with the runner.

This prints the count the build states, broken down by field and by reason, then each frozen line with the text that
stayed. A missing log is reported as unknown, never as zero: a report that never looked at the cards must not read
like a clean card set.
"""
import json, sys

path = sys.argv[1] if len(sys.argv) > 1 else '/tmp/pb_reprice_log.json'
try:
    log = json.load(open(path, encoding='utf-8'))
except (FileNotFoundError, ValueError) as e:
    print('## Frozen card lines')
    print()
    print('**unknown**: %s was not written (%s). The reprice did not run in this job, so this report has not looked '
          'at the cards. Not a zero.' % (path, type(e).__name__))
    sys.exit(1)

rows = {}   # (code, field, index) -> {'text': str, 'reasons': set}


def _add(code, field, index, reason, text, outcome='kept', would_have=''):
    r = rows.setdefault((code, field, index), {'text': '', 'reasons': set(), 'outcome': outcome, 'would_have': would_have})
    r['reasons'].add(reason)
    if not r['text'] and text:
        r['text'] = text
    if not r.get('would_have') and would_have:
        r['would_have'] = would_have


for e in log.get('skipped_roundtrip') or []:
    if isinstance(e, dict):
        _add(e.get('code'), e.get('field'), e.get('index'), e.get('reason') or 'unknown', e.get('text') or '',
             e.get('outcome') or 'kept', e.get('would_have') or '')
    else:   # a log written before the reason and the text were recorded
        _add(e[0], e[1], e[2] if len(e) > 2 else None, 'unknown', '')
for e in log.get('field_kept') or []:
    _add(e[0], e[1], None, 'empty_render', e[2] if len(e) > 2 else '')

FIELD_ORDER = {'lines_ar': 0, 'headline_ar': 1}
# A whole-card row is not a line: it says the reprice never reached this card's text at all. Kept out of the line tables
# and counted on its own, so 'nothing was attempted' never inflates a count of lines that failed. (main, 21 Dec 2026)
NOT_ATTEMPTED = {k: r for k, r in rows.items() if (r.get('outcome') or 'kept') == 'nothing_attempted'}
by_field = {}
for (code, field, index), r in rows.items():
    if (code, field, index) in NOT_ATTEMPTED: continue
    by_field.setdefault(field, []).append((code, index, r))
cards = sorted({c for (c, f, _) in rows if (c, f, _) not in NOT_ATTEMPTED})
na_cards = sorted({c for (c, _, _) in NOT_ATTEMPTED})
reasons = {}
for r in rows.values():
    for x in r['reasons']:
        reasons[x] = reasons.get(x, 0) + 1

outcomes = {}
for r in rows.values():
    for x in r['reasons']:
        pass
_oc = {'written': 0, 'kept': 0, 'blocked': 0, 'nothing_attempted': 0}
for e in log.get('skipped_roundtrip') or []:
    if isinstance(e, dict):
        o = e.get('outcome') or 'kept'
        _oc[o] = _oc.get(o, 0) + 1
print('## Card lines the reprice could not re-render')
print()
print('**%d line%s across %d card%s** did not reproduce from their template. They are three different things and are '
      'counted apart: **%d written** (the template\'s text replaced the card\'s text, nothing is frozen), **%d kept** '
      '(the card\'s text is still on the card), **%d blocked** (a guard stopped a write that would have printed a range '
      'on a card whose range was withdrawn).'
      % (len(rows) - len(NOT_ATTEMPTED), '' if len(rows) - len(NOT_ATTEMPTED) == 1 else 's',
         len(cards), '' if len(cards) == 1 else 's',
         _oc.get('written', 0), _oc.get('kept', 0), _oc.get('blocked', 0)))
print()
if NOT_ATTEMPTED:
    _na_why = {}
    for r in NOT_ATTEMPTED.values():
        for x in r['reasons']:
            _na_why[x] = _na_why.get(x, 0) + 1
    print('**%d card%s where nothing was attempted at all** (%s). These are not frozen lines: the reprice never reached '
          'their text, so before this they appeared nowhere in this report and a card that can never be listed read '
          'like a card with nothing to report. `hold_only` is deliberate; `no_fields_in_template` is a template row that '
          'carries no fields; `no_template_row` is a card with no row at all.'
          % (len(NOT_ATTEMPTED), '' if len(NOT_ATTEMPTED) == 1 else 's',
             ', '.join('%s %d' % (k, _na_why[k]) for k in sorted(_na_why))))
    print()
    print('| card | why nothing was attempted |')
    print('| --- | --- |')
    for (c, _, _), r in sorted(NOT_ATTEMPTED.items()):
        print('| %s | %s |' % (c, ' + '.join(sorted(r['reasons']))))
    print()
print('A kept line keeps whatever numbers it was written with, so it can carry an older close than its own card. This '
      'counts lines the template does not author; it does not yet say how many of them print a number that has moved.')
print()
print('| outcome | lines |')
print('| --- | --- |')
for o in ('written', 'kept', 'blocked', 'nothing_attempted'):
    print('| %s | %d |' % (o, _oc.get(o, 0)))
print()
print()
# THE CROSS-TAB IS THE NUMBER THAT MATTERS (main, 28 December 2026). This table split lines by field and the counts above
# split them by outcome, and nothing crossed the two - so «how many KEPT lines are lines_ar», the question the body-line
# item exists for, could not be read out of the file. It is one column.
_keptf = lambda f: [(c, i, r) for (c, i, r) in by_field[f] if (r.get('outcome') or 'kept') == 'kept']
print('| field | lines | cards | kept | kept cards |')
print('| --- | --- | --- | --- | --- |')
for field in sorted(by_field, key=lambda f: (FIELD_ORDER.get(f, 9), f)):
    fs = by_field[field]; kf = _keptf(field)
    print('| %s | %d | %d | %d | %d |' % (field, len(fs), len({c for (c, _, _) in fs}), len(kf),
                                          len({c for (c, _, _) in kf})))
print()
print('By reason: ' + ', '.join('%s %d' % (k, reasons[k]) for k in sorted(reasons)) + '.')
print()
_unk = sorted({c for (c, _, _), r in rows.items() if 'unknown' in r['reasons']})
if _unk:
    print('**%d line%s carry no reason at all** (%s). A skip that recorded no reason is not a template mismatch: it is '
          'a line nobody can account for, and it is listed as unknown so it is never read as the benign case.'
          % (sum(1 for r in rows.values() if 'unknown' in r['reasons']), '' if len(_unk) == 1 else 's', ', '.join(_unk)))
    print()
print()

held = log.get('no_row') or []
withheld = [x[0] if isinstance(x, list) else x for x in held if (x[1] if isinstance(x, list) and len(x) > 1 else '') == 'withheld']
no_price = [x[0] if isinstance(x, list) else x for x in held if (x[1] if isinstance(x, list) and len(x) > 1 else '') != 'withheld']
if withheld or no_price:
    print('### Cards held whole, not lines')
    print()
    print('These are card-level, and they are a different thing from a frozen line: `withheld` is the card held on '
          'purpose (it keeps its own no-range row), `no_price` is a card the session gave no price.')
    print()
    if withheld:
        print('- withheld, on purpose: %s' % ', '.join(sorted(withheld)))
    if no_price:
        print('- no price this session: %s' % ', '.join(sorted(no_price)))
    print()

print('### The lines')
print()
for field in sorted(by_field, key=lambda f: (FIELD_ORDER.get(f, 9), f)):
    print('**%s** (%d)' % (field, len(by_field[field])))
    print()
    print('| card | line | outcome | reason | text on the card | template would have written |')
    print('| --- | --- | --- | --- | --- | --- |')
    for code, index, r in sorted(by_field[field], key=lambda x: (x[0], -1 if x[1] is None else x[1])):
        t = ' '.join(str(r['text'] or '').split())
        w = ' '.join(str(r.get('would_have') or '').split())
        if len(t) > 140: t = t[:139] + '…'
        if len(w) > 140: w = w[:139] + '…'
        print('| %s | %s | %s | %s | %s | %s |' % (code, 'whole field' if index is None else index + 1,
                                                   r.get('outcome') or 'kept', ' + '.join(sorted(r['reasons'])),
                                                   t.replace('|', '/'), w.replace('|', '/')))
    print()
blocked = [(c, i, r) for (c, f, i), r in rows.items() if (r.get('outcome') or 'kept') == 'blocked']
if blocked:
    print('### Blocked: a range claim stopped on a card whose range was withdrawn')
    print()
    print('The card carries no range, and the template would have printed a sentence quoting one. The card keeps its own '
          'text. Each line below is a figure the withdrawal itself disqualified, stopped before it reached a reader.')
    print()
    for c, i, r in sorted(blocked, key=lambda x: x[0]):
        print('- **%s** %s: kept `%s`' % (c, 'whole field' if i is None else 'line %d' % (i + 1),
                                          ' '.join((r['text'] or '').split())[:200]))
        print('  would have written `%s`' % ' '.join((r.get('would_have') or '').split())[:200])
    print()
print('The whole text of every line above is in the reprice log (%s).' % path)

if len(sys.argv) > 2:
    import json as _j
    _doc = {'schema': 1,
            'contract': 'What the pb reprice could not re-author this session: counts by outcome, field and reason, and '
                        'every frozen line with the text that stayed. A line whose reason is unknown recorded none - it is '
                        'not a template mismatch. not_attempted lists the cards the reprice never reached, with why: they '
                        'are not frozen lines, and before this they appeared nowhere. held_whole lists the cards held on '
                        'purpose (withheld) and the ones the session gave no price, which the run log already knew.',
            'lines': len(rows) - len(NOT_ATTEMPTED), 'cards': len(cards),
            'counts': {o: _oc.get(o, 0) for o in ('written', 'kept', 'blocked', 'nothing_attempted')},
            'not_attempted': [{'code': c, 'reasons': sorted(r['reasons'])} for (c, _, _), r in sorted(NOT_ATTEMPTED.items())],
            'held_whole': {'withheld': sorted(withheld), 'no_price': sorted(no_price)},
            'by_field': {f: {'lines': len(by_field[f]), 'cards': len({c for (c, _, _) in by_field[f]})} for f in by_field},
            # the intersection the field split and the outcome counts could not express: kept lines, by field
            'kept_by_field': {f: {'lines': len(_keptf(f)), 'cards': len({c for (c, _, _) in _keptf(f)})} for f in by_field},
            'by_reason': dict(sorted(reasons.items())),
            'unknown_reason_codes': sorted({c for (c, _, _), r in rows.items() if 'unknown' in r['reasons']}),
            'frozen': [{'code': c, 'field': f, 'index': i, 'outcome': r.get('outcome') or 'kept',
                        'reasons': sorted(r['reasons']), 'text': ' '.join(str(r['text'] or '').split())}
                       for (c, f, i), r in sorted(rows.items(), key=lambda x: (x[0][0], x[0][1], -1 if x[0][2] is None else x[0][2]))
                       if (c, f, i) not in NOT_ATTEMPTED]}
    open(sys.argv[2], 'w', encoding='utf-8').write(_j.dumps(_doc, ensure_ascii=False, indent=1) + '\n')
    print()
    print('counts written to ' + sys.argv[2])
