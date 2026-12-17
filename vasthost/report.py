"""Report: snapshot + findings. Build, save (0600), load, render."""

import json
import os
import re
import uuid

from .checks import RANK, Finding, overall_status, run_checks
from .snapshot import Snapshot, SnapshotError, parse_snapshot

_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")


def safe_text(value: object) -> str:
    """Make untrusted text safe to print: control characters (terminal escapes)
    and lone surrogates become visible \\xNN / \\uNNNN sequences."""
    def esc(m: re.Match[str]) -> str:
        c = ord(m.group())
        return f"\\x{c:02x}" if c < 0x100 else f"\\u{c:04x}"
    return _UNSAFE.sub(esc, str(value))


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
    if data.get("status") not in RANK:
        raise SnapshotError(f"{path}: bad or missing report status")
    if not isinstance(data["findings"], list):
        raise SnapshotError(f"{path}: findings must be a list")
    for raw in data["findings"]:
        finding_from_dict(raw, path)
    return data


def finding_from_dict(raw: object, where: str = "report") -> Finding:
    """Build a Finding from untrusted data; unknown extra keys are ignored."""
    if not isinstance(raw, dict):
        raise SnapshotError(f"{where}: each finding must be an object")
    if raw.get("status") not in RANK:
        raise SnapshotError(f"{where}: finding has bad status {raw.get('status')!r}")
    if not isinstance(raw.get("check_id"), str) or not isinstance(raw.get("title"), str):
        raise SnapshotError(f"{where}: finding needs string check_id and title")
    fix = raw.get("fix", [])
    if not isinstance(fix, list) or not all(isinstance(x, str) for x in fix):
        raise SnapshotError(f"{where}: finding fix must be a list of strings")
    return Finding(raw["check_id"], raw["status"], raw["title"],
                   str(raw.get("cause", "")), fix, str(raw.get("note", "")))


def dir_is_open(path: str) -> bool:
    """True if group or others can access the directory."""
    return bool(os.stat(path).st_mode & 0o077)


def render_report(report: dict) -> str:
    snap = report["snapshot"]
    ips = ", ".join(safe_text(i) for i in snap["host_ips"]) or "no IPs"
    lines = [(f"Host {safe_text(snap['host_id'])}  ({ips})  "
              f"scanned {safe_text(snap['taken_at'])}"),
             f"Overall: {report['status'].upper()}", ""]
    for raw in report["findings"]:
        f = finding_from_dict(raw)
        lines.append(f"[{ICON[f.status]}] {safe_text(f.check_id)}: {safe_text(f.title)}")
        if f.status != "pass":
            if f.cause:
                lines.append(f"       cause: {safe_text(f.cause)}")
            for step in f.fix:
                lines.append(f"       fix:   {safe_text(step)}")
        if f.note:
            lines.append(f"       note:  {safe_text(f.note)}")
    return "\n".join(lines)
