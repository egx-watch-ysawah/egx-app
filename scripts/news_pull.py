#!/usr/bin/env python3
"""Daily official-disclosure pull for the study pages' news box.

Source of record: the Egyptian Exchange's own news feed. The EGX site (beta.egx.com.eg)
serves the media-centre feed from one BFF endpoint and filters it by "security type" ids;
the Corporate Disclosures tab uses the set {3,4,5,6,7,8,16}. Each returned item carries
the exchange's own Arabic heading, its timestamp, and the link to the primary document
the exchange publishes (a /downloads/Bulletins/*.pdf). Search is full-text, so every item
is matched back to the company by its Reuters code (CODE.CA) before it is used.

Writes the news box and nothing else on studies_rest/studies_rest/pages/<CODE>.json:
  news_as_of_ar, news_disclosure_ar, news_total, news_checks_ar, missing_ar,
  news_age_sessions, news_age_until
The workflow's guard holds the same list; a field added here belongs there in the same
commit, or this script's own correct output is refused (run 81, 27 December). Fail-safe: any fetch or parse failure exits non-zero before a single
file is written, so the page keeps its last good news instead of going blank.

Usage:
  python3 scripts/news_pull.py --codes MASR [--days 30] [--max-items 15] [--dry-run] [--root .]
"""
import argparse, html, json, os, re, sys, time, urllib.error, urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import settlement   # 15:30 Cairo: the moment a session has settled

CAIRO = ZoneInfo('Africa/Cairo')
BFF = 'https://beta.egx.com.eg/api/bff/egx/news-search'
# The Corporate Disclosures tab's security-type ids, read off the EGX site's own request.
DISCLOSURE_SEC_IDS = [3, 4, 5, 6, 7, 8, 16]
HEADERS = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'x-egx-bff-request': '1',
    'Origin': 'https://beta.egx.com.eg',
    'Referer': 'https://beta.egx.com.eg/en/media-center?tab=disclosure',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
}
AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
             'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
PDF_RE = re.compile(r'<a\s+href="(/downloads/[^"]+?\.pdf)"[^>]*>(.*?)</a>', re.I | re.S)


class PullError(Exception):
    pass


# One attempt's socket budget, and the waits between attempts.
#
# Both were learned on 20-21 December 2026, when the nightly run died three times at the same place:
# news-pull #55, #56 and #57 all ended at `_ssl.c:1001: The handshake operation timed out` and wrote
# nothing, so every page kept the previous night's box. The timeout that mattered was the ten-second
# one on the TLS handshake to beta.egx.com.eg, not the search itself: the same request from another
# network answered in 3.0s (connect 0.22s, handshake 0.83s), so the exchange was up and the path from
# the runner to it was the slow part. A handshake that slow deserves more than ten seconds and more
# than two tries. Each attempt now prints its own line, because a single error line cannot say
# whether the retries ran or the run never got that far.
ATTEMPT_TIMEOUT = 30
ATTEMPT_WAITS = (5, 20)


def post(body, tries=3, timeout=ATTEMPT_TIMEOUT):
    data = json.dumps(body).encode()
    err = None
    for i in range(tries):
        t0 = time.time()
        try:
            rq = urllib.request.Request(BFF, data=data, headers=HEADERS, method='POST')
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                raw = r.read().decode('utf-8', 'replace')
            if raw.lstrip().startswith('<'):
                raise PullError('the exchange answered with an HTML block page, not JSON')
            j = json.loads(raw)
            if not j.get('success', True) and not j.get('data'):
                raise PullError('BFF said: %s' % j.get('message'))
            if i:
                print('attempt %d of %d succeeded after %.1fs (%d earlier failed)'
                      % (i + 1, tries, time.time() - t0, i), file=sys.stderr)
            return j
        except Exception as e:  # network, block page, bad JSON
            err = e
            print('attempt %d of %d failed after %.1fs: %s: %s'
                  % (i + 1, tries, time.time() - t0, type(e).__name__, e), file=sys.stderr)
            # No wait after the last attempt: the run has already lost, and a sleep there only delays
            # the honest FAIL line.
            if i + 1 < tries:
                wait = ATTEMPT_WAITS[min(i, len(ATTEMPT_WAITS) - 1)]
                print('waiting %ds before attempt %d' % (wait, i + 2), file=sys.stderr)
                time.sleep(wait)
    raise PullError('news-search failed after %d attempt(s): %s: %s'
                    % (tries, type(err).__name__, err))


