"""Unit tests for merged-PR CSV export. HTTP is always mocked."""

from __future__ import annotations

import csv
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from fetch_merged_prs import (
    CSV_FIELDS,
    collect_merged_pr_rows,
    fetch_closed_pulls,
    fetch_pr_detail,
    main,
    row_from_pr_payloads,
    write_csv,
)


def _user(login: str = "alice", uid: int = 11) -> dict:
    return {
        "login": login,
        "id": uid,
        "html_url": f"https://github.com/{login}",
        "type": "User",
    }


def _list_pr(
    *,
    number: int = 1,
    merged_at: str | None = "2026-12-08T02:00:00Z",
    created_at: str = "2026-12-08T01:00:00Z",
    title: str = "Add fetcher",
) -> dict:
    return {
        "id": 1000 + number,
        "number": number,
        "title": title,
        "html_url": f"https://github.com/horselord-joe-8053/atlassian-interview-1/pull/{number}",
        "created_at": created_at,
        "merged_at": merged_at,
        "user": _user(),
    }


def _detail(number: int = 1, additions: int = 10, deletions: int = 2) -> dict:
    body = _list_pr(number=number)
    body["additions"] = additions
    body["deletions"] = deletions
    return body


def test_csv_headers_and_merger_copies_author(tmp_path: Path) -> None:
    row = row_from_pr_payloads(_list_pr(), _detail())
    assert list(row.keys()) == list(CSV_FIELDS)
    assert row["author_login"] == "alice"
    assert row["author_id"] == 11
    assert row["author_html_url"] == "https://github.com/alice"
    assert row["author_type"] == "User"
    assert row["merger_login"] == row["author_login"]
    assert row["merger_id"] == row["author_id"]
    assert row["merger_html_url"] == row["author_html_url"]
    assert row["merger_type"] == row["author_type"]

    path = tmp_path / "out.csv"
    write_csv(path, [row])
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == list(CSV_FIELDS)
        written = next(reader)
    assert written["merger_login"] == written["author_login"] == "alice"


def test_time_to_merge_seconds() -> None:
    row = row_from_pr_payloads(_list_pr(), _detail())
    assert row["time_to_merge_seconds"] == 3600
    assert row["created_at"] == "2026-12-08T01:00:00Z"
    assert row["merged_at"] == "2026-12-08T02:00:00Z"
    assert row["additions"] == 10
    assert row["deletions"] == 2
    assert row["pr_number"] == 1
    assert row["pr_title"] == "Add fetcher"


def _session_pages(pages: list[tuple[list, dict | None]]) -> Mock:
    """Each tuple is (json_body, next_url)."""
    session = Mock()
    responses = []
    for body, next_url in pages:
        response = Mock()
        response.json.return_value = body
        response.raise_for_status.return_value = None
        response.links = {"next": {"url": next_url}} if next_url else {}
        responses.append(response)
    session.get.side_effect = responses
    return session


def test_rejects_bad_repo() -> None:
    with pytest.raises(ValueError, match="owner/repo"):
        fetch_closed_pulls("not-a-repo", Mock())


def test_skips_closed_unmerged() -> None:
    merged = _list_pr(number=2)
    closed_only = _list_pr(number=3, merged_at=None)
    session = _session_pages([([closed_only, merged], None)])
    rows = fetch_closed_pulls("horselord-joe-8053/atlassian-interview-1", session)
    assert [row["number"] for row in rows] == [2]


def test_follows_next_link() -> None:
    page1 = _list_pr(number=1)
    page2 = _list_pr(number=4)
    next_url = "https://api.github.com/repos/horselord-joe-8053/atlassian-interview-1/pulls?page=2"
    session = _session_pages([([page1], next_url), ([page2], None)])
    repo = "horselord-joe-8053/atlassian-interview-1"
    rows = fetch_closed_pulls(repo, session)
    assert [row["number"] for row in rows] == [1, 4]
    first_call = session.get.call_args_list[0]
    assert first_call.kwargs["params"]["state"] == "closed"
    assert first_call.kwargs["params"]["per_page"] == 100
    second_url = session.get.call_args_list[1].args[0]
    assert second_url == next_url


def _json_response(body) -> Mock:
    response = Mock()
    response.json.return_value = body
    response.raise_for_status.return_value = None
    response.links = {}
    return response


def test_detail_get_supplies_additions_deletions() -> None:
    repo = "horselord-joe-8053/atlassian-interview-1"
    listed = _list_pr(number=7)
    listed["additions"] = 999
    listed["deletions"] = 999
    detail = _detail(number=7, additions=4, deletions=1)
    session = Mock()

    def getter(url, params=None, timeout=None):
        if url.endswith("/pulls/7"):
            return _json_response(detail)
        return _json_response([listed])

    session.get.side_effect = getter
    rows = collect_merged_pr_rows(repo, session)
    assert len(rows) == 1
    assert rows[0]["additions"] == 4
    assert rows[0]["deletions"] == 1
    assert rows[0]["pr_number"] == 7
    detail_urls = [call.args[0] for call in session.get.call_args_list if "/pulls/7" in call.args[0]]
    assert detail_urls, "expected a per-PR detail GET"


def test_fetch_pr_detail_path() -> None:
    session = Mock()
    session.get.return_value = _json_response(_detail(number=3, additions=8, deletions=1))
    body = fetch_pr_detail("horselord-joe-8053/atlassian-interview-1", 3, session)
    assert body["additions"] == 8
    called_url = session.get.call_args.args[0]
    assert called_url.endswith("/repos/horselord-joe-8053/atlassian-interview-1/pulls/3")


def test_cli_writes_output_csv(tmp_path: Path, capsys) -> None:
    out = tmp_path / "merged_prs.csv"
    row = row_from_pr_payloads(_list_pr(), _detail())
    argv = [
        "fetch_merged_prs.py",
        "--repo",
        "horselord-joe-8053/atlassian-interview-1",
        "--output",
        str(out),
    ]
    with (
        patch("fetch_merged_prs.collect_merged_pr_rows", return_value=[row]) as collect,
        patch("fetch_merged_prs.build_session", return_value=Mock()),
        patch("sys.argv", argv),
    ):
        assert main() == 0
        collect.assert_called_once()
    assert out.is_file()
    with out.open(newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == list(CSV_FIELDS)
        written = next(reader)
    assert written["pr_number"] == "1"
    assert written["additions"] == "10"
    captured = capsys.readouterr()
    printed = captured.out + captured.err
    assert "gho_" not in printed
    assert "GITHUB_TOKEN" not in printed
