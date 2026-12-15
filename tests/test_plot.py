import os
import subprocess
import sys
import unittest


class TestPlot(unittest.TestCase):
    def test_png_is_written(self):                 # AC-04 output contract
        out = os.path.join("outputs", "test_transfer_curve.png")
        r = subprocess.run([sys.executable, "main.py", "--idss", "8", "--vp", "-4",
                            "--vdd", "15", "--rd", "2", "--rs", "1", "--out", out],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 5000)
