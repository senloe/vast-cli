# Known issues (from the slice 1 review; to come back to)

Findings 1 to 3 of that review (terminal escapes in `show`, IPv6 scope ids, tracebacks on hostile input) are fixed. The rest are open.

| # | Sev | Where | Problem | Fix | When |
|---|---|---|---|---|---|
| 4 | low | `report.py` `render_report` | `show` prints the file's `status` without recomputing it; a report marked `pass` with a FAIL finding prints "Overall: PASS", and `show` always exits 0 | compute `overall_status` from the parsed findings; consider exiting with the scan exit code | slice 2 |
| 5 | low | `snapshot.py` `HOST_ID_RE` | `$` matches before a trailing newline, so `host_id="abc\n"` is accepted | use `fullmatch` | slice 2 (before host_id is a key or in logs) |
| 6 | low | `snapshot.py` `taken_at` | naive, date-only and far-future timestamps are accepted; the server's "newer than stored" compare needs aware datetimes and must reject more than 1 day ahead | require a timezone, parse to aware, reject future values | **before slice 2 server work** |
| 7 | low | `snapshot.py`, `report.py` loaders | input files are read with no size cap, so a huge file or `/dev/zero` hangs or exhausts memory | read at most ~8 MB, else error | slice 2, with the server body cap |
| 8 | low | `report.py` `save_report` | a failed write can leave an empty or partial 0600 file; an existing `--out` directory keeps its old mode (a warning is printed, after saving) | write to a temp name then `os.replace`; consider refusing a group/world-readable dir | slice 2 (the outbox needs this) |
| 9 | low | tests | no golden-output test (spec says "output matches the fixture"); no warn fixture, so exit 0 for warn is untested through the CLI | add a warn fixture and tests; reword the spec line if golden output is not wanted | slice 2 |
| 10 | low | `checks.py` `GPU_ROW_RE` | can match process-table rows, so a table with no GPUs could pass instead of warn | replaced by `nvidia-smi -L` in the slice 3 collector | slice 3 |

Also open: the exit code of a dead-driver `nvidia-smi` is unverified (see `docs/SCANNER.md`), and Python 3.10 compatibility was not tested (only 3.15 here).
