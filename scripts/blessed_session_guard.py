#!/usr/bin/env python3
"""blessed_session_guard.py [ROOT]

Refuse to publish a session that nothing blessed.

WHY (main, 29 December 2026). Sixteen workflows can commit to main and GitHub Pages serves main, so sixteen workflows
can put a session in front of a reader. One of them - close-build - runs the release gate. The interim is this script:
one place that answers "is the session this tree would publish the session fairvalue/data_publish.json names as
blessed?", called by every workflow that can land a session path.

THE BLESSING MARKER IS fairvalue/data_publish.json, written by close-build step 6b and committed with the store. Its
own words: "the data checks in step 6 passed for this session, and the store was committed with this marker, so a
deploy may publish a store at this session". That sentence is the contract this guard enforces.

THE RULE, and it is deliberately one direction:
  the session the store would publish (the newest as_of in store/manifest.json)
  may not be AHEAD of the session the marker blesses.
Equal is fine - that is the normal case. Behind is fine - the site keeps what it has. Ahead is the fault: a store
carrying a session no check passed, which is what published on 28 December while the gate was red.

A store with a session and NO marker is refused, because the only way to tell a blessed store from an unblessed one is
the marker. An empty store is allowed: there is nothing to publish, and refusing it would block a fresh tree for no
reason.

THIS IS STRICTLY WEAKER THAN THE DESTINATION, and the difference should not be lost because this works. With one landing
path there is one place a session can become visible. With this there are sixteen places that each promise not to.

Usage: python3 scripts/blessed_session_guard.py [ROOT]
Exit: 0 may publish, 1 may not (with the reason on one line, and ::error:: when running inside Actions).
"""
import json
import os
import sys


def _load(path):
    with open(path, encoding='utf8') as fh:
        return json.load(fh)


def store_session(root):
    man = _load(os.path.join(root, 'store', 'manifest.json'))
    rows = man.get('rows') or []
    return max((r.get('as_of') or '' for r in rows if r.get('status') != 'none'), default='')


def blessed_session(root):
    p = os.path.join(root, 'fairvalue', 'data_publish.json')
    if not os.path.exists(p):
        return None, 'fairvalue/data_publish.json is missing'
    d = _load(p)
    if not d.get('checked'):
        return None, 'fairvalue/data_publish.json is not checked (%r)' % (d.get('checked'),)
    s = str(d.get('session') or '')
    if not s:
        return None, 'fairvalue/data_publish.json carries no session'
    return s, ''


def verdict(root):
    """('ok'|'refuse', reason). One function so a caller, a test and a report all ask the same question."""
    try:
        top = store_session(root)
    except Exception as e:
        return 'refuse', 'the store could not be read (%s), so what this tree would publish is unknown' % type(e).__name__
    if not top:
        return 'ok', 'the store carries no session, so there is nothing to publish'
    blessed, why = blessed_session(root)
    if blessed is None:
        return 'refuse', '%s, and the store would publish %s - a session nothing blessed' % (why, top)
    if top > blessed:
        return 'refuse', ('the store would publish %s but the blessing marker names %s: %s is a session no check '
                          'passed' % (top, blessed, top))
    return 'ok', 'store %s, blessed %s' % (top, blessed)


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '.'
    ok, reason = verdict(root)
    if ok == 'ok':
        print('blessed session guard: may publish (%s)' % reason)
        return 0
    line = 'blessed session guard: MAY NOT PUBLISH - %s' % reason
    print(line)
    if os.environ.get('GITHUB_ACTIONS'):
        print('::error::%s' % line)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
