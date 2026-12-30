#!/usr/bin/env python3
"""feed_status_gen.py: a code whose store series stops before today says so on its page and in the list.

store/<CODE>.json carries `continuity` when the series has a hole:
  {"as_of": "2026-12-10", "missing": ["2026-12-13", ...], "kind": "store_behind", ...}
Eleven codes carry one today and not one page printed a word about it: the reader saw a series that stops sessions
back with nothing saying so, and the indicators beside it are computed across a series that ends there (main,
27 December 2026).

feed_status_ar is the field for this and it already has a reader at both ends: ui2026/DecisionCard.tsx prints it
under the price, and unavail.tsx reads it from the slim row, which slim_regen.py fills from the pb card. Nothing in
the tree wrote it for a gap, so both readers had nothing to print. This is that writer.

Writes feed_status_ar into the pb card AND the page, because the two readers read different files; removes the
sentence it wrote when the gap is gone, so a healed series stops apologising. A feed_status_ar that does not start
with PREFIX belongs to somebody else - the no-price-series codes carry a hand-written sentence of their own - and is
never overwritten: the disagreement is printed as CONFLICT for a person to settle.

Idempotent: a file whose sentence is already right is left byte-identical.
Usage: python3 scripts/feed_status_gen.py [root] [--check]
"""
import json
import os
import sys

AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
             'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
PREFIX = 'صفوف التداول عندنا آخرها إقفال '


def ar_date(iso):
    """'2026-12-10' -> '10 ديسمبر 2026'. A date that does not parse is returned as it came: a sentence carrying the
    raw string is still true, where a guessed month would not be."""
    s = str(iso or '').strip()
    try:
        y, m, d = s[:10].split('-')
        return '%d %s %s' % (int(d), AR_MONTHS[int(m) - 1], y)
    except (ValueError, IndexError):
        return s


def sessions_ar(n):
    """Arabic counts its noun: 3-10 take the plural, 11 and up the singular, and the small cases are written out."""
    if n == 0:
        return 'مفيش جلسات ناقصة'
    if n == 1:
        return 'ناقصة جلسة واحدة'
    if n == 2:
        return 'ناقصها جلستين'
    if 3 <= n <= 10:
        return 'ناقصها %d جلسات' % n
    return 'ناقصها %d جلسة' % n


def sentence(cont):
    as_of = ar_date(cont.get('as_of'))
    miss = sorted(x for x in (cont.get('missing') or []) if isinstance(x, str))
    span = ''
    if miss:
        span = ' من %s لـ %s' % (ar_date(miss[0]), ar_date(miss[-1])) if len(miss) > 1 else ' يوم %s' % ar_date(miss[0])
    # BEHIND AND NOT-AT-SOURCE ARE DIFFERENT FACTS AND ONLY ONE OF THEM IS TRUE (main, 29 December 2026). The
    # window fix asked the feed for 44 to 62 bars on AIH CFGH EGSA ELNA ELSH MPRC and the source had no row on
    # the missing date, so a page that says «ناقصها 8 جلسات» tells a reader that the data exists somewhere and we
    # have not collected it. The record that knows the difference is the continuity kind: no_source_row means the
    # source carries no bar for that date, store_behind means our own series stops short and the feed is ahead of
    # us. Only the first changes here - turning a genuinely delayed feed into «the source has no bar» would be the
    # same fault pointing the other way, and a code whose record does not say which it is keeps the old sentence.
    # A SESSION IN WHICH NOTHING TRADED IS ITS OWN FACT, NOT A MISSING ONE (30 December 2026). The reader must be able
    # to tell in one glance that the price is nine sessions old, so the sentence carries the session count AND the day
    # count, and it says the valuation is held because of the age rather than because anything is broken.
    if str(cont.get('kind') or '') == 'no_trade_session':
        nt = [x for x in (cont.get('no_trade') or []) if isinstance(x, str)]
        n = len(nt) or len(miss)
        last = (nt[-1] if nt else (miss[-1] if miss else str(cont.get('as_of') or '')))
        days = ''
        try:
            import datetime as _dt
            days = ' (آخر سعر عمره %d يوم)' % (_dt.date.fromisoformat(last[:10]) - _dt.date.fromisoformat(str(cont.get('as_of'))[:10])).days
        except Exception:
            days = ''
        count = 'وجلسة واحدة' if n == 1 else ('وجلستين' if n == 2 else 'و%d جلسات' % n)
        return (PREFIX + '%s، %s من غير تداول%s، فآخر سعر عندنا هو سعر %s نفسه، والتقييم موقوف لأنه قديم مش لأن فيه حاجة '
                'غلط.' % (as_of, count, days, as_of))
    if str(cont.get('kind') or '') == 'no_source_row':
        when = ''
        if miss:
            when = ' ليوم %s' % ar_date(miss[-1]) if len(miss) == 1 else ' للأيام من %s لـ %s' % (ar_date(miss[0]), ar_date(miss[-1]))
        return (PREFIX + '%s، ومفيش عند المصدر شمعة%s، فالمؤشرات والمدى محسوبين على آخر شمعة عندنا مش على النهاردة.'
                % (as_of, when))
    # A SESSION WITH NO TRADE IS NAMED, NOT COUNTED AS MISSING (30 December 2026): the reader is told which day had no
    # trade rather than being told we failed to collect it.
    nt = [x for x in (cont.get('no_trade') or []) if isinstance(x, str)]
    tail = ''
    if nt:
        tail = '، وفيه %s من غير تداول' % ('جلسة %s' % ar_date(nt[0]) if len(nt) == 1 else 'جلسات من %s لـ %s' % (ar_date(nt[0]), ar_date(nt[-1])))
    return (PREFIX + '%s، و%s%s%s، فالمؤشرات والمدى محسوبين على آخر شمعة عندنا مش على النهاردة.'
            % (as_of, sessions_ar(len(miss)), span, tail))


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