def fetch_feed(date_from, date_to):
    """One pull of the exchange's whole disclosure feed for the window, paginated. This is how
    the wide run works: a few requests for the market instead of one request per stock."""
    out, page = [], 1
    while page <= 60:
        # searchText is left out on purpose: an empty one trips the exchange's web filter,
        # while an absent one returns the whole feed for the window.
        j = post({'marketSessionNews': False, 'secIds': DISCLOSURE_SEC_IDS, 'interval': 50,
                  'pageNumber': page, 'pageSize': 50,
                  'dateFrom': date_from, 'dateTo': date_to, 'count': 50})
        chunk = j.get('data') or []
        out.extend(chunk)
        if len(chunk) < 50 or len(out) >= int(j.get('totalCount') or 0):
            break
        page += 1
    return out


def reuters_codes(it):
    """Every Reuters code the item prints, with the old first match kept first.

    A heading can carry two codes for the same company, the FAITA/FAIT form, and the single-match
    read returned neither, so the item was filed under no page at all and the page it belongs to was
    told its window was empty. The first code is read exactly as before, so no item changes the page
    it was already on; a parenthesised group that names more than one code adds the codes the old
    read lost. A group holding a single code adds nothing, because the old read already had it.
    """
    blob = '%s %s' % (it.get('headingArabic') or '', it.get('content') or '')
    out = []
    m = re.search(r'Reuters[^A-Z]{0,12}([A-Z0-9]{3,8})\.CA', blob)
    if m:
        out.append(m.group(1))
    else:
        m = re.search(r'\(([A-Z0-9]{3,8})\.CA\)', blob)
        if m:
            out.append(m.group(1))
    for grp in re.findall(r'\(([^()]*)\)', blob):
        toks = re.findall(r'(?<![A-Z0-9])([A-Z0-9]{3,8})\.CA(?![A-Z])', grp)
        if len(toks) < 2:
            continue
        for c in toks:
            if c not in out:
                out.append(c)
    return out


def reuters_code(it):
    codes = reuters_codes(it)
    return codes[0] if codes else None


def fetch_items(code, date_from, date_to):
    out, page = [], 1
    while page <= 10:
        j = post({'marketSessionNews': False, 'secIds': DISCLOSURE_SEC_IDS, 'interval': 50,
                  'pageNumber': page, 'pageSize': 50, 'searchText': code,
                  'dateFrom': date_from, 'dateTo': date_to, 'count': 50})
        chunk = j.get('data') or []
        out.extend(chunk)
        if len(chunk) < 50 or len(out) >= int(j.get('totalCount') or 0):
            break
        page += 1
    return out


def own(code, it):
    """Full-text search returns anything that mentions the code's company, so match it back
    by the Reuters code the exchange prints in the item itself."""
    blob = '%s %s' % (it.get('headingArabic') or '', it.get('content') or '')
    return re.search(r'(?<![A-Z])' + re.escape(code) + r'\.CA(?![A-Z])', blob) is not None


def ar_date(dt):
    return '%d %s %d' % (dt.day, AR_MONTHS[dt.month - 1], dt.year)


def ar_time(dt):
    h = dt.hour % 12 or 12
    return '%d:%02d %s' % (h, dt.minute, 'مساءً' if dt.hour >= 12 else 'صباحًا')


def subject_ar(it, code):
    """The exchange's own Arabic heading, cut back to what the disclosure is about: the
    "(CODE.CA)" marker comes out, and so does a company-name prefix when the heading already
    carries the subject after a dash or after "بشأن". A heading that puts a verb straight after
    the name keeps the name, or it would read as a sentence with no subject. Nothing is
    reworded: whatever is left is verbatim."""
    h = (it.get('headingArabic') or '').replace('\u00a0', ' ').strip()
    if not h:
        return ''
    m = re.search(r'\(\s*%s\.CA\s*\)' % re.escape(code), h)
    if m:
        before = h[:m.start()].strip()
        after = re.sub(r'^[\s\-\u2013\u2014:\u060c]+', '', h[m.end():]).strip()
        after = re.sub(r'^(بشأن|بخصوص)\s+', '', after).strip(' .\u060c')
        if not after:
            return before
        if re.match(r'^(تعلن|يعلن|تُعلن|إعلان|اعلان)\b', after) and before:
            return re.sub(r'\s+', ' ', before + ' ' + after)
        return re.sub(r'\s+', ' ', after)
    h = re.sub(r'^\s*(بيان|إفصاح)\s+من\s+.*?(بشأن|بخصوص)\s+', '', h)
    return re.sub(r'\s+', ' ', h).strip(' .\u060c')


