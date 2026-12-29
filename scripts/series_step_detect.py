#!/usr/bin/env python3
"""series_step_detect.py [ROOT] [--check] [--write]: catch a price series that carries a step no recorded corporate
action explains, and say so on the page before a reader draws a conclusion from the chart.

WHY (main, 28 December 2026). corporate_action_restate.py applies a factor it is given and cannot notice a factor it
was not given: a stale corporate_actions.json and an unrecorded action are the same event to it, and the result is a
series where the bars before the ex-date are in old units and the ones after it in new ones. Measured on the two
actions the store does record: EASB's ex-date is -4.48% as recorded and -23.58% unrecorded; ADRI's is -1.13% against
-23.95%. A quarter of a company's value gone in one session, drawn as a candle, with nothing in words to contradict it
because no page prints a multi-session percentage. The guard has to be in the data.

THE RULE, AND WHY IT IS NARROW. A step that goes DOWN, beyond the exchange's 20% band, and PERSISTS across the
following sessions. Narrow on purpose: "any move beyond the band" fires five times in the store today and three of them
are wrong. INEG's 16 November bar is bad data (the whole bar sits below the previous close and the next session opens
back above it), SEIG's 22.55% is upward and persists, and EALR and AMES are exactly +20.00%, a limit move. Each is a
different fault with a different fix, and a detector that pools them is wrong three times in five and gets switched off.
Measured against the store today the narrow rule fires once: IDRE, 25 October 2026, 40.00 -> 31.83, -20.43%, and the
level persists in the 30s afterwards - which is within a rounding of a 1.25 bonus.

WHAT IT WRITES. The same PREFIX sentence series_adjust_note.py already writes on five pages, in the same field, through
the same append-don't-replace rule, so a sentence a person wrote keeps its place and ours follows it. It fires only when
it fires: a page with no step is untouched, byte for byte.

Exit: 0 nothing to say; 1 a step was found (--check) or written (--write); 2 cannot read the store.
Usage: python3 scripts/series_step_detect.py . --check
"""
import glob
import json
import os
import sys

PREFIX = 'السلسلة السعرية عندنا مش معدّلة لـ '
BAND = 20.0        # the exchange's daily band; a move beyond it in one session is not a trade
PERSIST = 0.10     # the following sessions stay within this of the post-step level: the level moved, it did not bounce
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def ar_date(iso):
    y, m, d = str(iso)[:10].split('-')
    return '%d %s %s' % (int(d), MONTHS[int(m) - 1], y)


def load(p, default=None):
    try:
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def bars_of(doc):
    out = []
    for b in (doc.get('bars') or []):
        if isinstance(b, list) and len(b) > 4:
            try:
                out.append((str(b[0])[:10], float(b[4])))
            except (TypeError, ValueError):
                continue
    return sorted(out)


def find_steps(bars):
    """[(date, before, after, pct)] for every down step beyond the band that persists."""
    hits = []
    for i in range(1, len(bars) - 1):
        d0, c0 = bars[i - 1]
        d1, c1 = bars[i]
        if not c0 or c1 is None:
            continue
        chg = (c1 / c0 - 1) * 100
        if chg > -BAND:
            continue
        after = [c for _, c in bars[i + 1:i + 4]]
        if not after:
            continue
        if any(abs(c / c1 - 1) > PERSIST for c in after):
            continue          # it bounced back: a bad bar or a reversal, not a unit change
        hits.append((d1, c0, c1, round(chg, 2)))
    return hits


def sentence(date, pct):
    return ('%sنقلة سعر %.1f%% في يوم واحد في %s مش مسجّلة عندنا كتجزئة أو منحة، فالمدى والتغيرات والموشرات اللي '
            'بتعدّي على التاريخ ده محسوبين على الأرقام زي ما هي مش على أساس معدّل، وده بيخلي الحركة الميكانيكية تبان '
            'كأنها تحرك سعر.' % (PREFIX, abs(pct), ar_date(date)))


def set_line(holder, want):
    cur = holder.get('top_warning_ar')
    if not isinstance(cur, str) or not cur.strip():
        new = want
    elif PREFIX in cur:
        head = cur.split(PREFIX)[0].rstrip()
        new = (head + ' ' + want).strip() if head else want
    else:
        new = cur.rstrip() + ' ' + want
    return new, new != cur


def main(argv=None):
    argv = argv or sys.argv[1:]
    root = next((a for a in argv if not a.startswith('-')), '.')
    write = '--write' in argv
    store = os.path.join(root, 'store')
    if not os.path.isdir(store):
        print('series step detect: no store at %s' % store)
        return 2
    recorded = load(os.path.join(root, 'fairvalue', 'corporate_actions.json'), {}) or {}
    recorded = {c: str((r or {}).get('ex_date') or '')[:10] for c, r in (recorded.get('rows') or {}).items()}
    known = set((load(os.path.join(root, 'scripts', 'corporate_actions_unadjusted.json'), {}) or {}).get('rows') or {})
    found, written = [], []
    for f in sorted(glob.glob(os.path.join(store, '*.json'))):
        code = os.path.basename(f)[:-5]
        if code in ('index', 'manifest') or not code.isalnum():
            continue
        steps = find_steps(bars_of(load(f, {}) or {}))
        steps = [s for s in steps if recorded.get(code) != s[0]]
        if not steps:
            continue
        page_p = os.path.join(root, 'studies_rest', 'studies_rest', 'pages', '%s.json' % code)
        page = load(page_p)
        if not page:
            found.append((code, steps, 'no page'))
            continue
        holder = (page.get('stocks') or {}).get(code)
        if not isinstance(holder, dict):
            found.append((code, steps, 'no page block'))
            continue
        want = sentence(*steps[-1][0::3][:1], steps[-1][3]) if False else sentence(steps[-1][0], steps[-1][3])
        cur = holder.get('top_warning_ar') or ''
        if PREFIX in cur and 'نقلة سعر' in cur:
            found.append((code, steps, 'already said'))
            continue
        found.append((code, steps, 'says nothing'))
        if write:
            new, changed = set_line(holder, want)
            if changed:
                holder['top_warning_ar'] = new
                with open(page_p, 'w', encoding='utf-8') as fh:
                    json.dump(page, fh, ensure_ascii=False, indent=2)
                    fh.write('\n')   # these pages end with a newline; a writer that drops it shows a diff on a page it did not change
                written.append(code)
    print('series step detect: %d code(s) carry a down step beyond %.0f%% that persists and has no recorded action'
          % (len(found), BAND))
    for code, steps, state in found:
        for d, c0, c1, pct in steps:
            print('  %-6s %s  %.4f -> %.4f  %+.2f%%  %s%s' % (code, d, c0, c1, pct, state,
                                                             ' (already on the hand-kept list)' if code in known else ''))
    if write:
        print('  pages written: %s' % (', '.join(written) or 'none'))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
