<h1 id="doc-title" style="color:#0d47a1;font-size:1.5em;font-weight:700;border-bottom:2px solid #90caf9;padding-bottom:0.25em;margin-top:0">War stories</h1>

Portable lessons from this repo. Project-only notes would go in `war_stories/WAR_STORIES_PROJECT_SPECIFIC.md`.

## Document outline

1. [Reading guide](#reading-guide) — metadata and subsection labels.
2. [Story index](#story-index) — numbered lessons.
3. [1. Closed GitHub PRs are not merged PRs](#war-story-1)
4. [2. Pull list JSON omits additions and deletions](#war-story-2)
5. [3. Empty GitHub repos cannot host a pull request](#war-story-3)

---

<h2 id="reading-guide" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">1. Reading guide</h2>

<table>
<thead>
<tr style="background:#1565c0;color:white"><th style="padding:8px">Field / label</th><th style="padding:8px">Meaning</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd;padding:8px"><strong>creation</strong> / <strong>last_updated</strong></td><td style="background:#e8f5e9;padding:8px">Timestamp style YYMMDD-HHMMSS.</td></tr>
<tr><td style="background:#e3f2fd;padding:8px"><strong>keywords</strong></td><td style="background:#e8f5e9;padding:8px">Grep-friendly index into problem area and stack.</td></tr>
<tr><td style="background:#e3f2fd;padding:8px"><strong>N.1–N.5</strong></td><td style="background:#e8f5e9;padding:8px">Context → Root Cause → Key Insight → Resolution → Takeaway.</td></tr>
</tbody>
</table>

---

<h2 id="story-index" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">2. Story index</h2>

<table>
<thead>
<tr style="background:#1565c0;color:white"><th style="padding:8px">#</th><th style="padding:8px">Title</th><th style="padding:8px">Gist</th></tr>
</thead>
<tbody>
<tr><td style="background:#e3f2fd;padding:8px;text-align:right">1</td><td style="padding:8px;background:#fff3e0"><a href="#war-story-1">Closed GitHub PRs are not merged PRs</a></td><td style="padding:8px;background:#fff3e0">Filter <code>merged_at</code>; do not treat <code>state=closed</code> as merged.</td></tr>
<tr><td style="background:#e3f2fd;padding:8px;text-align:right">2</td><td style="padding:8px;background:#e8f5e9"><a href="#war-story-2">Pull list JSON omits additions and deletions</a></td><td style="padding:8px;background:#e8f5e9">Stats live on the single-PR GET, not the list payload.</td></tr>
<tr><td style="background:#e3f2fd;padding:8px;text-align:right">3</td><td style="padding:8px;background:#ede7f6"><a href="#war-story-3">Empty GitHub repos cannot host a pull request</a></td><td style="padding:8px;background:#ede7f6">Push one commit on <code>main</code> before <code>gh pr create</code>.</td></tr>
</tbody>
</table>

---

<h2 id="war-story-1" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">1. Closed GitHub PRs are not merged PRs</h2>

**creation:** 261208-100200
**last_updated:** 261208-100200
**keywords:** github, rest, pull requests, merged_at, pagination, api contract
**difficulty:** 3
**significance:** 7

<h3 id="war-story-1-sec-1" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">1.1 Context</h3>

A report asked for **merged** pull requests. The REST list endpoint takes `state=open|closed|all`. There is no `state=merged`.

<h3 id="war-story-1-sec-2" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">1.2 Root Cause</h3>

`closed` means the PR is no longer open: it was **merged or abandoned**. Unmerged closures still appear in `state=closed` with `merged_at: null`. Using that query as a merged-PR feed inflates the CSV with rejected work.

<h3 id="war-story-1-sec-3" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">1.3 Key Insight</h3>

<span style="background:#fff3e0;padding:2px 6px">List filters and entity status are different fields</span>. Ask which JSON key is the real predicate (`merged_at`) instead of stretching the nearest query enum.

<h3 id="war-story-1-sec-4" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">1.4 Resolution</h3>

`fetch_closed_pulls` requests `state=closed` (the closest list filter), then drops rows with falsy `merged_at`. Pagination follows `Link` `rel=next` and clears `params` on later pages because the next URL already carries the query string.

atlassian-interview-1, `fetch_merged_prs.py`:

```python
if not record.get("merged_at"):
    continue
# ...
next_url = response.links.get("next", {}).get("url")
if not next_url:
    return merged
url = next_url
params = None
```

<h3 id="war-story-1-sec-5" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">1.5 Takeaway</h3>

When an API has no `merged` list state, filter on the timestamp (or equivalent) after fetch — do not treat `closed` as a synonym.

---

<h2 id="war-story-2" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">2. Pull list JSON omits additions and deletions</h2>

**creation:** 261208-100400
**last_updated:** 261208-100400
**keywords:** github, rest, pull requests, additions, deletions, n-plus-one, api shape
**difficulty:** 4
**significance:** 8

<h3 id="war-story-2-sec-1" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">2.1 Context</h3>

The CSV needed line-change counts. `GET /repos/{owner}/{repo}/pulls` already returns each PR's title, author, and timestamps. It looks complete until you print the keys.

<h3 id="war-story-2-sec-2" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">2.2 Root Cause</h3>

GitHub splits **collection** and **resource** representations. The list payload is a summary. `additions` and `deletions` are only on `GET /repos/{owner}/{repo}/pulls/{number}`. Reading `list_item["additions"]` either KeyErrors or, if a test stub stuffed the field, reports the wrong number.

<h3 id="war-story-2-sec-3" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">2.3 Key Insight</h3>

<span style="background:#fff3e0;padding:2px 6px">Do not assume a list item is a subset of the detail document</span>. Confirm which fields exist on which resource with one live sample (or the OpenAPI spec) before mapping CSV columns.

<h3 id="war-story-2-sec-4" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">2.4 Resolution</h3>

`collect_merged_pr_rows` lists merged PRs, then calls `fetch_pr_detail` per number. `row_from_pr_payloads` takes additions/deletions **only** from the detail dict. Tests plant fake stats on the list item (`999`) and assert the CSV uses the detail values (`4` / `1`).

N+1 REST is acceptable for a small repo; GraphQL batching stays deferred.

atlassian-interview-1, `fetch_merged_prs.py`:

```python
for item in listed:
    detail = fetch_pr_detail(repo, item["number"], session)
    rows.append(row_from_pr_payloads(item, detail))
```

<h3 id="war-story-2-sec-5" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">2.5 Takeaway</h3>

When a report field is missing from the list endpoint, fetch the resource — do not invent zeros or copy a field that only exists on fixtures.

---

<h2 id="war-story-3" style="color:#1565c0;font-size:1.22em;font-weight:650;border-left:4px solid #42a5f5;padding-left:10px;margin-top:1.1em">3. Empty GitHub repos cannot host a pull request</h2>

**creation:** 261208-100700
**last_updated:** 261208-100700
**keywords:** git, github, empty repository, pull request, default branch
**difficulty:** 2
**significance:** 6

<h3 id="war-story-3-sec-1" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">3.1 Context</h3>

The work had to land through `feature/mod-1` and `gh pr create` / `gh pr merge`. The clone was an **empty** GitHub repository: no commits, no default branch.

<h3 id="war-story-3-sec-2" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">3.2 Root Cause</h3>

A pull request needs a **base ref**. GitHub does not create `main` until the first push. `gh pr create` against a zero-commit remote has nothing to target.

<h3 id="war-story-3-sec-3" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">3.3 Key Insight</h3>

<span style="background:#fff3e0;padding:2px 6px">Bootstrap `main` with a tiny commit, then branch</span>. The feature PR should carry the real change; the first push only exists so GitHub has a base.

<h3 id="war-story-3-sec-4" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">3.4 Resolution</h3>

Pushed README + `.gitignore` to `main`, then created `feature/mod-1` for the exporter. After squash-merge, `./run.sh` saw PR **#1** as the first merged row.

<h3 id="war-story-3-sec-5" style="color:#00695c;font-size:1.05em;font-weight:600;margin-top:0.85em">3.5 Takeaway</h3>

On a new GitHub repo, push `main` first — `gh pr create` cannot invent the base branch.
