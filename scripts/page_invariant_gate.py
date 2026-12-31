#!/usr/bin/env python3
"""page_invariant_gate.py: at the moment of commit, page date == card date == store last bar date, for every code.

WHY THIS EXISTS (main, 27 December 2026, spec from pod10). pages_price_sync writes the price it prints from the store's
last confirmed bar, while the cards it also consults are only as fresh as the last reprice. On 27 December 2026 the store
held a completed session for the 27th and every card still printed the 24th, so the writer would have rewritten almost
all the pages the ready list carried - 202 of them - to a close no card carried, and every gate would have gone green
doing it: the page checker compares a page
to the store, the card gate compares a card to its own price, and nothing in the chain compared a page to its card. This
gate is that missing comparison, and it runs before the writer rather than after it, because a step that cannot be
trusted to write must not write.

THE INVARIANT, in one line: page date == card date == store last bar date, for every code. Both directions are a
refusal, because both are a divergence a reader would see. Behind (card older than store) means a session has closed
that the card was never repriced to, and a page written now would print a close no card carries. Ahead (card newer than
store) happens when a store fetch failed, and is the more dangerous direction: the page would print a price the store
cannot reproduce.

PER CODE, NEVER AGAINST TODAY. The comparison is each card against its own store/<CODE>.json, never against the newest
session in the tree. Codes whose series genuinely stops earlier would otherwise be permanently behind and the gate would
be switched off within a week.

A PROVISIONAL BAR DOES NOT COUNT. The gate asks the same question the reprice asks: is there a FINAL bar newer than the
card's date. A store segment not marked volume_final is today's forming session, which the pipeline itself declines to
price on, so it is dropped before the comparison and named in the output.

A CARD WHOSE DATE MATCHES ITS STORE BUT WHOSE PRICE DOES NOT is a different fault - a stale figure, not a stale session -
and it prints as a warning line rather than a refusal, so the refusal keeps meaning one thing.

It prints what it looked at, so an empty result can never be mistaken for a missing directory: how many cards were read,
how many had a comparable store, how many were level, behind and ahead, and why the rest could not be compared.
"""
import glob
import json
import os
import re
import sys

