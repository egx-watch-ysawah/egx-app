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


def _iter_rows(rows):
    """Both files carry `rows` as an object keyed by code; accept a list too so a shape change reports instead of crashing."""
    if isinstance(rows, dict):
        return [(code, row) for code, row in rows.items() if isinstance(row, dict)]
    if isinstance(rows, list):
        return [(str((row or {}).get("code") or i), row) for i, row in enumerate(rows) if isinstance(row, dict)]
    return []


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _row_date(value):
    return value if isinstance(value, str) and len(value) == 10 else None


def store_row_dates(root):
    """Each code's own store row date. This is the price date the page prints (`t.date`, "الأسعار إقفال ...")."""
    data = _read_json(os.path.join(root, "store", "index.json")) or {}
    dates = {}
    for code, row in _iter_rows(data.get("rows") or {}):
        dates[code] = _row_date(row.get("date")) or _row_date(row.get("as_of"))
    return dates


def _compare(dates, store_dates, verbose=False, limit=8):
    """Compare every row to its OWN code's store row, never to the market maximum.

    The market maximum is a context metric: it says what the newest session in the store is, not whether any single
    card is behind the store row it reads. A card sitting on an older session because its own store row is older is a
    match, not a lag.
    """
    out = {"rows": len(dates), "dated": 0, "match": 0, "lagging": [], "ahead": [], "no_row_date": [], "no_store_row": []}
    for code, date in dates:
        if not date:
            out["no_row_date"].append(code)
            continue
        out["dated"] += 1
        own = store_dates.get(code)
        if not own:
            out["no_store_row"].append(code)
        elif date < own:
            out["lagging"].append((code, date, own))
        elif date > own:
            out["ahead"].append((code, date, own))
        else:
            out["match"] += 1
    if not verbose:
        out["lagging"] = [(code, date, own) for code, date, own in out["lagging"]]
    out["lagging"].sort(key=lambda item: item[1])
    out["ahead"].sort(key=lambda item: item[1], reverse=True)
    out["limit"] = limit
    return out


def _line(name, tally, file_date, file_key, store_as_of, verbose):
    text = ("%s: file_date=%s%s rows=%d dated=%d matches_own_store_row=%d lags_own_store_row=%d "
            "ahead_of_own_store_row=%d no_row_date=%d no_store_row=%d"
            % (name, file_date or "none", (" (%s)" % file_key) if file_date else "", tally["rows"], tally["dated"],
               tally["match"], len(tally["lagging"]), len(tally["ahead"]),
               len(tally["no_row_date"]), len(tally["no_store_row"])))
    if verbose:
        if tally["lagging"]:
            text += " | lagging: " + ", ".join("%s card=%s store=%s" % item for item in tally["lagging"][:tally["limit"]])
        if tally["ahead"]:
            text += " | ahead: " + ", ".join("%s card=%s store=%s" % item for item in tally["ahead"][:tally["limit"]])
        if tally["no_store_row"]:
            text += " | no store row: " + ", ".join(sorted(tally["no_store_row"])[:tally["limit"]])
    return text


def reverse_staleness(root, store_as_of, stream=sys.stdout, verbose=False, summary_path=None):
    """Report-only: is any card behind the store row it reads?

    publish_guard answers one direction: a store older than the last completed session fails the build. A store NEWER
    than the analysis that reads it is the same silence the other way round - on 15 December a store dated 15 December
    was nearly published over cards computed for 14 December, and nothing in the file would have said so.

    Scope is per code and per field. card_status.json dates its rows with `close_date` and its file with
    `computed_for`; ranges_slim.json has no file-level date and row dates that legitimately differ from the market
    maximum (a row keeps its own price date until it is repriced). Each card row is therefore compared to ITS OWN
    code's store row date - the date the page prints next to the price - and the market maximum is printed as context
    only. Rows that carry no date and rows whose code has no store row are counted separately, never dropped.

    Nothing here changes the exit code. Output is counts by default: this runs in a public repository, so naming the
    lagging codes is behind verbose and writing to the step summary is off unless a path is passed explicitly.
    """
    store_dates = store_row_dates(root)
    lines = []
    context = ("context only, not a lag: market store_as_of_max=%s, store rows older than it=%d, store rows with no date=%d"
               % (store_as_of, sum(1 for d in store_dates.values() if d and store_as_of and d < store_as_of),
                  sum(1 for d in store_dates.values() if not d)))
    if not store_as_of:
        lines.append("store carries no session date, so no comparison is possible; rows were not counted")
        lines.append(context)
    else:
        cs = _read_json(os.path.join(root, "fairvalue", "card_status.json"))
        if isinstance(cs, dict):
            file_date = _row_date(cs.get("computed_for")) or _row_date(cs.get("as_of"))
            file_key = "computed_for" if _row_date(cs.get("computed_for")) else "as_of"
            tally = _compare([(code, _row_date(row.get("close_date"))) for code, row in _iter_rows(cs.get("rows") or {})],
                             store_dates, verbose)
            lines.append(_line("card_status", tally, file_date, file_key, store_as_of, verbose))
        else:
            lines.append("card_status: unreadable at %s" % os.path.join(root, "fairvalue", "card_status.json"))
        rs = _read_json(os.path.join(root, "fairvalue", "ranges_slim.json"))
        if isinstance(rs, dict):
            tally = _compare([(code, _row_date(row.get("price_date"))) for code, row in _iter_rows(rs.get("rows") or {})],
                             store_dates, verbose)
            lines.append(_line("ranges_slim", tally, None, None, store_as_of, verbose))
        else:
            lines.append("ranges_slim: unreadable at %s" % os.path.join(root, "fairvalue", "ranges_slim.json"))
        lines.append(context)

    for line in lines:
        print("publish guard (report only, store_as_of_max=%s): %s" % (store_as_of, line), file=stream)
    if summary_path:
        try:
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write("\n**publish guard - store ahead of analysis (report only, store_as_of_max=%s)**\n\n" % store_as_of)
                for line in lines:
                    fh.write("- %s\n" % line)
        except Exception:
            pass
    return lines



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
    # The reverse check is report-only and its output lands in a public repository's Actions log. Counts are the
    # default; naming the codes, and writing to the step summary, are opt-in so nobody widens the audience by accident.
    ap.add_argument("--reverse-verbose", action="store_true", help="name the lagging codes (public log) instead of counts only")
    ap.add_argument("--reverse-summary", default=None, help="path to append the reverse report to, e.g. $GITHUB_STEP_SUMMARY; off by default")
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
    reverse_staleness(args.root, as_of, verbose=args.reverse_verbose, summary_path=args.reverse_summary)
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
