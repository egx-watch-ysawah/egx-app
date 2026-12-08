#!/usr/bin/env python3
"""Name every store row that is more than one session behind the newest row.

A store row freezes silently: store_extend_session.py refuses it when the fetch
disagrees with the stored close, records the refusal in
store/session_extend_report.json, and the row then looks normal on the page with
an old as_of. This check turns that into something a person can act on: the code,
how many sessions behind it is, and the reason the extend run gave, in the
extend run's own words.

Sessions are taken from the store itself (the last bar dates of the fullest
current rows), so holidays and half-days need no external calendar.

Exit status is always 0: a stale row is a data fact to report, not a reason to
block a deploy. The workflow that runs this opens or updates one issue instead.
"""

import argparse
import json
import os
import sys

MAX_SESSIONS = 12


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def manifest_rows(store_dir):
    data = load_json(os.path.join(store_dir, "manifest.json"))
    rows = data if isinstance(data, list) else data.get("rows") or []
    return [r for r in rows if isinstance(r, dict) and r.get("code")]


def bar_dates(store_dir, code):
    path = os.path.join(store_dir, f"{code}.json")
    if not os.path.exists(path):
        return []
    try:
        data = load_json(path)
    except (ValueError, OSError):
        return []
    out = []
    for bar in data.get("bars") or []:
        if isinstance(bar, list) and bar and isinstance(bar[0], str):
            out.append(bar[0])
    return out


def reference_sessions(store_dir, rows, newest_as_of):
    """The most recent trading sessions, read from the fullest rows at the newest date."""
    candidates = sorted(
        (r for r in rows if r.get("as_of") == newest_as_of and (r.get("bars") or 0) > 0),
        key=lambda r: r.get("bars") or 0,
        reverse=True,
    )
    dates = set()
    for row in candidates[:3]:
        dates.update(bar_dates(store_dir, row["code"]))
        if len(dates) >= MAX_SESSIONS + 2:
            break
    return sorted(dates)[-MAX_SESSIONS:]


def extend_reasons(store_dir):
    path = os.path.join(store_dir, "session_extend_report.json")
    if not os.path.exists(path):
        return {}, None
    try:
        report = load_json(path)
    except (ValueError, OSError):
        return {}, None
    excluded = report.get("excluded") or {}
    if not isinstance(excluded, dict):
        excluded = {}
    return excluded, report.get("date")


def build_report(store_dir):
    rows = manifest_rows(store_dir)
    dated = [r for r in rows if r.get("as_of")]
    empty = [r for r in rows if not r.get("as_of")]

    if not dated:
        return {
            "newest_session": None,
            "sessions": [],
            "checked": 0,
            "empty": len(empty),
            "behind": [],
            "report_date": None,
        }

    newest = max(r["as_of"] for r in dated)
    sessions = reference_sessions(store_dir, rows, newest)
    excluded, report_date = extend_reasons(store_dir)

    behind = []
    for row in dated:
        as_of = row["as_of"]
        later = [s for s in sessions if s > as_of]
        if len(later) < 2:
            continue
        code = row["code"]
        reason = excluded.get(code)
        behind.append(
            {
                "code": code,
                "name": row.get("name") or code,
                "as_of": as_of,
                "sessions_behind": len(later),
                "newest_missed": later[-1],
                "reason": reason,
                "reason_source": "extend run refused it" if reason else "no reason recorded",
                "status": row.get("status"),
                "bars": row.get("bars"),
            }
        )

    behind.sort(key=lambda r: (-r["sessions_behind"], r["code"]))
    return {
        "newest_session": newest,
        "sessions": sessions,
        "checked": len(dated),
        "empty": len(empty),
        "behind": behind,
        "report_date": report_date,
    }


def markdown(result):
    newest = result["newest_session"]
    behind = result["behind"]
    lines = []
    if not behind:
        lines.append(
            f"Every one of the {result['checked']} rows with bars is at most one session behind "
            f"the newest session, {newest}."
        )
    else:
        silent = [r for r in behind if not r["reason"]]
        lines.append(
            f"{len(behind)} store row(s) are more than one session behind {newest}. "
            f"{len(behind) - len(silent)} carry a reason from the extend run, "
            f"{len(silent)} carry none."
        )
        lines.append("")
        lines.append("| code | as_of | sessions behind | why the row stopped |")
        lines.append("| --- | --- | --- | --- |")
        for r in behind:
            why = r["reason"] if r["reason"] else "no reason recorded in store/session_extend_report.json"
            lines.append(f"| {r['code']} | {r['as_of']} | {r['sessions_behind']} | {why} |")
        if silent:
            lines.append("")
            lines.append(
                "Rows with no recorded reason are the ones to look at first: the extend run did not "
                "refuse them, so something else stopped them and nothing said so."
            )
    lines.append("")
    if result["report_date"]:
        lines.append(
            f"Reasons come from store/session_extend_report.json, which covers the extend run for "
            f"{result['report_date']}."
        )
        if result["report_date"] != newest:
            lines.append(
                "That run is older than the newest session, so a missing reason may only mean the "
                "row has not been through an extend run since it stopped."
            )
    if result["empty"]:
        lines.append("")
        lines.append(
            f"{result['empty']} row(s) in the manifest carry no bars at all and are left out of this count; "
            "they are a different question from a row that stopped updating."
        )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store-dir", default="store")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args()

    result = build_report(args.store_dir)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
