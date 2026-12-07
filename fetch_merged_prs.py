"""
Fetch merged GitHub pull requests and write a CSV for reporting.

GitHub's pull list does not include additions/deletions; those come from
the per-PR detail endpoint. Merger columns copy author columns for this
exercise (the brief does not require `merged_by`).
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit

import requests

CSV_FIELDS = [
    "pr_number",
    "pr_title",
    "pr_url",
    "additions",
    "deletions",
    "created_at",
    "merged_at",
    "time_to_merge_seconds",
    "author_login",
    "author_id",
    "author_html_url",
    "author_type",
    "merger_login",
    "merger_id",
    "merger_html_url",
    "merger_type",
]

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
API_HOST = "api.github.com"
DEFAULT_TIMEOUT = 15
MAX_PAGES_DEFAULT = 50


def _parse_github_time(value: str) -> datetime:
    """GitHub timestamps are UTC ISO-8601, usually ending in Z."""
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def row_from_pr_payloads(list_item: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
    """Map list + detail JSON into one CSV row with merger = author."""
    user = list_item.get("user") or {}
    author_login = user.get("login")
    author_id = user.get("id")
    author_html_url = user.get("html_url")
    author_type = user.get("type")
    created_at = list_item["created_at"]
    merged_at = list_item["merged_at"]
    delta = _parse_github_time(merged_at) - _parse_github_time(created_at)
    additions = detail.get("additions")
    deletions = detail.get("deletions")
    if type(additions) is not int or type(deletions) is not int:
        raise ValueError("PR detail must include integer additions and deletions")
    return {
        "pr_number": list_item["number"],
        "pr_title": list_item["title"],
        "pr_url": list_item["html_url"],
        "additions": additions,
        "deletions": deletions,
        "created_at": created_at,
        "merged_at": merged_at,
        "time_to_merge_seconds": int(delta.total_seconds()),
        "author_login": author_login,
        "author_id": author_id,
        "author_html_url": author_html_url,
        "author_type": author_type,
        "merger_login": author_login,
        "merger_id": author_id,
        "merger_html_url": author_html_url,
        "merger_type": author_type,
    }


def write_csv(path: Path | str, rows: Iterable[dict[str, Any]]) -> None:
    """Write rows with a stable header; create parent directories if needed."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _assert_repo(repo: str) -> None:
    if not REPO_RE.fullmatch(repo):
        raise ValueError("Repository must be owner/repo")


def _assert_github_pulls_url(url: str, repo: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != API_HOST
        or not parsed.path.startswith(f"/repos/{repo}/pulls")
    ):
        raise ValueError("Unexpected pagination URL")


def fetch_closed_pulls(
    repo: str,
    session: requests.Session,
    max_pages: int = MAX_PAGES_DEFAULT,
) -> list[dict[str, Any]]:
    """Return closed PRs that have merged_at, following Link pagination."""
    _assert_repo(repo)
    if max_pages < 1:
        raise ValueError("max_pages must be positive")

    url = f"https://{API_HOST}/repos/{repo}/pulls"
    params: dict[str, str | int] | None = {"state": "closed", "per_page": 100}
    seen: set[int] = set()
    merged: list[dict[str, Any]] = []

    for _ in range(max_pages):
        _assert_github_pulls_url(url, repo)
        response = session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
        records = response.json()
        if not isinstance(records, list):
            raise ValueError("Expected a JSON array of pull requests")

        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Invalid pull request record")
            if not record.get("merged_at"):
                continue
            pr_id = record.get("id")
            if type(pr_id) is not int:
                raise ValueError("Pull request id must be an integer")
            if pr_id in seen:
                continue
            seen.add(pr_id)
            merged.append(record)

        next_url = response.links.get("next", {}).get("url")
        if not next_url:
            return merged
        url = next_url
        params = None

    raise RuntimeError("Page limit reached before fetching all results")


def fetch_pr_detail(
    repo: str,
    number: int,
    session: requests.Session,
) -> dict[str, Any]:
    """Single-PR GET: this is where additions and deletions live."""
    _assert_repo(repo)
    url = f"https://{API_HOST}/repos/{repo}/pulls/{number}"
    _assert_github_pulls_url(url, repo)
    response = session.get(url, timeout=DEFAULT_TIMEOUT)
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict):
        raise ValueError("Expected a JSON object for pull request detail")
    return body


def collect_merged_pr_rows(
    repo: str,
    session: requests.Session,
    max_pages: int = MAX_PAGES_DEFAULT,
) -> list[dict[str, Any]]:
    """List merged PRs, enrich from detail, sort by number."""
    listed = fetch_closed_pulls(repo, session, max_pages=max_pages)
    rows = []
    for item in listed:
        detail = fetch_pr_detail(repo, item["number"], session)
        rows.append(row_from_pr_payloads(item, detail))
    return sorted(rows, key=lambda row: row["pr_number"])


def build_session() -> requests.Session:
    """Attach GitHub headers. Token comes from GITHUB_TOKEN only — never log it."""
    session = requests.Session()
    session.headers.update({"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        session.headers["Authorization"] = f"Bearer {token}"
    return session


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch merged GitHub pull requests and write a CSV.",
    )
    parser.add_argument(
        "--repo",
        default="horselord-joe-8053/atlassian-interview-1",
        help="owner/repo (default: this repository)",
    )
    parser.add_argument(
        "--output",
        default="output/merged_prs.csv",
        help="CSV path (default: output/merged_prs.csv)",
    )
    args = parser.parse_args(argv)
    session = build_session()
    try:
        rows = collect_merged_pr_rows(args.repo, session)
        write_csv(args.output, rows)
        print(f"Wrote {len(rows)} merged pull request(s) to {args.output}")
        return 0
    except (
        requests.RequestException,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        OSError,
    ) as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        detail = f" (HTTP {status})" if status is not None else ""
        print(f"Fetch failed: {type(exc).__name__}{detail}", file=sys.stderr)
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
