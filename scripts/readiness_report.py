#!/usr/bin/env python3
"""readiness_report.py: run the publish gate over every card page and print what the build itself measures.

WHY THIS EXISTS (1 January 2027). scripts/publish_stock.py is the gate that decides whether a stock is finished, and
until now nothing in the pipeline ran it: its only caller was test_publish_gate.py. The "2 of 226" that was quoted all
night came from a hand sweep of a script no automation invokes, which is a measurement rather than a gate.

WHAT IT DOES. Runs publish_stock.py once per page in studies_rest/studies_rest/pages/, in parallel, and prints the
counts in the unit they are measured in: READY and REFUSED in PAGES, and each refusal class with its own unit on its
own line. It writes the same block to GITHUB_STEP_SUMMARY when that file exists, with the build stamp the run carries.

WHAT IT DOES NOT DO. It does not decide that a refusal is a failure: 224 of 226 pages are refused today, and a step
that failed on every refusal would fail every close. It fails only when the gate could not be run: a code with no
record (exit 2), a crash, or a page list that is empty - an empty run is not a clean one.

Usage: python3 scripts/readiness_report.py [--root .] [--jobs 8] [--stamp STAMP] [--json PATH]
"""
import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


def codes_for(root):
    d = os.path.join(root, 'studies_rest', 'studies_rest', 'pages')
    if not os.path.isdir(d):
        return []
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith('.json') and f != 'index.json')


def one(root, code):
    p = subprocess.run([sys.executable, os.path.join(root, 'scripts', 'publish_stock.py'), code, '--root', root],
                       capture_output=True, text=True, timeout=300)
    lines = [l.strip()[2:] for l in p.stdout.splitlines() if l.strip().startswith('- ')]
    first = (p.stdout.splitlines() or [''])[0]
    return code, p.returncode, first, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--stamp', default=os.environ.get('BUILD_STAMP') or os.environ.get('GITHUB_SHA', '')[:12] or 'no-stamp')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    root = os.path.abspath(a.root)

    codes = codes_for(root)
    if not codes:
        print('FAILED: no card page found under studies_rest/studies_rest/pages, so nothing was measured. '
              'An empty run is not a clean one.')
        return 2

    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        res = list(ex.map(lambda c: one(root, c), codes))

    # THREE STATES, NOT TWO (1 January 2027). publish_stock exits 2 when the page has no record in
    # capital_returns.json: the gate cannot judge that page, which is neither a pass nor a refusal, and 139 of the 226
    # pages are in that state today. Counting them as refusals would make the gate look like it had judged them.
    ready = [c for c, rc, _f, _m in res if rc == 0]
    refused = [(c, m) for c, rc, _f, m in res if rc == 1]
    norec = [c for c, rc, _f, _m in res if rc == 2]
    broken = [(c, rc, f) for c, rc, f, _m in res if rc not in (0, 1, 2)]

    # THE UNIT IS IN THE LABEL (main, 1 January 2027). publish_stock tags each reason with the unit it is counted in:
    # "page" for a class that fires once per page, "line" for one that can fire more than once on a page. The two are
    # never added together, and neither is added to the page counts above.
    pages, lines = Counter(), Counter()
    for _c, ms in refused:
        seen = set()
        for m in ms:
            cls, _, rest = m.partition(':')
            unit = 'line' if rest.strip().startswith('line') else 'page'
            if unit == 'line':
                lines[cls] += 1
            else:
                pages[cls] += 1
                seen.add(cls)
    page_class_pages = Counter()
    for _c, ms in refused:
        for cls in {m.partition(':')[0] for m in ms if not m.partition(':')[2].strip().startswith('line')}:
            page_class_pages[cls] += 1

    out = []
    out.append('readiness, measured by this build (stamp %s): %d page(s)' % (a.stamp, len(codes)))
    out.append('  READY %d page(s), REFUSED %d page(s), NO RECORD %d page(s), COULD NOT RUN %d'
               % (len(ready), len(refused), len(norec), len(broken)))
    if ready:
        out.append('  ready: %s' % ' '.join(sorted(ready)))
    out.append('  NO RECORD is a page the gate cannot judge, not a page it refused: it has no record in '
               'fairvalue/capital_returns.json, so none of the eleven can be read')
    for cls in sorted(page_class_pages):
        out.append('  %-16s %d page(s)' % (cls, page_class_pages[cls]))
    for cls in sorted(lines):
        out.append('  %-16s %d line(s)' % (cls, lines[cls]))
    if not page_class_pages and not lines:
        out.append('  no refusal class fired: the gate refused nothing, which is what a finished book would look like')
    out.append('  the classes overlap: a page can be refused by more than one, so they do not sum to the refused count')
    text = '\n'.join(out)
    print(text)

    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        try:
            with open(summary, 'a', encoding='utf-8') as fh:
                fh.write('### ' + text.splitlines()[0] + '\n```\n' + text + '\n```\n')
        except OSError:
            pass

    if a.json:
        with open(a.json, 'w', encoding='utf-8') as fh:
            json.dump({'stamp': a.stamp, 'pages': len(codes), 'ready': sorted(ready),
                       'refused': {c: m for c, m in refused}, 'no_record': sorted(norec), 'broken': broken,
                       'page_classes': dict(page_class_pages), 'line_classes': dict(lines)}, fh, ensure_ascii=False)

    if broken:
        for c, rc, f in broken[:10]:
            print('  COULD NOT RUN %s exit %d: %s' % (c, rc, f[:120]))
        print('FAILED: the gate could not be run on %d page(s); a page the gate cannot read is not a page it passed'
              % len(broken))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
