# vasthost scanner: collection, signals and checks (DRAFT for slice 3)

Grounded in a short search for real captures. Sources are user forum posts unless noted, so treat patterns as likely, not guaranteed. Fixtures built from them must say where the text came from.

## Collector allowlist (read-only, root, 10 s timeout each, output capped)
| Name in snapshot | Command | Why |
|---|---|---|
| `nvidia-smi` | `nvidia-smi` | failure messages, hang detection, header |
| `nvidia-smi-list` | `nvidia-smi -L` | stable GPU list (replaces scraping the table) |
| `nvidia-smi-csv` | `nvidia-smi --query-gpu=index,name,pci.bus_id,driver_version --format=csv,noheader` | per-GPU facts |
| `dmesg` | `dmesg`, **filtered by the collector** to lines matching `NVRM\|Xid\|AER\|pcieport\|nvidia`, last 2000 | Xid and driver errors; filtering also limits sensitive data and size |
| `nvidia-version` | `/proc/driver/nvidia/version` | kernel module version |
| `uname` | `uname -r` | kernel version |
| `machine-id`, `hostname`, `ip-addr` | `/etc/machine-id`, `hostname`, `ip -o addr` | host identity and IPs |
Added later: `nslookup` (DNS to Vast), `systemctl is-active <daemon>` (service name unknown). Never collected: `ps` arguments, environment, whole config files, anything that resets or reloads a GPU.

## Checks (statuses: fail / warn / unknown / pass)
**driver-visible** (exists in slice 1; widened in slice 3)
- fail: non-zero exit, a timeout, or any of these (case-insensitive, whitespace-tolerant): "couldn't communicate with the nvidia driver", "driver/library version mismatch", "unable to determine the device handle", "gpu is lost", "fallen off the bus". Also `NVRM: API mismatch` in `dmesg` (kernel module and userspace versions differ, typically after an update); fix: make the versions match, then reboot only if no rentals.
- warn: driver answers but `nvidia-smi -L` lists no GPUs.
- unknown: command missing or no exit code.
- Exit code for a dead driver is **unverified**: no source stated it.

**gpu-xid** (slice 3)
- Parse with `NVRM: Xid \(PCI:([0-9a-fA-F:.]+)\):\s*(\d+)`; tolerate an optional `pid=..., name=...`, any timestamp style (`dmesg -T`, raw `[seconds]`, syslog prefix), and PCI addresses with or without `.N`.
- 79 fail (fell off the bus, often PCIe link or power: reseat, check power, support). 48 fail (double-bit ECC). 62 fail (microcontroller halt, GPU reset needed). 95 fail (uncontained memory error). 154 fail (driver says GPU reset required). 94 warn (contained; affected app restarts). 74 fail only on A100/H-class (NVLink), else ignore. Any other Xid: warn, "unmapped Xid N, see NVIDIA's Xid catalog".
- Every fix that resets, reboots or stops containers carries the active-rentals warning.
- unknown if `dmesg` is unreadable (never pass).

## Findings carry evidence
`Finding` gains `evidence[]`: up to 5 matching output lines (and the PCI address when known), so an operator can see why. Additive field, so `schema_version` stays 1 and older `show` ignores it.

## Fixtures
Rebuild from the captured snippets, each labelled with its source URL and driver version (535 style with `pid=`, newer style without, L40S with Xid 154). Still hand-copied, so they stay "unverified on our hardware".

## Not captured (still guesses)
PCIe AER lines; real lines for Xid 48/61/62/74/94/95; a healthy multi-GPU table; the exit code of a dead-driver `nvidia-smi`; Vast-specific failure text.

## Sources
NVIDIA forums: driver not communicating (…/t/264094), version mismatch (…/t/258356), Xid 79 on 4090 (…/t/288976), device handle error (…/t/272161), L40S (…/t/345185). NVIDIA Xid catalog: docs.nvidia.com/deploy/xid-errors/analyzing-xid-catalog.html. Vast: docs.vast.ai/host/machine-offline.