def pdf_links(it):
    out = []
    for href, label in PDF_RE.findall(it.get('content') or ''):
        lab = html.unescape(re.sub(r'<[^>]+>', '', label)).strip()
        m = re.search(r'\((\d+)\s*KB\)', lab, re.I)
        out.append({'url': 'https://www.egx.com.eg' + href,
                    'kb': int(m.group(1)) if m else None,
                    'label': re.sub(r'\s*\(\d+\s*KB\)\s*$', '', lab, flags=re.I).strip()})
    return out


def held_newest(root, code):
    """The newest disclosure date the page already carries, or '' when it carries none. Read off the page
    so an empty window can still name the last disclosure we hold instead of saying nothing at all."""
    try:
        with open('%s/studies_rest/studies_rest/pages/%s.json' % (root, code), encoding='utf-8') as f:
            page = json.load(f)
        for it in page.get('stocks', {}).get(code, {}).get('news_checks_ar') or []:
            d = it.get('date_ar')
            if d:
                return d
    except Exception:
        pass
    return ''


def summary(line):
    """Write a line to the run summary as well as the log. A warning that exists only in a step log is a
    warning nobody reads, and the run page is where this is actually looked at."""
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if not path:
        return
    try:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def has_box(root, code):
    """Whether the page already carries a news box. The empty-window rule is about boxes that exist; a page
    with none is left with none rather than gaining a box nobody asked for."""
    try:
        with open('%s/studies_rest/studies_rest/pages/%s.json' % (root, code), encoding='utf-8') as f:
            p = json.load(f).get('stocks', {}).get(code, {})
        # A box is what this script writes, and it writes the stamp and the total together. Keying on the
        # stamp alone counted a hand-written coverage note (QNBE) and a manual review stamp (OCDI) as boxes,
        # and the generated empty sentence then replaced an honest "we have not checked" with a confident
        # "there is nothing there". A page that carries a note but no total has no box and is left alone.
        return p.get('news_as_of_ar') is not None and p.get('news_total') is not None
    except Exception:
        return False


# Pages that own a news box even when the window is empty: complete study pages (33-40 fields) that
# never had the news field, so a reader sees a gap where a fact belongs. The four thin pages missing the
# box too - ELWA, IRON, KWIN, RKAZ - are not here on purpose: they carry 20-21 fields and their news box
# comes with the rest of the page from the batch that builds them. The run's accounting keeps them named
# until then.
EMPTY_BOX_CODES = {'EHDR', 'GOUR', 'OLFI', 'SIPC', 'ELWA', 'IRON', 'KWIN', 'RKAZ', 'OCDI', 'QNBE'}


def has_note(root, code):
    """Whether the page carries a hand-written note in the news field and no box. Such a page is skipped and
    named in the run summary: a count would not let anyone check the pages that were skipped."""
    try:
        with open('%s/studies_rest/studies_rest/pages/%s.json' % (root, code), encoding='utf-8') as f:
            p = json.load(f).get('stocks', {}).get(code, {})
        return bool(p.get('news_disclosure_ar')) and not has_box(root, code)
    except Exception:
        return False


NOT_COLLECTED = 'الإفصاحات الرسمية آخر 30 يوم ما اتجمعتش'


def drop_not_collected(root, code):
    """The page's missing_ar with the hand-written not-collected clause removed, or None when it is not there.

    The clause predates the pull and says the official disclosures for the last 30 days were not collected.
    Once this run has written a disclosure sentence for the code the clause is false, and an empty window
    counts: "we read them and there were none" contradicts "not collected" just as plainly as a list does.
    It is dropped in the same write that sets the sentence, for both branches, because a clause left behind
    is a false sentence on a live page rather than a gap."""
    try:
        with open('%s/studies_rest/studies_rest/pages/%s.json' % (root, code), encoding='utf-8') as f:
            p = json.load(f).get('stocks', {}).get(code, {})
    except Exception:
        return None
    text = p.get('missing_ar') or ''
    if NOT_COLLECTED not in text:
        return None
    kept = [s for s in re.split(r'(?<=\.)\s+', text) if NOT_COLLECTED not in s]
    return ' '.join(s.strip() for s in kept if s.strip())


