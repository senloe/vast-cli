# vasthost: diagnose Vast.ai host machines, fleet-wide

## Problem
Operators of many Vast.ai hosts (up to hundreds) who have shell access to them. When a machine goes offline, unlists or fails verification, the symptom doesn't point to a cause: driver dead after a kernel update, Xid/PCIe errors, broken DNS, daemon down, SSH password login on. Vast doesn't support getting machines working, and there is no single place to see the whole fleet.

## Goal
A root scanner on each host checks it locally, explains what's wrong with copy-pasteable fixes (never auto-applied), keeps the report on disk, and sends it to one central server that keeps fleet status.

## Main flow
1. On each host (root, systemd timer or by hand): `vasthost scan` collects command outputs into a snapshot, runs the checks, prints the report and saves it locally. `vasthost show report.json` re-reads one anywhere.
2. With `--server URL` the report is also posted. If the post fails it stays in the host's outbox and the next scan retries it (oldest first, capped at 20, oldest dropped with a warning). `vasthost upload report.json` sends one manually from any machine that can reach the server.
3. The operator runs `vasthost serve` (token from `VASTHOST_TOKEN`). It queues each snapshot; a worker analyzes it and stores findings and status.
4. The operator reads `GET /api/hosts` and `GET /api/hosts/<id>` (token required). A dashboard comes later.

## Must have
1. **Snapshot + analyzer.** Checks are pure functions over a versioned snapshot. Statuses: pass / warn / fail / `unknown` (couldn't look). Check: dead-driver fixture gives `fail` with cause and fix; healthy passes; an unreadable `nvidia-smi` gives `unknown`, never `pass` (the dmesg case arrives with slice 3's Xid check).
2. **Scan CLI + local report.** `scan [--snapshot file] [--out DIR]` prints and saves a report (snapshot + findings + host IPs), mode 0600. `show` reads it. Check: output matches the fixture; the saved file has mode 0600.
3. **Server ingest + queue + read API.** `POST /api/snapshots` validates, queues, returns 202; a worker analyzes at ingest. `GET /api/hosts` lists status, IPs, last_seen, silent flag. Check: two posted fixtures appear; bad or missing token gives 401 (GET too); bad, oversized or unknown-version input gives 400; a crashing job is marked failed and the next job still runs.
4. **Delivery.** `scan --server`, outbox retry, `upload`. Check: server down, so the report is saved to the outbox, exit non-zero; after restart the next scan delivers it; an uploaded report shows the host's own IP, not the uploader's.

## Later (in order)
1. `GET /api/hosts/<id>`; more checks: Xid/PCIe, DNS to Vast, daemon running, CUDA/driver minimum, SSH password login
2. Redact key/token/password lines in saved output; GPU count, Docker disk space, NTP checks; systemd unit and timer example
3. Dashboard (server-rendered HTML): counts, top problems, host page
4. Scan history, retention, filters; re-analyze stored snapshots after a check changes
5. Disk health, thermals, ports, bandwidth checks

## Not doing
- Auto-fixing: risky on revenue-earning machines
- Dashboard this session: postponed
- Hosts the owner can't reach, or external reachability (closed ports, NAT): no scan, no analysis; the server's silent flag is the only signal (known limits)
- TLS or user accounts: single owner, put a proxy or VPN in front
- Anything using Vast internal data or APIs; alerting

## Assumptions
- One owner runs hosts, scanners and server; one shared token means one trust domain, so a token holder can post as any host (accepted).
- Scanner runs as root, read-only, from a fixed allowlist of commands (no `ps` args, env or whole config files); reports and outbox are 0600 in a 0700 dir. Redaction is Later (my pick, not yet confirmed).
- `host_id` defaults to `/etc/machine-id`, else hostname; IPs come from the snapshot. Silent threshold 24h (`--silent-hours`).
- Fix text always warns: no reboot or container stop during active rentals.
- Fixtures are hand-written guesses; the first check is labelled unverified until run on a real host.

## Open questions
- Real `nvidia-smi`/`dmesg` captures; minimum driver version; daemon service name; scan interval.
- Redaction now or Later (above).

## Stack
Python 3 stdlib (`http.server`, `sqlite3`, `threading`, `unittest`): no dependencies, already on Ubuntu hosts. SQLite is the queue (one table, one polling worker thread). `check.sh`: compileall + unittest, plus ruff/mypy if you allow them.

## Data model
- `Snapshot`: schema_version, scanner_version, host_id (`^[A-Za-z0-9._-]{1,64}$`), hostname, host_ips[] (validated), taken_at, commands{name: {exit_code, stdout, stderr, error?, timed_out?}}
- `Finding`: check_id, status, title, cause, fix[]
- `Report` (file): snapshot + findings; the server re-analyzes the snapshot and ignores local findings.
- `Host`: host_id, ips, last_seen (server receive time), taken_at of latest, status, findings[]
- `Job`: id, host_id, received_at, raw_snapshot, state (pending/processing/done/failed), attempts (max 3), error

## Edge cases
- Status rank fail > unknown > warn > pass; a host with only pending jobs shows `pending`.
- Host state updates only if `taken_at` is newer than stored; future `taken_at` beyond 1 day is rejected.
- Unknown schema major version: 400; unknown extra fields accepted.
- Server: constant-time token compare, body cap by Content-Length (1 MB), per-command output cap, parameterized SQL, binds 127.0.0.1 unless `--bind`.
- Report filenames are timestamp + random id, never host_id. On startup `processing` jobs reset to `pending`.
- A check that raises becomes `unknown`; missing command or permission is data. No token set: server, scan --server and upload refuse to run. `VASTHOST_TOKEN` is listed in `.env.example`.

## Slices
Budget 45 min: about 36 to build, last 9 for review and docs. Stop after each for diff review.
1. **Scanner core** [DONE] (done when `scan --snapshot fixture` prints and saves a report, `show` reads it, `./check.sh` passes): snapshot format, `driver-visible` check, report file, `show`; fills in CLAUDE.md and `check.sh`.
2. **Server and delivery** (done when a fixture scanned with `--server` appears in `GET /api/hosts`): `serve`, queue, worker, auth, read API, `scan --server`, outbox, `upload`, `.env.example`.
3. **Live collector** (done when `scan` with no snapshot runs on a real host): allowlisted commands, per-command timeout, lock file, plus the Xid check. A first run on one real host is the acceptance step.

**Riskiest part:** the server pipeline (slice 2) is the largest piece and now starts second, so slice 1 does not test it. Slice 1 reduces the risk by fixing the snapshot and report format that slice 2 consumes.
