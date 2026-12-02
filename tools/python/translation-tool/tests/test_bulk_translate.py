"""Unit tests for the bulk translation protection helpers (no network)."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bulk_translate.py"
spec = importlib.util.spec_from_file_location("bulk_translate", SCRIPT)
bulk = importlib.util.module_from_spec(spec)
sys.modules["bulk_translate"] = bulk
assert spec.loader is not None
spec.loader.exec_module(bulk)


class ProtectionTests(unittest.TestCase):
    def test_glossary_plural_and_restore(self):
        rules = [bulk.Rule("Champion", "勇士")]
        body, mapping, lead, trail = bulk.protect("+5 Attack vs Champions", rules)
        self.assertEqual(body, "+5 Attack vs ⟦G0⟧")
        self.assertEqual(bulk.restore(body, mapping), "+5 Attack vs 勇士")
        self.assertEqual((lead, trail), ("", ""))

    def test_glossary_does_not_match_inside_words(self):
        rules = [bulk.Rule("Champion", "勇士")]
        body, _, _, _ = bulk.protect("Championship", rules)
        self.assertEqual(body, "Championship")

    def test_placeholders_and_tags(self):
        body, mapping, lead, trail = bulk.protect(
            "  <color 160 50 50>Code %s1 at <name>\\nDone  ",
            [],
        )
        self.assertEqual(lead, "  ")
        self.assertEqual(trail, "  ")
        self.assertIn("⟦P0⟧", body)
        self.assertIn("%s1", bulk.restore(body, mapping))
        self.assertIn("<color 160 50 50>", bulk.restore(body, mapping))
        self.assertIn("<name>", bulk.restore(body, mapping))
        self.assertIn("\\n", bulk.restore(body, mapping))

    def test_validate_allows_glossary_reordering(self):
        rules = [bulk.Rule("Champion", "勇士"), bulk.Rule("Hero", "英雄")]
        body, mapping, _, _ = bulk.protect("Champion and Hero", rules)
        self.assertIsNone(bulk.validate(body, "⟦G0⟧ 與 ⟦G1⟧", mapping))
        self.assertIsNone(bulk.validate(body, "⟦G1⟧ 與 ⟦G0⟧", mapping))

    def test_validate_rejects_positional_reordering(self):
        body, mapping, _, _ = bulk.protect("A %s and %d", [])
        self.assertIsNone(bulk.validate(body, "⟦P0⟧ 與 ⟦P1⟧", mapping))
        self.assertIsNotNone(bulk.validate(body, "⟦P1⟧ 與 ⟦P0⟧", mapping))

    def test_validate_allows_named_tag_reordering(self):
        body, mapping, _, _ = bulk.protect("Buy <amount> for $<reward>", [])
        self.assertIsNone(bulk.validate(body, "以 $⟦P1⟧ 購買 ⟦P0⟧", mapping))

    def test_validate_rejects_structural_tag_reordering(self):
        body, mapping, _, _ = bulk.protect("<VStart>text<VEnd>", [])
        self.assertIsNotNone(bulk.validate(body, "⟦P1⟧text⟦P0⟧", mapping))

    def test_validate_rejects_missing_placeholder(self):
        body, mapping, _, _ = bulk.protect("Line one\\nLine two", [])
        self.assertIsNotNone(bulk.validate(body, "第一行第二行", mapping))

    def test_tidy_cjk(self):
        self.assertEqual(bulk.tidy_cjk("單位 每輪治療 2 點"), "單位每輪治療 2 點")
        self.assertEqual(bulk.tidy_cjk("失敗。 \\n請安裝"), "失敗。\\n請安裝")


if __name__ == "__main__":
    unittest.main()
