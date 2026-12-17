#!/usr/bin/env bash
# One command that says whether the project is healthy: compile, lint, types, tests.
# Stack: Python 3 stdlib only. ruff and mypy run if installed and are reported as
# skipped if not, so a skipped check is never silent.
set -euo pipefail
cd "$(dirname "$0")"

python3 -m compileall -q vasthost tests

skipped=""
for tool in ruff mypy; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "check.sh: SKIPPED $tool (not installed)" >&2
    skipped="$skipped $tool"
  fi
done
if command -v ruff >/dev/null 2>&1; then ruff check .; fi
if command -v mypy >/dev/null 2>&1; then mypy vasthost; fi

python3 -m unittest discover -s tests -t . -q

if [ -n "$skipped" ]; then
  echo "Checks passed, but SKIPPED:$skipped (compile and tests only)"
else
  echo "All checks passed"
fi
