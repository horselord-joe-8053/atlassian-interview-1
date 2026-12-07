# atlassian-interview-1

Fetch **merged** GitHub pull requests and write `output/merged_prs.csv`.

## Run

```bash
./run.sh
```

`run.sh` uses `GITHUB_TOKEN` if set, otherwise `gh auth token`. It installs `requirements.txt` into `.venv` and writes `output/merged_prs.csv` (overwrites that file).

Direct CLI:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
GITHUB_TOKEN="$(gh auth token)" .venv/bin/python fetch_merged_prs.py \
  --repo horselord-joe-8053/atlassian-interview-1 \
  --output output/merged_prs.csv
```

## Tests

```bash
.venv/bin/python -m pytest
```

HTTP is mocked. Tests do not call GitHub. Run them from the repo root.

## CSV columns

Author fields come from the PR `user` object. Merger fields copy the author (exercise rule). Additions and deletions come from the per-PR detail endpoint, not the list payload. `time_to_merge_seconds` is `merged_at - created_at` in UTC.

`pr_number`, `pr_title`, `pr_url`, `additions`, `deletions`, `created_at`, `merged_at`, `time_to_merge_seconds`, `author_login`, `author_id`, `author_html_url`, `author_type`, `merger_login`, `merger_id`, `merger_html_url`, `merger_type`
