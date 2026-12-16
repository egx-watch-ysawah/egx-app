#!/usr/bin/env python3
# one-off: a hand audit of card price dates against the session each printed number came from; no workflow runs it. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""A card must not print a price without saying which session it came from, and must not print a
date its own number contradicts.

The comparison that matters is the label against the session of the number, not against the store's
latest date. A card that prints the 26 November close and says so is honest and out of date, which a
reader can see. A card that prints that same number with no date claims to be current, which he cannot
see. A card that prints a number and a date the number never closed at is the only false statement in
the set, and it is the one worth failing on.

Three findings, in that order of seriousness:
  FALSE_LABEL   the card states a date and the printed price never closed on that date
  UNDATED       the printed price is not the store's latest close and the card states no date for it
  UNEXPLAINED   the printed price is not a close on any session in the store history

It annotates and never blocks: the exit code is 0 unless --strict is passed, because the standing rule
is that a guard does not block or alter data. A card that states no price at all is reported separately:
it cannot be checked, and saying so is better than passing it.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MONTHS = 'يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر'.split()

# a price the card states: "السعر 47.60", "سعر السهم 4.10", "السعر الحالي 21.90"
# "سعر السهم 1 ديسمبر 2026" is a date, not a price: a number followed by a month name is excluded.
_MONTH = '(?:يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)'
_NUM = r'(\d[\d,]*\.?\d*)'
PRICE = re.compile(
    r'(?:سعر السهم\s*' + _NUM + r'(?!\s*' + _MONTH + r')'
    r'|السعر\s*(?:الحالي\s*)?' + _NUM + r'\s*جنيه)')
# a date the card states: "إغلاق 26 نوفمبر 2026", "آخر إقفال متاح في 2 ديسمبر 2026", "إقفال 03/12/2026"
DATE_AR = re.compile(r'(?:إغلاق|إقفال)[^\d]{0,12}(\d{1,2})\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})')
DATE_NUM = re.compile(r'(?:إغلاق|إقفال)[^\d]{0,12}(\d{1,2})/(\d{1,2})/(\d{4})')


def card_text(root, code):
    for sub in ('pages', 'pb'):
        p = os.path.join(root, 'studies_rest', 'studies_rest', sub, code + '.json')
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return json.load(f), sub
    return None, None


def body(obj, code):
    """The text of one code's card, wherever the file keeps it."""
    if isinstance(obj, dict) and isinstance(obj.get('stocks'), dict) and code in obj['stocks']:
        obj = obj['stocks'][code]
    return json.dumps(obj, ensure_ascii=False)


def dates_in(text):
    out = []
    for m in DATE_AR.finditer(text):
        out.append('%04d-%02d-%02d' % (int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1))))
    for m in DATE_NUM.finditer(text):
        out.append('%04d-%02d-%02d' % (int(m.group(3)), int(m.group(2)), int(m.group(1))))
    return out


def prices_in(text):
    out = []
    for a, b in PRICE.findall(text):
        v = a or b
        if v:
            out.append(float(v.replace(',', '')))
    return out


def sessions_for(root, code):
    """[(date, close)] from the store's own history file, oldest first."""
    p = os.path.join(root, 'store', code + '.json')
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        bars = (json.load(f) or {}).get('bars') or []
    out = []
    for b in bars:
        try:
            out.append((str(b[0]), float(b[4])))
        except (IndexError, TypeError, ValueError):
            continue
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    strict = '--strict' in sys.argv
    root = args[0] if args else ROOT
    with open(os.path.join(root, 'store', 'index.json'), encoding='utf-8') as f:
        store = (json.load(f) or {}).get('rows') or {}
    findings, noprice, checked = [], [], 0
    for code, row in sorted(store.items()):
        obj, sub = card_text(root, code)
        if obj is None:
            continue
        text = body(obj, code)
        pr, dt = prices_in(text), dates_in(text)
        close, sdate = row.get('close'), row.get('date')
        if not pr:
            noprice.append((code, sub))
            continue
        checked += 1
        sessions = sessions_for(root, code)          # [(date, close), ...] oldest first
        for price in sorted(set(pr)):
            closed_on = [d for d, c in sessions if abs(c - price) < 0.005]
            session = closed_on[-1] if closed_on else None
            if session is None:
                findings.append(('UNEXPLAINED', code, sub, price, None, dt, sdate))
            elif dt and not (set(dt) & set(closed_on)):
                # the label is false only if the price never closed on the date the card names
                findings.append(('FALSE_LABEL', code, sub, price, session, dt, sdate))
            elif not dt and isinstance(close, (int, float)) and abs(price - close) > 0.005:
                findings.append(('UNDATED', code, sub, price, session, dt, sdate))
    order = {'FALSE_LABEL': 0, 'UNEXPLAINED': 1, 'UNDATED': 2}
    findings.sort(key=lambda f: (order[f[0]], f[1]))
    print('cards stating a price: %d | no price stated: %d | findings: %d' % (checked, len(noprice), len(findings)))
    for kind, code, sub, price, session, dt, sdate in findings:
        print('  %-11s %-6s %-6s price %-8s session %-10s card says %-14s store latest %s'
              % (kind, code, sub, price, session or '-', ','.join(dt) or '-', sdate))
    if noprice:
        print('no price stated (not checkable):', ' '.join(c for c, _ in noprice[:40]))
    # annotates, never blocks: the standing rule is that no guard blocks or alters data. --strict is for a
    # human running it by hand, not for a build step.
    return (1 if findings else 0) if strict else 0


if __name__ == '__main__':
    sys.exit(main())
