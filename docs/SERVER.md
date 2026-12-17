# vasthost server: API, queue and health design (approved)

Applies to slice 2. Stdlib only: `http.server.ThreadingHTTPServer`, `sqlite3`, `threading`.

## Config
Env: `VASTHOST_TOKEN` (required; server refuses to start without it). Flags: `--bind 127.0.0.1`, `--port 8080`, `--db fleet.db` (created 0600), `--silent-hours 24`, `--max-pending 1000`. TLS is out of scope; run behind a proxy or VPN.

## Conventions
- Prefix `/api/v1`. All JSON. Errors are `{"error": "<reason>"}` with the status below.
- Auth: `Authorization: Bearer <token>` on everything except `GET /healthz`. Constant-time compare (`hmac.compare_digest`). Wrong or missing: 401, never says which.
- Request size: `Content-Length` required (411 if absent), max 1 MiB (413). `Content-Type: application/json` (415).
- One log line per request to stderr: method, path, status, ms. Never the token or body.

## Routes
| Method | Path | Auth | Success | Errors |
|---|---|---|---|---|
| POST | `/api/v1/snapshots` | yes | **202** `{"job_id":7,"state":"pending"}`; **200** `{"job_id":7,"duplicate":true}` if (host_id, taken_at) already received | 400 invalid snapshot or unknown schema_version (reason given), 401, 411, 413, 415, **503** + `Retry-After: 30` when pending jobs >= `--max-pending` |
| GET | `/api/v1/jobs/<id>` | yes | 200 `{"id","host_id","state","attempts","error"}` | 401, 404 |
| GET | `/api/v1/hosts` | yes | 200 `{"hosts":[{"host_id","ips","seen_from","status","taken_at","last_seen","silent","pending","counts":{"fail":1,"unknown":0,"warn":0,"pass":3}}]}`; filters `?status=fail`, `?silent=true` | 400 bad filter, 401 |
| GET | `/api/v1/hosts/<host_id>` | yes | 200 host row plus `findings[]` (later slice) | 401, 404 |
| GET | `/api/v1/health` | yes | 200 detailed health (below); **503** when unhealthy | 401 |
| GET | `/healthz` | **no** | 200 `{"status":"ok"}` if the process answers; reveals nothing else | none |

`status` is the worst finding (fail > unknown > warn > pass), or `pending` if the host has jobs but none analyzed yet. `silent` is computed on read: `now - last_seen > silent_hours`. `pending` is true while a pending or processing job exists for the host.

## Queue (SQLite table, one worker thread)
```
jobs(id INTEGER PK, host_id, taken_at, received_at, seen_from, raw_snapshot,
     state CHECK IN ('pending','processing','done','failed'),
     attempts INT DEFAULT 0, not_before REAL DEFAULT 0, error,
     UNIQUE(host_id, taken_at))
hosts(host_id PK, ips, seen_from, taken_at, last_seen, status, findings)
```
- **Ingest** (HTTP thread): validate with `parse_snapshot`, `INSERT OR IGNORE` into `jobs` as `pending`, set a `threading.Event` to wake the worker, return 202. Analysis never runs in the request.
- **Worker** (one thread): claim the oldest `pending` job with `not_before <= now` in one transaction (`UPDATE ... state='processing'`), run `build_report`, then in one transaction upsert `hosts` **only if the job's `taken_at` is newer** than the stored one (stale or replayed uploads never overwrite newer state), and mark the job `done`. Sleeps on the Event, 1 s poll fallback.
- **Failure:** exception means `attempts += 1`, `error` stored, `not_before = now + 5s * 2^attempts`, back to `pending`; after 3 attempts `failed`. A failed job never blocks the next one.
- **Restart:** on startup `processing` resets to `pending` (crash recovery); `failed` jobs older than 7 days are purged.
- **Retention:** after each success keep only the newest 5 `done` jobs per host (raw snapshots are the bulk of the disk).
- **Backpressure:** 503 above `--max-pending` so a flood can't fill the disk; scanners treat 503 as "keep in outbox, retry later".
- **SQLite:** WAL mode, `busy_timeout=5000`, one connection per thread.
- **Shutdown:** SIGTERM stops accepting, lets the worker finish its current job, then exits.

## Scanner behavior on responses (slice 2, `scan --server` / `upload`)
- 200/202: delivered, remove from outbox.
- Network error, 5xx, 503, 401: keep in outbox, retry next scan (401 also prints "token rejected").
- 400/413/415: permanent, so move the file to `outbox/rejected/` with the reason, so it cannot loop forever.

## Health
- `GET /healthz`: liveness only, unauthenticated, for proxies and process supervisors.
- `GET /api/v1/health` returns `{"status":"ok|degraded|unhealthy","version","uptime_s","db_ok","worker_alive","queue":{"pending","processing","failed","oldest_pending_age_s"},"last_job_done_at","hosts":{"total","silent","fail"}}`.
  - **unhealthy** (HTTP 503): worker thread dead, or DB query fails.
  - **degraded** (HTTP 200): oldest pending job older than 300 s, or any job `failed` in the last 24 h.
  - **ok** otherwise.
- The worker records `last_job_done_at` after each job so a stuck worker (alive but not progressing) shows as degraded via the pending-age rule.

## Tests (slice 2 done-checks)
Auth on every route; 400/411/413/415/503 paths; duplicate POST returns 200; stale upload does not overwrite newer state; a crashing analysis retries 3 times, ends `failed`, and the next job still completes; restart resets `processing`; retention keeps 5; `/healthz` unauthenticated while `/api/v1/health` needs a token; health turns `unhealthy` with a dead worker and `degraded` with an old pending job.

## Decisions I made without asking
`/api/v1` prefix; 202 with job id plus a job-status route; unauthenticated `/healthz` only; duplicate detection on (host_id, taken_at); permanent-reject folder in the outbox.