def build(code, items, now, max_items, window_days=30, held='', empty_ok=False, hol=None):
    hol = set() if hol is None else hol
    rows = []
    for it in items:
        if not own(code, it):
            continue
        try:
            dt = datetime.strptime(it['dateStamp'], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=CAIRO)
        except Exception:
            continue
        pdfs = pdf_links(it)
        subj = subject_ar(it, code)
        if pdfs:
            doc = 'المستند الأصلي (%d\u00a0ك.ب)' % pdfs[0]['kb'] if pdfs[0]['kb'] else 'المستند الأصلي (ملف PDF)'
            if len(pdfs) > 1:
                doc += ' وملف تاني (%d\u00a0ك.ب)' % pdfs[1]['kb'] if pdfs[1]['kb'] else ' وملف تاني'
            url = pdfs[0]['url']
        else:
            doc = 'الخبر على موقع البورصة (من غير مستند مرفق)'
            url = 'https://beta.egx.com.eg/en/news/%s' % it['code']
        rows.append({'dt': dt, 'subject': subj, 'url': url, 'doc': doc, 'id': it['code']})
    rows.sort(key=lambda r: r['dt'], reverse=True)
    # The newest disclosure this box knows: from the window's own rows, or, when the window is empty, from
    # the date the page already carries. One age for the box, whichever shape it takes.
    age = age_fields(rows[0]['dt'] if rows else parse_ar_date(held), now, hol)
    if not rows:
        # Checked and empty is a fact, and a better fact than an old date. The box states the day it was
        # checked and says in words that nothing falls inside the window, so a page a run skips can no
        # longer sit for weeks carrying a stamp from the last time it had something. The list the page
        # already holds is deliberately not returned here: the writer updates only the keys it is given,
        # so a disclosure that has dropped out of the window stays on the page, under a sentence that says
        # it is older than the window.
        head = 'قرأنا الإفصاحات الرسمية من البورصة في آخر %d يوم: مفيش ولا إفصاح.' % window_days
        if not empty_ok:
            return None
        if held:
            head += ' آخر إفصاح عند الشركة قبل كده يوم %s.' % held
        # With nothing held, the sentence stops at the count. A clause about what we hold rather than
        # about the company reads as a claim about the company (main, 17 December: EHDR disclosed on
        # 10 November and «ومفيش عندنا إفصاح محفوظ بتاريخ» would read as us not knowing).
        return {
            'news_as_of_ar': 'آخر تحديث للصندوق: %s، %s' % (ar_date(now), ar_time(now)),
            'news_disclosure_ar': head,
            'news_total': 0,
            **age,
        }, 0
    shown = rows[:max_items]
    # Each item carries its own date, so a page can name the newest disclosure's date without parsing
    # the sentence, and without falling back to news_as_of_ar, which is the pull's own stamp and not the
    # newest item's date (BONY on 9 December: stamp today, newest disclosure 16 November).
    checks = [{'text': 'إفصاح رسمي (%s، %s): %s. %s.' % (ar_date(r['dt']), ar_time(r['dt']), r['subject'], r['doc']),
               'date_ar': ar_date(r['dt']),
               'url': r['url']} for r in shown]
    d_first, d_last = rows[-1]['dt'], rows[0]['dt']
    span = ar_date(d_first) if d_first.date() == d_last.date() else '%s لحد %s' % (ar_date(d_first), ar_date(d_last))
    # The old frame read "N إفصاح من <first> لحد <last>", which a reader takes as the window that was
    # searched rather than the list that was found. This says what it is: how many, the newest one and its
    # day, and the oldest day only when it differs. Same fields, same date format.
    # The window is named in the sentence. Without it "4 إفصاحات" reads as the company's own count,
    # when it is what we found inside the days we searched: COMI has 11 in six months and the page
    # said 4, because the window starts thirty days back and the reader cannot see the cut.
    if len(rows) == 1:
        head = 'قرأنا الإفصاحات الرسمية من البورصة في آخر %d يوم: إفصاح واحد، وهو %s يوم %s.' % (
            window_days, rows[0]['subject'], ar_date(d_last))
    else:
        head = 'قرأنا الإفصاحات الرسمية من البورصة في آخر %d يوم: %d إفصاحات، أحدثها %s يوم %s' % (
            window_days, len(rows), rows[0]['subject'], ar_date(d_last))
        if d_first.date() != d_last.date():
            head += '، وأقدمها يوم %s' % ar_date(d_first)
        head += '.'
    if len(rows) > len(shown):
        head += ' تحت آخر %d إفصاح منهم.' % len(shown)
    return {
        'news_as_of_ar': 'آخر تحديث للصندوق: %s، %s' % (ar_date(now), ar_time(now)),
        'news_disclosure_ar': head,
        # The total the sentence counts, so a surface that shows only the newest few can still say how many
        # disclosures there are instead of quoting the length of its own shortened list.
        'news_total': len(rows),
        'news_checks_ar': checks,
        **age,
    }, len(rows)


