#!/usr/bin/env bash
# Run the merged-PR CSV exporter against this repository.
# Uses GITHUB_TOKEN when set; otherwise gh auth token. Never echoes the token.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ -z "${GITHUB_TOKEN:-}" ]]; then
  if command -v gh >/dev/null 2>&1; then
    GITHUB_TOKEN="$(gh auth token)"
    export GITHUB_TOKEN
  fi
fi

PYTHON="${ROOT}/.venv/bin/python"
if [[ ! -x "${PYTHON}" ]]; then
  python3 -m venv "${ROOT}/.venv"
  PYTHON="${ROOT}/.venv/bin/python"
fi

"${PYTHON}" -m pip install -q -r "${ROOT}/requirements.txt"
"${PYTHON}" "${ROOT}/fetch_merged_prs.py" \
  --repo "${REPO:-horselord-joe-8053/atlassian-interview-1}" \
  --output "${OUTPUT:-${ROOT}/output/merged_prs.csv}"
