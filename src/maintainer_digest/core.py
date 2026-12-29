"""Pure classification and rendering logic for maintainer-digest.

Everything in this module is a pure function over plain dicts so it can be
unit-tested without any network access. The CLI layer normalizes GitHub API
responses into the item shape used here:

    {
        "kind": "pr" | "issue",
        "number": int,
        "title": str,
        "url": str,
        "author": str,
        "created_at": datetime (tz-aware),
        "updated_at": datetime (tz-aware),
        "comments": int,
        "labels": [str, ...],
        "draft": bool,            # PRs only, False for issues
    }
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone


def parse_iso(value: str) -> datetime:
    """Parse a GitHub ISO-8601 timestamp (``2026-12-30T01:00:00Z``)."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def age_days(item: dict, now: datetime) -> int:
    """Whole days between the item's creation and ``now`` (never negative)."""
    return max(0, (now - item["created_at"]).days)


def idle_days(item: dict, now: datetime) -> int:
    """Whole days since the item was last updated (never negative)."""
    return max(0, (now - item["updated_at"]).days)


def sort_by_wait(items: list[dict], now: datetime) -> list[dict]:
    """Oldest-waiting first; ties broken by item number for stability."""
    return sorted(items, key=lambda i: (-age_days(i, now), i["number"]))


def unanswered(items: list[dict]) -> list[dict]:
    """Items nobody has commented on yet."""
    return [i for i in items if i.get("comments", 0) == 0]


def stale(items: list[dict], now: datetime, stale_days: int) -> list[dict]:
    """Items not updated within ``stale_days`` days, most idle first."""
    cutoff = now - timedelta(days=stale_days)
    result = [i for i in items if i["updated_at"] < cutoff]
    return sorted(result, key=lambda i: (-idle_days(i, now), i["number"]))


def label_distribution(items: list[dict]) -> list[tuple[str, int]]:
    """Label counts across items, most common first, name breaks ties."""
    counter: Counter[str] = Counter()
    for item in items:
        counter.update(item.get("labels", []))
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def build_report(
    repo: str,
    prs: list[dict],
    issues: list[dict],
    now: datetime,
    stale_days: int = 14,
) -> dict:
    """Assemble the digest sections from normalized PR/issue items."""
    ready_prs = [p for p in prs if not p.get("draft")]
    draft_prs = [p for p in prs if p.get("draft")]
    all_items = prs + issues
    return {
        "repo": repo,
        "generated_at": now,
        "stale_days": stale_days,
        "counts": {
            "open_prs": len(prs),
            "ready_prs": len(ready_prs),
            "draft_prs": len(draft_prs),
            "open_issues": len(issues),
            "unanswered_issues": len(unanswered(issues)),
            "stale_items": len(stale(all_items, now, stale_days)),
        },
        "prs_waiting": sort_by_wait(ready_prs, now),
        "draft_prs": sort_by_wait(draft_prs, now),
        "issues_backlog": sort_by_wait(issues, now),
        "issues_unanswered": sort_by_wait(unanswered(issues), now),
        "stale_items": stale(all_items, now, stale_days),
        "labels": label_distribution(all_items),
    }


def _item_line(item: dict, now: datetime, note: str = "") -> str:
    labels = "".join(f" `{label}`" for label in item.get("labels", []))
    suffix = f" — {note}" if note else ""
    return (
        f"- [#{item['number']}]({item['url']}) {item['title']} "
        f"(@{item['author']}, waiting {age_days(item, now)}d){labels}{suffix}"
    )


def _section(title: str, lines: list[str], empty: str) -> list[str]:
    out = [f"## {title}", ""]
    out.extend(lines if lines else [f"_{empty}_"])
    out.append("")
    return out


def render_markdown(report: dict) -> str:
    """Render a report dict from :func:`build_report` as Markdown."""
    now = report["generated_at"]
    counts = report["counts"]
    lines = [
        f"# Maintainer digest — {report['repo']}",
        "",
        f"Generated {now.strftime('%Y-%m-%d %H:%M UTC')} · "
        f"{counts['open_prs']} open PRs ({counts['draft_prs']} draft) · "
        f"{counts['open_issues']} open issues · "
        f"{counts['unanswered_issues']} unanswered · "
        f"{counts['stale_items']} stale (>{report['stale_days']}d idle)",
        "",
    ]
    lines += _section(
        "Pull requests waiting for review (oldest first)",
        [_item_line(p, now) for p in report["prs_waiting"]],
        "No PRs waiting. 🎉",
    )
    if report["draft_prs"]:
        lines += _section(
            "Draft pull requests",
            [_item_line(p, now) for p in report["draft_prs"]],
            "",
        )
    lines += _section(
        "Unanswered issues (no comments yet)",
        [_item_line(i, now) for i in report["issues_unanswered"]],
        "Every open issue has at least one reply.",
    )
    lines += _section(
        "Issue backlog (oldest first)",
        [_item_line(i, now) for i in report["issues_backlog"]],
        "No open issues.",
    )
    lines += _section(
        f"Stale items (no update in {report['stale_days']}+ days)",
        [
            _item_line(i, now, note=f"idle {idle_days(i, now)}d")
            for i in report["stale_items"]
        ],
        "Nothing is stale.",
    )
    label_lines = [
        f"- `{name}`: {count}" for name, count in report["labels"]
    ]
    lines += _section("Label distribution", label_lines, "No labels in use.")
    return "\n".join(lines).rstrip() + "\n"
