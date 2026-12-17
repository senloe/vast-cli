# Project

vasthost: Python 3 (stdlib only) scanner + central server that diagnoses Vast.ai host machines. See SPEC.md.

# Commands

- Setup (once): `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`
- Check everything: `./check.sh` (lint, types, tests)
- Run the app: `python3 -m vasthost scan --snapshot fixtures/dead_driver.json` (then `python3 -m vasthost show <report>`)

# How we work

- SPEC.md, when present, is the source of truth for scope. If a request conflicts
  with it, say so, propose the change to SPEC.md, and wait for my approval.
- If there's no SPEC.md and I ask for something new and non-trivial, suggest `/spec`.
- Build one vertical slice at a time. A slice is done when the app runs and
  `./check.sh` passes.
- Slice 1 also fills in the project line and run command above, and makes
  `./check.sh` run lint, types and tests for the chosen stack.
- Do major work (a slice, or anything of similar size) on a branch, not on main.
- Stop after each slice so I can read the diff. Once I approve, commit, push the
  branch and open a PR, then wait for me before starting the next one.
- Mark the slice done in SPEC.md as part of its commit.
- Every slice includes a test of its main behavior. Never weaken or delete a test
  to make it pass; tell me why it fails.
- When you report a slice done, show the check output and give me one command or
  click path to try it myself. Say if any check was skipped.
- If a choice is hard to reverse (data model, framework, API shape), give me two
  options with the tradeoff and your pick. Decide small things yourself.

# Code

- Simplest design that meets the need. No abstractions for future needs.
- Ask before adding a dependency the spec didn't mention. Lint, type and test
  tools that `./check.sh` needs are fine.
- Keep core logic separate from UI and I/O so it can be tested directly.
- Validate input at the edges and show useful errors.
- Never hardcode secrets. Read them from the environment, and list each variable
  in `.env.example`.
- Flag anything stubbed or faked; don't let it pass as working.
