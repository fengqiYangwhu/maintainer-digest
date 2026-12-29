# maintainer-digest

A zero-dependency Python CLI that turns a GitHub repository's open pull
requests and issues into a single Markdown **maintainer digest**: PRs waiting
for review (oldest first), unanswered issues, the issue backlog, stale items,
and label distribution.

> 中文简介：maintainer-digest 是一个零依赖的 Python 命令行小工具，把 GitHub
> 仓库的 open PR 和 issue 汇总成一份 Markdown 维护者周报：待审 PR（按等待天数
> 排序）、无人回复的 issue、积压 issue、长期未更新的条目和 label 分布。适合
> 每周花一分钟扫一遍自己维护的仓库，不用在 GitHub 页面里逐个翻。

## Why

Maintaining even a small project means repeatedly answering the same
questions: *Which PR has been waiting longest? Did anyone's issue get no
reply? What has gone stale?* GitHub's UI can answer each one with the right
search query, but not all of them on one page you can paste into your notes,
a weekly update, or an issue. This tool produces that page.

## Install

Requires Python 3.10+. No third-party dependencies.

```bash
pip install git+https://github.com/fengqiYangwhu/maintainer-digest
```

Or run it straight from a clone:

```bash
git clone https://github.com/fengqiYangwhu/maintainer-digest
cd maintainer-digest
PYTHONPATH=src python -m maintainer_digest owner/repo
```

## Usage

```bash
# Digest for a repository (token from $GITHUB_TOKEN or `gh auth token`)
maintainer-digest owner/repo

# Treat items idle for 30+ days as stale, write to a file
maintainer-digest owner/repo --stale-days 30 -o digest.md
```

Authentication: the tool looks for a token in `--token`, then the
`GITHUB_TOKEN` environment variable, then `gh auth token` (GitHub CLI). A
token is recommended — unauthenticated GitHub API rate limits are low, and
private repositories require one.

## Example output

Sample generated from fixture data:

```markdown
# Maintainer digest — example/widget

Generated 2026-12-30 12:00 UTC · 3 open PRs (1 draft) · 2 open issues · 1 unanswered · 1 stale (>14d idle)

## Pull requests waiting for review (oldest first)

- [#9](https://github.com/example/widget/pull/9) Add dark mode (@carol, waiting 20d) `enhancement` `bug`
- [#12](https://github.com/example/widget/pull/12) Fix tray icon flicker (@alice, waiting 10d) `bug`

## Draft pull requests

- [#15](https://github.com/example/widget/pull/15) WIP: new layout (@bob, waiting 2d)

## Unanswered issues (no comments yet)

- [#20](https://github.com/example/widget/issues/20) Crash on startup (@dave, waiting 5d) `bug`

## Issue backlog (oldest first)

- [#18](https://github.com/example/widget/issues/18) Docs unclear (@erin, waiting 29d) `documentation`
- [#20](https://github.com/example/widget/issues/20) Crash on startup (@dave, waiting 5d) `bug`

## Stale items (no update in 14+ days)

- [#9](https://github.com/example/widget/pull/9) Add dark mode (@carol, waiting 20d) `enhancement` `bug` — idle 19d

## Label distribution

- `bug`: 3
- `documentation`: 1
- `enhancement`: 1
```

## How it works

Two paginated REST calls (`/repos/{owner}/{repo}/pulls` and `.../issues`),
then pure-function classification and Markdown rendering. The core logic in
`src/maintainer_digest/core.py` has no I/O and is covered by unit tests using
fixture API payloads:

```bash
python -m unittest discover -s tests -v
```

## License

MIT
