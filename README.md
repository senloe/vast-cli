# vasthost

A diagnostic tool for people who run Vast.ai GPU hosts. A scanner on each host checks it locally, says what is wrong and how to fix it, and (planned) sends the result to a central server that tracks the whole fleet. It never changes the machine.

**Status: slice 1 of 3.** Only the scanner core works, from saved snapshots. The server, delivery and live collection are designed (`SPEC.md`, `docs/`) but not built.

## Run it
Python 3.10+, standard library only.
```
python3 -m vasthost scan --snapshot fixtures/dead_driver.json   # prints a report and saves it
python3 -m vasthost show vasthost-reports/<file>.json           # re-read a saved report
```
Exit codes for `scan`: 0 pass or warn, 1 error, 2 usage or not implemented, 3 any fail, 4 unknown only. Fixtures: `healthy`, `dead_driver`, `hung`, `no_nvidia_smi`.

## Test it
```
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # once
./check.sh        # compile, ruff, mypy, 27 tests; fails if ruff or mypy is missing
```

## Key decisions
| Decision | Tradeoff |
|---|---|
| Checks are pure functions over a **snapshot** of command output, separate from the collector | Testable without a GPU and replayable from a file; a check can only see what the collector gathers |
| **Analyze on the server at ingest**, from a queue, storing findings | Fast reads and queued load; fixing a check does not re-evaluate old data (re-analysis is later) |
| **Diagnose and print fixes, never auto-fix**; every risky fix warns about active rentals | Safer on machines that earn money; the operator runs the commands |
| Scanner runs as **root, read-only**, from a fixed command allowlist | `dmesg` is restricted otherwise; allowlist limits what sensitive data is collected |
| Failed posts kept in an **outbox** and retried; manual `upload` as a fallback | A sick host's evidence survives an outage; a bounded outbox can drop old reports |
| **Standard library only**, SQLite as the queue | Nothing to install on hosts; no TLS or accounts, so run behind a proxy or VPN with one shared token |
| `unknown` is its own status | A check that could not look is never shown as healthy |

## Known limitations
- **Stubbed:** `scan` without `--snapshot` exits 2 ("not implemented"). No server, queue, `upload` or outbox yet.
- **Checks are guesses:** one check (`driver-visible`). Its patterns and the fixtures come from forum posts and hand-written samples, not our own hardware; every finding is labelled unverified. The exit code of a dead-driver `nvidia-smi` is unconfirmed.
- Cannot see hosts the owner cannot reach, or outside reachability (closed ports, NAT).
- Open review findings: `docs/KNOWN_ISSUES.md`. Tested only on Python 3.15.

## Next steps
1. Fix `docs/KNOWN_ISSUES.md` item 6 (timezone-aware `taken_at`), then slice 2: server, queue, auth, `GET /api/hosts`, outbox, `upload` (`docs/SERVER.md`).
2. Slice 3: live collector, timeouts and lock file, widened `driver-visible`, `gpu-xid` (`docs/SCANNER.md`).
3. Run on one real host and replace fixtures with real captures; then dashboard, more checks, redaction.
