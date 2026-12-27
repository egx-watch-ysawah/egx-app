#!/usr/bin/env python3
"""series_adjust_note.py: a page whose price series carries a bonus or split the store does not adjust says so.

Six codes executed a bonus or a split and the store holds one series across the event, so the 52-week range, the RSI
and every percentage change across that date are computed over a mechanical jump and read it as a move. Until the
event is grounded in a disclosure and a factor is applied, the honest state is a sentence: the series is not
adjusted, and here is the event it is not adjusted for (main, 27 December 2026).

Writes top_warning_ar - the line topwarn.tsx prints above the page - and appends to it rather than replacing it, so a
warning a person wrote stays above this one. The sentence carries PREFIX, which is what makes it safe to update and to
remove: a top_warning_ar that does not contain PREFIX is never touched.

Source of the six events: scripts/corporate_actions_unadjusted.json, whose contract says what is recorded there and
what is deliberately not.

Idempotent: a page whose line is already right is left byte-identical.
Usage: python3 scripts/series_adjust_note.py [root] [--check]
"""
import json
import os
import sys

PREFIX = 'السلسلة السعرية عندنا مش معدّلة لـ '


def sentence(row):
    return ('%s%s %s، فالمدى والتغيرات والموشرات اللي بتعدّي على التاريخ ده محسوبين على الأرقام زي ما هي مش على '
            'أساس معدّل، وده بيخلي الحركة الميكانيكية تبان كأنها تحرك سعر.' % (PREFIX, row.get('event_ar') or 'تجزئة أو منحة',
                                                                            row.get('when_ar') or ''))


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def had_trailing_newline(path):
    with open(path, 'rb') as fh:
        fh.seek(-1, os.SEEK_END)
        return fh.read(1) == b'\n'


def dump(path, obj):
    txt = json.dumps(obj, ensure_ascii=False, indent=2)
    if had_trailing_newline(path):
        txt += '\n'
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(txt)


def set_line(holder, want):
    """The field is a single string. A sentence of ours that is already there is replaced in place; a sentence
    somebody else wrote keeps its place and ours follows it; nothing is written twice."""
    cur = holder.get('top_warning_ar')
    if not isinstance(cur, str) or not cur.strip():
        new = want
    elif PREFIX in cur:
        head = cur.split(PREFIX)[0].rstrip()
        new = (head + ' ' + want).strip() if head else want
    else:
        new = cur.rstrip() + ' ' + want
    return new, new != cur


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    root = args[0] if args else '.'
    check = '--check' in argv
    src = os.path.join(root, 'scripts/corporate_actions_unadjusted.json')
    pages_dir = os.path.join(root, 'studies_rest/studies_rest/pages')
    try:
        rows = load(src).get('rows') or {}
    except (OSError, ValueError) as exc:
        print('series adjust note: cannot read %s (%s)' % (src, exc))
        return 1

    written = unchanged = 0
    no_page = []
    for code, row in sorted(rows.items()):
        path = os.path.join(pages_dir, code + '.json')
        if not os.path.exists(path):
            no_page.append(code)
            continue
        page = load(path)
        holder = (page.get('stocks') or {}).get(code)
        if not isinstance(holder, dict):
            print('NO STOCK BLOCK pages/%s' % code)
            continue
        want, changed = set_line(holder, sentence(row))
        if not changed:
            unchanged += 1
            continue
        if check:
            print('STALE pages/%s: the unadjusted-series line is missing or out of date' % code)
            written += 1
            continue
        holder['top_warning_ar'] = want
        dump(path, page)
        written += 1

    # A code that leaves the file loses the sentence this script wrote, and keeps whatever else was in the field.
    removed = 0
    for name in sorted(os.listdir(pages_dir)):
        if not name.endswith('.json') or name == 'index.json':
            continue
        code = name[:-5]
        if code in rows:
            continue
        path = os.path.join(pages_dir, name)
        try:
            page = load(path)
        except (OSError, ValueError):
            continue
        holder = (page.get('stocks') or {}).get(code)
        if not isinstance(holder, dict):
            continue
        cur = holder.get('top_warning_ar')
        if isinstance(cur, str) and PREFIX in cur:
            if check:
                print('STALE pages/%s: a line for an event the file no longer carries' % code)
            else:
                head = cur.split(PREFIX)[0].strip()
                if head:
                    holder['top_warning_ar'] = head
                else:
                    holder.pop('top_warning_ar', None)
                dump(path, page)
            removed += 1

    print('series adjust note: %d code(s) named (%s); written %d, unchanged %d, removed %d'
          % (len(rows), ', '.join(sorted(rows)) or 'none', written, unchanged, removed))
    if no_page:
        print('WARN no page file for %s' % ', '.join(no_page))
    if check and (written or removed):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
