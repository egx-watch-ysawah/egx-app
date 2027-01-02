#!/usr/bin/env python3
"""A URL written in a served data file is a claim that the page exists.

Two ways to test the claim:

  --shape   No network. Flags a URL that cannot be the one that was fetched:
            a trailing underscore or hyphen, an unencoded space, a host with
            no dot. This is the shape a truncated string leaves behind.

  --certs   Reads the TLS certificate of every host the served files point at
            and prints its notAfter. A note that describes a temporary
            condition has to have a way to clear itself: for every host whose
            certificate reads valid again, this pass names the fields that
            still carry a caveat about that host, so the caveat comes off
            instead of sitting there warning about a door that opens.

  --fetch   Asks every distinct URL for its status and sorts it three ways:
            opens      (2xx / 3xx)
            dead       (404 / 410)
            unverified (403, 429, 5xx, timeout, DNS, TLS)

An unverified link is not a dead one and is never counted as either. Sites
that answer a plain HTTP client with 403 do so to every client without a
browser, so a 403 says "this script cannot see it", not "the page is gone".

Every line names the file, the field path and the record code it came from.
"""

import argparse
import json
import os
import re
import ssl
import subprocess
import sys
import datetime
import time
import urllib.error
import urllib.request
from collections import defaultdict

URL_RE = re.compile(r'https?://[^\s"\'<>)\]}]+')
SKIP_DIRS = {'.git', 'node_modules', 'testdata'}
PROSE_HINTS = ('note', 'reason', 'why', 'correction', 'risks', 'caption',
               'explain', 'prose', 'sentence', 'claim')
HOST_GAP = {'foudalens.com': 8.0}
DEFAULT_GAP = 0.5
UA = 'Mozilla/5.0 (compatible; link-check)'


def is_prose(field, value):
    k = re.sub(r'\[\d+\]', '', field).lower()
    if any(h in k for h in PROSE_HINTS) or k.endswith('_ar'):
        return True
    return len(value) > 120 and ' ' in value


def code_of(path):
    for seg in path.split('.'):
        seg = re.sub(r'\[\d+\]', '', seg)
        if re.fullmatch(r'[A-Z]{3,6}', seg):
            return seg
    return ''


def json_files(root):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in sorted(fn):
            if f.endswith('.json'):
                yield os.path.join(dp, f)


def collect(root, only_prose):
    out = []
    for p in sorted(json_files(root)):
        try:
            with open(p, encoding='utf-8') as fh:
                doc = json.load(fh)
        except Exception as e:
            print('PARSE FAIL %s %s' % (os.path.relpath(p, root), e))
            continue

        def walk(o, path):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, path + '.' + k if path else k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, path + '[%d]' % i)
            elif isinstance(o, str):
                for m in URL_RE.findall(o):
                    if only_prose and not is_prose(path.split('.')[-1], o):
                        continue
                    out.append({
                        'file': os.path.relpath(p, root),
                        'field': path,
                        'code': code_of(path),
                        'url': m.rstrip('.,;'),
                    })
        walk(doc, '')
    return out


def shape_problems(url):
    bad = []
    if url.endswith('_') or url.endswith('-'):
        bad.append('truncated_tail')
    if ' ' in url:
        bad.append('unencoded_space')
    host = url.split('//', 1)[-1].split('/')[0]
    if '.' not in host:
        bad.append('host_without_dot')
    if re.search(r'\.(pdf|html?|xlsx?|docx?|csv)\d*\.\1$', url):
        bad.append('doubled_extension')
    return bad


def host_of(url):
    return url.split('//', 1)[-1].split('/')[0].lower()


def fetch_status(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
            return r.status, ''
    except urllib.error.HTTPError as e:
        return e.code, ''
    except urllib.error.URLError as e:
        reason = getattr(e, 'reason', e)
        kind = 'tls' if 'CERTIFICATE' in str(reason).upper() else 'unreachable'
        return None, '%s: %s' % (kind, reason)
    except Exception as e:
        return None, 'error: %s' % e


def classify(status, note):
    if status is None:
        return 'unverified', note
    if 200 <= status < 400:
        return 'opens', ''
    if status in (404, 410):
        return 'dead', 'HTTP %d' % status
    return 'unverified', 'HTTP %d' % status



CAVEAT_MARK = 'شهادة'


def caveats(root):
    """Strings that carry a caveat about a site's certificate, with their hosts."""
    found = []
    for p in sorted(json_files(root)):
        try:
            with open(p, encoding='utf-8') as fh:
                doc = json.load(fh)
        except Exception:
            continue

        def walk(o, path):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, path + '.' + k if path else k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, path + '[%d]' % i)
            elif isinstance(o, str) and CAVEAT_MARK in o:
                hosts = {host_of(u) for u in URL_RE.findall(o)}
                if hosts:
                    found.append({'file': os.path.relpath(p, root), 'field': path,
                                  'code': code_of(path), 'hosts': sorted(hosts)})
        walk(doc, '')
    return found


