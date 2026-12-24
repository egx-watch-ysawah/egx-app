#!/usr/bin/env python3
"""served_render_check.py: the served page must PAINT TEXT on a COLD load, on the routes a reader reaches.

Why this exists, in one paragraph. On 24 December 2026 the site served a build whose every resource returned 200 and
whose app.js was byte-identical to the previous build's, and a cold load of /#/egx30 painted nothing: #root had no
children, body.innerText was empty, and the same page rendered on a warm load. served-paths-check asserted that every
file the app fetches resolves, which is a different question from whether anything paints, and it passed throughout.
A 200 is not a render, and a warm load hides exactly this fault because the second visit has the data the first visit
was still waiting for.

What it asserts, per route: after a COLD load (a fresh Chrome profile, so an empty HTTP cache), the served document
carries at least --min-text characters of visible text. A shell with no characters in it is a blank page to a reader.

Usage:
  python3 scripts/served_render_check.py [--base URL] [--routes "#/home,#/egx30"] [--min-text 200] [--json]
  python3 scripts/served_render_check.py --self-test

Exit 0 when every route painted, 1 when any route painted nothing (naming the route, the character count and the
build), 2 when Chrome is not available. --self-test proves the checker can fail: it runs the same comparison against a
document that renders nothing, and fails if that is reported as painted.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

DEFAULT_BASE = 'https://egx-watch-ysawah.github.io/egx-app/'
# The routes a reader reaches, not every route the app has. A route with no data still paints its own chrome.
ROUTES = ['#/home', '#/egx30', '#/stocks', '#/fair', '#/signals', '#/gold']
CHROME_CANDIDATES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')


def chrome():
    for name in CHROME_CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    return None


def cold_dump(url, budget_ms=15000, timeout=60):
    """The rendered DOM of one URL, from a fresh profile so the HTTP cache is empty."""
    exe = chrome()
    if not exe:
        return None, 'no chrome binary (tried %s)' % ', '.join(CHROME_CANDIDATES)
    profile = tempfile.mkdtemp(prefix='egx-render-')
    cmd = [exe, '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-dev-shm-usage',
           '--hide-scrollbars', '--mute-audio', '--no-first-run', '--no-default-browser-check',
           '--user-data-dir=' + profile, '--virtual-time-budget=%d' % budget_ms, '--dump-dom', url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.stdout or '', None
    except subprocess.TimeoutExpired:
        return '', 'chrome timed out after %ss' % timeout
    except Exception as exc:  # noqa: BLE001  a browser that will not start is a verdict, not a crash
        return '', 'chrome failed: %s' % exc
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def visible_text(dom):
    """The characters a reader would see: script and style removed, tags removed, whitespace collapsed."""
    body = re.sub(r'(?is)<(script|style|template)[^>]*>.*?</\1>', ' ', dom or '')
    text = re.sub(r'(?s)<[^>]+>', ' ', body)
    return re.sub(r'\s+', ' ', text).strip()


def build_id(dom):
    m = re.search(r'app\.js\?v=([a-z0-9]+)', dom or '')
    return m.group(1) if m else None


def judge(text, min_text):
    """One decision, kept separate from the browser so the self-test exercises the same rule the check runs."""
    return len(text) >= min_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=DEFAULT_BASE)
    ap.add_argument('--routes', default=','.join(ROUTES))
    ap.add_argument('--min-text', type=int, default=200)
    ap.add_argument('--budget-ms', type=int, default=15000)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()

    if args.self_test:
        return self_test(args.min_text)
    if not chrome():
        print('ERROR no chrome binary: this check cannot run here, and a check that cannot run is not a pass')
        return 2

    results, failed = [], []
    for route in [r.strip() for r in args.routes.split(',') if r.strip()]:
        url = args.base.rstrip('/') + '/' + route
        dom, err = cold_dump(url, budget_ms=args.budget_ms)
        text = visible_text(dom)
        ok = judge(text, args.min_text)
        results.append({'route': route, 'url': url, 'chars': len(text), 'ok': ok, 'build': build_id(dom), 'error': err})
        if not ok:
            failed.append(results[-1])

    if args.json:
        print(json.dumps({'results': results, 'min_text': args.min_text, 'failed': len(failed)}, ensure_ascii=False))
    else:
        for r in results:
            print('%s %-12s %6d chars  build %s%s' % ('OK  ' if r['ok'] else 'BLANK', r['route'], r['chars'],
                                                      r['build'] or 'unknown', ('  ' + r['error']) if r['error'] else ''))
        if failed:
            print('RENDER CHECK FAILED: %d of %d route(s) painted fewer than %d characters on a cold load: %s'
                  % (len(failed), len(results), args.min_text, ' '.join(r['route'] for r in failed)))
    return 0 if not failed else 1


def self_test(min_text=200):
    """The checker must be able to fail, and it must be able to pass, on the same rule."""
    blank = '<html><body><div id="root"></div><script src="app.js?v=selftest"></script></body></html>'
    full = '<html><body><div id="root"><p>' + ('نص ' * 120) + '</p></div></body></html>'
    problems = []
    if judge(visible_text(blank), min_text):
        problems.append('a document with an empty #root was judged as painted')
    if not judge(visible_text(full), min_text):
        problems.append('a document carrying %d characters was judged as blank' % len(visible_text(full)))
    if build_id(blank) != 'selftest':
        problems.append('the build stamp was not read from the app.js version')
    if problems:
        print('SELF-TEST FAILED:')
        for p in problems:
            print('  ' + p)
        return 1
    print('self-test ok: an empty #root fails, a page with text passes, the build stamp is read')
    return 0


if __name__ == '__main__':
    sys.exit(main())
