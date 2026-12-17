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
            self.assertEqual(code, 3)  # any fail finding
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

    def test_exit_codes_by_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, expected in [("healthy", 0), ("dead_driver", 3),
                                   ("hung", 3), ("no_nvidia_smi", 4)]:
                code, _, _ = run("scan", "--snapshot", str(FIX / f"{name}.json"),
                                 "--out", tmp)
                self.assertEqual(code, expected, name)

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

    def make_report(self, tmp, mutate):
        rpt = os.path.join(tmp, "r")
        run("scan", "--snapshot", str(FIX / "dead_driver.json"), "--out", rpt)
        path = os.path.join(rpt, os.listdir(rpt)[0])
        with open(path) as f:
            data = json.load(f)
        mutate(data)
        out = os.path.join(tmp, "hostile.json")
        Path(out).write_text(json.dumps(data))  # json.dumps escapes surrogates safely
        return out

    def test_show_neutralizes_terminal_escapes_and_surrogates(self):
        with tempfile.TemporaryDirectory() as tmp:
            def hostile(d):
                d["findings"][0]["title"] = "x\x1b]0;PWNED\x07\x1b[2J"
                d["findings"][0]["fix"] = ["ok\x1b[8m hidden", "bad \ud800 surrogate"]
            code, out, _ = run("show", self.make_report(tmp, hostile))
            self.assertEqual(code, 0)
            self.assertNotIn("\x1b", out)
            self.assertNotIn("\x07", out)
            self.assertIn("\\x1b[8m hidden", out)
            self.assertIn("\\ud800", out)

    def test_hostile_input_never_gives_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = {
                "bigint": '{"schema_version": ' + "9" * 5000 + "}",
                "deep": "[" * 100000,
                "not-utf8": b"\xff\xfe\x00",
            }
            for name, content in cases.items():
                path = os.path.join(tmp, f"{name}.json")
                mode = "wb" if isinstance(content, bytes) else "w"
                with open(path, mode) as f:
                    f.write(content)
                for argv in (("scan", "--snapshot", path, "--out", tmp), ("show", path)):
                    code, _, err = run(*argv)
                    self.assertEqual(code, 1, (name, argv[0]))
                    self.assertTrue(err.startswith("error:"), (name, argv[0]))

    def test_live_scan_is_flagged_as_not_implemented(self):
        code, _, err = run("scan")
        self.assertEqual(code, 2)
        self.assertIn("not implemented", err)

    def test_show_survives_odd_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            rpt = os.path.join(tmp, "r")
            code, _, _ = run("scan", "--snapshot", str(FIX / "dead_driver.json"), "--out", rpt)
            path = os.path.join(rpt, os.listdir(rpt)[0])
            with open(path) as f:
                data = json.load(f)
            data["findings"][0]["future_field"] = 1  # newer scanner adds a key
            ok = os.path.join(tmp, "ok.json"); Path(ok).write_text(json.dumps(data))
            self.assertEqual(run("show", ok)[0], 0)
            for mutate in (lambda d: d["findings"][0].update(status="error"),
                           lambda d: d.pop("status"),
                           lambda d: d.update(findings="x")):
                bad = json.loads(json.dumps(data)); mutate(bad)
                p = os.path.join(tmp, "bad.json"); Path(p).write_text(json.dumps(bad))
                code, _, err = run("show", p)
                self.assertEqual(code, 1)
                self.assertTrue(err.startswith("error:"))

    def test_io_errors_are_clean_and_unsaved_report_is_not_claimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run("scan", "--snapshot", tmp, "--out", tmp)  # a directory
            self.assertEqual(code, 1)
            self.assertIn("error:", err)
            blocker = os.path.join(tmp, "file"); Path(blocker).write_text("x")
            code, out, err = run("scan", "--snapshot", str(FIX / "healthy.json"),
                                 "--out", os.path.join(blocker, "sub"))
            self.assertEqual(code, 1)
            self.assertIn("NOT saved", err)
            self.assertNotIn("Report saved", out)
            binary = os.path.join(tmp, "bin.json"); Path(binary).write_bytes(b"\xff\xfe\x00")
            self.assertEqual(run("scan", "--snapshot", binary, "--out", tmp)[0], 1)

    def test_open_output_dir_triggers_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.chmod(tmp, 0o755)
            code, _, err = run("scan", "--snapshot", str(FIX / "healthy.json"), "--out", tmp)
            self.assertEqual(code, 0)
            self.assertIn("readable by other users", err)

    def test_show_rejects_non_report(self):
        code, _, err = run("show", str(FIX / "healthy.json"))
        self.assertEqual(code, 1)
        self.assertIn("not a vasthost report", err)


if __name__ == "__main__":
    unittest.main()
