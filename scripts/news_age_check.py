#!/usr/bin/env python3
"""news_age_check.py [ROOT] [--now ISO]: does a page's news age equal the settled sessions since its own disclosure?

THE FAULT THIS EXISTS FOR, 27 December 2026. The news pull writes two fields on every page: news_age_sessions (how
many trading sessions the newest disclosure has survived) and news_age_until (the session it counted to). Run 82, at
07:19 that morning, counted to the day's own session, which had not opened yet: every page printed one session too
many and named a close that did not exist. The first correction stopped at the 10:00 open and would have written the
same number again from 10:00 until the 15:30 settlement. No check in the tree read the field, so six green checks
passed through it twice before anyone looked.

WHAT IT ASSERTS, for every page that carries the field, three things a reader can check with the page alone:
 1. news_age_until is a session: not a Friday, not a Saturday, not a date in egx_holidays.json.
 2. news_age_until has settled: the last settled session at the moment of the run is the latest session whose 15:30
    Cairo settlement has passed. A page may be older than that. It may not be ahead of it.
 3. news_age_sessions equals the sessions strictly after the newest disclosure date in news_disclosure_ar, up to and
    including news_age_until.

The newest disclosure date is the first date the sentence carries. The three shapes the pull writes put the newest
first («آخر إفصاح عند الشركة قبل كده يوم ...», «أحدثها ... يوم ...», «إفصاح واحد، وهو ... يوم ...»), and the only other
number in the sentence is the 30-day window, which carries no month.

Exit codes: 0 every page agrees; 1 at least one page disagrees; 2 nothing disagreed but some pages could not be read
(no sentence, no date in it, or no fields). 2 does not block a build, the same convention pages_price_check uses.

--now takes an ISO instant and is for proving the check against a past run; without it the check uses the clock it
runs on, which is the only clock a build has.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import settlement  # 15:30 Cairo: the same moment the close pipeline calls a session settled

CAIRO = ZoneInfo('Africa/Cairo')
# The spellings the pull writes, not a general Arabic month table: a month name this file invents would parse
# sentences that do not exist and miss the ones that do.
AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
             'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
DATE_RE = re.compile(r'([0-9]{1,2})\s+(' + '|'.join(AR_MONTHS) + r')\s+([0-9]{4})')


def newest_disclosure(sentence):
    """The newest disclosure date in a page's sentence, or None when the sentence carries no date.

    [0-9] rather than \\d: \\d matches Arabic-Indic digits and int() reads them, so a date that did not come from the
    pull's own formatter would silently become a number."""
    m = DATE_RE.search(sentence or '')
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), AR_MONTHS.index(m.group(2)) + 1, int(m.group(1)))
    except ValueError:
        return None


def load_holidays(root):
    """The exchange's own closure list: the same egx_holidays.json the rest of the repo reads."""
    try:
        with open(os.path.join(root, 'egx_holidays.json'), encoding='utf-8') as f:
            return set(json.load(f).get('dates') or [])
    except Exception:
        return set()


def is_session(day, hol):
    return day.weekday() not in (4, 5) and day.isoformat() not in hol


def last_settled(now, hol):
    """The latest session whose 15:30 Cairo settlement has passed. Walked back rather than computed from a table,
    because the closure list is the authority on which days traded and a table would be a second copy of it."""
    day = now.date()
    while True:
        if is_session(day, hol) and now >= settlement(day):
            return day
        day -= datetime.timedelta(days=1)


def sessions_between(day, upto, hol):
    """Sessions strictly after `day` up to and including `upto`. Friday and Saturday are not sessions and neither is a
    date in egx_holidays.json."""
    n, d = 0, day + datetime.timedelta(days=1)
    while d <= upto:
        if is_session(d, hol):
            n += 1
        d += datetime.timedelta(days=1)
    return n


def check_page(code, page, hol, settled):
    """(status, detail): 'ok', 'disagree' or 'unread'."""
    if not isinstance(page, dict):
        return 'unread', 'no page object'
    printed = page.get('news_age_sessions')
    until_raw = page.get('news_age_until')
    if printed is None and until_raw is None:
        return 'unread', 'no age fields'
    if not isinstance(printed, int) or isinstance(printed, bool) or not isinstance(until_raw, str):
        return 'unread', 'age fields are not a count and a date: %r, %r' % (printed, until_raw)
    try:
        until = datetime.date.fromisoformat(until_raw[:10])
    except ValueError:
        return 'unread', 'news_age_until is not a date: %r' % (until_raw,)
    newest = newest_disclosure(page.get('news_disclosure_ar'))
    if newest is None:
        return 'unread', 'the disclosure sentence carries no date to count from'
    bad = []
    if not is_session(until, hol):
        bad.append('%s is not a session (Friday, Saturday or an exchange closure)' % until)
    if until > settled:
        # The number that belongs, not only the date that is wrong: a red that says «29 to a session that had not
        # settled» leaves the reader to work out what it should have said. 27 December 2026, run 82: 29 printed, 28
        # belonged, and the sentence named a close five and a half hours away.
        bad.append('it prints %d session(s) to %s, which had not settled; counted to the last settled session %s the span holds %d'
                   % (printed, until, settled, sessions_between(newest, settled, hol)))
    recount = sessions_between(newest, until, hol)
    if recount != printed:
        bad.append('it prints %d sessions from %s to %s; %d sessions lie in that span' % (printed, newest, until, recount))
    if bad:
        return 'disagree', '; '.join(bad)
    return 'ok', ''


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--now', default='', help='ISO instant to judge settlement against; default is the clock this runs on')
    a = ap.parse_args(argv)
    root = a.root
    if a.now:
        now = datetime.datetime.fromisoformat(a.now.replace('Z', '+00:00'))
        if now.tzinfo is None:
            now = now.replace(tzinfo=CAIRO)
        now = now.astimezone(CAIRO)
    else:
        now = datetime.datetime.now(CAIRO)
    hol = load_holidays(root)
    settled = last_settled(now, hol)
    pages = sorted(p for p in glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pages', '*.json'))
                   if not p.endswith('index.json'))
    ok, disagree, unread = [], [], []
    for path in pages:
        code = os.path.basename(path)[:-5]
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception as e:
            unread.append((code, 'unreadable: %s' % e))
            continue
        page = (doc.get('stocks') or {}).get(code)
        status, detail = check_page(code, page, hol, settled)
        if status == 'ok':
            ok.append(code)
        elif status == 'disagree':
            disagree.append((code, detail))
        else:
            unread.append((code, detail))
    print('news age: %d page(s), %d agree, %d disagree, %d unread (last settled session %s, judged at %s)'
          % (len(pages), len(ok), len(disagree), len(unread), settled, now.strftime('%Y-%m-%dT%H:%M%z')))
    print('news age rule: the age names the last SETTLED session, and a session settles at 15:30 Cairo - so before '
          '15:30 it counts to yesterday\'s session, not today\'s. A morning pair is (sessions through %s) / %s, '
          'never (through today) / today.' % (settled, settled))
    for code, detail in disagree:
        print('FAIL %s: %s' % (code, detail))
    for code, detail in unread:
        print('UNREAD %s: %s' % (code, detail))
    if disagree:
        return 1
    if unread:
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
