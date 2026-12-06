"""Tests for the repository planning renderer."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "render_plan.py"
SPEC = importlib.util.spec_from_file_location("render_plan", MODULE_PATH)
assert SPEC and SPEC.loader
render_plan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render_plan)


class PlanRendererTests(unittest.TestCase):
    def test_plan_is_valid_and_has_four_owners(self) -> None:
        rows = render_plan.load()
        self.assertEqual({row["owner"] for row in rows}, {"A", "O", "L", "K"})
        self.assertEqual(len(rows), len({row["id"] for row in rows}))

    def test_generated_views_contain_every_task(self) -> None:
        rows = render_plan.load()
        gantt = (ROOT / "planning" / "gantt.md").read_text(encoding="utf-8")
        kanban = (ROOT / "planning" / "kanban.md").read_text(encoding="utf-8")
        for row in rows:
            self.assertIn(row["id"], gantt)
            self.assertIn(row["id"], kanban)

    def test_week_rejects_non_numeric_input(self) -> None:
        with self.assertRaisesRegex(ValueError, "not an integer"):
            render_plan.week("week-one", "TEST-01")


if __name__ == "__main__":
    unittest.main()