def stamp(it):
    """An item's own timestamp, or None when the feed sends one we cannot read."""
    try:
        return datetime.strptime(it['dateStamp'], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=CAIRO)
    except Exception:
        return None


def newest_stamp(items):
    ds = [d for d in (stamp(it) for it in items) if d]
    return max(ds) if ds else None


def load_holidays(root):
    """The exchange's own closure list: the same egx_holidays.json the rest of the repo reads."""
    try:
        with open(os.path.join(root, 'egx_holidays.json'), encoding='utf-8') as f:
            return set(json.load(f).get('dates') or [])
    except Exception:
        return set()


def session_before(day, n, hol):
    """The day n EGX sessions before `day`. Friday and Saturday are not sessions and neither is a
    date in egx_holidays.json. Counting with timedelta(days=n) instead would call every Saturday
    stale, and a guard that cries wolf on Saturdays gets switched off."""
    cur, left = day, n
    while left > 0:
        cur -= timedelta(days=1)
        if cur.weekday() not in (4, 5) and cur.isoformat() not in hol:
            left -= 1
    return cur


def last_session_on_or_before(day, hol):
    """The close a page is priced on when the pull runs on a weekend or a closure day. The age line is
    counted to this date and names it, so a Saturday run never claims a Saturday close."""
    cur = day
    while cur.weekday() in (4, 5) or cur.isoformat() in hol:
        cur -= timedelta(days=1)
    return cur


def sessions_since(day, upto, hol):
    """EGX sessions strictly after `day` up to and including `upto`: Friday and Saturday are not sessions
    and neither is a date in egx_holidays.json. Same convention as live_prices.sessions_between and
    fetch_flow_hist.sessions_between, so a page and a guard never count one gap two ways."""
    n, d = 0, day + timedelta(days=1)
    while d <= upto:
        if d.weekday() not in (4, 5) and d.isoformat() not in hol:
            n += 1
        d += timedelta(days=1)
    return n


def parse_ar_date(text):
    """A date in the shape ar_date writes it ('16 نوفمبر 2026'), read back. None when it is not one: the
    page carries these as text, and a number built on a guessed date is worse than no number at all."""
    # [0-9] rather than \d: \d matches Arabic-Indic digits and int() reads them, so a date that did not come
    # from ar_date would silently become a number. The shape this reads is the shape ar_date writes.
    m = re.match(r'^\s*([0-9]{1,2})\s+(\S+)\s+([0-9]{4})\s*$', str(text or ''))
    if not m:
        return None
    try:
        return date(int(m.group(3)), AR_MONTHS.index(m.group(2)) + 1, int(m.group(1)))
    except (ValueError, IndexError):
        return None


