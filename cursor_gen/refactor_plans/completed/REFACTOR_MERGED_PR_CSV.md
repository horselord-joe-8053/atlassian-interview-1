---
title: Merged GitHub pull requests to CSV
status: completed
authored: 2026-12-08
execution: implreftdd — TDD chain 2 (onlyreftdd plan)
---

<h1 id="doc-title" style="color:#0d47a1;font-size:1.5em;font-weight:700;border-bottom:2px solid #90caf9;padding-bottom:0.25em;margin-top:0">Merged GitHub pull requests to CSV</h1>

Authored with **`onlyreftdd`**. Execute with **`implreftdd`** (or **`aciubtdd`** on this file). Do not mix with classic **`implref`**.

## Document outline

1. [Goal](#goal) — what this pass ships.
2. [Decisions locked](#decisions) — no product questions left.
3. [Evidence](#evidence) — GitHub REST shapes and empty-repo git constraint.
4. [Quality bar](#quality-bar) — tests, comments, docs, per-phase TDD.
5. [Phase 1 — CSV row contract](#phase-1) — headers, author/merger copy, timestamps.
6. [Phase 2 — List merged PRs](#phase-2) — closed list, `merged_at` filter, pagination.
7. [Phase 3 — Additions and deletions](#phase-3) — per-PR detail GET.
8. [Phase 4 — CLI and shell](#phase-4) — `run.sh`, `output/` path, token.
9. [Phase 5 — Docs](#phase-5) — README how to run.
10. [Phase 6 — Feature branch PR](#phase-6) — `feature/mod-1`, `gh pr create`, `gh pr merge`.
11. [Phase 7 — Live CSV](#phase-7) — write `output/merged_prs.csv` from this repo.
12. [Deferred / follow-ups](#deferred) — GraphQL, user profile extra GET.

---

<h2 id="goal" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">1. Goal</h2>

Ship a **small stdlib-plus-`requests` Python project** that:

1. Fetches **merged** pull requests from the GitHub REST API.
2. Writes one CSV under **`output/`** with author fields, merger fields (copy of author for this exercise), additions, deletions, created/merged timestamps, and the create-to-merge time difference.
3. Lands through **`feature/mod-1`** via **`gh pr create`** and **`gh pr merge`**.

Repo: `horselord-joe-8053/atlassian-interview-1`. Layout stays flat (no package extra): `fetch_merged_prs.py`, `run.sh`, `tests/`, `output/`.

---

<h2 id="decisions" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">2. Decisions locked</h2>

<table>
<thead>
<tr style="background:#1565c0;color:white"><th>Decision</th><th>Locked choice</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd">Default repo</td><td style="background:#e8f5e9"><code>horselord-joe-8053/atlassian-interview-1</code> (override with <code>--repo owner/repo</code>).</td></tr>
<tr><td style="background:#e3f2fd">Merged-only</td><td style="background:#e8f5e9"><code>GET /repos/{repo}/pulls?state=closed</code>, keep rows where <code>merged_at</code> is a non-empty string. Do not use Search API.</td></tr>
<tr><td style="background:#e3f2fd">Additions / deletions</td><td style="background:#e8f5e9">List payload does not include stats. <code>GET /repos/{repo}/pulls/{number}</code> per merged PR. Missing ints fail that row visibly (raise), no silent zero.</td></tr>
<tr><td style="background:#e3f2fd">Author</td><td style="background:#e8f5e9">Flatten PR <code>user</code>: <code>login</code>, <code>id</code>, <code>html_url</code>, <code>type</code>. No extra <code>GET /users/{login}</code>.</td></tr>
<tr><td style="background:#e3f2fd">Merger</td><td style="background:#e8f5e9">Copy author columns (exercise instruction). Do not require <code>merged_by</code>.</td></tr>
<tr><td style="background:#e3f2fd">Time difference</td><td style="background:#e8f5e9">Integer <code>time_to_merge_seconds</code> = <code>merged_at - created_at</code> in UTC. GitHub ISO-8601 with <code>Z</code>.</td></tr>
<tr><td style="background:#e3f2fd">CSV path</td><td style="background:#e8f5e9">Default <code>output/merged_prs.csv</code>. Create <code>output/</code> if missing. <code>csv.DictWriter</code>, header row, unix newlines.</td></tr>
<tr><td style="background:#e3f2fd">Auth</td><td style="background:#e8f5e9"><code>GITHUB_TOKEN</code> if set; else <code>gh auth token</code> from the shell wrapper. Unit tests never hit the network.</td></tr>
<tr><td style="background:#e3f2fd">HTTP client</td><td style="background:#e8f5e9"><code>requests.Session</code> injected into fetch functions. Timeout 15s. <code>Accept: application/vnd.github+json</code>.</td></tr>
<tr><td style="background:#e3f2fd">Pagination</td><td style="background:#e8f5e9">Follow <code>Link</code> <code>rel=next</code>. Cap 50 pages. Dedup by PR <code>id</code>. Sort output by <code>pr_number</code>.</td></tr>
<tr><td style="background:#e3f2fd">Git vehicle</td><td style="background:#e8f5e9">Bootstrap <code>main</code> with README + <code>.gitignore</code> only (empty-repo requirement). All fetcher code on <code>feature/mod-1</code>.</td></tr>
<tr><td style="background:#e3f2fd">TDD mode default</td><td style="background:#e8f5e9">Phases 1–4 <strong>strict-TDD</strong>. Phases 5–7 <strong>smoke-after-delete</strong> (docs / git ops / live run).</td></tr>
</tbody>
</table>

**CSV columns (fixed order):**

`pr_number`, `pr_title`, `pr_url`, `additions`, `deletions`, `created_at`, `merged_at`, `time_to_merge_seconds`, `author_login`, `author_id`, `author_html_url`, `author_type`, `merger_login`, `merger_id`, `merger_html_url`, `merger_type`

No blocking ambiguities.

---

<h2 id="evidence" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">3. Evidence</h2>

<table>
<thead>
<tr style="background:#1565c0;color:white"><th>Fact</th><th>Implication</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd">Empty clone 2026-12-08: no commits on <code>main</code></td><td style="background:#fff3e0">Cannot open a PR until one commit is on <code>main</code>. Bootstrap README first.</td></tr>
<tr><td style="background:#e3f2fd">List pulls omits <code>additions</code> / <code>deletions</code></td><td style="background:#fff3e0">Need the single-PR endpoint for stats.</td></tr>
<tr><td style="background:#e3f2fd"><code>state=closed</code> includes unmerged closes</td><td style="background:#fff3e0">Filter on <code>merged_at</code>, not on state alone.</td></tr>
<tr><td style="background:#e3f2fd">Exercise: merger information same as author</td><td style="background:#e8f5e9">Duplicate columns; skip <code>merged_by</code> mismatch handling.</td></tr>
</tbody>
</table>

REST refs: [List pull requests](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests), [Get a pull request](https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request), [Pagination Link headers](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api).

---

<h2 id="quality-bar" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">4. Quality bar</h2>

**Tests (global)**

- `pytest` with injected `requests.Session` mocks. No live GitHub in CI/unit.
- One green gate after each phase before `[X]`.
- File headers on `fetch_merged_prs.py` and `run.sh`. Non-obvious comments at the list-vs-detail split and merger-copy rule.

**TDD bar**

<table>
<thead>
<tr style="background:#1565c0;color:white"><th>Phase</th><th>TDD mode</th><th>Test-first artifact</th><th>Red case</th><th>Green gate</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd">1 CSV row contract</td><td style="background:#e8f5e9"><strong>strict-TDD</strong></td><td style="background:#e8f5e9"><code>tests/test_fetch_merged_prs.py::test_csv_headers_and_merger_copies_author</code></td><td style="background:#ffebee">Writer missing or merger columns differ from author</td><td style="background:#e8f5e9"><code>pytest tests/test_fetch_merged_prs.py::test_csv_headers_and_merger_copies_author tests/test_fetch_merged_prs.py::test_time_to_merge_seconds</code></td></tr>
<tr><td style="background:#e3f2fd">2 List merged PRs</td><td style="background:#e8f5e9"><strong>strict-TDD</strong></td><td style="background:#e8f5e9"><code>test_skips_closed_unmerged</code>, <code>test_follows_next_link</code></td><td style="background:#ffebee">Closed-unmerged row appears, or page 2 never requested</td><td style="background:#e8f5e9"><code>pytest tests/test_fetch_merged_prs.py -k 'skips_closed or follows_next or rejects_bad_repo'</code></td></tr>
<tr><td style="background:#e3f2fd">3 Additions / deletions</td><td style="background:#e8f5e9"><strong>strict-TDD</strong></td><td style="background:#e8f5e9"><code>test_detail_get_supplies_additions_deletions</code></td><td style="background:#ffebee">CSV additions stay empty when only the list payload exists</td><td style="background:#e8f5e9"><code>pytest tests/test_fetch_merged_prs.py -k 'additions or detail'</code></td></tr>
<tr><td style="background:#e3f2fd">4 CLI and shell</td><td style="background:#e8f5e9"><strong>strict-TDD</strong></td><td style="background:#e8f5e9"><code>test_cli_writes_output_csv</code></td><td style="background:#ffebee">No file at <code>output/merged_prs.csv</code></td><td style="background:#e8f5e9"><code>pytest tests/test_fetch_merged_prs.py</code> (full file)</td></tr>
<tr><td style="background:#e3f2fd">5 Docs</td><td style="background:#fff8e1"><strong>smoke-after-delete</strong></td><td style="background:#fff8e1">README names <code>run.sh</code>, token, CSV path</td><td style="background:#fff8e1">n/a (docs)</td><td style="background:#e8f5e9">README contains those three strings; pytest still green</td></tr>
<tr><td style="background:#e3f2fd">6 Feature branch PR</td><td style="background:#fff8e1"><strong>smoke-after-delete</strong></td><td style="background:#fff8e1"><code>gh pr view</code> merged</td><td style="background:#fff8e1">n/a (git ops)</td><td style="background:#e8f5e9"><code>gh pr list --state merged --head feature/mod-1</code> shows one merged PR</td></tr>
<tr><td style="background:#e3f2fd">7 Live CSV</td><td style="background:#fff8e1"><strong>smoke-after-delete</strong></td><td style="background:#fff8e1"><code>output/merged_prs.csv</code></td><td style="background:#fff8e1">n/a (live run after merge)</td><td style="background:#e8f5e9">CSV has the locked header and ≥1 data row for this repo</td></tr>
</tbody>
</table>

---

<h2 id="phase-1" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 5. Phase 1 — CSV row contract</h2>

TDD mode phase 1: strict-TDD — headers, merger copy, duration before any HTTP.

- [X] Add `CSV_FIELDS` and `row_from_pr_payloads(list_item, detail)` (detail may be unused until phase 3; phase 1 can pass a dict with `additions`/`deletions`).
- [X] Merger columns equal author columns.
- [X] `time_to_merge_seconds` from `created_at` / `merged_at`.
- [X] `write_csv(path, rows)` uses `csv.DictWriter` with `CSV_FIELDS`.
- [X] Tests named in the Quality bar exist and go red, then green.

---

<h2 id="phase-2" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 6. Phase 2 — List merged PRs</h2>

TDD mode phase 2: strict-TDD — closed-unmerged skip and next-link before real `session.get`.

- [X] `fetch_closed_pulls(repo, session, max_pages=50)` validates `owner/repo`.
- [X] `state=closed`, `per_page=100`, follow `response.links["next"]`.
- [X] Drop records with falsy `merged_at`.
- [X] Reject non-list JSON and unexpected pagination hosts (`api.github.com` only).

---

<h2 id="phase-3" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 7. Phase 3 — Additions and deletions</h2>

TDD mode phase 3: strict-TDD — detail GET contract before wiring CLI.

- [X] `fetch_pr_detail(repo, number, session)` → `GET /repos/{repo}/pulls/{number}`.
- [X] `collect_merged_pr_rows(repo, session)` lists, filters, details, maps rows, sorts by `pr_number`.
- [X] `additions` and `deletions` come from the detail body, not the list body.

---

<h2 id="phase-4" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 8. Phase 4 — CLI and shell</h2>

TDD mode phase 4: strict-TDD — CLI writes `output/merged_prs.csv` via a fake session.

- [X] `python fetch_merged_prs.py --repo owner/repo --output output/merged_prs.csv`.
- [X] `run.sh` sets `GITHUB_TOKEN` from env or `gh auth token`, installs `requirements.txt`, invokes the CLI with this repo as default.
- [X] `requirements.txt`: `requests`, `pytest`.
- [X] Exit non-zero on HTTP/shape errors; do not print the token.

---

<h2 id="phase-5" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 9. Phase 5 — Docs</h2>

TDD mode phase 5: smoke-after-delete — README runbook after code is green.

- [X] README: purpose, `python3 -m pytest`, `./run.sh`, `GITHUB_TOKEN`, output path, column list.
- [X] `output/.gitkeep` so the directory exists before the first live run.

---

<h2 id="phase-6" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 10. Phase 6 — Feature branch PR</h2>

TDD mode phase 6: smoke-after-delete — merge `feature/mod-1` with `gh`.

- [X] Commit fetcher, tests, plan, docs on `feature/mod-1`.
- [X] `gh pr create` targeting `main`.
- [X] `gh pr merge` (merge commit or squash — squash is fine).
- [X] Confirm merged-PR list is non-empty for this repo.

---

<h2 id="phase-7" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">[X] 11. Phase 7 — Live CSV</h2>

TDD mode phase 7: smoke-after-delete — run the fetcher against the just-merged PR.

- [X] On up-to-date `main`, run `./run.sh`.
- [X] `output/merged_prs.csv` has the locked header and at least one row (the `feature/mod-1` PR).
- [X] Commit the generated CSV on `main` (artifact deliverable; no second feature-branch requirement).

---

<h2 id="deferred" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">12. Deferred / follow-ups</h2>

<table>
<thead>
<tr style="background:#1565c0;color:white"><th>Item</th><th>Reason</th><th>Urgency</th><th>Recommended handling</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd">GraphQL single-query stats</td><td style="background:#fff3e0">N+1 REST is enough for a tiny repo</td><td style="background:#e8f5e9">low</td><td>Later if the repo grows large</td></tr>
<tr><td style="background:#e3f2fd"><code>GET /users/{login}</code> for name/company</td><td style="background:#fff3e0">Exercise asked for user details already present on <code>user</code></td><td style="background:#e8f5e9">low</td><td>Add columns only if a reviewer wants display name</td></tr>
<tr><td style="background:#e3f2fd">Use real <code>merged_by</code></td><td style="background:#fff3e0">Exercise says merger = author</td><td style="background:#e8f5e9">low</td><td>Swap copy rule if a later brief wants the actual merger</td></tr>
</tbody>
</table>
