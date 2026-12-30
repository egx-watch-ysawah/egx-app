#!/usr/bin/env python3
"""bundle_page_check.py [ROOT]: the three page checks, pointed at the object a reader actually gets.

WHY THIS EXISTS (main, 30 December 2026). V7Card reads studies_rest/studies_rest/egx14_v7.json first and only falls
back to studies_rest/studies_rest/pages/<CODE>.json when the bundle has no entry. The bundle carries 34 codes, and all
34 have a page JSON that differs from what the bundle serves - not one of the 34 has an identical book_value. So
page_ratio_check, page_pct_check and page_base_check have been checking a file those readers never receive, and a patch
that corrected three page files (0007) was half inert for exactly that reason.

This is not a new check. It is the same three checks, run twice: once against the page JSON, which is what they always
read, and once against the bundle entry for every code the bundle carries, written into a scratch tree with the rest of
the tree symlinked in so the checks see the same cards, the same prices and the same ranges. Both results print side by
side, and neither can fail a build: if the bundle fails a check, that is a finding and the publish decision belongs to
main, not to this script.

Exit: always 0.
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
BUNDLE = os.path.join(ROOT, 'studies_rest/studies_rest/egx14_v7.json')
CHECKS = [
    ('page_ratio_check', ['scripts/page_ratio_check.py', '--root']),
    ('page_pct_check', ['scripts/page_pct_check.py']),
    ('page_base_check', ['scripts/page_base_check.py']),
]


def bundle_tree():
    """A tree whose pages/ hold the bundle's entries, with everything else symlinked to the real tree."""
    with open(BUNDLE, encoding='utf-8') as f:
        b = json.load(f)
    stocks = b.get('stocks') or {}
    scratch = tempfile.mkdtemp(prefix='bundle-pages-')
    sr = os.path.join(scratch, 'studies_rest', 'studies_rest')
    os.makedirs(os.path.join(sr, 'pages'))
    for code, entry in stocks.items():
        page = dict(entry or {})
        page['footer'] = b.get('footer_ar')
        with open(os.path.join(sr, 'pages', code + '.json'), 'w', encoding='utf-8') as f:
            json.dump(page, f, ensure_ascii=False)
    for rel in ('studies_rest/studies_rest/pb', 'fairvalue', 'store'):
        src = os.path.join(ROOT, rel)
        if os.path.exists(src):
            os.symlink(src, os.path.join(scratch, rel))
    return scratch, sorted(stocks)


def run(argv, root):
    p = subprocess.run([sys.executable] + argv + [root], capture_output=True, text=True, cwd=ROOT)
    out = (p.stdout or '').strip().splitlines()
    line = ''
    for ln in reversed(out):
        if ln.strip() and not ln.startswith(' '):
            line = ln.strip()
            break
    return line or ('(no summary line; exit %d)' % p.returncode), p.returncode


def main():
    if not os.path.exists(BUNDLE):
        print('bundle page check: no studies_rest/studies_rest/egx14_v7.json in this tree, so there is no bundle to read')
        return 0
    scratch, codes = bundle_tree()
    try:
        print('bundle page check: %d code(s) in the bundle, and the same three checks run twice - page JSON first, '
              'bundle second' % len(codes))
        for name, argv in CHECKS:
            page_line, _ = run(argv, ROOT)
            bundle_line, _ = run(argv, scratch)
            print('  %-17s page JSON: %s' % (name, page_line))
            print('  %-17s bundle   : %s' % ('', bundle_line))
            print('  %-17s %s' % ('', 'SAME' if page_line == bundle_line else 'DIFFERS'))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print('SCOPE the bundle is what V7Card serves for these codes; the page JSON is what these three checks have always '
          'read. A difference here is a page the reader gets that no check has looked at. Reports only.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
