#!/usr/bin/env python3
"""served_store_check.py: the store the site is SERVING is as new as the session the build was for.

publish_guard.py already asks the right question and asks it of the local tree before the artifact is uploaded.
Nothing asks it of the URL a reader opens. That gap is why telling a fresh bundle from fresh data has been a person
reading Last-Modified: the build can be green, the deploy can succeed, and the page can still be serving yesterday's
store - either because the deploy did not reach Pages or because the tree it published was already old.

TWO STATES, NAMED, because they are different faults and a check that says "stale" without saying which has moved the
work instead of removing it:

  deploy did not land  the tree in this run carries a newer as_of_max than the served store. The data was there and
                       the site is not showing it. Look at the Pages deployment, not at the data.
  tree was stale       the served store is as new as the tree this run built, and both are behind the session. The
                       build published what it had. Look at the data steps, not at the deploy.

Usage:
  python3 scripts/served_store_check.py [--root .] [--base URL] [--now 2026-12-24T12:00:00Z] [--json]
  python3 scripts/served_store_check.py --self-test

Exit 0 when the served store is as new as the expected session, 1 when it is not (the message names which of the two
states), 2 when the served store cannot be read at all. --self-test exits 0 only when every verdict below is produced
by the same code the real check runs.
"""

import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish_guard import expected_session, store_state  # noqa: E402  the one definition of "the session the build was for"

DEFAULT_BASE = "https://egx-watch-ysawah.github.io/egx-app/"
STORE_PATH = "store/index.json"
STATES = {
    "current": "the served store is as new as the session the build was for",
    "deploy did not land": "the tree in this run is at %s and the site is serving %s - the data is there and the deploy is not showing it",
    "tree was stale": "the site is serving %s, which is what this run built, and the session was %s - the build published what it had",
    "not served": "the served site has no readable %s at all",
    "unreadable": "the served %s could not be fetched",
}


def fetch_served(base, timeout=30):
    """The served store's top-level as_of_max, or an error string. One request, one field: the file carries it."""
    url = base.rstrip("/") + "/" + STORE_PATH
    req = urllib.request.Request(url, headers={"User-Agent": "egx-served-store-check/1", "Cache-Control": "no-cache"})
    try:
        raw = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001  a fetch failure is a verdict, not a crash
        return None, "unreadable", str(exc)
    try:
        data = json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        return None, "unreadable", "not json: %s" % exc
    value = data.get("as_of_max")
    if not (isinstance(value, str) and len(value) == 10):
        return None, "not served", "no as_of_max in the served file"
    return value, None, None


def _iso(value):
    """A date or a string, one form. The self-test passes strings and the real path passes a date; both must reach the
    same comparison, so the rule normalises rather than trusting its caller (24 December 2026: the first version of
    this file passed its own self-test on strings and crashed on the first live run)."""
    if value is None:
        return None
    return value.isoformat()[:10] if hasattr(value, "isoformat") else str(value)[:10]


def verdict(served, local, expected):
    """The one decision. Kept separate from every fetch so the self-test exercises the real rule."""
    served, local, expected = _iso(served), _iso(local), _iso(expected)
    if not expected:
        return "current", "no expected session to compare against"
    if not served:
        return "not served", None
    if served >= expected:
        return "current", None
    if local and local > served:
        return "deploy did not land", None
    return "tree was stale", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--local", default=None,
                    help="the as_of_max this run built, when the checker has no checkout of the built tree")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--now", default=None, help="ISO instant; defaults to the current time")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    expected = expected_session(now)
    local = args.local or (store_state(args.root) or {}).get("as_of_max")
    served, fetch_state, fetch_note = fetch_served(args.base)
    state, note = verdict(served, local, expected)
    if fetch_state and state == "current":
        state, note = fetch_state, fetch_note

    out = {"state": state, "expected": str(expected) if expected else None, "served": served, "local": local,
           "base": args.base, "note": note}
    if args.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        print("served store: expected session %s, served %s, this tree %s" % (expected, served or "none", local or "none"))
        if state == "current":
            print("OK: " + STATES["current"])
        elif state in ("deploy did not land", "tree was stale"):
            print("STALE (%s): %s" % (state, STATES[state] % ((local, served) if state == "deploy did not land" else (served, expected))))
        elif state == "not served":
            print("STALE (not served): " + STATES["not served"] % STORE_PATH + (" - " + note if note else ""))
        else:
            print("STALE (unreadable): " + STATES["unreadable"] % STORE_PATH + (" - " + note if note else ""))
    return 0 if state == "current" else (2 if state == "unreadable" else 1)


def self_test():
    """Every verdict, through the same verdict() the real check calls. A check that cannot be shown to fail is a report."""
    cases = [
        # served,     local,      expected,    want
        ("2026-12-23", "2026-12-23", "2026-12-23", "current"),
        ("2026-12-24", "2026-12-23", "2026-12-23", "current"),          # served ahead of expected: never a failure
        ("2026-12-22", "2026-12-23", "2026-12-23", "deploy did not land"),
        ("2026-12-22", "2026-12-22", "2026-12-23", "tree was stale"),
        ("2026-12-22", None, "2026-12-23", "tree was stale"),           # a tree with no readable store is not a deploy fault
        (None, "2026-12-23", "2026-12-23", "not served"),
        ("2026-12-23", "2026-12-23", None, "current"),                  # no expected session: nothing to assert
    ]
    # the real caller passes a date, not a string: the same verdicts must come out when it does
    import datetime as _dt
    cases += [("2026-12-22", "2026-12-23", _dt.date(2026, 12, 23), "deploy did not land"),
              ("2026-12-23", "2026-12-23", _dt.date(2026, 12, 23), "current")]
    bad = []
    for served, local, expected, want in cases:
        got, _ = verdict(served, local, expected)
        if got != want:
            bad.append("served=%s local=%s expected=%s -> %s, wanted %s" % (served, local, expected, got, want))
    if bad:
        print("self-test FAILED, the rule does not produce the verdicts it documents:")
        for line in bad:
            print("  " + line)
        return 1
    print("self-test ok: %d verdicts, including two stale states that name different faults" % len(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
