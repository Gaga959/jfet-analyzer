import subprocess
import sys
import unittest


def run_cli(*args):
    return subprocess.run([sys.executable, "main.py", *args],
                          capture_output=True, text=True, encoding="utf-8")


BASE = ("--idss", "8", "--vp", "-4", "--vdd", "15", "--rd", "2", "--rs", "1")


class TestCli(unittest.TestCase):
    def test_j4_prints_qpoint(self):               # AC-04
        r = run_cli(*BASE, "--no-plot")
        self.assertEqual(r.returncode, 0)
        self.assertIn("IDQ = 2.000 mA", r.stdout)
        self.assertIn("VGSQ = -2.000 V", r.stdout)
        self.assertIn("VDSQ = 9.000 V", r.stdout)
        self.assertIn("STATUS : SATURATION", r.stdout)

    def test_j5_shows_warning_and_zero(self):      # AC-05 + Review Focus 2
        r = run_cli("--idss", "8", "--vp", "-4", "--vdd", "6", "--rd", "2", "--rs", "1", "--no-plot")
        self.assertEqual(r.returncode, 0)
        self.assertIn("VDSQ = 0.000 V", r.stdout)
        self.assertNotIn("-0.000", r.stdout)
        self.assertIn("STATUS : NO_HEADROOM", r.stdout)
        self.assertIn("WARNING", r.stdout)
        self.assertIn("แบบจำลองไม่ครอบคลุม", r.stdout)

    def test_vgs_option_matches_hand_calc(self):   # AC-03
        r = run_cli(*BASE, "--vgs", "-2", "--no-plot")
        self.assertEqual(r.returncode, 0)
        self.assertIn("ID = 2.000 mA", r.stdout)

    def test_vgs_at_pinched_off_is_cutoff(self):   # Review Focus 5
        r = run_cli(*BASE, "--vgs", "-4", "--no-plot")
        self.assertEqual(r.returncode, 0)
        self.assertIn("CUTOFF", r.stdout)

    def test_positive_vgs_exits_2(self):           # AC-08
        r = run_cli(*BASE, "--vgs", "1", "--no-plot")
        self.assertEqual(r.returncode, 2)
        self.assertIn("VGS", r.stderr)

    def test_zero_vp_exits_2(self):                # AC-07
        r = run_cli("--idss", "8", "--vp", "0", "--vdd", "15", "--rd", "2", "--rs", "1", "--no-plot")
        self.assertEqual(r.returncode, 2)
        self.assertIn("VP", r.stderr)

    def test_negative_rs_is_validation_error(self):  # Review Focus 1
        r = run_cli("--idss", "8", "--vp", "-4", "--vdd", "15", "--rd", "2", "--rs", "-1", "--no-plot")
        self.assertEqual(r.returncode, 2)
        self.assertIn("RS", r.stderr)
        self.assertNotIn("unrecognized arguments", r.stderr)

    def test_triode_shows_warning(self):           # AC-06
        r = run_cli("--idss", "8", "--vp", "-4", "--vdd", "7", "--rd", "2", "--rs", "1", "--no-plot")
        self.assertEqual(r.returncode, 0)
        self.assertIn("STATUS : TRIODE", r.stdout)
        self.assertIn("WARNING", r.stdout)
        self.assertIn("ไม่ใช่ Q-point ที่ใช้งานได้", r.stdout)

    def test_tiny_rs_does_not_crash(self):
        r = run_cli("--idss", "8", "--vp", "-4", "--vdd", "15", "--rd", "2", "--rs", "0.01", "--no-plot")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("STATUS :", r.stdout)

    def test_nan_vgs_exits_2(self):
        r = run_cli(*BASE, "--vgs", "nan", "--no-plot")
        self.assertEqual(r.returncode, 2)
        self.assertIn("VGS", r.stderr)
        self.assertNotIn("IDQ", r.stdout)

    def test_inf_vdd_exits_2(self):
        r = run_cli("--idss", "8", "--vp", "-4", "--vdd", "inf", "--rd", "2", "--rs", "1", "--no-plot")
        self.assertEqual(r.returncode, 2)
        self.assertIn("VDD", r.stderr)
