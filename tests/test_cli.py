import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from vasthost.cli import main

FIX = Path(__file__).resolve().parent.parent / "fixtures"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ScanAndShow(unittest.TestCase):
    def test_scan_prints_saves_0600_and_show_rereads(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = os.path.join(tmp, "reports")
            code, out, _ = run("scan", "--snapshot", str(FIX / "dead_driver.json"),
                               "--out", out_dir)
            self.assertEqual(code, 0)
            self.assertIn("FAIL", out)
            self.assertIn("NVIDIA driver not responding", out)
            files = os.listdir(out_dir)
            self.assertEqual(len(files), 1)
            self.assertNotIn("host-17", files[0])  # host_id never in filenames
            path = os.path.join(out_dir, files[0])
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(out_dir).st_mode), 0o700)
            with open(path) as f:
                self.assertEqual(json.load(f)["status"], "fail")
            code, shown, _ = run("show", path)
            self.assertEqual(code, 0)
            self.assertIn("NVIDIA driver not responding", shown)

    def test_healthy_scan_reports_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run("scan", "--snapshot", str(FIX / "healthy.json"),
                               "--out", tmp)
            self.assertEqual(code, 0)
            self.assertIn("Overall: PASS", out)

    def test_bad_snapshot_gives_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.json")
            Path(bad).write_text("{not json")
            code, _, err = run("scan", "--snapshot", bad, "--out", tmp)
            self.assertEqual(code, 1)
            self.assertIn("not valid JSON", err)
            code, _, err = run("scan", "--snapshot", os.path.join(tmp, "nope"),
                               "--out", tmp)
            self.assertEqual(code, 1)
            self.assertIn("cannot read", err)

    def test_live_scan_is_flagged_as_not_implemented(self):
        code, _, err = run("scan")
        self.assertEqual(code, 2)
        self.assertIn("not implemented", err)

    def test_show_rejects_non_report(self):
        code, _, err = run("show", str(FIX / "healthy.json"))
        self.assertEqual(code, 1)
        self.assertIn("not a vasthost report", err)


if __name__ == "__main__":
    unittest.main()
