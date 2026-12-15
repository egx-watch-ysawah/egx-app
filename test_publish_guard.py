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


if __name__ == "__main__":
    unittest.main(verbosity=2)
