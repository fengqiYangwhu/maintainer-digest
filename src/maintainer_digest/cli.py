"""Command-line entry point for maintainer-digest."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from .core import build_report, render_markdown
from .github_api import GitHubError, fetch_open_items, resolve_token


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="maintainer-digest",
        description="Generate a Markdown maintainer digest for a GitHub repo.",
    )
    parser.add_argument("repo", help="Repository in owner/name form")
    parser.add_argument(
        "--stale-days",
        type=int,
        default=14,
        help="Days without an update before an item counts as stale (default 14)",
    )
    parser.add_argument(
        "--output",
        "-o",
        help="Write the digest to this file instead of stdout",
    )
    parser.add_argument(
        "--token",
        help="GitHub token (default: $GITHUB_TOKEN or `gh auth token`)",
    )
    args = parser.parse_args(argv)

    if args.repo.count("/") != 1:
        parser.error("repo must be in owner/name form")

    token = resolve_token(args.token)
    try:
        prs, issues = fetch_open_items(args.repo, token)
    except GitHubError as exc:
        print(f"error: {exc}", file=sys.stderr)
        if token is None:
            print(
                "hint: no token found — set GITHUB_TOKEN or log in with "
                "`gh auth login` (unauthenticated rate limits are low).",
                file=sys.stderr,
            )
        return 1

    report = build_report(
        args.repo, prs, issues, datetime.now(timezone.utc), args.stale_days
    )
    markdown = render_markdown(report)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(markdown)
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
