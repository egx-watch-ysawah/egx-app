#!/usr/bin/env python3
"""Tests for scripts/publish_guard.py.

The case that matters: a build that publishes a store older than the last completed session must fail, because that is
the only kind of failure nobody investigates when the run says success.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "scripts", "publish_guard.py")


def build_root(as_of, rows=2):
    root = tempfile.mkdtemp(prefix="pubguard-")
    os.makedirs(os.path.join(root, "store"))
    payload = {"rows": {("C%d" % i): {"as_of": as_of} for i in range(rows)}}
    with open(os.path.join(root, "store", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return root


def run(root, now, event="schedule", extra=None):
    cmd = [sys.executable, SCRIPT, "--root", root, "--now", now, "--event", event]
    if extra:
        cmd += extra
    out = subprocess.run(cmd, capture_output=True, text=True)
    return out.returncode, out.stdout + out.stderr


class PublishGuard(unittest.TestCase):
    def test_morning_redeploy_of_the_previous_close_passes(self):
        # 11:08 Cairo on 15 Dec: the last completed session is 14 Dec, so a store on 14 Dec is current.
        root = build_root("2026-12-14")
        try:
            code, out = run(root, "2026-12-15T09:08:00Z", "workflow_run")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)

    def test_evening_deploy_after_a_missed_close_build_fails(self):
        # 20:00 Cairo on 15 Dec, four hours past the close: a store still on 14 Dec is the silence.
        root = build_root("2026-12-14")
        try:
            code, out = run(root, "2026-12-15T18:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 1, out)
        self.assertIn("2026-12-14", out)
        self.assertIn("2026-12-15", out)

    def test_the_close_builds_own_slot_is_not_required_before_the_grace(self):
        # 15:45 Cairo, the close build has just run: it is not yet a failure for the store to be on yesterday.
        root = build_root("2026-12-14")
        try:
            code, out = run(root, "2026-12-15T13:45:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)

    def test_friday_expects_thursdays_session(self):
        # Friday 18 Dec 2026 is not a trading day, so the expected session is Thursday 17 Dec.
        root = build_root("2026-12-17")
        try:
            code, out = run(root, "2026-12-18T18:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertIn("expected_session=2026-12-17", out)

    def test_skipped_data_steps_are_reported_even_when_the_store_is_current(self):
        root = build_root("2026-12-14")
        try:
            code, out = run(root, "2026-12-15T09:08:00Z", "workflow_run", ["--data-steps", "skipped"])
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertIn("::warning::", out)
        self.assertIn("without running its data steps", out)

    def test_positional_root_is_accepted_the_way_daily_yml_calls_it(self):
        # The build step runs `python3 scripts/publish_guard.py .` and used to die on argparse before it read the store:
        # every build after the step landed went red on a usage error, so nothing deployed. The positional root is the
        # shape the workflow uses, and a stale store passed positionally must still fail.
        root = build_root("2026-12-14")
        try:
            out = subprocess.run([sys.executable, SCRIPT, root, "--now", "2026-12-15T09:08:00Z", "--event", "workflow_run"],
                                 capture_output=True, text=True)
        finally:
            shutil.rmtree(root)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("store_as_of_max=2026-12-14", out.stdout)

        stale = build_root("2026-12-11")
        try:
            out = subprocess.run([sys.executable, SCRIPT, stale, "--now", "2026-12-15T09:08:00Z", "--event", "workflow_run"],
                                 capture_output=True, text=True)
        finally:
            shutil.rmtree(stale)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn("publish guard:", out.stderr or out.stdout)

    def test_missing_store_is_its_own_exit(self):
        root = tempfile.mkdtemp(prefix="pubguard-")
        try:
            code, out = run(root, "2026-12-15T09:08:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 2, out)


def build_root_with_cards(as_of, card_rows, slim_rows=None, slim_session=None):
    """A root whose store is current and whose published card rows carry their own basis dates.

    The store carries a row for every code the card set or the slim names, because a code the store does not carry is a
    coverage gap and is counted apart - the reverse check must not read it as a stale store.
    """
    root = tempfile.mkdtemp(prefix="pubguard-")
    os.makedirs(os.path.join(root, "store"))
    codes = set(card_rows or {}) | set(slim_rows or {})
    with open(os.path.join(root, "store", "index.json"), "w", encoding="utf-8") as fh:
        json.dump({"as_of_max": as_of, "rows": {c: {"date": as_of, "as_of": as_of} for c in sorted(codes)}}, fh)
    os.makedirs(os.path.join(root, "fairvalue"))
    with open(os.path.join(root, "fairvalue", "card_status.json"), "w", encoding="utf-8") as fh:
        json.dump({"computed_for": as_of, "rows": card_rows}, fh)
    slim = {"rows": slim_rows or {}}
    if slim_session:
        slim["session"] = slim_session
    with open(os.path.join(root, "fairvalue", "ranges_slim.json"), "w", encoding="utf-8") as fh:
        json.dump(slim, fh)
    return root


class ReverseCheckIsPerCode(unittest.TestCase):
    """A code that prices off a close older than the session its header carries is withheld, and does not stop the
    publish. Main, 23 December 2026: one code that could not advance may not hold 227 cards that are right."""

    def test_a_behind_code_is_named_with_both_dates_and_the_build_stays_green(self):
        root = build_root_with_cards("2026-12-22", {"CPCI": {"close_date": "2026-12-15", "status": "withhold"}})
        try:
            code, out = run(root, "2026-12-23T07:50:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertIn("CPCI basis=2026-12-15 header=2026-12-22", out)
        self.assertIn("withheld per code rather than stopping the publish", out)
        self.assertNotIn("::warning::", out)

    def test_a_behind_code_the_committed_file_does_not_withhold_is_a_warning(self):
        # The page would print an older close's numbers under a newer session. That is named, and it still does not
        # stop the other cards from publishing.
        root = build_root_with_cards("2026-12-22", {"CPCI": {"close_date": "2026-12-15", "status": "release"}})
        try:
            code, out = run(root, "2026-12-23T07:50:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertIn("::warning::", out)
        self.assertIn("not withheld in the committed card_status.json", out)
        self.assertIn("CPCI", out)

    def test_a_card_on_the_session_is_not_named(self):
        root = build_root_with_cards("2026-12-22", {"CPCI": {"close_date": "2026-12-22", "status": "release"}})
        try:
            code, out = run(root, "2026-12-23T07:50:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("rest on a close older", out)

    def test_a_slim_row_behind_the_session_is_named_even_when_the_card_set_lacks_it(self):
        root = build_root_with_cards("2026-12-22", {},
                                     {"ELSH": {"price_date": "2026-12-17"}}, slim_session="2026-12-22")
        try:
            code, out = run(root, "2026-12-23T07:50:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertIn("ELSH basis=2026-12-17 header=2026-12-22", out)

    def test_the_store_not_advancing_is_still_the_site_wide_refusal(self):
        root = build_root_with_cards("2026-12-14", {"CPCI": {"close_date": "2026-12-15", "status": "withhold"}})
        try:
            code, out = run(root, "2026-12-15T18:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 1, out)
        self.assertIn("2026-12-14", out)
        self.assertIn("2026-12-15", out)


def build_root_ahead(store_as_of, store_dates, card_rows=None, slim_rows=None):
    """A root whose rows can be dated AFTER the store row they were computed from.

    build_root_with_cards dates every store row to the same session, which is the ordinary case and cannot express the
    reverse fault: a row that carries a session the store never published for that code.
    """
    root = tempfile.mkdtemp(prefix="pubguard-")
    os.makedirs(os.path.join(root, "store"))
    # Only the codes given a store date get a store row: a code the store does not carry must stay absent here, or the
    # coverage case cannot be told from the ahead case.
    rows = {c: {"date": d, "as_of": d} for c, d in sorted((store_dates or {}).items())}
    with open(os.path.join(root, "store", "index.json"), "w", encoding="utf-8") as fh:
        json.dump({"as_of_max": store_as_of, "rows": rows}, fh)
    os.makedirs(os.path.join(root, "fairvalue"))
    with open(os.path.join(root, "fairvalue", "card_status.json"), "w", encoding="utf-8") as fh:
        json.dump({"computed_for": store_as_of, "rows": card_rows or {}}, fh)
    with open(os.path.join(root, "fairvalue", "ranges_slim.json"), "w", encoding="utf-8") as fh:
        json.dump({"session": store_as_of, "rows": slim_rows or {}}, fh)
    return root


class ARowTheStoreCannotBackBlocks(unittest.TestCase):
    """A row dated after its own store row is a number the store cannot back. It blocks (main, 23 December 2026).

    The zero that was printed on origin/main on 23 December came from nothing being ahead that day, not from the check
    working: a row ahead printed and the build exited 0 regardless. These pin the exit, not the count.
    """

    def test_a_card_ahead_of_its_own_store_row_fails_the_build(self):
        root = build_root_ahead("2026-12-18", {"CPCI": "2026-12-18"},
                                {"CPCI": {"close_date": "2026-12-22", "status": "release"}})
        try:
            code, out = run(root, "2026-12-18T13:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 1, out)
        self.assertIn("dated AFTER their own store row", out)
        self.assertIn("CPCI", out)
        self.assertIn("::error::", out)

    def test_a_slim_row_ahead_of_its_own_store_row_fails_the_build(self):
        root = build_root_ahead("2026-12-18", {"ELSH": "2026-12-17"},
                                slim_rows={"ELSH": {"price_date": "2026-12-22"}})
        try:
            code, out = run(root, "2026-12-18T13:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 1, out)
        self.assertIn("ELSH", out)
        self.assertIn("own store row=2026-12-17", out)

    def test_a_row_on_its_own_store_row_does_not_block(self):
        # The ordinary case, and today's: every row matches its own store row.
        root = build_root_ahead("2026-12-18", {"CPCI": "2026-12-18"},
                                {"CPCI": {"close_date": "2026-12-18", "status": "release"}},
                                slim_rows={"CPCI": {"price_date": "2026-12-18"}})
        try:
            code, out = run(root, "2026-12-18T13:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("dated AFTER", out)

    def test_a_code_the_store_does_not_carry_is_coverage_not_ahead(self):
        # No store row is a coverage gap, counted apart: it must not read as a row the store cannot back.
        root = build_root_ahead("2026-12-18", {"CPCI": "2026-12-18"},
                                slim_rows={"NEWC": {"price_date": "2026-12-22"}})
        try:
            code, out = run(root, "2026-12-18T13:00:00Z")
        finally:
            shutil.rmtree(root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("dated AFTER", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
