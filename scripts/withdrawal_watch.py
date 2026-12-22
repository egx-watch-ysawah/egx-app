#!/usr/bin/env python3
"""withdrawal_watch.py: the record reports its own withdrawals, so nobody has to remember to say them.

Every card that stops printing a range is a thing the owner has to hear the same day. Until now that depended on
whoever changed the card remembering to write it down, and on 10 December nine cards went at five different hours
and only four were told. This script closes that gap at the source: it runs inside the build, compares the pb set
to the status map the previous build left behind, and appends every move into and out of no_range to
fairvalue/withdrawal_log.json, with the card's own headline and its own return-condition sentence.

The log is committed on its own (build step 7c), so a night the card checks fail still lands the record, and a
daily check reads the log instead of reconstructing nine commits.

Usage:
  python3 scripts/withdrawal_watch.py .                 # build step: append what changed, print the day's list
  python3 scripts/withdrawal_watch.py . --report        # read-only: print the entries of the last N days
  python3 scripts/withdrawal_watch.py . --report --days 3
Exit code is 0 even when cards moved: a withdrawal must never stop the build. The summary goes to stdout and to
$GITHUB_STEP_SUMMARY when that is set.
"""
import argparse, datetime, json, os, re, sys
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')
PB = os.path.join('studies_rest', 'studies_rest', 'pb')
LOG = os.path.join('fairvalue', 'withdrawal_log.json')
RETURN_RE = re.compile(r'النطاق\s+(?:يرجع|ترجع)\s+لما[^.،\n"]{0,160}')
SCHEMA = 1


def load_cards(root):
    cards = {}
    d = os.path.join(root, PB)
    for name in sorted(os.listdir(d)):
        if not name.endswith('.json'):
            continue
        try:
            doc = json.load(open(os.path.join(d, name), encoding='utf-8'))
        except Exception:
            continue
        cards[doc.get('code') or name[:-5]] = doc
    return cards


# What lifts a withhold, where the reason itself settles it. A reason not listed here records nothing rather than a
# sentence that guesses: an empty returns_when prints the generic clause, which asserts no return the record does not
# hold (main, 22 Dec 2026 - the entries written so far all carried an empty one, so the reader was told nothing about
# what would bring the band back).
RETURN_BY_REASON = {
    'shares_count_unresolved': 'عدد الأسهم يتحسم من إفصاح الشركة وسجل إجراءاتها، ويبقى الأساس واحد على كل رقم للسهم',
    'band_far_above_price': 'الحد الأعلى للنطاق يرجع جوه مدى معقول من سعر السوق',
    'band_far_below_price': 'الحد الأدنى للنطاق يرجع جوه مدى معقول من سعر السوق',
    'peer_band_far_below': 'المقارنة ترجع لشركات بتوصف السهم',
}


def return_sentence(doc):
    """What brings the range back: the card's own sentence when it prints one, else the reason's own."""
    m = RETURN_RE.search(json.dumps(doc, ensure_ascii=False))
    if m:
        return m.group(0).strip()
    reason = str(doc.get('reason') or doc.get('no_range_reason') or '').strip()
    return RETURN_BY_REASON.get(reason, '')


def load_log(root):
    path = os.path.join(root, LOG)
    if not os.path.exists(path):
        return None
    try:
        doc = json.load(open(path, encoding='utf-8'))
    except Exception:
        return None
    doc.setdefault('entries', [])
    doc.setdefault('status', {})
    return doc


def save_log(root, doc):
    path = os.path.join(root, LOG)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')


def watch(root, today):
    cards = load_cards(root)
    log = load_log(root)
    now_status = {c: (d.get('status') or '') for c, d in cards.items()}

    if log is None:                                   # first run: record the map, claim nothing moved
        save_log(root, {'schema': SCHEMA, 'status': now_status, 'entries': []})
        print('withdrawal_watch: first run, status map written for %d cards, no entries' % len(now_status))
        return 0

    before = log['status']
    open_withdrawn = {e['code'] for e in log['entries'] if e.get('event') == 'withdrawn' and not e.get('restored_on')}
    new_entries = []

    for code in sorted(cards):
        was, is_now = before.get(code), now_status[code]
        if was is None:
            continue
        if was == 'range' and is_now != 'range' and code not in open_withdrawn:
            doc = cards[code]
            new_entries.append({'event': 'withdrawn', 'code': code, 'date': today,
                                'from': was, 'to': is_now,
                                'headline': (doc.get('headline_ar') or '').strip(),
                                'returns_when': return_sentence(doc)})
        elif was != 'range' and is_now == 'range':
            for e in reversed(log['entries']):
                if e.get('code') == code and e.get('event') == 'withdrawn' and not e.get('restored_on'):
                    e['restored_on'] = today
                    break
            new_entries.append({'event': 'restored', 'code': code, 'date': today,
                                'headline': (cards[code].get('headline_ar') or '').strip()})

    log['entries'].extend(new_entries)
    log['status'] = now_status
    log['updated'] = today
    save_log(root, log)

    down = [e['code'] for e in new_entries if e['event'] == 'withdrawn']
    up = [e['code'] for e in new_entries if e['event'] == 'restored']
    lines = ['withdrawal_watch %s: %d withdrawn, %d restored' % (today, len(down), len(up))]
    for e in new_entries:
        if e['event'] == 'withdrawn':
            lines.append('  - %s: %s' % (e['code'], e['headline'][:160] or '(no headline)'))
            lines.append('    back when: %s' % (e['returns_when'] or '(the card prints no return condition)'))
        else:
            lines.append('  + %s: range is back' % e['code'])
    text = '\n'.join(lines)
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(text + '\n')
    return 0


def report(root, days):
    log = load_log(root)
    if log is None:
        print('withdrawal_watch: no log yet at %s' % LOG)
        return 0
    since = (datetime.datetime.now(CAIRO).date() - datetime.timedelta(days=days)).isoformat()
    rows = [e for e in log['entries'] if (e.get('date') or '') >= since]
    print('%d entries since %s' % (len(rows), since))
    for e in rows:
        if e['event'] == 'withdrawn':
            print('%s  -  %s  (%s -> %s)' % (e['date'], e['code'], e.get('from'), e.get('to')))
            print('        %s' % (e.get('headline') or ''))
            print('        back when: %s' % (e.get('returns_when') or '(none printed)'))
        else:
            print('%s  +  %s  range is back' % (e['date'], e['code']))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--report', action='store_true', help='read-only: print the log instead of updating it')
    ap.add_argument('--days', type=int, default=1)
    ap.add_argument('--today', help='override the date (tests)')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if a.report:
        return report(root, a.days)
    today = a.today or datetime.datetime.now(CAIRO).date().isoformat()
    return watch(root, today)


if __name__ == '__main__':
    sys.exit(main())
