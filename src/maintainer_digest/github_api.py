"""Minimal GitHub REST client (standard library only) and normalization."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request

from .core import parse_iso

API_ROOT = "https://api.github.com"


class GitHubError(RuntimeError):
    pass


def resolve_token(explicit: str | None = None) -> str | None:
    """Token from --token, then $GITHUB_TOKEN, then `gh auth token`."""
    if explicit:
        return explicit
    env = os.environ.get("GITHUB_TOKEN")
    if env:
        return env
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    token = result.stdout.strip()
    return token or None


def _get_page(url: str, token: str | None) -> tuple[list, str | None]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "maintainer-digest",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
            link = response.headers.get("Link", "")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise GitHubError(f"GitHub API {exc.code} for {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GitHubError(f"Cannot reach GitHub API: {exc.reason}") from exc
    next_url = None
    for part in link.split(","):
        if 'rel="next"' in part:
            next_url = part[part.find("<") + 1 : part.find(">")]
    return payload, next_url


def _get_all(path: str, token: str | None) -> list:
    url: str | None = f"{API_ROOT}{path}?state=open&per_page=100"
    items: list = []
    while url:
        page, url = _get_page(url, token)
        items.extend(page)
    return items


def _labels(raw: dict) -> list[str]:
    names = []
    for label in raw.get("labels", []):
        if isinstance(label, dict) and label.get("name"):
            names.append(label["name"])
        elif isinstance(label, str):
            names.append(label)
    return names


def normalize_pr(raw: dict) -> dict:
    return {
        "kind": "pr",
        "number": raw["number"],
        "title": raw.get("title", ""),
        "url": raw.get("html_url", ""),
        "author": (raw.get("user") or {}).get("login", "unknown"),
        "created_at": parse_iso(raw["created_at"]),
        "updated_at": parse_iso(raw["updated_at"]),
        # The pulls list endpoint has no comment count; review activity is
        # approximated as answered so PRs never land in "unanswered".
        "comments": 1,
        "labels": _labels(raw),
        "draft": bool(raw.get("draft")),
    }


def normalize_issue(raw: dict) -> dict:
    return {
        "kind": "issue",
        "number": raw["number"],
        "title": raw.get("title", ""),
        "url": raw.get("html_url", ""),
        "author": (raw.get("user") or {}).get("login", "unknown"),
        "created_at": parse_iso(raw["created_at"]),
        "updated_at": parse_iso(raw["updated_at"]),
        "comments": raw.get("comments", 0),
        "labels": _labels(raw),
        "draft": False,
    }


def fetch_open_items(repo: str, token: str | None) -> tuple[list[dict], list[dict]]:
    """Return (open PRs, open issues) for ``owner/name``, normalized."""
    raw_prs = _get_all(f"/repos/{repo}/pulls", token)
    raw_issues = _get_all(f"/repos/{repo}/issues", token)
    prs = [normalize_pr(r) for r in raw_prs]
    # The issues endpoint also returns PRs; drop those (marked pull_request).
    issues = [normalize_issue(r) for r in raw_issues if "pull_request" not in r]
    return prs, issues
