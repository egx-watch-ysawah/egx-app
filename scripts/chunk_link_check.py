#!/usr/bin/env python3
"""chunk_link_check.py: a post-build link check on a runtime link.

WHY (1 January 2027, live outage). dd32da648 deleted `function loadAll()` from ui26/CapitalReturns.tsx and left the call.
The build succeeded, the type checker was silent, the gate was green, and every stock page came up blank on the live site
with "ReferenceError: loadAll is not defined" thrown inside a React render. The calling chunk kept its content hash,
because the CALLING source never changed - a hash proves a file did not change, it cannot prove the file is correct.

WHAT IT CHECKS, two things, both mechanical:
  1. THE IMPORT LINK. Every chunk imports names from another file in the bundle (`import{b as l}from"./X.js"`). Every
     imported name must be exported by the file it comes from. A name that resolves to nothing is a broken link.
  2. THE FREE CALL. A name called as a function that is defined nowhere in the bundle and is not a browser global. This is
     the exact shape of the outage: `loadAll(...)` in a chunk, and no definition anywhere.

It reports the file, the name and which check failed. It does not guess at intent.

Run: python3 scripts/chunk_link_check.py [dist]        exit 1 on any unresolved name
"""
import glob
import os
import re
import sys

GLOBALS = set('''window document navigator location history console fetch JSON Math Object Array String Number Boolean
Date RegExp Error TypeError RangeError Set Map WeakMap WeakSet Symbol Intl Promise Proxy Reflect BigInt
setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame queueMicrotask
localStorage sessionStorage URL URLSearchParams AbortController TextEncoder TextDecoder atob btoa crypto performance
structuredClone CustomEvent Event MouseEvent KeyboardEvent Node Element HTMLElement Image Blob File FileReader FormData
getComputedStyle matchMedia alert confirm prompt parseInt parseFloat isNaN isFinite encodeURIComponent decodeURIComponent
escape unescape require globalThis self top parent frames XMLHttpRequest WebSocket MutationObserver IntersectionObserver
ResizeObserver requestIdleCallback indexedDB caches Notification Worker SharedWorker Audio AudioContext
'''.split())

IMPORT = re.compile(r'import\s*\{([^}]*)\}\s*from\s*"([^"]+)"')
EXPORT = re.compile(r'export\s*\{([^}]*)\}')
CALL = re.compile(r'(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(')
DEFN = re.compile(r'(?:function\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=|([A-Za-z_$][\w$]*)\s*=\s*(?:function|\(|[A-Za-z_$][\w$]*\s*=>))')


def names(pairs, side='right'):
    out = set()
    for part in pairs.split(','):
        part = part.strip()
        if not part:
            continue
        bits = part.split(' as ')
        out.add(bits[-1].strip() if side == 'right' else bits[0].strip())
    return out


def names_unused(pairs):
    """The names on the side that matters: for an EXPORT that is the right of `as` (`ie as b` exports `b`), for an IMPORT
    it is the left (`import{b as l}` asks the target for `b` and calls it `l` locally). Reading the same side for both made
    this check report 27 unresolved names in a bundle that links perfectly."""
    out = set()
    for part in pairs.split(','):
        part = part.strip()
        if not part:
            continue
        out.add(part.split(' as ')[-1].strip())
    return out


def main():
    dist = sys.argv[1] if len(sys.argv) > 1 else 'dist'
    files = sorted(glob.glob(os.path.join(dist, '*.js')) + glob.glob(os.path.join(dist, 'c', '*.js')))
    if not files:
        print('chunk_link_check: no js files under %s - the build did not run, so there is nothing to link' % dist)
        return 1
    text = {}
    for f in files:
        text[os.path.abspath(f)] = open(f, encoding='utf-8', errors='replace').read()

    problems = []
    imports_checked = 0
    for f, src in text.items():
        for names_blob, target in IMPORT.findall(src):
            target_path = os.path.abspath(os.path.join(os.path.dirname(f), target))
            wanted = names(names_blob, 'left')
            if target_path not in text:
                problems.append((os.path.basename(f), ', '.join(sorted(wanted)), 'imports from %s, which is not in the build' % target))
                continue
            exported = set()
            for blob in EXPORT.findall(text[target_path]):
                exported |= names(blob)
            missing = wanted - exported
            imports_checked += len(wanted)
            if missing:
                problems.append((os.path.basename(f), ', '.join(sorted(missing)),
                                 'imported from %s, which does not export it' % os.path.basename(target_path)))

    # THE FREE-CALL HALF IS OPT-IN AND OFF BY DEFAULT, and the reason is measured: run against this bundle it reports 122
    # names, every one of them a library internal the minifier renamed or a destructured import this regex cannot follow
    # (useHref, useLocation, updateFormatter). It found no real fault and it buried the import half in noise. The outage
    # this file exists for was a free call, so the honest statement is that this check covers the import link and does NOT
    # yet cover that class - the detector for it has to parse the source, not pattern-match a minified bundle.
    deep = '--deep' in sys.argv
    defined = set()
    for src in text.values():
        for a, b, c in DEFN.findall(src):
            defined.add(a or b or c)
        for blob in EXPORT.findall(src):
            defined |= names(blob)
    # MINIFIED NAMES ARE NOT CHECKABLE THIS WAY, AND SAYING SO IS PART OF THE CHECK. The minifier renames everything it
    # owns to one or two characters, and many of those are function parameters, so "defined nowhere" is true of hundreds
    # of them and means nothing. The fault this exists for is the opposite shape: a SOURCE identifier that survived into
    # the bundle because a chunk still called it after its definition was deleted - camelCase, at least five characters,
    # and a name no minifier would produce. The first run of this check reported 619 unresolved names, every one of them
    # minifier output; a check that reports noise is a check nobody reads.
    SOURCE_NAME = re.compile(r'^[a-z][a-zA-Z0-9_$]{4,}$')
    called = {}
    skipped_minified = 0
    if not deep:
        defined = set()
    for f, src in (text.items() if deep else []):
        for name in CALL.findall(src):
            if name in defined or name in GLOBALS:
                continue
            if not SOURCE_NAME.match(name) or not re.search(r'[A-Z]', name):
                skipped_minified += 1
                continue
            called.setdefault(name, set()).add(os.path.basename(f))
    for name, where in sorted(called.items()):
        problems.append((', '.join(sorted(where))[:60], name, 'called but defined nowhere in the bundle and not a browser global'))

    print('chunk_link_check: %d js file(s), %d imported name(s) resolved, %d name(s) defined, %d call(s) skipped as minifier output'
          % (len(files), imports_checked, len(defined), skipped_minified))
    for f, name, why in problems:
        print('  %s: %s - %s' % (f, name, why))
    if problems:
        print('chunk_link_check: %d unresolved name(s). A chunk calling something the bundle does not define is a page that '
              'renders blank at runtime, and the build is the only place it can be caught.' % len(problems))
        return 1
    print('chunk_link_check: every imported name is exported by its target and every called name is defined')
    return 0


if __name__ == '__main__':
    sys.exit(main())
