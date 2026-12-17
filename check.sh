#!/usr/bin/env bash
# One command that says whether the project is healthy: compile, lint, types, tests.
# Stack: Python 3.10+ stdlib only. Lint and type tools are dev-only and REQUIRED:
#   python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
set -euo pipefail
cd "$(dirname "$0")"

bin=""
[ -d .venv/bin ] && bin=".venv/bin/"
for tool in ruff mypy; do
  if ! command -v "${bin}${tool}" >/dev/null 2>&1; then
    echo "check.sh: $tool not found. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt" >&2
    exit 1
  fi
done

python3 -m compileall -q vasthost tests
"${bin}ruff" check .
"${bin}mypy" vasthost
python3 -m unittest discover -s tests -t . -q

echo "All checks passed"
