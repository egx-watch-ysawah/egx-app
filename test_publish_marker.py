#!/usr/bin/env python3
"""Tests for scripts/publish_marker.py.

The two cases that matter, and they are the two halves of 24 December 2026: a data set committed as publishable must be
able to publish whatever the run's conclusion says, and a store that no data check blessed must not publish even though
it is on main and its own session is the newest one there.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "scripts", "publish_marker.py")


def build_root(as_of, rows=None, marker=None, marker_text=None, checked=True):
    root = tempfile.mkdtemp(prefix="pubmarker-")
    os.makedirs(os.path.join(root, "store"))
    payload = {"rows": rows if rows is not None else {"C%d" % i: {"as_of": as_of} for i in range(2)}}
    with open(os.path.join(root, "store", "index.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    if marker is not None or marker_text is not None:
        os.makedirs(os.path.join(root, "fairvalue"))
        with open(os.path.join(root, "fairvalue", "data_publish.json"), "w", encoding="utf-8") as fh:
            fh.write(marker_text if marker_text is not None else json.dumps({"session": marker, "checked": checked}))
    return root


def run(root, *args):
    proc = subprocess.run([sys.executable, SCRIPT, "--root", root] + list(args),
                          capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


class PublishMarker(unittest.TestCase):
    def test_a_data_set_committed_as_publishable_may_publish(self):
        rc, out = run(build_root("2026-12-24", marker="2026-12-24"), "--check")
        self.assertEqual(rc, 0, out)
        self.assertIn("2026-12-24", out)

    def test_a_store_ahead_of_its_marker_may_not_publish(self):
        # The 2b shape: the store's newest session is the 24th and the last blessed data set is the 21st.
        rc, out = run(build_root("2026-12-24", marker="2026-12-21"), "--check")
        self.assertEqual(rc, 1, out)
        self.assertIn("2026-12-24", out)
        self.assertIn("2026-12-21", out)

    def test_a_missing_marker_may_not_publish(self):
        rc, out = run(build_root("2026-12-24"), "--check")
        self.assertEqual(rc, 1, out)
        self.assertIn("missing", out)

    def test_one_advanced_row_is_enough_to_refuse(self):
        rows = {"A": {"as_of": "2026-12-21"}, "B": {"as_of": "2026-12-24"}}
        rc, out = run(build_root(None, rows=rows, marker="2026-12-21"), "--check")
        self.assertEqual(rc, 1, out)

    def test_a_marker_naming_no_session_may_not_publish(self):
        rc, out = run(build_root("2026-12-24", marker_text=json.dumps({"writer": "close-build step 6b"})), "--check")
        self.assertEqual(rc, 1, out)

    def test_an_unreadable_marker_is_not_a_verdict(self):
        rc, out = run(build_root("2026-12-24", marker_text="{not json"), "--check")
        self.assertEqual(rc, 2, out)

    def test_an_unreadable_store_is_not_a_verdict(self):
        root = tempfile.mkdtemp(prefix="pubmarker-")
        rc, out = run(root, "--check")
        self.assertEqual(rc, 2, out)

    def test_write_is_deterministic_so_a_quiet_night_commits_nothing(self):
        root = build_root("2026-12-24")
        rc, out = run(root, "--write", "2026-12-24")
        self.assertEqual(rc, 0, out)
        path = os.path.join(root, "fairvalue", "data_publish.json")
        with open(path, "rb") as fh:
            first = fh.read()
        rc, out = run(root, "--write", "2026-12-24")
        self.assertEqual(rc, 0, out)
        self.assertIn("unchanged", out)
        with open(path, "rb") as fh:
            self.assertEqual(first, fh.read())

    def test_a_backfill_leaves_the_newer_blessing_alone(self):
        # close-build can be dispatched with a past session while the store's top row is newer. That run checked the
        # older session, so it must not overwrite the blessing the newer one already has: a marker moved back to the
        # 21st would refuse every deploy until the next normal night.
        root = build_root("2026-12-24", marker="2026-12-24")
        path = os.path.join(root, "fairvalue", "data_publish.json")
        with open(path, "rb") as fh:
            before = fh.read()
        rc, out = run(root, "--write", "2026-12-21")
        self.assertEqual(rc, 0, out)
        self.assertIn("left", out)
        with open(path, "rb") as fh:
            self.assertEqual(before, fh.read())
        self.assertEqual(run(root, "--check")[0], 0)

    def test_a_run_whose_session_the_store_has_not_reached_blesses_nothing(self):
        # A store that did not advance for the session the run checked cannot be blessed for it: the marker names the
        # session the store is on (the 21st) and not the one the run asked about (the 24th), so the tree publishes at the
        # 21st or not at all - refusing a stale store is publish_guard's decision, not this gate's.
        root = build_root("2026-12-21", marker="2026-12-21")
        rc, out = run(root, "--write", "2026-12-24")
        self.assertEqual(rc, 0, out)
        self.assertIn("left", out)
        with open(os.path.join(root, "fairvalue", "data_publish.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["session"], "2026-12-21")
        self.assertEqual(run(root, "--check")[0], 0)

    def test_a_store_committed_but_not_checked_may_not_publish(self):
        # The 2b shape in the tree's own words: the store's session is named, and no step 6 has passed for it.
        rc, out = run(build_root("2026-12-24", marker="2026-12-24", checked=False), "--check")
        self.assertEqual(rc, 1, out)
        self.assertIn("committed, not checked", out)

    def test_the_checked_write_upgrades_the_store_only_marker(self):
        root = build_root("2026-12-24")
        self.assertEqual(run(root, "--write", "2026-12-24", "--store-only")[0], 0)
        self.assertEqual(run(root, "--check")[0], 1)
        self.assertEqual(run(root, "--write", "2026-12-24", "--checked")[0], 0)
        self.assertEqual(run(root, "--check")[0], 0)

    def test_a_store_only_write_never_takes_back_a_blessing(self):
        root = build_root("2026-12-24", marker="2026-12-24")
        rc, out = run(root, "--write", "2026-12-24", "--store-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("already blessed", out)
        self.assertEqual(run(root, "--check")[0], 0)

    def test_write_then_check_publishes(self):
        root = build_root("2026-12-24")
        self.assertEqual(run(root, "--write", "2026-12-24")[0], 0)
        rc, out = run(root, "--check")
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
