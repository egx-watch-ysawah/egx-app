#!/usr/bin/env python3
"""input_freshness_check.py [ROOT]: can each hand-kept input say how old it is, and does it still point at things that exist?

WHY IT EXISTS (main, 27 December 2026). Six files under fairvalue/ are maintained by a person rather than derived by a
build: card_templates.json, short_sellable.json, corporate_actions.json, pilot_peer_bvps.json, peer_name_map.json and
peer_reprice_codes.json. Five of the six carry no date at all, so nothing can tell a stale one from a current one, and a
file that cannot say how old it is depends on somebody remembering. This is the caller for that: it dates what can be
dated, and it tests the one failure a stale copy actually produces on the pages - a name that no longer resolves to the
code it was matched on, and a code that carries a band while sitting outside the list that is supposed to reprice it.

WHAT IT ASSERTS
  A. Every ticker peer_name_map.json maps to exists in store/index.json. A name pointing at a code that is gone is the
     stale-map failure, and it is a hard one: the sentence that uses it prints a name beside another company's number.
  B. Every peer code printed on a card has a name in the map, and that name maps back to the same code. A mismatch is
     reported, not failed: the pilot refuses such a card rather than writing it, so the reader sees nothing wrong.
  C. Every code in peer_reprice_codes.json has a card. A code listed with no card is a list that has drifted from the tree.
  D. The census: each of the six files' own claimed date (where it has one), how many sessions behind the store it is,
     and whether it can be dated at all.

Exit: 0 everything resolves; 1 a mapping points at a code that does not exist (A); 2 nothing hard failed but something
could not be resolved or dated (B, C, and the undated files) - the same non-blocking convention pages_price_check uses,
because a file with no date is a fact about the file, not a fault in today's numbers.
"""
import glob
import json
import os
import sys

INPUTS = [
    ('card_templates.json', 'the card sentences: slots regenerated, wording kept'),
    ('short_sellable.json', 'the short list: which codes carry the lending caveat'),
    ('corporate_actions.json', 'splits and bonus shares: prices before an ex-date are in other units'),
    ('pilot_peer_bvps.json', 'the frozen peer book values the peer multiples are computed on'),
    ('peer_name_map.json', 'printed peer name -> ticker, used to match a peer to its code'),
    ('peer_reprice_codes.json', 'which codes the peer reprice runs on, and which it must not'),
]


def load(root, name):
    try:
        with open(os.path.join(root, 'fairvalue', name), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def store_session(root):
    try:
        rows = (json.load(open(os.path.join(root, 'store', 'index.json'), encoding='utf-8')).get('rows') or {})
        dates = [str(r.get('date') or '')[:10] for r in rows.values() if r.get('date')]
        return max(dates) if dates else ''
    except Exception:
        return ''


def claimed_date(name, j):
    """The date the file itself carries, or '' when it carries none. Not a file mtime: a file rewritten by a build has
    a fresh mtime and old contents, which is exactly the confusion this check exists to end."""
    if not isinstance(j, dict):
        return ''
    if name == 'short_sellable.json':
        return str(((j.get('source') or {}).get('date')) or '')[:10]
    if name == 'corporate_actions.json':
        dates = [str(r.get('ex_date') or '')[:10] for r in (j.get('rows') or {}).values() if isinstance(r, dict)]
        return max(dates) if dates else ''
    return ''


def main(argv=None):
    root = (argv or sys.argv[1:] or ['.'])[0]
    session = store_session(root)
    hard = []
    soft = []

    # A + B: the name map against the store and against the cards
    nm = load(root, 'peer_name_map.json') or {}
    names = nm.get('names') or {}
    store_codes = set((json.load(open(os.path.join(root, 'store', 'index.json'), encoding='utf-8')).get('rows') or {})) if session else set()
    for printed, rec in names.items():
        code = rec.get('code') if isinstance(rec, dict) else rec
        if code and store_codes and code not in store_codes:
            hard.append('peer_name_map: %r maps to %s, which is not in store/index.json' % (printed, code))
    by_code = {}
    for printed, rec in names.items():
        code = rec.get('code') if isinstance(rec, dict) else rec
        if code:
            by_code.setdefault(code, set()).add(printed)
    unresolved = 0
    for path in sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pb', '*.json'))):
        try:
            card = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        for p in (card.get('peers') or []):
            if not isinstance(p, dict) or not p.get('applied'):
                continue
            code = str(p.get('code') or '')
            nm_printed = str(p.get('name') or '')
            if not code:
                continue
            if code not in by_code:
                unresolved += 1
                if unresolved <= 5:
                    soft.append('%s: peer %s (%s) has no name in the map' % (os.path.basename(path)[:-5], nm_printed or '?', code))
            elif nm_printed and nm_printed not in by_code[code]:
                unresolved += 1
                if unresolved <= 5:
                    soft.append('%s: peer %r does not map back to %s' % (os.path.basename(path)[:-5], nm_printed, code))

    # C: the codes list against the cards
    codes_file = load(root, 'peer_reprice_codes.json') or {}
    listed = set(codes_file.get('codes') or [])
    cards = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pb', '*.json'))}
    missing_cards = sorted(listed - cards)
    if missing_cards:
        soft.append('peer_reprice_codes: %d listed code(s) have no card: %s' % (len(missing_cards), ', '.join(missing_cards[:8])))

    # D: the census
    print('input freshness: store session %s' % (session or '<unknown>'))
    for name, what in INPUTS:
        j = load(root, name)
        if j is None:
            print('  %-26s MISSING' % name)
            soft.append('%s is missing' % name)
            continue
        d = claimed_date(name, j)
        rows = j.get('rows') if isinstance(j, dict) else None
        n = len(rows) if hasattr(rows, '__len__') else (len(j.get('names') or j.get('codes') or {}) if isinstance(j, dict) else 0)
        if d:
            behind = ''
            if session and d:
                behind = ', %s the store' % ('same day as' if d == session else 'behind')
            print('  %-26s %5d row(s), dated %s%s  - %s' % (name, n, d, behind, what))
        else:
            print('  %-26s %5d row(s), NO DATE IN THE FILE      - %s' % (name, n, what))
            soft.append('%s carries no date, so nothing can tell a stale copy from a current one' % name)

    for m in hard:
        print('FAIL %s' % m)
    for m in soft:
        print('NOTE %s' % m)
    if hard:
        return 1
    if soft:
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
