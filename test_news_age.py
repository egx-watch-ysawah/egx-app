#!/usr/bin/env python3
# The age line on the news box: how many trading sessions since the newest disclosure, counted to the close
# the page is priced on. Written 26 December 2026 for the BONY pilot (todo 01M9FY1AR8125JRXWKYD70E8ZQ).
# A test rather than a spot check because the number IS the line, and a session count is the figure that looks
# right while being counted three other ways: calendar days, Fridays and Saturdays included, or the disclosure's
# own day counted as one of the sessions after it.
import importlib.util, os, sys
from datetime import date, datetime

SRC = sys.argv[1] if len(sys.argv) > 1 else '.'
spec = importlib.util.spec_from_file_location('np', os.path.join(SRC, 'scripts/news_pull.py'))
np = importlib.util.module_from_spec(spec)
spec.loader.exec_module(np)

hol = np.load_holidays(SRC)
assert hol, 'egx_holidays.json must load: without it a closure day is counted as a session'
def dt(y, m, d, h=10, mi=0): return datetime(y, m, d, h, mi, tzinfo=np.CAIRO)

# 1. BONY's own gap. Newest disclosure 16 November 2026, the page priced on the 24 December close.
#    17 Nov to 24 Dec is five weeks of Sun-Thu sessions plus the three days after the fifth Thursday.
n = np.sessions_since(date(2026, 11, 16), date(2026, 12, 24), hol)
assert n == 28, 'sessions from 16 Nov to 24 Dec: expected 28, got %r' % n
assert np.sessions_since(date(2026, 11, 16), date(2026, 12, 23), hol) == 27, 'one day later is one session more'

# 2. Friday and Saturday are not sessions, and the disclosure's own day is not counted as one after it.
#    20 Nov 2026 is a Friday, 22 Nov a Sunday: the only session in that span is the Sunday.
assert np.sessions_since(date(2026, 11, 20), date(2026, 11, 22), hol) == 1, 'a Friday start must not swallow the Sunday'
assert np.sessions_since(date(2026, 11, 16), date(2026, 11, 16), hol) == 0, 'a gap of no days is no sessions'

# 3. A closure day in egx_holidays.json is not a session, whichever weekday it lands on.
assert '2026-01-07' in hol, 'the fixture holiday must still be in the file'
assert np.sessions_since(date(2026, 1, 6), date(2026, 1, 7), hol) == 0, '7 January is a closure and must not be counted'

# 4. The count is taken to the last session on or before the pull's day, so a Saturday run names Thursday's close.
assert np.last_session_on_or_before(date(2026, 12, 26), hol) == date(2026, 12, 24), 'Saturday 26 Dec -> Thursday 24 Dec'
assert np.last_session_on_or_before(date(2026, 12, 25), hol) == date(2026, 12, 24), 'Friday 25 Dec -> Thursday 24 Dec'
assert np.last_session_on_or_before(date(2026, 12, 24), hol) == date(2026, 12, 24), 'a session day is its own close'

# 5. The page carries the date as text, so reading it back must be exact or nothing.
for m in range(1, 13):
    d = date(2026, m, 9)
    got = np.parse_ar_date(np.ar_date(d))
    assert got == d, 'ar_date round trip for month %d: %r -> %r' % (m, np.ar_date(d), got)
for junk in ('', None, 'مفيش', '16 نوفمبر', '16 نوفمبر 2026.', '٣ نوفمبر ٢٠٢٦'):
    assert np.parse_ar_date(junk) is None, 'unreadable date %r must give None, not a guess' % (junk,)

# 6. The fields the page will carry, for BONY's exact shape.
f = np.age_fields(dt(2026, 11, 16, 10, 43), dt(2026, 12, 26, 12), hol)
assert f == {'news_age_sessions': 28, 'news_age_until': '2026-12-24'}, 'BONY age fields: %r' % (f,)

# 7. No date to count from is no number, not a zero: a page with nothing to age says nothing.
assert np.age_fields(None, dt(2026, 12, 26, 12), hol) == {}, 'no newest date must write no field'

# 8. The empty window with a held date - BONY's shape in the pull - carries the same number out of build().
res, cnt = np.build('BONY', [], dt(2026, 12, 26, 12), 20, 30, held='16 نوفمبر 2026', empty_ok=True, hol=hol)
assert cnt == 0, 'the empty window still counts zero disclosures'
assert res.get('news_age_sessions') == 28 and res.get('news_age_until') == '2026-12-24', \
    'the empty window must carry the age: %r' % ({k: res.get(k) for k in ('news_age_sessions', 'news_age_until')},)

# 9. And the window that found disclosures carries it too, off the newest row rather than the held text.
np.own = lambda code, it: True
res2, cnt2 = np.build('BONY', [{'code': 'x', 'dateStamp': '2026-11-16T10:43:00', 'title': 'نموذج الإفصاح'}],
                      dt(2026, 12, 26, 12), 20, 30, hol=hol)
assert cnt2 == 1, 'one disclosure in the window'
assert res2.get('news_age_sessions') == 28 and res2.get('news_age_until') == '2026-12-24', \
    'a window with rows must carry the same age: %r' % ({k: res2.get(k) for k in ('news_age_sessions', 'news_age_until')},)

# 10. Nothing held and nothing found: the box says nothing was found and says nothing about age.
res3, _ = np.build('BONY', [], dt(2026, 12, 26, 12), 20, 30, empty_ok=True, hol=hol)
assert 'news_age_sessions' not in res3, 'an unknown newest date must not become 0 sessions'

print('PASS news age: 28 sessions from 16 Nov to the 24 Dec close, counted Sun-Thu and off the closure list, '
      'taken to the last session on or before the pull day and naming it; Fridays, Saturdays, closure days and '
      'the disclosure\'s own day all excluded; the date read back exactly from the page text or not at all; '
      'and both build() shapes carrying the field while an unknown newest date carries none')
