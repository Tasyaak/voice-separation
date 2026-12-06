#!/usr/bin/env python3
"""Render editable Gantt and Kanban views from planning/plan.csv.

The CSV is the single source of truth. Run from any directory:

    python scripts/render_plan.py

Statuses accepted: Backlog, Ready, In Progress, Review, Blocked, Done.
Weeks are positive integers. Dependencies are semicolon-separated task IDs.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "planning" / "plan.csv"
GANTT = ROOT / "planning" / "gantt.md"
KANBAN = ROOT / "planning" / "kanban.md"
STATUSES = ["Backlog", "Ready", "In Progress", "Review", "Blocked", "Done"]
FIELDS = {
    "id",
    "title",
    "owner",
    "status",
    "milestone",
    "start_week",
    "end_week",
    "depends_on",
    "priority",
    "acceptance",
}


def week(value: str, task_id: str) -> int:
    """Parse a positive project-week number with a task-specific error."""
    try:
        parsed = int(value)
    except ValueError as error:
        raise ValueError(f"{task_id}: week is not an integer: {value!r}") from error
    if parsed < 1:
        raise ValueError(f"{task_id}: week must be positive: {parsed}")
    return parsed


def load() -> list[dict[str, str]]:
    with PLAN.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("planning/plan.csv is empty")
    if set(rows[0]) != FIELDS:
        raise ValueError(f"CSV columns must be exactly: {sorted(FIELDS)}")
    ids: set[str] = set()
    for row in rows:
        if not row["id"] or row["id"] in ids:
            raise ValueError(f"invalid or duplicate task id: {row['id']!r}")
        ids.add(row["id"])
        if row["status"] not in STATUSES:
            raise ValueError(f"{row['id']}: unsupported status {row['status']!r}")
        start = week(row["start_week"], row["id"])
        end = week(row["end_week"], row["id"])
        if end < start:
            raise ValueError(f"{row['id']}: invalid week range {start}-{end}")
        if row["owner"] not in {"A", "O", "L", "K"}:
            raise ValueError(f"{row['id']}: owner must be A, O, L, or K")
    for row in rows:
        for dependency in filter(None, row["depends_on"].split(";")):
            if dependency not in ids:
                raise ValueError(f"{row['id']}: unknown dependency {dependency}")
            dep = next(item for item in rows if item["id"] == dependency)
            if week(dep["end_week"], dependency) > week(row["start_week"], row["id"]):
                raise ValueError(
                    f"{row['id']} starts in week {row['start_week']} before "
                    f"{dependency} ends in week {dep['end_week']}"
                )
    return rows


def clean(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_gantt(rows: list[dict[str, str]]) -> str:
    last_week = max(week(row["end_week"], row["id"]) for row in rows)
    lines = [
        "# Gantt chart",
        "",
        "> Generated from `planning/plan.csv` by `python scripts/render_plan.py`.",
        "> Edit the CSV, not this file. Weeks are relative project weeks.",
        "",
        "```mermaid",
        "gantt",
        "    title Singing Voice Separation — 12-week plan",
        "    dateFormat  X",
        "    axisFormat  Week %s",
        "    excludes weekdays",
    ]
    milestones: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        milestones[row["milestone"]].append(row)
    for milestone in sorted(milestones):
        lines.append(f"    section {milestone}")
        for row in milestones[milestone]:
            duration = week(row["end_week"], row["id"]) - week(row["start_week"], row["id"]) + 1
            lines.append(
                f"    {clean(row['id'])} {clean(row['title'])} :"
                f"{row['status'].lower().replace(' ', '_')}, "
                f"{row['start_week']}, {duration}w"
            )
    lines += [
        "```",
        "",
        f"Coverage: weeks 1–{last_week}. See `team-plan.md` for roles and cadence.",
        "",
    ]
    return "\n".join(lines)


def render_kanban(rows: list[dict[str, str]]) -> str:
    lines = [
        "# Kanban board",
        "",
        "> Generated from `planning/plan.csv` by `python scripts/render_plan.py`.",
        "> Edit status/owner/dependencies in the CSV, then regenerate.",
        "",
        "## Workflow",
        "",
        "`Backlog → Ready → In Progress → Review → Done`; use `Blocked` with a note in the PR/issue.",
        "",
    ]
    for status in STATUSES:
        lines += [
            f"## {status}",
            "",
            "| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |",
            "|---|---|---|---|---:|---|---|",
        ]
        selected = [row for row in rows if row["status"] == status]
        if not selected:
            lines.append("| — | No tasks | — | — | — | — | — |")
        for row in selected:
            weeks = f"{row['start_week']}–{row['end_week']}"
            lines.append(
                f"| {clean(row['id'])} | {clean(row['title'])} | {row['owner']} | "
                f"{row['milestone']} | {weeks} | {clean(row['depends_on']) or '—'} | "
                f"{clean(row['acceptance'])} |"
            )
        lines.append("")
    lines += [
        "## Tracking rules",
        "",
        "- Move a task to `In Progress` before starting work.",
        "- Move to `Review` only after acceptance evidence is attached.",
        "- Move to `Done` only when the definition of done in `team-plan.md` is met.",
        "- Keep one owner per task; reassign by editing the CSV.",
        "- For GitHub Projects, import `plan.csv` as a CSV issue import or mirror its fields.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    try:
        rows = load()
        GANTT.write_text(render_gantt(rows), encoding="utf-8")
        KANBAN.write_text(render_kanban(rows), encoding="utf-8")
    except (OSError, ValueError, KeyError) as error:
        print(f"plan rendering failed: {error}", file=sys.stderr)
        return 1
    print(f"rendered {len(rows)} tasks to {GANTT.relative_to(ROOT)} and {KANBAN.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
