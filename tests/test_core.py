"""Unit tests for the pure digest logic, using fixture API payloads."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from maintainer_digest.core import (
    age_days,
    build_report,
    label_distribution,
    parse_iso,
    render_markdown,
    stale,
    unanswered,
)
from maintainer_digest.github_api import normalize_issue, normalize_pr

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)

# Fixture payloads shaped like real GitHub REST responses.
RAW_PRS = [
    {
        "number": 12,
        "title": "Fix tray icon flicker",
        "html_url": "https://github.com/example/widget/pull/12",
        "user": {"login": "alice"},
        "created_at": "2026-12-20T09:00:00Z",
        "updated_at": "2026-12-29T09:00:00Z",
        "labels": [{"name": "bug"}],
        "draft": False,
    },
    {
        "number": 15,
        "title": "WIP: new layout",
        "html_url": "https://github.com/example/widget/pull/15",
        "user": {"login": "bob"},
        "created_at": "2026-12-28T09:00:00Z",
        "updated_at": "2026-12-28T10:00:00Z",
        "labels": [],
        "draft": True,
    },
    {
        "number": 9,
        "title": "Add dark mode",
        "html_url": "https://github.com/example/widget/pull/9",
        "user": {"login": "carol"},
        "created_at": "2026-12-10T09:00:00Z",
        "updated_at": "2026-12-11T09:00:00Z",
        "labels": [{"name": "enhancement"}, {"name": "bug"}],
        "draft": False,
    },
]

RAW_ISSUES = [
    {
        "number": 20,
        "title": "Crash on startup",
        "html_url": "https://github.com/example/widget/issues/20",
        "user": {"login": "dave"},
        "created_at": "2026-12-25T09:00:00Z",
        "updated_at": "2026-12-25T09:00:00Z",
        "comments": 0,
        "labels": [{"name": "bug"}],
    },
    {
        "number": 18,
        "title": "Docs unclear",
        "html_url": "https://github.com/example/widget/issues/18",
        "user": {"login": "erin"},
        "created_at": "2026-12-01T09:00:00Z",
        "updated_at": "2026-12-29T09:00:00Z",
        "comments": 4,
        "labels": [{"name": "documentation"}],
    },
]


def items():
    return [normalize_pr(r) for r in RAW_PRS], [normalize_issue(r) for r in RAW_ISSUES]


class TestParsing(unittest.TestCase):
    def test_parse_iso_zulu(self):
        parsed = parse_iso("2026-12-30T01:02:03Z")
        self.assertEqual(parsed.tzinfo, timezone.utc)
        self.assertEqual(parsed.hour, 1)

    def test_age_days(self):
        prs, _ = items()
        self.assertEqual(age_days(prs[0], NOW), 10)


class TestClassification(unittest.TestCase):
    def setUp(self):
        self.prs, self.issues = items()

    def test_unanswered(self):
        result = unanswered(self.issues)
        self.assertEqual([i["number"] for i in result], [20])

    def test_stale(self):
        result = stale(self.prs + self.issues, NOW, stale_days=14)
        # #9 idle since Dec 11; everything else updated within 14 days.
        self.assertEqual([i["number"] for i in result], [9])

    def test_label_distribution(self):
        result = label_distribution(self.prs + self.issues)
        self.assertEqual(result[0], ("bug", 3))
        self.assertIn(("enhancement", 1), result)
        self.assertIn(("documentation", 1), result)


class TestReport(unittest.TestCase):
    def setUp(self):
        prs, issues = items()
        self.report = build_report("example/widget", prs, issues, NOW, stale_days=14)

    def test_counts(self):
        counts = self.report["counts"]
        self.assertEqual(counts["open_prs"], 3)
        self.assertEqual(counts["ready_prs"], 2)
        self.assertEqual(counts["draft_prs"], 1)
        self.assertEqual(counts["open_issues"], 2)
        self.assertEqual(counts["unanswered_issues"], 1)
        self.assertEqual(counts["stale_items"], 1)

    def test_prs_sorted_oldest_first(self):
        numbers = [p["number"] for p in self.report["prs_waiting"]]
        self.assertEqual(numbers, [9, 12])

    def test_render_markdown(self):
        md = render_markdown(self.report)
        self.assertIn("# Maintainer digest — example/widget", md)
        self.assertIn("[#9](https://github.com/example/widget/pull/9)", md)
        self.assertIn("Unanswered issues", md)
        self.assertIn("`bug`: 3", md)
        # Draft PRs get their own section, not the waiting list.
        self.assertIn("Draft pull requests", md)

    def test_empty_repo(self):
        report = build_report("example/empty", [], [], NOW)
        md = render_markdown(report)
        self.assertIn("No PRs waiting", md)
        self.assertIn("No open issues", md)


if __name__ == "__main__":
    unittest.main()
