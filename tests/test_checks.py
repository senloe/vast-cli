import copy
import json
import unittest
from pathlib import Path

from vasthost.checks import FAIL, PASS, UNKNOWN, WARN, driver_visible, run_checks
from vasthost.snapshot import SnapshotError, load_snapshot, parse_snapshot

FIX = Path(__file__).resolve().parent.parent / "fixtures"


def load(name):
    return load_snapshot(str(FIX / f"{name}.json"))


class DriverVisible(unittest.TestCase):
    def test_dead_driver_fails_with_cause_and_fix(self):
        f = driver_visible(load("dead_driver"))
        self.assertEqual(f.status, FAIL)
        self.assertTrue(f.cause)
        self.assertTrue(any("dkms" in s for s in f.fix))
        self.assertTrue(any("rentals" in s for s in f.fix))

    def test_healthy_passes(self):
        self.assertEqual(driver_visible(load("healthy")).status, PASS)

    def test_missing_command_is_unknown_never_pass(self):
        self.assertEqual(driver_visible(load("no_nvidia_smi")).status, UNKNOWN)

    def test_hung_command_fails(self):
        self.assertEqual(driver_visible(load("hung")).status, FAIL)

    def test_no_gpus_listed_warns(self):
        snap = load("healthy")
        snap.commands["nvidia-smi"].stdout = "NVIDIA-SMI 550\n"
        self.assertEqual(driver_visible(snap).status, WARN)

    def test_crashing_check_becomes_unknown(self):
        snap = load("healthy")
        snap.commands = None  # makes the check raise
        self.assertEqual(run_checks(snap)[0].status, UNKNOWN)


class CheckLogic(unittest.TestCase):
    def test_has_failed_text_with_exit_zero_does_not_fail(self):
        snap = load("healthy")
        snap.commands["nvidia-smi"].stderr = "warning: a helper has failed, ignoring"
        self.assertEqual(driver_visible(snap).status, PASS)

    def test_null_exit_code_is_unknown_not_dead_driver(self):
        snap = load("healthy")
        snap.commands["nvidia-smi"].exit_code = None
        self.assertEqual(driver_visible(snap).status, UNKNOWN)

    def test_driver_message_fails_even_with_exit_zero(self):
        snap = load("healthy")
        snap.commands["nvidia-smi"].stderr = "couldn't communicate with the NVIDIA driver"
        self.assertEqual(driver_visible(snap).status, FAIL)


class SnapshotValidation(unittest.TestCase):
    def good(self):
        return json.loads((FIX / "healthy.json").read_text())

    def test_valid(self):
        parse_snapshot(self.good())

    def test_rejects_other_schema_version(self):
        d = self.good(); d["schema_version"] = 2
        with self.assertRaises(SnapshotError):
            parse_snapshot(d)

    def test_rejects_bad_host_id_and_ip_and_time(self):
        for key, val in [("host_id", "../etc"), ("host_ips", ["nope"]),
                         ("taken_at", "yesterday")]:
            d = copy.deepcopy(self.good()); d[key] = val
            with self.assertRaises(SnapshotError, msg=key):
                parse_snapshot(d)

    def test_rejects_ipv6_scope_id_with_odd_characters(self):
        for ip in ("fe80::1%eth0", "fe80::1%\x1b[31mEVIL"):
            d = copy.deepcopy(self.good()); d["host_ips"] = [ip]
            with self.assertRaises(SnapshotError, msg=ip):
                parse_snapshot(d)

    def test_rejects_missing_field_and_non_object(self):
        d = self.good(); del d["commands"]
        for bad in (d, [], "x"):
            with self.assertRaises(SnapshotError):
                parse_snapshot(bad)

    def test_rejects_wrong_types(self):
        cases = [("schema_version", True), ("host_ips", [16909060])]
        for key, val in cases:
            d = copy.deepcopy(self.good()); d[key] = val
            with self.assertRaises(SnapshotError, msg=key):
                parse_snapshot(d)
        for field, val in [("exit_code", "0"), ("exit_code", True), ("stdout", None),
                           ("error", 5), ("timed_out", "yes")]:
            d = copy.deepcopy(self.good()); d["commands"]["nvidia-smi"][field] = val
            with self.assertRaises(SnapshotError, msg=field):
                parse_snapshot(d)

    def test_ignores_unknown_extra_fields(self):
        d = self.good(); d["future_field"] = 1
        parse_snapshot(d)


if __name__ == "__main__":
    unittest.main()
