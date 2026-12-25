#!/usr/bin/env python3
"""Tests for the corporate-action mechanism (fairvalue/corporate_actions.json, live_common.ca_factor, live_prices guard path).

The case: ADRI's store reference close is 8 December at 13.78, pre-distribution. The feed prints 10.59, which is 23.2% below
that raw reference, so guard() rejected it every run for six days. Dividing the pre-ex reference by the disclosed factor of
1.3 gives 10.60, the guard accepts 10.59, and the stock prices again.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scripts"))
import live_common as L  # noqa: E402


def build_root(rows):
    root = tempfile.mkdtemp(prefix="ca-")
    os.makedirs(os.path.join(root, "fairvalue"))
    with open(os.path.join(root, "fairvalue", "corporate_actions.json"), "w", encoding="utf-8") as fh:
        json.dump({"schema": 1, "rows": rows}, fh, ensure_ascii=False)
    return root


class CorporateActions(unittest.TestCase):
    def test_the_shipped_adri_row_is_readable_and_grounded(self):
        rows = L.corporate_actions(HERE)
        self.assertIn("ADRI", rows)
        adri = rows["ADRI"]
        self.assertEqual(adri["ex_date"], "2026-12-09")
        self.assertEqual(adri["factor"], 1.3)
        self.assertIn("21,081,102", adri["disclosure"])
        self.assertTrue(adri.get("volume_adjusted"))

    def test_a_pre_ex_reference_is_restated_and_the_guard_accepts_the_real_price(self):
        adri = L.corporate_actions(HERE)["ADRI"]
        ref_before = 13.78
        factor = L.ca_factor(adri, "2026-12-08")
        self.assertEqual(factor, 1.3)
        ref = ref_before / factor
        self.assertAlmostEqual(ref, 10.6, places=4)
        # before the fix this was 'bad' and the stock was rejected
        self.assertEqual(L.guard(10.59, None, ref_before), "bad")
        self.assertEqual(L.guard(10.59, None, ref), "ok")

    def test_a_bar_on_or_after_the_ex_date_is_not_restated(self):
        adri = L.corporate_actions(HERE)["ADRI"]
        self.assertEqual(L.ca_factor(adri, "2026-12-09"), 1.0)
        self.assertEqual(L.ca_factor(adri, "2026-12-15"), 1.0)

    def test_a_restated_store_is_not_restated_twice(self):
        # After scripts/corporate_action_restate.py has run, the store's last close is already 10.60 and the guard must not
        # divide again: restating twice is the same error as not restating, in the other direction.
        adri = L.corporate_actions(HERE)["ADRI"]
        self.assertEqual(L.ca_factor(adri, "2026-12-08", {"2026-12-09"}), 1.0)
        self.assertEqual(L.ca_factor(adri, "2026-12-08"), 1.3)

    def test_the_shipped_adri_store_is_marked_restated(self):
        marked = L.restated_codes(HERE)
        self.assertIn("ADRI", marked)
        self.assertIn("2026-12-09", marked["ADRI"])

    def test_a_row_without_a_usable_factor_changes_nothing(self):
        self.assertEqual(L.ca_factor({"ex_date": "2026-12-09"}, "2026-12-08"), 1.0)
        self.assertEqual(L.ca_factor({"factor": 1.3}, "2026-12-08"), 1.0)
        self.assertEqual(L.ca_factor({"ex_date": "2026-12-09", "factor": 0}, "2026-12-08"), 1.0)
        self.assertEqual(L.ca_factor(None, "2026-12-08"), 1.0)

    def test_a_missing_file_is_not_an_error(self):
        root = tempfile.mkdtemp(prefix="ca-")
        try:
            self.assertEqual(L.corporate_actions(root), {})
        finally:
            shutil.rmtree(root)

    def test_a_code_with_no_row_is_untouched(self):
        root = build_root({"ADRI": L.corporate_actions(HERE)["ADRI"]})
        try:
            rows = L.corporate_actions(root)
            self.assertNotIn("MPRC", rows)
            self.assertEqual(L.ca_factor(rows.get("MPRC"), "2026-12-08"), 1.0)
        finally:
            shutil.rmtree(root)

    def test_easb_is_the_free_share_disclosure_of_2_december(self):
        # EASB's gap begins at its ex-date: the store ends 16 December and the 17th is the ex-date of a 1-for-4
        # free-share distribution. The row exists because the disclosure exists (EGX news-search, secId 4, 2 Dec 2026),
        # not because the price fell, and the factor is the ratio the disclosure prints.
        row = L.corporate_actions(HERE)["EASB"]
        self.assertEqual(row["ex_date"], "2026-12-17")
        self.assertEqual(row["factor"], 1.25)
        self.assertEqual(row["kind"], "free_shares")
        self.assertEqual(row["last_entitlement"], "2026-12-16")
        self.assertEqual(L.ca_factor(row, "2026-12-16"), 1.25)   # a bar before the ex-date is in old shares
        self.assertEqual(L.ca_factor(row, "2026-12-17"), 1.0)    # on the ex-date it is already post-action
        # 5.47 pre-ex / 1.25 = 4.376, against the 4.18 the fetch returned: -4.5%, not the -23.6% the repair refused
        self.assertLess(abs(4.18 / (5.47 / 1.25) - 1), 0.12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
