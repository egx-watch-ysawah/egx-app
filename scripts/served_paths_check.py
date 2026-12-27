#!/usr/bin/env python3
"""Every file the app asks for at runtime must exist where the app runs.

The list is extracted from the source, never typed by hand: a hand list forgets, and what
it forgets first is the file someone added today.

Extraction, per .ts/.tsx file:
  * a fetch whose first argument is a string literal          -> a path
  * a local helper that fetches through a prefix, and its calls -> base + argument
  * a fetch whose argument is a variable holding an array of literals -> each member
  * a wrapper that takes a url and calls fetch(url), and its calls -> the call's literal
  * http(s) urls are external and are not checked
  * anything else must be named in scripts/served_paths_allow.json with a written reason

Two modes, one list:
  --dist DIR   the built tree. Run before a deploy: catches a file that exists in the
               repository but that the build never copies into dist.
  --base URL   the published site. Run after a deploy: catches a copy that did not land.

THE PATHS HERE ARE DATA FILES, NOT PAGES (main, 28 December 2026). The app is hash-routed (HashRouter), so a page is
/egx-app/#/o/adci and a bare /egx-app/o/adci is a GitHub Pages 404 that looks like a missing page and is really the
wrong URL. Nothing in this file builds a page URL: --base prepends the site root to a data path and asks whether that
file resolves. A page is checked by served_render_check.py, which takes its routes in the '#/home,#/egx30' form for
exactly this reason. Anyone checking a URL by hand should carry that too, or they will report a 404 for a page that is
serving correctly.

Exit 1 and name every missing path. Silence is not success.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'node_modules', 'dist', '.git', '.github'}
ALLOW_FILE = os.path.join(ROOT, 'scripts', 'served_paths_allow.json')

RE_FETCH = re.compile(r"""fetch\(\s*(['"])([^'"\n]+)\1""")
RE_FETCH_IDENT = re.compile(r"""fetch\(\s*(\w+)\s*[,)]""")
RE_HELPER = re.compile(
    r"""(?:const|let|var)\s+(\w+)\s*=\s*\(\s*(\w+)\s*(?::\s*[^)]*)?\)\s*(?::\s*[^=]+)?=>\s*fetch\(\s*(['"])([^'"\n]*)\3""")
RE_PASSTHROUGH = re.compile(
    r"""(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*\(\s*(\w+)\s*(?::\s*[^)]*)?\)\s*(?::\s*[^=]+)?=>\s*fetch\(\s*\2\s*[,)]""")
RE_WRAPPER = re.compile(
    r"""(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*\(\s*(\w+)\s*(?::\s*[^)]*)?\)\s*(?::\s*[^=]+)?=>\s*\{[^}]*?fetch\(\s*\2\b""", re.S)
# A wrapper written as a function declaration rather than an arrow: `async function fetchOnce(url: string, ms: number) {
# ... fetch(url, {...}) ... }`. The arrow forms below already resolve; this is the same binding shape written the other
# way, and feed.ts used it on 17 December 2026, so the check went red on its own extractor while every path it serves
# was present. One shape per regex, both feeding the same `helpers` map, so a call site carries the path either way.
RE_FN_PASSTHROUGH = re.compile(
    r"""(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(\s*(\w+)\s*(?::\s*[^)]*)?\)[^{]*\{[^}]*?fetch\(\s*\2\s*[,)]""", re.S)
RE_FN_HELPER = re.compile(
    r"""(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(\s*(\w+)\s*(?::\s*[^)]*)?\)[^{]*\{[^}]*?fetch\(\s*(['"])([^'"\n]*)\3""", re.S)
RE_CALL = re.compile(r"""\b(\w+)\(\s*'([^'\n]+)'""")
RE_ARRAY = re.compile(r"""(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::[^=]+)?=\s*\[([^\]]*)\]""")
RE_STR = re.compile(r"""'([^'\n]+)'""")
RE_URL_CONST = re.compile(r"""(?:const|let|var)\s+(\w+)\s*=\s*'(https?://[^']+)'""")


def rel(p):
    return os.path.relpath(p, ROOT)


def sources():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith(('.ts', '.tsx')):
                yield os.path.join(base, f)


def path_of(lit):
    return lit.split('?')[0].split('#')[0]


def norm(p):
    while p.startswith('./'):
        p = p[2:]
    return p


def collect():
    static, families, external, unextractable = {}, {}, {}, {}
    arrays_by_file = {}
    for src in sources():
        try:
            text = open(src, encoding='utf8').read()
        except OSError:
            continue
        where = rel(src)

        def line_of(i):
            return text[:i].count('\n') + 1

        arrays = {}
        for m in RE_ARRAY.finditer(text):
            lits = [s for s in RE_STR.findall(m.group(2))]
            if lits and all(not s.startswith('http') for s in lits):
                arrays[m.group(1)] = lits
        arrays_by_file[where] = arrays
        # a fetch whose argument is a loop or callback variable bound to an array of literals
        bound = {}
        for m in re.finditer(r"""(\w+)\.(?:reduce|map|forEach|flatMap)\(\s*\(([^)]*)\)""", text):
            if m.group(1) in arrays:
                for seg in m.group(2).split(','):
                    ident = re.match(r"\s*(\w+)", seg)
                    if ident:
                        bound[ident.group(1)] = m.group(1)
        for m in re.finditer(r"""for\s*\(\s*(?:const|let|var)\s+(\w+)\s+of\s+(\w+)""", text):
            if m.group(2) in arrays:
                bound[m.group(1)] = m.group(2)
        url_consts = {m.group(1): m.group(2) for m in RE_URL_CONST.finditer(text)}
        helpers = {}          # name -> base prefix ('' means passthrough)
        for m in RE_HELPER.finditer(text):
            helpers[m.group(1)] = norm(m.group(4))
        for m in RE_WRAPPER.finditer(text):
            helpers.setdefault(m.group(1), '')
        for m in RE_PASSTHROUGH.finditer(text):
            helpers.setdefault(m.group(1), '')
        for m in RE_FN_PASSTHROUGH.finditer(text):
            helpers.setdefault(m.group(1), '')
        for m in RE_FN_HELPER.finditer(text):
            helpers.setdefault(m.group(1), norm(m.group(4)))

        for m in RE_FETCH.finditer(text):
            lit = m.group(2)
            if lit.startswith('http') or lit.startswith('//'):
                external[lit] = f'{where}:{line_of(m.start())}'
                continue
            if lit.startswith('data:') or lit.startswith('blob:'):
                continue
            tail = text[m.end():m.end() + 24]
            if '?' not in lit and re.match(r"""['"]?\s*\+""", tail):
                families[norm(lit)] = f'{where}:{line_of(m.start())}'
                continue
            static[norm(path_of(lit))] = f'{where}:{line_of(m.start())}'

        for m in re.finditer(r"""fetch\(\s*(\w+)\s*\+""", text):
            if m.group(1) in url_consts:
                external[url_consts[m.group(1)]] = f'{where}:{line_of(m.start())}'
        for m in RE_FETCH_IDENT.finditer(text):
            ident = m.group(1)
            where_line = f'{where}:{line_of(m.start())}'
            if ident in url_consts:
                external[url_consts[ident]] = where_line
                continue
            if ident in arrays:
                for lit in arrays[ident]:
                    static[norm(path_of(lit))] = f'{where}:{line_of(m.start())} (array {ident})'
                continue
            if ident in bound:
                for lit in arrays[bound[ident]]:
                    static[norm(path_of(lit))] = f'{where}:{line_of(m.start())} ({bound[ident]} member)'
                continue
            if ident in helpers:
                continue  # a passthrough wrapper's own body: its call sites carry the path
            if any(v == '' for v in helpers.values()) and ident not in arrays:
                # a parameter of a wrapper defined in this file: call sites carry the path
                if re.search(r"""\(\s*%s\s*:\s*string""" % re.escape(ident), text):
                    continue
            unextractable[f'{where}:{line_of(m.start())} fetch({ident})'] = where_line

        for name, base in helpers.items():
            for m in RE_CALL.finditer(text):
                if m.group(1) != name:
                    continue
                lit = m.group(2)
                where_line = f'{where}:{line_of(m.start())} ({name})'
                if lit.startswith('http'):
                    external[lit] = where_line
                    continue
                if '?' not in lit and re.match(r"""['"]?\s*\+""", text[m.end():m.end() + 24]):
                    families[norm(base + lit)] = where_line
                    continue
                static[norm(path_of(base + lit))] = where_line
    return static, families, external, unextractable


def allowlist():
    if not os.path.exists(ALLOW_FILE):
        return []
    try:
        return json.load(open(ALLOW_FILE, encoding='utf8')).get('allow', [])
    except ValueError as e:
        print(f'ERROR served_paths_allow.json is not valid JSON: {e}')
        sys.exit(2)


def allowed(path, rules):
    for r in rules:
        p = r.get('path', '')
        if p.endswith('*') and path.startswith(p[:-1]):
            return r
        if p == path:
            return r
    return None


def live_ok(path, base):
    url = base.rstrip('/') + '/' + path.lstrip('/')
    req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'served-paths-check'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        return e.code == 200
    except Exception:
        return False


def dist_ok(path, dist):
    return os.path.exists(os.path.join(dist, path))


def tree_json_not_requested(static, families):
    try:
        out = subprocess.check_output(['git', '-C', ROOT, 'ls-files', '*.json'], text=True)
    except Exception:
        return None
    fams = tuple(families)
    n = 0
    for p in out.split('\n'):
        if not p or p in static:
            continue
        if fams and p.startswith(fams):
            continue
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dist')
    ap.add_argument('--base')
    ap.add_argument('--quiet-families', action='store_true')
    args = ap.parse_args()
    if not args.dist and not args.base:
        ap.error('one of --dist or --base is required')

    static, families, external, unextractable = collect()
    rules = allowlist()
    missing, suppressed = [], []

    for path in sorted(static):
        where = static[path]
        ok = dist_ok(path, args.dist) if args.dist else live_ok(path, args.base)
        if ok:
            continue
        rule = allowed(path, rules)
        if rule:
            suppressed.append((path, where, rule.get('reason', 'no reason written')))
        else:
            missing.append((path, where))

    fam_missing = []
    for base in sorted(families):
        if args.dist:
            if not glob.glob(os.path.join(args.dist, base + '*')):
                rule = allowed(base + '*', rules)
                if rule:
                    suppressed.append((base + '*', families[base], rule.get('reason', '')))
                else:
                    fam_missing.append((base, families[base]))
        else:
            rule = allowed(base + '*', rules)
            if rule:
                suppressed.append((base + '*', families[base], rule.get('reason', '')))

    for key, where in unextractable.items():
        rule = allowed('<unextractable>', rules) or allowed(key, rules)
        if rule:
            suppressed.append((key, where, rule.get('reason', '')))
        else:
            missing.append((key, where))

    target = args.dist or args.base
    print(f'served paths check against {target}')
    print(f'  {len(static)} static paths, {len(families)} dynamic families, '
          f'{len(external)} external urls (not checked)')
    for path, where in missing:
        print(f'MISSING {path}    <- {where}')
    for base, where in fam_missing:
        print(f'MISSING {base}*    <- {where}')
    for path, where, reason in suppressed:
        print(f'ALLOWED {path}    <- {where}    ({reason})')
    if not args.quiet_families:
        for base in sorted(families):
            print(f'family  {base}    {families[base]}')
    n = tree_json_not_requested(static, families)
    if n is not None:
        print(f'{n} JSON files in the tree are not requested at runtime (outside this gate by design)')
    print(f'result: {len(missing) + len(fam_missing)} missing, {len(suppressed)} allowed')
    return 1 if (missing or fam_missing) else 0


if __name__ == '__main__':
    sys.exit(main())
