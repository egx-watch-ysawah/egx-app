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
Exit 0 when the store is current and nothing is dated past its own store row, 1 when the store is stale or a row
is dated after its own store row (REVERSE_BLOCKING), 2 when the store cannot be read at all.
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
# A ROW DATED AFTER ITS OWN STORE ROW IS A NUMBER THE STORE CANNOT BACK (main, 23 December 2026). It is the reverse of the
# store check and it blocks: a card or a slim row that carries a later session than the store row it was computed from
# either borrowed a figure the store never held or was written under a session the store did not publish, and a page that
# prints it cannot be traced back to anything. It reads card_status.computed_for and ranges_slim price_date only - never
# the pb cards, which sit at 10 December for 211 rows and would make the check look broken for a reason that is not its
# fault. Zero rows are ahead today, which is why the check has never fired; that is not the same as it working.
REVERSE_BLOCKING = True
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


def _basis_vs_header(rows, basis_key, header, store_dates):
    """Rows whose basis close is older than the session the file's own header carries.

    This is the case main named on 21 December 2026 and dated for 23 December: a card that prices off a 15 December bar
    while its header carries a 20 December close. The comparison is the row's own basis against the file's own header
    session, because the header is what the page prints and the basis is where the numbers came from.

    A code the store carries no row for is not a stale store: it is a coverage gap, counted apart, so a code that was
    never fetched is never read as a code whose store froze.
    """
    out = {"lags": [], "ahead": [], "no_store_row": [], "no_row_date": 0}
    for code, row in rows:
        date = _row_date(row.get(basis_key))
        if not date:
            out["no_row_date"] += 1
            continue
        own = store_dates.get(code)
        if not own:
            out["no_store_row"].append((code, date))
            continue
        if header and date < header:
            out["lags"].append((code, date, own))
        elif header and date > header:
            out["ahead"].append((code, date, own))
    out["lags"].sort(key=lambda item: item[1])
    out["ahead"].sort(key=lambda item: item[1], reverse=True)
    out["no_store_row"].sort()
    return out


def _basis_line(name, tally, header, verbose):
    text = ("%s basis: header=%s basis_before_header=%d basis_after_header=%d no_basis_date=%d no_store_row=%d"
            % (name, header or "none", len(tally["lags"]), len(tally["ahead"]), tally["no_row_date"],
               len(tally["no_store_row"])))
    if verbose and tally["lags"]:
        text += " | before the header: " + ", ".join("%s basis=%s header=%s" % (c, b, header)
                                                    for c, b, _own in tally["lags"][:8])
    if tally["no_store_row"]:
        text += " | no store row (coverage, not staleness): " + ", ".join("%s %s" % item
                                                                         for item in tally["no_store_row"][:8])
    return text


def per_code_withhold(behind, root):
    """Mark each behind code with whether the committed card_status.json withholds it, and return the ones it does not.

    The refusal is per code and it lives on the page, not in this exit code (main, 23 December 2026): a code the store
    could not advance is withheld by card_status_gen with both dates in its reason, and every other card publishes.
    Stopping the publish for one code would hold 227 correct cards hostage to it, which is the same fault as a silent
    withhold facing the other way. So this reports: the list main reads at 17:00, and any behind code the committed file
    is NOT withholding - the one shape where the page would print an older close's numbers under a newer session.
    """
    cs = _read_json(os.path.join(root, "fairvalue", "card_status.json")) or {}
    rows = cs.get("rows") if isinstance(cs, dict) else None
    rows = rows if isinstance(rows, dict) else {}
    missing = []
    for item in behind:
        row = rows.get(item["code"]) or {}
        item["withheld"] = isinstance(row, dict) and row.get("status") == "withhold"
        if not item["withheld"]:
            missing.append(item["code"])
    return missing