ISO = re.compile(r'(\d{4})-(\d{2})-(\d{2})')
AR_MONTHS = {'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'مايو': 5, 'يونيو': 6, 'يوليو': 7,
             'أغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12}
AR_DATE = re.compile(r'(\d{1,2})\s+(' + '|'.join(AR_MONTHS) + r')\s+(\d{4})')


def iso_from_ar(s):
    """The date a page prints in Arabic («24 ديسمبر 2026») as ISO, or None. Pages carry no ISO price date."""
    m = AR_DATE.search(str(s or ''))
    if not m:
        return None
    return '%s-%02d-%02d' % (m.group(3), AR_MONTHS[m.group(2)], int(m.group(1)))


def card_date(d):
    """The date the card's price belongs to: price_date, else as_of."""
    for k in ('price_date', 'as_of'):
        m = ISO.search(str(d.get(k) or ''))
        if m:
            return m.group(0)
    return None


def store_session(root, code):
    """(date, close, provisional, reason) for the code's own store. A segment not marked volume_final is provisional."""
    p = os.path.join(root, 'store', code + '.json')
    if not os.path.exists(p):
        return None, None, False, 'no store file'
    try:
        d = json.load(open(p, encoding='utf8'))
    except Exception as e:
        return None, None, False, 'store unreadable (%s)' % e.__class__.__name__
    bars = [b for b in (d.get('bars') or []) if isinstance(b, (list, tuple)) and b and ISO.search(str(b[0]))]
    if not bars:
        return None, None, False, 'store has no dated bars'
    segs = d.get('segments') or []
    final = bool(segs and isinstance(segs[-1], dict) and segs[-1].get('volume_final') is True)
    if not final:
        # the last bar is a session the pipeline itself will not price on: drop it and compare what is confirmed
        bars = bars[:-1]
        if not bars:
            return None, None, True, 'only a provisional bar'
    last = bars[-1]
    close = last[4] if len(last) > 4 and isinstance(last[4], (int, float)) else None
    return ISO.search(str(last[0])).group(0), close, not final, None


def page_reading(root, code):
    """(date, price) as the page prints them, so the failure message can show all three dates side by side."""
    p = os.path.join(root, 'studies_rest', 'studies_rest', 'pages', code + '.json')
    try:
        d = json.load(open(p, encoding='utf8'))
    except Exception:
        return None, None
    st = ((d.get('stocks') or {}).get(code)) or {}
    mp = st.get('market_price') or {}
    v = mp.get('value')
    return iso_from_ar(mp.get('as_of_ar')), (v if isinstance(v, (int, float)) else None)


def main(root, limit=10, quiet=False):
    cards = sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pb', '*.json')))
    if not cards:
        print('page_invariant_gate: looked for studies_rest/studies_rest/pb/*.json under %s and found none' % root)
        return 2
    level = 0
    behind, ahead, skipped, warn, prov = [], [], [], [], []
    for f in cards:
        code = os.path.basename(f)[:-5]
        try:
            cd = card_date(json.load(open(f, encoding='utf8')))
        except Exception as e:
            skipped.append((code, 'card unreadable (%s)' % e.__class__.__name__))
            continue
        sd, close, is_prov, why = store_session(root, code)
        if is_prov:
            prov.append(code)
        if not cd or not sd:
            skipped.append((code, why or 'card carries no price date'))
            continue
        pd_, pprice = page_reading(root, code)
        row = (code, pd_, cd, sd)
        if cd == sd:
            level += 1
            card = json.load(open(f, encoding='utf8'))
            cprice = card.get('price')
            if isinstance(cprice, (int, float)) and isinstance(close, (int, float)) and abs(cprice - close) > 0.005:
                warn.append((code, cprice, close))
        elif cd < sd:
            behind.append(row)
        else:
            ahead.append(row)
    print('page_invariant_gate: %d card(s) read, %d comparable, %d level, %d behind the store, %d ahead of it, '
          '%d not comparable, %d with a provisional last bar dropped'
          % (len(cards), level + len(behind) + len(ahead), level, len(behind), len(ahead), len(skipped), len(prov)))
    if skipped and not quiet:
        print('  not comparable: %s' % ' '.join('%s(%s)' % x for x in skipped[:limit]))
    if warn:
        print('  WARNING, date level but the card price and the store close differ (a stale figure, not a stale '
              'session): %s' % ' '.join('%s card %s store %s' % w for w in warn[:limit]))
    if not behind and not ahead:
        print('OK: every card sits on its store\'s last final session')
        return 0
    print('INVARIANT: page date == card date == store last bar date, for every code, at the moment of commit.')
    if behind:
        gap = max((len([1 for b in (json.load(open(os.path.join(root, 'store', c + '.json'), encoding='utf8'))
                                    .get('bars') or []) if str(b[0])[:10] > cd]) for c, _, cd, _ in behind), default=0)
        print('REFUSED: %d card(s) are BEHIND their store - a session has closed that the card was never repriced to, '
              'so a page written now would print a close no card carries. Largest gap: %d session(s).'
              % (len(behind), gap))
        for code, pd_, cd, sd in behind[:limit]:
            print('  %-6s page %-10s card %-10s store %-10s  behind' % (code, pd_ or 'n/a', cd, sd))
        if len(behind) > limit:
            print('  ... and %d more' % (len(behind) - limit))
    if ahead:
        print('REFUSED: %d card(s) are AHEAD of their store - the store cannot reproduce the price the card prints, '
              'which is what a failed store fetch leaves behind.' % len(ahead))
        for code, pd_, cd, sd in ahead[:limit]:
            print('  %-6s page %-10s card %-10s store %-10s  ahead' % (code, pd_ or 'n/a', cd, sd))
        if len(ahead) > limit:
            print('  ... and %d more' % (len(ahead) - limit))
    return 1


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    sys.exit(main(args[0] if args else '.', quiet='--quiet' in sys.argv))