def put(path, obj, holder, want, label, check):
    """One field, three answers: written, unchanged, or a conflict that is not this writer's to settle."""
    cur = holder.get('feed_status_ar')
    if isinstance(cur, str) and cur.strip() and not cur.startswith(PREFIX):
        print('CONFLICT %s: a hand-written feed_status_ar is already there and was left alone; the store says: %s'
              % (label, want))
        return 'conflict'
    if cur == want:
        return 'unchanged'
    if check:
        print('STALE %s: no sentence, or a different one' % label)
        return 'stale'
    holder['feed_status_ar'] = want
    dump(path, obj)
    return 'written'


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    root = args[0] if args else '.'
    check = '--check' in argv
    # --adopt CODE,CODE: a hand-written sentence this writer would otherwise leave alone, checked against the store
    # and found stale. Naming the code here is the record that somebody looked at the series; the old text is printed
    # so the commit can quote what it replaced. Without --adopt the hand-written line always wins.
    adopt = set()
    for i, a in enumerate(argv):
        if a == '--adopt' and i + 1 < len(argv):
            adopt |= {c.strip().upper() for c in argv[i + 1].split(',') if c.strip()}
    store = os.path.join(root, 'store')
    pb_dir = os.path.join(root, 'studies_rest/studies_rest/pb')
    pages_dir = os.path.join(root, 'studies_rest/studies_rest/pages')

    gaps = {}
    for name in sorted(os.listdir(store)):
        if not name.endswith('.json') or name == 'index.json':
            continue
        try:
            d = load(os.path.join(store, name))
        except (OSError, ValueError):
            print('UNREAD store/%s' % name)
            continue
        cont = d.get('continuity')
        if isinstance(cont, dict) and (cont.get('missing') or cont.get('as_of')):
            gaps[name[:-5]] = cont

    tally = {'written': 0, 'unchanged': 0, 'conflict': 0, 'stale': 0}
    no_page = []
    for code, cont in sorted(gaps.items()):
        want = sentence(cont)
        pb_path = os.path.join(pb_dir, code + '.json')
        if os.path.exists(pb_path):
            card = load(pb_path)
            held = card.get('feed_status_ar')
            if (isinstance(held, str) and held.strip() and not held.startswith(PREFIX) and code in adopt):
                print('ADOPT %s: replacing the hand-written sentence, which said: %s' % (code, held.strip()))
                card['feed_status_ar'] = want
                if check:
                    tally['stale'] += 1
                    continue
                dump(pb_path, card)
                tally['written'] += 1
            elif isinstance(held, str) and held.strip() and not held.startswith(PREFIX):
                # ONE CODE, ONE SENTENCE. Writing the page while the card keeps a hand-written one would print two
                # different accounts of the same series on two screens, so a conflict stops both sides here.
                print('CONFLICT %s: a hand-written feed_status_ar is already on the card and was left alone, and the '
                      'page is left alone with it; the store says: %s' % (code, want))
                tally['conflict'] += 1
                continue
            if code not in adopt:
                tally[put(pb_path, card, card, want, 'pb/' + code, check)] += 1
        else:
            print('NO PB CARD %s: the sentence has nowhere to go on the card' % code)
        page_path = os.path.join(pages_dir, code + '.json')
        if os.path.exists(page_path):
            page = load(page_path)
            stock = (page.get('stocks') or {}).get(code)
            if isinstance(stock, dict):
                tally[put(page_path, page, stock, want, 'pages/' + code, check)] += 1
            else:
                print('NO STOCK BLOCK pages/%s' % code)
        else:
            no_page.append(code)

    # A gap that healed must stop apologising. Only a sentence this script wrote is removed; a hand-written one stays.
    removed = 0
    for base in (pb_dir, pages_dir):
        for name in sorted(os.listdir(base)):
            if not name.endswith('.json') or name == 'index.json':
                continue
            code = name[:-5]
            if code in gaps:
                continue
            path = os.path.join(base, name)
            try:
                obj = load(path)
            except (OSError, ValueError):
                continue
            holder = obj if base == pb_dir else (obj.get('stocks') or {}).get(code)
            if not isinstance(holder, dict):
                continue
            cur = holder.get('feed_status_ar')
            if isinstance(cur, str) and cur.startswith(PREFIX):
                if check:
                    print('STALE %s/%s: a sentence for a gap that is gone' % (os.path.basename(base), code))
                else:
                    holder.pop('feed_status_ar', None)
                    dump(path, obj)
                removed += 1

    print('feed status: %d code(s) with a gap (%s); written %d, unchanged %d, conflicts %d, removed %d'
          % (len(gaps), ', '.join(sorted(gaps)) or 'none', tally['written'], tally['unchanged'],
             tally['conflict'], removed))
    if no_page:
        print('WARN no page file for %s: the sentence reaches the card and the list only' % ', '.join(no_page))
    if check and (tally['written'] or tally['stale'] or removed):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