def cert_dates(host):
    """notAfter of the host's certificate, read without trusting it."""
    try:
        out = subprocess.run(['openssl', 's_client', '-connect', host + ':443',
                              '-servername', host],
                             input=b'', capture_output=True, timeout=30).stdout
        txt = subprocess.run(['openssl', 'x509', '-noout', '-dates'],
                             input=out, capture_output=True, timeout=30).stdout.decode('utf-8', 'replace')
    except Exception as e:
        return None, None, 'openssl failed: %s' % e
    after = re.search(r'notAfter=(.+)', txt)
    before = re.search(r'notBefore=(.+)', txt)
    if not after:
        return None, None, 'no certificate read'
    try:
        dt = datetime.datetime.strptime(after.group(1).strip(), '%b %d %H:%M:%S %Y %Z')
    except Exception:
        return None, None, 'unparsed notAfter: %s' % after.group(1).strip()
    return dt, (before.group(1).strip() if before else ''), ''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument('--shape', action='store_true')
    ap.add_argument('--fetch', action='store_true')
    ap.add_argument('--certs', action='store_true')
    ap.add_argument('--only-prose', action='store_true')
    ap.add_argument('--fail-on', choices=('none', 'dead', 'any'), default='none')
    args = ap.parse_args()
    if not args.shape and not args.fetch and not args.certs:
        args.shape = args.fetch = True

    hits = collect(args.root, args.only_prose)
    print('urls found: %d occurrences, %d distinct (prose only: %s)'
          % (len(hits), len({h['url'] for h in hits}), args.only_prose))

    truncated = 0
    if args.shape:
        for h in hits:
            bad = shape_problems(h['url'])
            if bad:
                truncated += 1
                print('TRUNCATED  %-38s %-34s %-6s %s  (%s)'
                      % (h['file'], h['field'], h['code'], h['url'], ','.join(bad)))
        print('shape: %d of %d occurrences cannot be the URL that was fetched'
              % (truncated, len(hits)))

    dead = 0
    if args.fetch:
        # THE MORNING LINE (main, 2 January 2027): three numbers and no prose - cited, dead, unverified. Unverified is
        # a real answer and must never be allowed to become zero by being assumed: a 403, a 429, a TLS refusal and a
        # timeout are all "we did not find out", which is different from "it opened".
        counts = {'opens': 0, 'dead': 0, 'unverified': 0}
        by_url = defaultdict(list)
        for h in hits:
            by_url[h['url']].append(h)
        last = {}
        blocked_hosts = {}
        for url in sorted(by_url):
            host = host_of(url)
            if host in blocked_hosts:
                verdict, note = 'unverified', 'host_rate_limited (skipped this run)'
            else:
                gap = HOST_GAP.get(host, DEFAULT_GAP)
                since = time.time() - last.get(host, 0)
                if since < gap:
                    time.sleep(gap - since)
                status, note = fetch_status(url)
                last[host] = time.time()
                verdict, note = classify(status, note)
                if status == 429:
                    blocked_hosts.setdefault(host, 0)
                    blocked_hosts[host] += 1
            where = by_url[url][0]
            print('%-10s %-3s %-38s %-34s %-6s %s%s'
                  % (verdict.upper(), status if status else '---',
                     where['file'], where['field'], where['code'], url,
                     ('  (' + note + ')') if note else ''))
            counts[verdict if verdict in counts else 'unverified'] += 1
            if verdict == 'dead':
                dead += 1
        print('fetch: %d distinct urls, %d dead, %d hosts rate-limited this run'
              % (len(by_url), dead, len(blocked_hosts)))
        print('SUMMARY cited=%d dead=%d unverified=%d opens=%d hosts_rate_limited=%d'
              % (len(by_url), counts['dead'], counts['unverified'], counts['opens'], len(blocked_hosts)))


    if args.certs:
        hosts = sorted({host_of(h['url']) for h in hits})
        notes = caveats(args.root)
        now = datetime.datetime.utcnow()
        valid = []
        for host in hosts:
            after, before, err = cert_dates(host)
            if after is None:
                print('CERT  %-28s %s' % (host, err))
                continue
            left = (after - now).days
            verdict = 'expired' if left < 0 else ('expires_soon' if left <= 30 else 'ok')
            print('CERT  %-28s notAfter %s  (%s, %d days)'
                  % (host, after.strftime('%Y-%m-%dT%H:%M:%SZ'), verdict, left))
            if verdict == 'ok':
                valid.append(host)
        for host in valid:
            for c in notes:
                if host in c['hosts']:
                    print('CLEARABLE  %-26s %-38s %-34s %-6s the certificate reads valid again: remove the caveat'
                          % (host, c['file'], c['field'], c['code']))

    if args.fail_on == 'dead' and dead:
        return 1
    if args.fail_on == 'any' and (dead or truncated):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
