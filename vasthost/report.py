"""Report: snapshot + findings. Build, save (0600), load, render."""

import json
import os
import uuid

from .checks import Finding, overall_status, run_checks
from .snapshot import Snapshot, SnapshotError, parse_snapshot

ICON = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "unknown": "????"}


def build_report(snap: Snapshot) -> dict:
    findings = run_checks(snap)
    return {
        "status": overall_status(findings),
        "snapshot": snap.to_dict(),
        "findings": [f.to_dict() for f in findings],
    }


def report_filename(snap: Snapshot) -> str:
    # Never uses host_id: a hostile id must not influence paths.
    stamp = "".join(c for c in snap.taken_at if c.isdigit())[:14] or "unknown"
    return f"{stamp}-{uuid.uuid4().hex[:8]}.json"


def save_report(report: dict, out_dir: str, snap: Snapshot) -> str:
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    path = os.path.join(out_dir, report_filename(snap))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return path


def load_report(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise SnapshotError(f"cannot read {path}: {e.strerror}") from None
    except json.JSONDecodeError as e:
        raise SnapshotError(f"{path} is not valid JSON: {e}") from None
    if not isinstance(data, dict) or "snapshot" not in data or "findings" not in data:
        raise SnapshotError(f"{path} is not a vasthost report")
    parse_snapshot(data["snapshot"])  # validate
    return data


def render_report(report: dict) -> str:
    snap = report["snapshot"]
    lines = [f"Host {snap['host_id']}  ({', '.join(snap['host_ips']) or 'no IPs'})  "
             f"scanned {snap['taken_at']}",
             f"Overall: {report['status'].upper()}", ""]
    for raw in report["findings"]:
        f = Finding(**raw)
        lines.append(f"[{ICON[f.status]}] {f.check_id}: {f.title}")
        if f.status != "pass":
            if f.cause:
                lines.append(f"       cause: {f.cause}")
            for step in f.fix:
                lines.append(f"       fix:   {step}")
        if f.note:
            lines.append(f"       note:  {f.note}")
    return "\n".join(lines)