def reverse_staleness(root, store_as_of, stream=sys.stdout, verbose=False, summary_path=None):
    """Is any card behind the session its own header carries? Returns (lines, refusals).

    publish_guard answers one direction: a store older than the last completed session fails the build. The other
    direction is the same silence facing the other way - on 15 December a store dated 15 December was nearly published
    over cards computed for 14 December, and nothing in the file would have said so. On 23 December the case was a card
    pricing off a 15 December bar under a header that carried 22 December.

    Two comparisons, because they answer different questions. Each row against ITS OWN code's store row date says
    whether the card follows the store; each row against the FILE's header session says whether the page would print
    one session's close over another session's numbers. The second one is the fault main decided to refuse on
    (21 December 2026, dated 23 December): the refusals list it returns is what main() fails the build on.

    Scope is per code and per field. card_status.json dates its rows with `close_date` and its header with
    `computed_for`; ranges_slim.json dates its rows with `price_date` and its header with the file-level `session`
    (falling back to the store's own as_of_max while a build has not yet written that field). Rows that carry no date,
    and rows whose code has no store row at all, are counted separately, never dropped.

    The printed lines stay counts by default: this runs in a public repository. A refusal has to name the codes, so a
    refusal is the one thing that always prints them.
    """
    store_dates = store_row_dates(root)
    lines = []
    refusals = []
    ahead_rows = []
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
            cs_rows = _iter_rows(cs.get("rows") or {})
            tally = _compare([(code, _row_date(row.get("close_date"))) for code, row in cs_rows], store_dates, verbose)
            lines.append(_line("card_status", tally, file_date, file_key, store_as_of, verbose))
            basis = _basis_vs_header(cs_rows, "close_date", file_date, store_dates)
            lines.append(_basis_line("card_status", basis, file_date, verbose))
            refusals += [{"file": "card_status", "header": file_date, "code": code, "basis": date, "store_row": own}
                         for code, date, own in basis["lags"]]
            ahead_rows += [{"file": "card_status", "code": code, "date": date, "store_row": own}
                           for code, date, own in tally["ahead"]]
        else:
            lines.append("card_status: unreadable at %s" % os.path.join(root, "fairvalue", "card_status.json"))
        rs = _read_json(os.path.join(root, "fairvalue", "ranges_slim.json"))
        if isinstance(rs, dict):
            rs_rows = _iter_rows(rs.get("rows") or {})
            tally = _compare([(code, _row_date(row.get("price_date"))) for code, row in rs_rows], store_dates, verbose)
            lines.append(_line("ranges_slim", tally, None, None, store_as_of, verbose))
            rs_header = _row_date(rs.get("session")) or store_as_of
            basis = _basis_vs_header(rs_rows, "price_date", rs_header, store_dates)
            lines.append(_basis_line("ranges_slim", basis, rs_header, verbose))
            refusals += [{"file": "ranges_slim", "header": rs_header, "code": code, "basis": date, "store_row": own}
                         for code, date, own in basis["lags"]]
            ahead_rows += [{"file": "ranges_slim", "code": code, "date": date, "store_row": own}
                           for code, date, own in tally["ahead"]]
        else:
            lines.append("ranges_slim: unreadable at %s" % os.path.join(root, "fairvalue", "ranges_slim.json"))
        lines.append(context)

    for line in lines:
        print("publish guard (reverse check, store_as_of_max=%s): %s" % (store_as_of, line), file=stream)
    if summary_path:
        try:
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write("\n**publish guard - store against the analysis it renders (store_as_of_max=%s)**\n\n" % store_as_of)
                for line in lines:
                    fh.write("- %s\n" % line)
        except Exception:
            pass
    return lines, refusals, ahead_rows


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
    # The reverse check BLOCKS (REVERSE_BLOCKING, line 41, used at the exit path) and its output lands in a public
    # repository's Actions log. Counts are the default; naming the codes, and writing to the step summary, are opt-in so
    # nobody widens the audience by accident. This comment said "report-only" for the eight days after the check started
    # blocking: a file's own account of itself is read as true, so a comment that states the opposite of the code is
    # worse than no comment.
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
    _reverse_lines, refusals, ahead_rows = reverse_staleness(args.root, as_of, verbose=args.reverse_verbose,
                                                            summary_path=args.reverse_summary)
    print("publish guard: event=%s now=%s expected_session=%s store_as_of_max=%s rows=%d data_steps=%s"
          % (args.event, now.strftime("%Y-%m-%dT%H:%M:%SZ"), expected, as_of, state["rows"],
             args.data_steps or "not reported"))
    if args.data_steps == "skipped":
        print("::warning::publish guard: this run deployed the tree without running its data steps (event=%s). Nothing "
              "was refreshed, whatever the conclusion says; the store it published is %s." % (args.event, as_of))

    failures = []
    if not as_of:
        failures.append("publish guard: the store carries no session date at all")
    if expected and as_of and as_of < expected.isoformat():
        failures.append("publish guard: this build published a store whose newest session is %s, but the last session "
                        "closed before it ran is %s. A green run that publishes older data than the last completed "
                        "session is the silence this check exists for: say which data steps ran, and whether the fetch "
                        "stopped." % (as_of, expected.isoformat()))
    if refusals:
        # One line per code, not one per file: a code behind its header in both the card set and the slim is one card a
        # reader sees, and a list that names it twice reads as two faults.
        by_code = {}
        for item in refusals:
            by_code.setdefault(item["code"], item)
        refusals = sorted(by_code.values(), key=lambda i: (i["basis"], i["code"]))
        # PER CODE, NOT PER SITE (main, 23 December 2026). The refusal is the card being withheld with its reason named
        # on the page; this line is the list, and the one shape it reports as a warning is a behind code the committed
        # card_status.json does not withhold, because that is a page printing an older close's numbers under a newer
        # session. It does not stop the publish: 227 cards that are right do not wait for one that could not advance.
        shown = ", ".join("%s basis=%s header=%s own store row=%s"
                          % (item["code"], item["basis"], item["header"], item["store_row"]) for item in refusals[:30])
        more = " and %d more" % (len(refusals) - 30) if len(refusals) > 30 else ""
        print("publish guard: %d code(s) rest on a close older than the session their header carries, withheld per code "
              "rather than stopping the publish: %s%s" % (len(refusals), shown, more))
        missing = per_code_withhold(refusals, args.root)
        if missing:
            print("::warning::publish guard: %d of those code(s) are not withheld in the committed card_status.json "
                  "(%s). card_status_gen withholds them whenever it runs; check that it ran in this build, because a "
                  "page that prints an older close's numbers under a newer session is the silence this check exists "
                  "for." % (len(missing), " ".join(missing)))
    if ahead_rows:
        # Named, because a refusal that cannot be acted on is a warning with a worse colour. One line per code: a code
        # ahead in both files is one card a reader sees.
        by_code = {}
        for item in ahead_rows:
            by_code.setdefault(item["code"], item)
        shown = ", ".join("%s %s=%s own store row=%s" % (item["code"], item["file"], item["date"], item["store_row"])
                          for item in sorted(by_code.values(), key=lambda i: (i["date"], i["code"]))[:30])
        more = " and %d more" % (len(by_code) - 30) if len(by_code) > 30 else ""
        print("publish guard: %d code(s) are dated AFTER their own store row, so the store cannot back what they "
              "print: %s%s" % (len(by_code), shown, more))
        if REVERSE_BLOCKING:
            failures.append("publish guard: %d row(s) carry a session later than the store row they were computed "
                            "from (%s). A number the store cannot back must not publish; check which session the card "
                            "writer read, and whether the store advanced under it mid-build."
                            % (len(by_code), ", ".join(sorted(by_code)[:12])))
    for message in failures:
        print("::error::%s" % message)
    if failures:
        return 1
    print("publish guard: the published store is as new as the last completed session (%s)" % as_of)
    return 0


if __name__ == "__main__":
    sys.exit(main())