def age_fields(newest, now, hol):
    """How old the newest disclosure is, in trading sessions that have happened, counted to the last elapsed
    session and naming that session. Always written, not only past a threshold: whether a quiet company has
    become a stale page is not an editorial judgement (todo 01M9FY1AR8125JRXWKYD70E8ZQ). Empty when there is
    no date to count from, which is a page that has nothing to age rather than a zero, and when the date is in
    the future, which is a parse to distrust rather than an age of zero.

    An age counts settled sessions, and a session settles at 15:30 Cairo (final_close_rule.settlement, the rule
    the close pipeline already uses; not a second boundary written here). Before that, the last elapsed session is
    the one before today. Two runs on 27 December 2026 taught this the hard way: run 82 at 07:19 wrote 29 for a
    page whose newest disclosure had survived 28, and the first correction stopped at the 10:00 open, which would
    have written 29 again from 10:00 to 15:30, under a sentence naming a close that did not exist yet."""
    if not newest:
        return {}
    today = now.date() if isinstance(now, datetime) else now
    upto = last_session_on_or_before(today, hol)
    if isinstance(now, datetime):
        at = now if now.tzinfo else now.replace(tzinfo=CAIRO)
        if upto == today and at.astimezone(CAIRO) < settlement(today):
            upto = last_session_on_or_before(today - timedelta(days=1), hol)
    day = newest.date() if isinstance(newest, datetime) else newest
    if day > today:
        return {}
    return {'news_age_sessions': sessions_since(day, upto, hol), 'news_age_until': upto.isoformat()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--codes', default='', help='comma-separated tickers, e.g. MASR')
    ap.add_argument('--all', action='store_true', help='every page file under studies_rest/studies_rest/pages')
    ap.add_argument('--days', type=int, default=30)
    ap.add_argument('--max-items', type=int, default=20)
    ap.add_argument('--root', default='.')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    now = datetime.now(CAIRO)
    hol = load_holidays(a.root)
    d_to = now.strftime('%Y-%m-%d')
    d_from = (now - timedelta(days=a.days)).strftime('%Y-%m-%d')

    built, failed = {}, []
    feed_newest = None
    counts, feed_items, feed_codes = {}, 0, 0
    if a.all:
        codes = sorted(p[:-5] for p in os.listdir('%s/studies_rest/studies_rest/pages' % a.root)
                       if p.endswith('.json') and p != 'index.json')
        try:
            feed = fetch_feed(d_from, d_to)
        except PullError as e:
            print('FAIL feed: %s' % e, file=sys.stderr)
            return 2
        by_code = {}
        for it in feed:
            for c in reuters_codes(it):
                by_code.setdefault(c, []).append(it)
        feed_items, feed_codes = len(feed), len(by_code)
        feed_newest = newest_stamp(feed)
        print('feed: %d items, %d companies, %d page files' % (len(feed), len(by_code), len(codes)))
        skipped_notes = []
        skipped = []
        for code in codes:
            items = by_code.get(code, [])
            empty_ok = False
            held = ''
            if not items and has_note(a.root, code):
                # A page carrying a typed note and no box: the pull owns it now (main, 17 December). The per-code
                # probe runs first; disclosures it finds become the box, and a window it finds nothing in becomes
                # the pull's own zero box rather than a sentence somebody typed. Either way the page states what
                # the pull saw and when it looked, and the typed note stops being the only voice on the page.
                try:
                    probe = [it for it in fetch_items(code, d_from, d_to) if own(code, it)]
                except PullError as e:
                    print('FAIL probe %s: %s' % (code, e), file=sys.stderr)
                    failed.append(code)
                    continue
                if probe:
                    items = probe
                else:
                    empty_ok = True
            if not items and has_box(a.root, code):
                # The wide feed is matched by the Reuters code printed inside the item, and a company whose
                # items print two codes never matches (KNOWN_DEFECTS, 2026-12-11). Before a page is told its
                # window is empty, ask the per-code search, which matches the code anywhere in the item.
                # Disclosures it finds mean the page is left exactly as it is and the run says so: that is a
                # mapping defect to fix, not an empty window to record.
                try:
                    probe = [it for it in fetch_items(code, d_from, d_to) if own(code, it)]
                except PullError as e:
                    print('FAIL probe %s: %s' % (code, e), file=sys.stderr)
                    failed.append(code)
                    continue
                if probe:
                    w = ('WARN %s: %d disclosure(s) in the window that the wide feed did not map to this '
                         'code; page left as it is (see KNOWN_DEFECTS)' % (code, len(probe)))
                    print(w, file=sys.stderr)
                    summary(w)
                    skipped.append(('wide feed did not map its disclosures', code))
                    continue
                empty_ok = True
            if not items and not has_box(a.root, code) and code in EMPTY_BOX_CODES:
                # A complete page with no news field at all: the pull gives it the box, and the box states the
                # day it was checked rather than the day of the newest disclosure anywhere, so the sentence
                # reads the same in a month: checked, nothing inside the window.
                empty_ok = True
            # A page whose window is empty gets its date from a wider search when its own list cannot give one:
            # "nothing in 30 days" alone leaves a reader unable to tell a quiet company from a quiet month, and a
            # page that has just been given a box has no list to read the date from (main, 16 December: zero counts
            # and the newest date named, generated rather than typed).
            held = held_newest(a.root, code) or held
            if not items and not held:
                try:
                    wide = [it for it in fetch_items(code, (now - timedelta(days=90)).strftime('%Y-%m-%d'), d_to) if own(code, it)]
                except PullError as e:
                    print('FAIL wide probe %s: %s' % (code, e), file=sys.stderr)
                    failed.append(code)
                    continue
                if wide:
                    held = ar_date(newest_stamp(wide))
            res = build(code, items, now, a.max_items, a.days, held, empty_ok, hol)
            if res is None:
                reason = ('no box and nothing in the window' if not has_box(a.root, code)
                          else 'empty window, nothing written')
                skipped.append((reason, code))
                continue
            built[code] = res[0]
            counts[code] = res[1]
        print('built %d pages' % len(built))
        if skipped_notes:
            line = ('left as they are (hand-written note, no box): %d page(s): %s'
                    % (len(skipped_notes), ', '.join('%s (%d found)' % (c, n) for c, n in skipped_notes)))
            print(line, file=sys.stderr)
            summary(line)
        # Every page file is either written or named with a reason. "215 of 226" on its own was the
        # fault: a page the run declines silently reads exactly like a page with nothing to say.
        by_reason = {}
        for reason, code in skipped:
            by_reason.setdefault(reason, []).append(code)
        for reason in sorted(by_reason):
            names = sorted(by_reason[reason])
            line = ('not written (%s): %d page(s): %s' % (reason, len(names), ', '.join(names)))
            print(line, file=sys.stderr)
            summary(line)
        if failed:
            line = ('not written (probe failed): %d page(s): %s'
                    % (len(failed), ', '.join(sorted(failed))))
            print(line, file=sys.stderr)
            summary(line)
        line = ('accounting: %d written + %d not written = %d page files'
                % (len(built), len(skipped) + len(failed), len(codes)))
        print(line, file=sys.stderr)
        summary(line)
        if len(built) + len(skipped) + len(failed) != len(codes):
            line = ('ACCOUNTING GAP: %d pages are neither written nor named'
                    % (len(codes) - len(built) - len(skipped) - len(failed)))
            print(line, file=sys.stderr)
            summary(line)
    for code in [c.strip().upper() for c in a.codes.split(',') if c.strip()]:
        try:
            items = [it for it in fetch_items(code, d_from, d_to) if own(code, it)]
            cand = newest_stamp(items)
            if cand and (feed_newest is None or cand > feed_newest):
                feed_newest = cand
            # The same two facts the wide run uses, so a single-code run cannot say something the nightly run would
            # not: a page with no box gets the pull's own zero box when it is on the boxless list, and a page whose
            # window is empty names the company's newest disclosure from a wider search rather than saying nothing.
            held = held_newest(a.root, code)
            empty_ok = has_box(a.root, code)
            if not items and not has_box(a.root, code) and code in EMPTY_BOX_CODES:
                empty_ok = True
            # A page that already has a box loses the date the moment its own list is empty, because the page's
            # newest held disclosure was the only place the date came from. The wider search answers it for any
            # page whose window is empty, box or no box (ELWA, KWIN, RKAZ: their newest is in the 90-day tail).
            if not items and not held:
                wide = [it for it in fetch_items(code, (now - timedelta(days=90)).strftime('%Y-%m-%d'), d_to) if own(code, it)]
                if wide:
                    held = ar_date(newest_stamp(wide))
            res = build(code, items, now, a.max_items, a.days, held, empty_ok, hol)
        except PullError as e:
            print('FAIL %s: %s' % (code, e), file=sys.stderr)
            failed.append(code)
            continue
        if res is None:
            print('note: %s has no news box; left as it is' % code, file=sys.stderr)
            continue
        built[code] = res[0]
        counts[code] = res[1]
        print('ok %s: %d disclosure(s), %d listed' % (code, res[1], len(res[0].get('news_checks_ar') or [])))

    # The line every run leaves behind, including a run that wrote nothing. A mechanism that passes without
    # doing anything looks exactly like one that works, which is how "no change" hid two real defects in
    # December 2026. Zero written is not a failure on its own: a quiet night with an empty feed is a quiet
    # night. The failure is a feed that carried disclosures and wrote none of them.
    disclosures = sum(counts.values())
    print('آخر تشغيل كتب %d إفصاح في %d صفحة (feed %d items, %d companies، أحدث إفصاح %s)'
          % (disclosures, len(built), feed_items, feed_codes,
             ar_date(feed_newest) if feed_newest else 'مفيش'))

    # A feed that stops moving is the failure this line exists to catch: the pull writes nothing,
    # prints a zero, and every gate calls it a quiet night. Three sessions, not three days, and
    # counted off the exchange's own calendar so a weekend or a holiday is not a false alarm.
    if a.all:
        hol = load_holidays(a.root)
        cutoff = session_before(now.date(), 3, hol)
        if feed_newest is None:
            print('FAIL: the feed came back empty; that is not a quiet night', file=sys.stderr)
            return 4
        if feed_newest.date() < cutoff:
            print('FAIL: newest disclosure in the feed is %s, older than three sessions (cutoff %s)'
                  % (feed_newest.date().isoformat(), cutoff.isoformat()), file=sys.stderr)
            return 4
    # A probe that fails costs its own page and nothing else. Until 20 December 2026 this returned here,
    # before the writer, so two timed-out probes out of 226 pages threw away 224 pages that had already been
    # built and every page went stale for as long as the egress kept flaking. The guard's promise is that no
    # page is dropped without being said; it is not that a page must be dropped. The failed pages are named in
    # the accounting line below, are never written, and the run still ends red.
    if failed and not built:
        print('nothing written: %s failed' % ','.join(failed), file=sys.stderr)
        return 2
    if feed_items and not built:
        print('FAIL: the feed carried %d disclosure(s) and no page was written' % feed_items, file=sys.stderr)
        return 3
    if not built:
        return 0
    if a.dry_run:
        print(json.dumps(built, ensure_ascii=False, indent=1))
        return 2 if failed else 0
    for code, fields in built.items():
        path = '%s/studies_rest/studies_rest/pages/%s.json' % (a.root, code)
        with open(path, encoding='utf-8') as f:
            page = json.load(f)
        if code not in page.get('stocks', {}):
            print('FAIL %s: no stocks.%s in %s' % (code, code, path), file=sys.stderr)
            return 2
        # A zero box says the window was read and held nothing. A typed item left in the page's own list that says
        # the disclosures were never opened contradicts that sentence, and it is the claim main struck on 17
        # December: the page would be telling a reader two things at once about the same window. Only that claim is
        # removed; an older real disclosure stays, because the box already says it is older than the window.
        if fields.get('news_total') == 0:
            cur = page['stocks'][code].get('news_checks_ar')
            if isinstance(cur, list):
                kept = [c for c in cur if not re.search(r'ما فتحناش', str((c or {}).get('text') or ''))]
                if len(kept) != len(cur):
                    fields = dict(fields)
                    fields['news_checks_ar'] = kept
        # The clause is dropped here, in the writer, because every path that writes a page passes through this
        # loop: the --codes loop and the wide --all loop both end up as a dict in built, and a call placed inside
        # either build loop misses the other. 20 December 2026: the first version of this fix sat in the --codes
        # loop, the nightly --all run never entered it, and the log still read "1 of 4 fields changed".
        cleared = drop_not_collected(a.root, code)
        if cleared is not None:
            fields = dict(fields)
            fields['missing_ar'] = cleared
        before = {k: page['stocks'][code].get(k) for k in fields}
        page['stocks'][code].update(fields)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(page, f, ensure_ascii=False, indent=2)
            f.write('\n')
        print('wrote %s (%d of %d fields changed)' % (path, sum(1 for k in fields if before[k] != fields[k]), len(fields)))
    if failed:
        print('FAIL: %d page(s) written, %d not written because their probe failed: %s'
              % (len(built), len(failed), ', '.join(sorted(failed))), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
