"""Command line: thin I/O layer over snapshot, checks and report."""

import argparse
import sys

from .report import (
    build_report,
    dir_is_open,
    load_report,
    render_report,
    safe_text,
    save_report,
)
from .snapshot import load_snapshot

DEFAULT_OUT = "vasthost-reports"
# Exit codes: 0 pass/warn, 1 error, 2 usage/not implemented, 3 any fail, 4 unknown only.
EXIT_BY_STATUS = {"pass": 0, "warn": 0, "unknown": 4, "fail": 3}


def cmd_scan(args: argparse.Namespace) -> int:
    if not args.snapshot:
        print("error: live collection is not implemented yet (slice 3). "
              "Use --snapshot FILE.", file=sys.stderr)
        return 2
    snap = load_snapshot(args.snapshot)
    report = build_report(snap)
    print(render_report(report))
    try:
        path = save_report(report, args.out, snap)
    except OSError as e:
        print(f"\nerror: report NOT saved: {e.strerror or e}", file=sys.stderr)
        return 1
    print(f"\nReport saved to {path}")
    if dir_is_open(args.out):
        print(f"warning: {args.out} is readable by other users; reports can contain "
              f"sensitive output. Run: chmod 700 {args.out}", file=sys.stderr)
    return EXIT_BY_STATUS[report["status"]]


def cmd_show(args: argparse.Namespace) -> int:
    print(render_report(load_report(args.report)))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vasthost")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="check this host and save a report")
    s.add_argument("--snapshot", help="read a saved snapshot instead of running commands")
    s.add_argument("--out", default=DEFAULT_OUT, help="report directory")
    s.set_defaults(func=cmd_scan)
    h = sub.add_parser("show", help="print a saved report")
    h.add_argument("report")
    h.set_defaults(func=cmd_show)
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, RecursionError) as e:
        # ValueError covers SnapshotError, bad JSON, bad encodings and over-long ints.
        print(f"error: {safe_text(getattr(e, 'strerror', None) or e)}", file=sys.stderr)
        return 1
