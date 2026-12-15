#!/usr/bin/env python3
"""publish_guard.py: a build that publishes data older than the last completed session fails, and says so.

The failure this exists for is the silent one. On 15 December 2026 the daily build ran at 09:08Z, its event was
`workflow_run`, so `daily.yml` skipped every data step (the gate is `event_name != 'push' && != 'workflow_run'`), it
committed nothing, it redeployed the tree it was handed, and it recorded success. `index.html` got a new
Last-Modified, the ready list did not move, and the run's conclusion said nothing was wrong. On 14 December the same
shape: a close-build recorded success while steps 1 through 31 were skipped.

A run that skips its data steps and turns green is worse than a run that fails, because it is the only kind of failure
nobody investigates. So this check does not ask whether the data steps ran; it asks the only question a reader cares
about: is the store this build published as new as the last session that had closed when it ran. If it is older, the
build fails with a signal, whatever its conclusion field says.

The expected session: EGX trades Sunday to Thursday and closes at 14:30 Cairo. The expected session date is the most
recent of those whose 14:30 Cairo has already passed.

Usage:
  python3 scripts/publish_guard.py [--root .] [--now 2026-12-15T09:08:00Z] [--event workflow_run]
Exit 0 when the store is current, 1 when it is stale, 2 when the store cannot be read at all.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

CAIRO = timezone(timedelta(hours=2))   # Egypt has used no DST since 2023; winter offset is UTC+2
CLOSE = (14, 30)
# The close build publishes the close at 16:40 Cairo and retries at 18:00, and the evening deploy follows. Requiring the
# session before that would fail the 15:30 Cairo deploy every day for data the close build has not published yet.
GRACE_HOURS = 4
TRADING_DAYS = (6, 0, 1, 2, 3)         # Sunday..Thursday in Python's Monday=0 numbering


def expected_session(now_utc, grace_hours=GRACE_HOURS):
    """The most recent trading day whose close, plus the grace for the close build, has passed at now_utc."""
    now = now_utc.astimezone(CAIRO)
    day = now.date()
    if day.weekday() in TRADING_DAYS:
        close_at = now.replace(hour=CLOSE[0], minute=CLOSE[1], second=0, microsecond=0) + timedelta(hours=grace_hours)
        if now >= close_at:
            return day
    for back in range(1, 11):
        cand = day - timedelta(days=back)
        if cand.weekday() in TRADING_DAYS:
            return cand
    return None


def store_state(root):
    path = os.path.join(root, "store", "index.json")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    rows = data.get("rows") or {}
    dates = []
    for row in rows.values():
        if isinstance(row, dict):
            value = row.get("as_of") or row.get("date")
            if isinstance(value, str) and len(value) == 10:
                dates.append(value)
    return {"rows": len(rows), "as_of_max": max(dates) if dates else None}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    # daily.yml calls this as `publish_guard.py .`, so the root also arrives positionally. Both shapes run the same
    # check; accepting the positional is what stops the build failing on argparse instead of on stale data.
    ap.add_argument("root_path", nargs="?", default=None, help="root, when the caller passes it positionally")
    ap.add_argument("--now", default=None, help="UTC instant, e.g. 2026-12-15T09:08:00Z")
    ap.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME") or "unknown")
    ap.add_argument("--grace-hours", type=int, default=GRACE_HOURS)
    ap.add_argument("--data-steps", default=os.environ.get("PUBLISH_GUARD_DATA_STEPS") or "", help="outcome of the refresh step, when the workflow passes it")
    args = ap.parse_args(argv)
    if args.root_path:
        args.root = args.root_path

    if args.now:
        now = datetime.fromisoformat(args.now.replace("Z", "+00:00"))
    else:
        now = datetime.now(timezone.utc)

    expected = expected_session(now, args.grace_hours)
    try:
        state = store_state(args.root)
    except Exception as exc:
        print("::error::publish guard: store/index.json unreadable (%s)" % exc)
        return 2

    as_of = state["as_of_max"]
    print("publish guard: event=%s now=%s expected_session=%s store_as_of_max=%s rows=%d data_steps=%s"
          % (args.event, now.strftime("%Y-%m-%dT%H:%M:%SZ"), expected, as_of, state["rows"],
             args.data_steps or "not reported"))
    if args.data_steps == "skipped":
        print("::warning::publish guard: this run deployed the tree without running its data steps (event=%s). Nothing "
              "was refreshed, whatever the conclusion says; the store it published is %s." % (args.event, as_of))

    if not as_of:
        print("::error::publish guard: the store carries no session date at all")
        return 1
    if expected and as_of < expected.isoformat():
        print("::error::publish guard: this build published a store whose newest session is %s, but the last session "
              "closed before it ran is %s. A green run that publishes older data than the last completed session is "
              "the silence this check exists for: say which data steps ran, and whether the fetch stopped."
              % (as_of, expected.isoformat()))
        return 1
    print("publish guard: the published store is as new as the last completed session (%s)" % as_of)
    return 0


if __name__ == "__main__":
    sys.exit(main())
