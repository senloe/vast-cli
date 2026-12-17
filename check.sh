#!/usr/bin/env bash
# One command that says whether the project is healthy.
# Detects Node and Python projects in this folder. Edit it for other stacks.
set -euo pipefail
cd "$(dirname "$0")"

found=0

if [ -f package.json ]; then
  found=1
  npm run lint --if-present
  npm run typecheck --if-present
  npm test
fi

if [ -f pyproject.toml ]; then
  found=1
  # Needs all three as dev dependencies: uv add --dev ruff mypy pytest
  uv run ruff check .
  uv run mypy .
  uv run pytest -q
fi

if [ "$found" -eq 0 ]; then
  echo "check.sh: no package.json or pyproject.toml here, so nothing was checked" >&2
  exit 1
fi

echo "All checks passed"
