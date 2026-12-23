"""stamp_page_files.py: every page-pipeline file declares the session it was written for.

The rule the build already applies elsewhere is that a file answers "which session are you?" before it answers "what do you
say?" (main, 23 December 2026). Two files under studies_rest/studies_rest/ had no writer at all and therefore no date:
unavailable.json (a bare list of codes with a written reason for each) and pages/index.json (one key, `ready`). Neither is
generated anywhere in the repo - they are committed artefacts - so the session is stamped here, from the one source that
knows it: store/index.json as_of_max, the newest session the store holds.

Where a row carries its own date, the row wins: nothing here touches a row.

Shape, and why it is this shape:
  pages/index.json   {"session": "YYYY-MM-DD", "ready": [...]}            - one key added, every reader unaffected
  unavailable.json   {"session": "YYYY-MM-DD", "rows": [...]}            - the list moved under `rows`
unavailable.json was a bare list, so the wrapper is a shape change and the two readers (unavail.tsx, others.tsx) accept both
forms. That tolerance is required, not defensive: both readers treat a non-list as empty, so a shape change without it would
have emptied the unavailable list on the page with nothing failing.

Idempotent: a file already carrying the session is left byte-identical when the session has not moved.
Usage: python3 scripts/stamp_page_files.py [root]
"""
import json
import os
import re
import sys


def main(argv):
    root = ([a for a in argv if not a.startswith('--')] or ['.'])[0]
    idx = os.path.join(root, 'store/index.json')
    try:
        with open(idx, encoding='utf-8') as fh:
            session = json.load(fh).get('as_of_max')
    except (OSError, ValueError) as exc:
        print('stamp_page_files: cannot read %s (%s)' % (idx, exc))
        return 1
    if not session:
        print('stamp_page_files: store/index.json carries no as_of_max, so no file is stamped')
        return 1
    out = []
    for rel, key in (('studies_rest/studies_rest/pages/index.json', 'ready'),
                     ('studies_rest/studies_rest/unavailable.json', None)):
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            out.append('%s: absent' % rel)
            continue
        with open(path, encoding='utf-8') as fh:
            raw = fh.read()
        try:
            data = json.loads(raw)
        except ValueError as exc:
            out.append('%s: unreadable (%s), left alone' % (rel, exc))
            continue
        if key:   # an object already: add or refresh the session, keep every other key in place
            if isinstance(data, dict) and data.get('session') == session:
                out.append('%s: already on %s' % (rel, session))
                continue
            if not isinstance(data, dict):
                out.append('%s: unexpected shape, left alone' % rel)
                continue
            # Textual insert/replace, so the file keeps the formatting it was committed with and the diff is the one line that changed.
            if data.get('session'):
                stamped = re.sub(r'("session"\s*:\s*)"[^"]*"', lambda m: m.group(1) + json.dumps(session), raw, count=1)
            else:
                m = re.search(r'\{\s*\n(\s*)"', raw)
                indent = m.group(1) if m else '  '
                i = raw.find('{')
                rest = raw[i + 1:].lstrip('\n')
                if rest.startswith(indent):
                    rest = rest[len(indent):]
                stamped = '{\n' + indent + '"session": ' + json.dumps(session) + ',\n' + indent + rest
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(stamped)
            out.append('%s: session %s' % (rel, session))
        else:     # a bare list becomes {"session": ..., "rows": [...]}; the list text is preserved verbatim
            if isinstance(data, dict) and data.get('session') == session:
                out.append('%s: already on %s' % (rel, session))
                continue
            rows = data if isinstance(data, list) else (data.get('rows') if isinstance(data, dict) else None)
            if not isinstance(rows, list):
                out.append('%s: unexpected shape, left alone' % rel)
                continue
            body = raw.strip() if isinstance(data, list) else json.dumps(rows, ensure_ascii=False, indent=1)
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write('{"session": %s, "rows": %s}\n' % (json.dumps(session), body))
            out.append('%s: session %s, %d row(s) under "rows"' % (rel, session, len(rows)))
    for line in out:
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
