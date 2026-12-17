"""Checks: pure functions Snapshot -> Finding. No subprocess, no file access."""

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from .snapshot import Snapshot

PASS, WARN, FAIL, UNKNOWN = "pass", "warn", "fail", "unknown"
RANK = {PASS: 0, WARN: 1, UNKNOWN: 2, FAIL: 3}

GPU_ROW_RE = re.compile(r"^\|\s+\d+\s+\S", re.MULTILINE)  # e.g. "|   0  NVIDIA ..."

RENTAL_NOTE = "Do not reboot or stop containers while the machine has active rentals."


@dataclass
class Finding:
    check_id: str
    status: str
    title: str
    cause: str = ""
    fix: list[str] = field(default_factory=list)
    note: str = ""  # e.g. "unverified against real output"

    def to_dict(self) -> dict:
        return asdict(self)


def driver_visible(snap: Snapshot) -> Finding:
    cid = "driver-visible"
    note = "Unverified against real nvidia-smi output; fixtures are approximations."
    r = snap.commands.get("nvidia-smi")
    if r is None or r.error:
        why = r.error if r else "not collected"
        return Finding(
            cid, UNKNOWN, "Could not run nvidia-smi",
            cause=f"nvidia-smi unavailable ({why}). The driver may not be installed, or "
                  "the scanner lacks permission.",
            fix=["which nvidia-smi", "ls /dev/nvidia*"], note=note,
        )
    if r.timed_out:
        return Finding(
            cid, FAIL, "nvidia-smi hung",
            cause="nvidia-smi did not return in time, which usually means a GPU or "
                  "the driver is stuck.",
            fix=["sudo dmesg | grep -iE 'nvrm|xid'", RENTAL_NOTE], note=note,
        )
    if r.exit_code is None:
        return Finding(
            cid, UNKNOWN, "nvidia-smi result incomplete",
            cause="The snapshot has no exit code for nvidia-smi and no error or "
                  "timeout, so the result cannot be judged.",
            fix=["Re-run the scan."], note=note,
        )
    text = f"{r.stdout}\n{r.stderr}".lower()
    if r.exit_code != 0 or "couldn't communicate with the nvidia driver" in text:
        return Finding(
            cid, FAIL, "NVIDIA driver not responding",
            cause="The kernel driver is not loaded or is mismatched with the userspace "
                  "libraries, often after a kernel or OS update.",
            fix=["dkms status", "sudo dmesg | grep -iE 'nvrm|nvidia'",
                 ("# If the module is missing for the running kernel, reinstall the driver "
                  "package for your distro, then reboot."), RENTAL_NOTE],
            note=note,
        )
    if not GPU_ROW_RE.search(r.stdout):
        return Finding(
            cid, WARN, "nvidia-smi ran but listed no GPUs",
            cause="The driver is loaded but no GPU was reported.",
            fix=["lspci | grep -i nvidia", "sudo dmesg | grep -iE 'nvrm|xid|pcie'"],
            note=note,
        )
    return Finding(cid, PASS, "NVIDIA driver responding", note=note)


CHECKS: list[Callable[[Snapshot], Finding]] = [driver_visible]


def run_checks(snap: Snapshot) -> list[Finding]:
    """Run every check; a check that raises becomes an `unknown` finding."""
    findings = []
    for check in CHECKS:
        try:
            findings.append(check(snap))
        except Exception as e:  # noqa: BLE001 - one bad check must not kill the scan
            findings.append(Finding(
                check.__name__.replace("_", "-"), UNKNOWN, "Check crashed",
                cause=f"{type(e).__name__}: {e}"))
    return findings


def overall_status(findings: list[Finding]) -> str:
    return max((f.status for f in findings), key=RANK.__getitem__, default=PASS)
