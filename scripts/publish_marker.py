#!/usr/bin/env python3
"""publish_marker.py: a deploy may publish only a data set that was committed as publishable.

The fault this exists for (24 December 2026). daily-build's build job was gated on the triggering run's conclusion, and
close-build's own commits are made with GITHUB_TOKEN, which fires no push: so the run's conclusion was the data commit's
only route to the site, and that route closes whenever the run is red. The 24 December data landed at 17:55:18Z inside a
run that was red by the end, and the site kept serving 23 December until an unrelated push happened to carry it.

Removing the conclusion gate alone publishes the other half of the same night. close-build's step 2b commits the store
BEFORE step 6 checks it (data: store 2026-12-24, 15:12:54Z, on the run whose step 6 then failed), so every deploy of main
after that - a cron, another workflow's workflow_run - carries a store whose data checks never passed. A conclusion
cannot tell that from a red card side, and neither can the store: both are "data on main".

So the question a deploy has to ask is not "was the triggering run green" but "was this data set committed as
publishable". That is a fact in the tree, written with the data it describes: close-build's step 6b runs only when step
6's checks passed, and it writes fairvalue/data_publish.json naming the session it is committing. Marker and store land
in one commit, so they cannot disagree unless something outside 6b moved the store. A deploy publishes when the marker
names the session the store's own rows carry, and refuses when it does not: a store ahead of its marker is a store no
check blessed, which is exactly what 2b leaves behind when the analysis then fails.

Usage:
  python3 scripts/publish_marker.py --write 2026-12-24 --store-only   close-build step 2b, the store's own commit
  python3 scripts/publish_marker.py --write 2026-12-24 --checked      close-build step 6b, the data commit
  python3 scripts/publish_marker.py [--root .] --check                daily.yml, before anything is built

Exit codes for --check: 0 the marker names the store's session and says its data checks passed, so a deploy may publish;
1 the store is ahead of its marker, the marker names the session but not as checked, or the marker is missing, so nothing
may publish; 2 the store or the marker cannot be read at all.

The marker's bytes depend only on the session, so a night whose store does not move writes an identical file and the
data commit stays empty - a marker that changed on every run would put a commit on main every night to say nothing.

THE MARKER HAS TWO JOBS, and the second one is not about deploys (main, 24 December 2026). The first is to bless a
publish. The second is to remember which store session was ever checked: close-build's step 2b commits the store before
step 6 checks it, so a store can sit on main that no data check passed, and before this file there was no record of that
anywhere a deploy could read - publish_guard saw a current session and called it current. That is why the marker carries
`checked`: 2b writes the session with checked=false (the store's own contract passed; the data checks have not), 6b
upgrades the same session to checked=true, and the deploy publishes only the second. A session committed and never blessed
therefore reads as exactly that, in the tree, permanently.

WHICH SESSION IT NAMES (the backfill case). --write writes only when the session the run checked IS the newest session the
store carries, and leaves the marker alone otherwise. close-build's `session` input can fill a skipped past session while
the store's top row is already newer: that run's step 6 checked the older session, so it may not bless the newer store,
and it must not overwrite the blessing the newer session already has - overwriting it with an older session would refuse
every deploy until the next normal night. Two sessions that disagree are printed by name rather than resolved.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARKER = os.path.join("fairvalue", "data_publish.json")
WRITERS = {True: "close-build step 6b", False: "close-build step 2b"}
WHY = {True: ("the data checks in step 6 passed for this session, and the store was committed with this marker, so a "
              "deploy may publish a store at this session"),
       False: ("the store's own contract passed for this session and the data checks have not run yet; this marker "
               "remembers which store session was committed, and a deploy may not publish it until 6b says checked")}

# ONE DEFINITION OF THE STORE'S SESSION. publish_guard.store_state already reads it for the deploy path, and a gate that
# disagreed with the guard about which session the store is on would be a second opinion nobody asked for. Imported from
# this script's own directory, never from the root being checked: the tests build a root that holds a store and nothing
# else, and a gate that needed the repo around it could not be tested.
try:
    sys.path.insert(0, HERE)
    from publish_guard import store_state as _store_state
    _IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - the import is the contract with publish_guard
    _store_state = None
    _IMPORT_ERROR = exc
finally:
    if HERE in sys.path:
        sys.path.remove(HERE)


def marker_path(root):
    return os.path.join(root, MARKER)


def store_session(root):
    """The newest session any store row carries, or None when the store has none."""
    if _store_state is None:
        raise RuntimeError("publish_guard.store_state could not be imported: %s" % _IMPORT_ERROR)
    return _store_state(root)["as_of_max"]


def marker_bytes(session, checked):
    payload = {"session": session, "checked": bool(checked), "writer": WRITERS[bool(checked)], "why": WHY[bool(checked)]}
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def read_marker(path):
    """The marker as a dict, None when there is no file. A corrupt file raises: the caller decides, the reader does not."""
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except FileNotFoundError:
        return None
    return payload if isinstance(payload, dict) else {}


def write(root, session, checked):
    path = marker_path(root)
    try:
        newest = store_session(root)
    except Exception as exc:
        print("::error::publish marker: the store cannot be read (%s), so no marker was written" % exc)
        return 2
    if newest != session:
        # A backfill (this run's session is behind the store's newest) or a store that did not advance for this session.
        # Either way this run did not check the session a deploy would publish, so it neither blesses it nor takes the
        # blessing away.
        print("publish marker: left %s alone - this run's session is %s and the store's newest is %s"
              % (MARKER, session, newest or "none"))
        return 0
    try:
        existing = read_marker(path)
    except Exception:
        existing = None   # a corrupt marker blocks the deploy; the writer is the thing that can repair it
    if existing:
        have = existing.get("session")
        if isinstance(have, str) and have > session:
            print("publish marker: left %s alone - it blesses the newer session %s and this run's is %s"
                  % (MARKER, have, session))
            return 0
        if have == session and existing.get("checked") is True and not checked:
            # A store-only write never takes back a blessing: a repair at an already-checked session would otherwise
            # refuse every deploy until the next full night.
            print("publish marker: left %s alone - session %s is already blessed as checked" % (MARKER, session))
            return 0
    body = marker_bytes(session, checked)
    try:
        with open(path, "rb") as fh:
            if fh.read() == body:
                print("publish marker: unchanged for session %s (%s)" % (session, "checked" if checked else "store only"))
                return 0
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(body)
    print("publish marker: wrote %s for session %s (%s)" % (MARKER, session, "checked" if checked else "store only"))
    return 0


def check(root):
    try:
        session = store_session(root)
    except Exception as exc:
        print("::error::publish marker: the store cannot be read (%s), so no deploy may publish it" % exc)
        return 2
    if not session:
        print("::error::publish marker: store/index.json carries no session date at all, so no deploy may publish it")
        return 2
    path = marker_path(root)
    try:
        payload = read_marker(path)
        if payload is None:
            raise FileNotFoundError(path)
    except FileNotFoundError:
        print("::error::publish marker: %s is missing, so the store's session %s was never committed as publishable "
              "(close-build step 6b writes it, and only when step 6's data checks passed). Nothing may publish."
              % (MARKER, session))
        return 1
    except Exception as exc:
        print("::error::publish marker: %s cannot be read (%s), so nothing may publish" % (MARKER, exc))
        return 2
    blessed = payload.get("session")
    if blessed == session and payload.get("checked") is not True:
        print("::error::publish marker: the store is on session %s and the marker names it as committed, not checked - "
              "close-build step 2b wrote it and no step 6 has passed for it since. Nothing may publish until 6b does."
              % session)
        return 1
    if blessed != session:
        print("::error::publish marker: the store is on session %s and the marker blesses %s. A store ahead of its "
              "marker is a store no data check passed - close-build step 2b commits the store before step 6 checks it - "
              "so nothing may publish until a run commits a data set that names this session."
              % (session, blessed or "no session"))
        return 1
    print("publish marker: store session %s is the session the marker blesses, so this tree may publish" % session)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true", help="refuse unless the marker names the store's session")
    ap.add_argument("--write", metavar="SESSION", default=None, help="write the marker for this session")
    ap.add_argument("--checked", action="store_true", help="the data checks passed for this session (step 6b)")
    ap.add_argument("--store-only", action="store_true", help="the store's contract passed, the data checks have not (step 2b)")
    args = ap.parse_args(argv)
    if args.write:
        if args.checked and args.store_only:
            ap.error("--checked and --store-only are opposites")
        return write(args.root, args.write, not args.store_only)
    return check(args.root)


if __name__ == "__main__":
    sys.exit(main())
