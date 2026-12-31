#!/usr/bin/env python3
"""Tests for scripts/card_number_basis_check.py.

The case that matters is MPRC's: a book value per share printed inside a sentence
with no field anywhere in the card carrying it, so the card cannot account for the
figure a reader sees. The check must flag that, must flag the same number when it
hides as a slot parameter (`{x_vs:2:21.75}`), and must not flag a number the card
does carry, including a rounded rendering of it.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "scripts", "card_number_basis_check.py")


def build_root(card, lines):
    root = tempfile.mkdtemp(prefix="cardbasis-")
    os.makedirs(os.path.join(root, "fairvalue"))
    os.makedirs(os.path.join(root, "studies_rest", "studies_rest", "pb"))
    templates = {"rows": {"TEST": {"fields": {"lines_ar": lines}}}}
    with open(os.path.join(root, "fairvalue", "card_templates.json"), "w", encoding="utf-8") as fh:
        json.dump(templates, fh, ensure_ascii=False)
    with open(os.path.join(root, "studies_rest", "studies_rest", "pb", "TEST.json"), "w", encoding="utf-8") as fh:
        json.dump(card, fh, ensure_ascii=False)
    return root


class CardNumberBasisCheck(unittest.TestCase):
    def run_check(self, root):
        out = subprocess.run([sys.executable, SCRIPT, root, "--json"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_unsupported_literal_is_flagged(self):
        # MPRC's shape: 21.75 printed, nothing in the card carrying it.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}, "eps": {"base": 3.5936}}
        root = build_root(card, ["السعر حوالي 1.79 مرة القيمة الدفترية للسهم 21.75."])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        flagged = {f["literal"] for f in result["findings"]}
        self.assertIn("21.75", flagged, result["findings"])
        self.assertIn("1.79", flagged, result["findings"])

    def test_slot_parameter_is_flagged(self):
        # The same number hidden as a slot default, which is how it shipped.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}}
        root = build_root(card, ["السعر حوالي {x_vs:2:21.75} مرة القيمة الدفترية للسهم 21.75."])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertIn("21.75", {f["literal"] for f in result["findings"]})

    def test_a_scale_change_is_not_truncation(self):
        # main's boundary: a carried 12,970,000,000 printed as 12,970 is a mismatch by
        # three orders of magnitude, not a shorter rendering of the same figure.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}, "profit": 12970000000}
        root = build_root(card, ["الأرباح 12,970 مليون جنيه."])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertIn("12,970", {f["literal"] for f in result["findings"]}, result["findings"])

    def test_truncation_across_decimals_is_supported(self):
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}, "profit_m": 15.481901}
        root = build_root(card, ["صافي الربح 15.481 مليون جنيه."])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertEqual(result["findings"], [], result["findings"])

    def test_format_spec_is_not_a_literal(self):
        # {price:3} prints the card's own price at three decimals; the 3 is a
        # format spec, not a figure, and must not be flagged.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}}
        root = build_root(card, ["السعر {price:3} والنطاق 32.0 إلى 71.9."])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertEqual(result["findings"], [], result["findings"])

    def test_carried_value_passes_including_a_rounded_one(self):
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}, "eps": {"base": 3.5936},
                "multiples": {"low": 8.9, "base": 13.7, "high": 20.0}}
        root = build_root(card, [
            "النطاق 32.0 إلى 71.9 بمكرر 13.7.",
            "ربح السهم 3.59 محوّل لسنة كاملة.",
        ])
        try:
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertEqual(result["findings"], [], result["findings"])

    def test_row_date_does_not_support_a_printed_figure(self):
        # Every row of card_templates.json carries written_for since 30 December 2026. "2026-12-30" is provenance, not
        # a figure the card carries: read as three numbers it would let a card print 12, 30 or 2026 with no basis.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}}
        root = build_root(card, ["السعر حوالي 30.0 مرة الربح."])
        try:
            p = os.path.join(root, "fairvalue", "card_templates.json")
            with open(p, encoding="utf-8") as fh:
                tpl = json.load(fh)
            tpl["rows"]["TEST"]["written_for"] = "2026-12-30"
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(tpl, fh, ensure_ascii=False)
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        flagged = {f["literal"] for f in result["findings"]}
        self.assertIn("30.0", flagged, result["findings"])

    def test_row_date_does_not_stop_a_carried_figure_passing(self):
        # The control for the test above: skipping the provenance must not weaken support for a figure the card has.
        card = {"range": {"low": 32.0, "base": 49.2, "high": 71.9}}
        root = build_root(card, ["النطاق 32.0 إلى 71.9."])
        try:
            p = os.path.join(root, "fairvalue", "card_templates.json")
            with open(p, encoding="utf-8") as fh:
                tpl = json.load(fh)
            tpl["rows"]["TEST"]["written_for"] = "2026-12-30"
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(tpl, fh, ensure_ascii=False)
            result = self.run_check(root)
        finally:
            shutil.rmtree(root)
        self.assertEqual(result["findings"], [], result["findings"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
