#!/usr/bin/env python3
"""Builds gold/news.json: recent gold headlines from Google News RSS (free, keyless).
Arabic query first, English second, deduped by link, newest first, capped at 30.
Fail-safe: fetch or sanity failure exits non-zero WITHOUT touching the existing file."""
import datetime, html, json, re, sys, time, urllib.request, xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')

FEEDS = [
    ('ar', 'https://news.google.com/rss/search?q=%D8%A7%D9%84%D8%B0%D9%87%D8%A8%20%D8%A3%D9%88%20%D8%A7%D9%84%D8%B0%D9%87%D8%A8%20%D8%B9%D8%A7%D9%84%D9%85%D9%8A%D8%A7%20when:2d&hl=ar&gl=EG&ceid=EG:ar'),
    ('en', 'https://news.google.com/rss/search?q=gold%20price%20OR%20gold%20futures%20when:2d&hl=en-US&gl=US&ceid=US:en'),
]

def get(url, tries=3):
    err = None
    for i in range(tries):
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            return urllib.request.urlopen(rq, timeout=20).read()
        except Exception as e:
            err = e; time.sleep(3 * (i + 1))
    raise SystemExit('feed failed: %s %s' % (url, err))

def clean(t):
    t = html.unescape(re.sub(r'<[^>]+>', '', t or '')).strip()
    return re.sub(r'\s+', ' ', t)

def main():
    items, seen = [], set()
    for lang, url in FEEDS:
        root = ET.fromstring(get(url))
        for it in root.iter('item'):
            title = clean(it.findtext('title'))
            link = (it.findtext('link') or '').strip()
            src = clean(it.findtext('source') or '')
            pub = it.findtext('pubDate') or ''
            if not title or not link.startswith('https://') or link in seen: continue
            try:
                dt = datetime.datetime.strptime(pub, '%a, %d %b %Y %H:%M:%S %Z')
            except Exception:
                continue
            seen.add(link)
            items.append({'t': title, 'u': link, 's': src, 'lang': lang,
                          'at': dt.replace(tzinfo=datetime.timezone.utc).astimezone(CAIRO).strftime('%Y-%m-%d %H:%M'), 'ts': dt.timestamp()})
    items.sort(key=lambda x: -x['ts'])
    items = items[:30]
    if len(items) < 8: raise SystemExit('too few news items: %d' % len(items))
    for it in items: del it['ts']
    cairo_now = datetime.datetime.now(CAIRO)
    doc = {'kind': 'gold-news', 'builtAt': cairo_now.strftime('%Y-%m-%d %H:%M'), 'builtAtTs': int(cairo_now.timestamp() * 1000),
           'source': 'Google News RSS', 'items': items}
    # Write only when the headlines changed, so the hourly bot does not commit on every run.
    try: old = json.load(open('gold/news.json'))
    except Exception: old = None
    if old is not None and old.get('items') == doc['items']:
        print('news: no change'); return
    with open('gold/news.json', 'w') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print('news ok: %d items, newest %s' % (len(items), items[0]['at']))

if __name__ == '__main__':
    main()
