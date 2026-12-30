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
    """(session, marker, why-not) - the marker's session whether or not it says checked."""
    p = os.path.join(root, 'fairvalue', 'data_publish.json')
    if not os.path.exists(p):
        return None, None, 'fairvalue/data_publish.json is missing'
    d = _load(p)
    s = str(d.get('session') or '')
    if not s:
        return None, d, 'fairvalue/data_publish.json carries no session'
    return s, d, ''


INFLIGHT_LIMIT_H = 6


def marker_age_note(root):
    """How long the marker has said unchecked HERE, and what that means in this checkout."""
    p = os.path.join(root, 'fairvalue', 'data_publish.json')
    try:
        import time
        mins = int(max(0.0, time.time() - os.path.getmtime(p)) // 60)
    except Exception:
        return 0, 'the marker\'s age could not be read here'
    if mins < 2:
        return mins, 'written just now here (in a fresh checkout that is the checkout, not the write)'
    return mins, 'written %d minute(s) ago here (in a fresh checkout that is the checkout, not the write)' % mins


def verdict(root):
    """('ok'|'inflight'|'refuse', reason). One function so a caller, a test and a report all ask the same question.

    THREE STATES, NAMED (main, 30 December 2026). The guard used to answer one question - may this tree publish - and
    refused a marker that said unchecked. That refused a legitimate state: close-build step 2b commits the session with
    the marker unchecked and step 6b blesses it hours later, and main carried that state for 4h13m on 29 December while
    three scheduled workflows fired inside it. So the guard now separates what it found:
      STORE AHEAD OF THE MARKER - refuse. A session exists that no check passed.
      SAME SESSION, UNCHECKED  - in flight, and it says so in words: 2b committed it, 6b blesses it, the deploy gate
                                 refuses an unchecked session, so nothing publishes from this state. It stops being
                                 in flight after INFLIGHT_LIMIT_H hours of the marker saying unchecked here, because a
                                 state that never resolves must not sit as a permanent pass.
      BLESSED                  - may publish, and says who blessed it.
    """
    try:
        top = store_session(root)
    except Exception as e:
        return 'refuse', 'the store could not be read (%s), so what this tree would publish is unknown' % type(e).__name__
    if not top:
        return 'ok', 'the store carries no session, so there is nothing to publish'
    blessed, marker, why = blessed_session(root)
    if blessed is None:
        return 'refuse', '%s, and the store would publish %s - a session nothing blessed' % (why, top)
    if top > blessed:
        return 'refuse', ('the store would publish %s but the blessing marker names %s: %s is a session no check '
                          'passed' % (top, blessed, top))
    if not (marker or {}).get('checked'):
        mins, note = marker_age_note(root)
        if mins >= INFLIGHT_LIMIT_H * 60:
            return 'refuse', ('the marker has named %s as unchecked for %d minute(s) here and close-build step 6b has '
                              'not blessed it - a build that never finished is not a build in progress' % (top, mins))
        return 'inflight', ('store %s and the marker names %s but says unchecked: close-build step 2b committed the '
                            'session and step 6b has not blessed it yet. The deploy gate refuses an unchecked session, '
                            'so this is a build in progress and not a publish. Marker %s.' % (top, blessed, note))
    return 'ok', 'store %s, blessed %s by %s' % (top, blessed, marker.get('writer') or 'a writer it does not name')


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '.'
    state, reason = verdict(root)
    if state == 'ok':
        print('blessed session guard: MAY PUBLISH - %s' % reason)
        return 0
    if state == 'inflight':
        print('blessed session guard: IN FLIGHT, MAY PUBLISH - %s' % reason)
        return 0
    line = 'blessed session guard: MAY NOT PUBLISH - %s' % reason
    print(line)
    if os.environ.get('GITHUB_ACTIONS'):
        print('::error::%s' % line)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
