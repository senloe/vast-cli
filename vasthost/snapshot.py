"""Snapshot: raw command outputs from one host. Pure data, no I/O except load."""

import ipaddress
import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from . import SCHEMA_VERSION

HOST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class SnapshotError(ValueError):
    """Raised with a human-readable reason when a snapshot is invalid."""


@dataclass
class CommandResult:
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    error: str | None = None  # e.g. "not found", "permission denied"
    timed_out: bool = False


@dataclass
class Snapshot:
    schema_version: int
    scanner_version: str
    host_id: str
    hostname: str
    host_ips: list[str]
    taken_at: str
    commands: dict[str, CommandResult] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "scanner_version": self.scanner_version,
            "host_id": self.host_id,
            "hostname": self.hostname,
            "host_ips": self.host_ips,
            "taken_at": self.taken_at,
            "commands": {
                k: {
                    "exit_code": v.exit_code,
                    "stdout": v.stdout,
                    "stderr": v.stderr,
                    "error": v.error,
                    "timed_out": v.timed_out,
                }
                for k, v in self.commands.items()
            },
        }


def _require(d: dict, key: str, typ: type):
    if key not in d:
        raise SnapshotError(f"missing field '{key}'")
    if not isinstance(d[key], typ) or (typ is int and isinstance(d[key], bool)):
        raise SnapshotError(f"field '{key}' must be {typ.__name__}")
    return d[key]


def _parse_command(name: str, c: dict) -> CommandResult:
    code, error = c.get("exit_code"), c.get("error")
    if code is not None and (not isinstance(code, int) or isinstance(code, bool)):
        raise SnapshotError(f"command '{name}': exit_code must be an integer or null")
    if error is not None and not isinstance(error, str):
        raise SnapshotError(f"command '{name}': error must be a string or null")
    for key in ("stdout", "stderr"):
        if not isinstance(c.get(key, ""), str):
            raise SnapshotError(f"command '{name}': {key} must be a string")
    timed_out = c.get("timed_out", False)
    if not isinstance(timed_out, bool):
        raise SnapshotError(f"command '{name}': timed_out must be true or false")
    return CommandResult(code, c.get("stdout", ""), c.get("stderr", ""), error, timed_out)


def parse_snapshot(data: object) -> Snapshot:
    """Validate untrusted data (file or HTTP body) into a Snapshot."""
    if not isinstance(data, dict):
        raise SnapshotError("snapshot must be a JSON object")
    version = _require(data, "schema_version", int)
    if version != SCHEMA_VERSION:
        raise SnapshotError(
            f"unsupported schema_version {version} (this build reads {SCHEMA_VERSION})"
        )
    host_id = _require(data, "host_id", str)
    if not HOST_ID_RE.match(host_id):
        raise SnapshotError("host_id must match [A-Za-z0-9._-]{1,64}")
    ips = _require(data, "host_ips", list)
    for ip in ips:
        if not isinstance(ip, str):
            raise SnapshotError(f"invalid host IP {ip!r}")
        if "%" in ip:  # IPv6 scope ids can contain arbitrary characters
            raise SnapshotError(f"invalid host IP {ip!r}")
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            raise SnapshotError(f"invalid host IP {ip!r}") from None
    taken_at = _require(data, "taken_at", str)
    try:
        # The replace() is needed: Python < 3.11 (Ubuntu 22.04 has 3.10) rejects "Z".
        datetime.fromisoformat(taken_at.replace("Z", "+00:00"))  # noqa: FURB162
    except ValueError:
        raise SnapshotError("taken_at must be an ISO-8601 timestamp") from None
    raw_cmds = _require(data, "commands", dict)
    commands: dict[str, CommandResult] = {}
    for name, c in raw_cmds.items():
        if not isinstance(c, dict):
            raise SnapshotError(f"command '{name}' must be an object")
        commands[name] = _parse_command(name, c)
    return Snapshot(
        schema_version=version,
        scanner_version=str(data.get("scanner_version", "unknown")),
        host_id=host_id,
        hostname=str(data.get("hostname", "")),
        host_ips=ips,
        taken_at=taken_at,
        commands=commands,
    )


def load_snapshot(path: str) -> Snapshot:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise SnapshotError(f"cannot read {path}: {e.strerror}") from None
    except json.JSONDecodeError as e:
        raise SnapshotError(f"{path} is not valid JSON: {e}") from None
    return parse_snapshot(data)
