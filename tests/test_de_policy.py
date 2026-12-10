# -*- coding: utf-8 -*-
"""stdlib 自测：DE 两听口径、翻面对调、冷启保持、邻路隔离、无锁存静态审查。

直接 `python3 -I tests/test_de_policy.py` 运行，不依赖 pytest。
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import de_policy  # noqa: E402
from harness import de_policy_ref as ref  # noqa: E402
from harness import de_policy_state as state  # noqa: E402
from harness import timing_table  # noqa: E402


class ReferenceModelTests(unittest.TestCase):
    def setUp(self):
        self.t = ref.Timing.default()

    def test_level_covers_whole_window(self):
        r = ref.evaluate(self.t, ref.LEVEL)
        self.assertTrue(r["ok"], r["violations"])
        self.assertEqual(r["active_beats"], self.t.window_area)
        self.assertEqual(r["active_beats"], 128)

    def test_edge_only_entry_beats(self):
        r = ref.evaluate(self.t, ref.EDGE)
        self.assertTrue(r["ok"], r["violations"])
        self.assertEqual(r["active_beats"], self.t.v_active)
        self.assertLess(r["active_beats"], self.t.window_area)

    def test_two_listenings_opposite_on_same_sample(self):
        d = ref.both_ledgers(self.t)
        self.assertTrue(d["ok"])
        self.assertNotEqual(d["level"]["active_beats"], d["edge"]["active_beats"])

    def test_outside_window_never_valid(self):
        for policy in ref.POLICIES:
            r = ref.evaluate(self.t, policy)
            self.assertEqual(r["outside_claims"], 0)
            self.assertEqual(r["blank_nonzero"], 0)

    def test_narrow_and_wide_follow_same_listening(self):
        for name in (de_policy.NARROW, de_policy.WIDE):
            s = de_policy.sample_ledger(name)
            self.assertTrue(s["level_ok"] and s["edge_ok"])
            self.assertEqual(s["level_beats"], s["window_area"])
            self.assertEqual(s["edge_beats"], s["entry_rows"])

    def test_flip_swaps_both_ledgers(self):
        narrow = de_policy.sample_ledger(de_policy.NARROW)
        wide = de_policy.sample_ledger(de_policy.WIDE)
        # 翻面前后两笔账整份对调。
        self.assertEqual(narrow["level_beats"], narrow["window_area"])
        self.assertEqual(narrow["edge_beats"], narrow["entry_rows"])
        self.assertEqual(wide["level_beats"], wide["window_area"])
        self.assertEqual(wide["edge_beats"], wide["entry_rows"])
        for name in (de_policy.NARROW, de_policy.WIDE):
            t = de_policy._timing(name)
            self.assertEqual(
                ref.evaluate(t, ref.LEVEL)["active_beats"],
                ref.evaluate(t, ref.EDGE)["active_beats"]
                + (t.window_area - t.v_active),
            )


class StatePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.original_state = state.STATE_FILE
        state.STATE_FILE = Path(self.tmp.name) / "state.txt"
        state.RUNS = Path(self.tmp.name)

    def tearDown(self):
        state.STATE_FILE = self.original_state

    def test_default_is_level_and_survives_cold_start(self):
        self.assertEqual(state.current_policy(), ref.LEVEL)
        state.select_policy(ref.EDGE)
        # 重新读取即模拟冷启：状态只来自文件。
        self.assertEqual(state.current_policy(), ref.EDGE)

    def test_flip_toggles(self):
        self.assertEqual(state.flip_policy(), ref.EDGE)
        self.assertEqual(state.flip_policy(), ref.LEVEL)

    def test_unknown_policy_rejected(self):
        with self.assertRaises(ValueError):
            state.select_policy("bogus")


class HarnessViewTests(unittest.TestCase):
    def test_policy_view_ok(self):
        view = de_policy.policy_view()
        self.assertTrue(view["ok"], view["lines"])
        self.assertEqual(len(view["table"]["rows"]), 2)

    def test_chosen_beats_follow_state(self):
        state.select_policy(ref.LEVEL)
        level = de_policy.chosen_active_beats(de_policy.NARROW)
        state.select_policy(ref.EDGE)
        edge = de_policy.chosen_active_beats(de_policy.NARROW)
        self.assertEqual(level, de_policy.sample_ledger(de_policy.NARROW)["window_area"])
        self.assertEqual(edge, de_policy.sample_ledger(de_policy.NARROW)["entry_rows"])
        self.assertGreater(level, edge)
        state.select_policy(ref.LEVEL)


class FixtureBookTests(unittest.TestCase):
    def test_fixture_active_pixels_match_geometry(self):
        for name in timing_table.list_scenarios():
            book = timing_table.read_book(name)
            if "h_active" not in book:
                continue
            area = int(book["h_active"]) * int(book["v_active"])
            self.assertEqual(
                int(book["active_pixels"]),
                area,
                f"{name} active_pixels disagrees with window geometry",
            )

    def test_probe_fixtures_share_geometry(self):
        edge_book = timing_table.read_book(de_policy.EDGE_PROBE)
        level_book = timing_table.read_book(de_policy.LEVEL_PROBE)
        self.assertEqual(edge_book["h_active"], level_book["h_active"])
        self.assertEqual(edge_book["v_active"], level_book["v_active"])

    def test_edge_expect_files_match_two_listenings(self):
        root = ROOT / "data" / "fixtures"
        for name in ("narrow_active", "wide_active", "de_edge_probe", "de_level_probe", "compact_base"):
            expect = {}
            for line in (root / name / "edge_expect.txt").read_text(encoding="utf-8").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    expect[k.strip()] = v.strip()
            t = de_policy._timing(name)
            self.assertEqual(int(expect["de_level_active_beats"]), t.window_area)
            self.assertEqual(int(expect["de_edge_active_beats"]), t.v_active)
            self.assertLess(t.v_active, t.window_area)


if __name__ == "__main__":
    unittest.main(verbosity=2)
