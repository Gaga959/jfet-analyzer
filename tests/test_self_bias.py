import unittest

from src.self_bias import region_status, solve_qpoint

IDSS, VP, RD, RS = 8e-3, -4.0, 2e3, 1e3


class TestSolveQPoint(unittest.TestCase):
    def test_j4_saturation(self):                  # AC-04
        q = solve_qpoint(IDSS, VP, 15.0, RD, RS)
        self.assertAlmostEqual(q.idq_a, 2e-3, places=12)
        self.assertAlmostEqual(q.vgsq_v, -2.0, places=9)
        self.assertAlmostEqual(q.vdsq_v, 9.0, places=9)
        self.assertAlmostEqual(q.vds_margin_v, 7.0, places=9)
        self.assertEqual(q.status, "SATURATION")

    def test_j5_no_headroom(self):                 # AC-05
        q = solve_qpoint(IDSS, VP, 6.0, RD, RS)
        self.assertAlmostEqual(q.vdsq_v, 0.0, places=9)
        self.assertEqual(q.status, "NO_HEADROOM")

    def test_triode_at_seven_volts(self):          # AC-06
        q = solve_qpoint(IDSS, VP, 7.0, RD, RS)
        self.assertAlmostEqual(q.vdsq_v, 1.0, places=9)
        self.assertEqual(q.status, "TRIODE")

    def test_selected_root_is_physical(self):
        q = solve_qpoint(IDSS, VP, 15.0, RD, RS)
        self.assertTrue(VP <= q.vgsq_v <= 0.0)
        residual = abs(q.idq_a - IDSS * (1 - q.vgsq_v / VP) ** 2)
        self.assertLess(residual, 1e-12 * IDSS)
        self.assertNotAlmostEqual(q.idq_a, IDSS, places=9)   # ไม่ใช่รากที่ VGS = -8 V

    def test_large_rs_stays_physical(self):        # Review Focus 3
        q = solve_qpoint(IDSS, VP, 15.0, RD, 100e3)
        self.assertGreater(q.idq_a, 0.0)
        self.assertTrue(VP <= q.vgsq_v <= 0.0)
        self.assertFalse(q.idq_a != q.idq_a)       # ไม่ใช่ NaN

    def test_small_rs_stays_in_range(self):        # Review Focus 4
        q = solve_qpoint(IDSS, VP, 15.0, RD, 1.0)
        self.assertLess(q.idq_a, IDSS)
        self.assertGreater(q.idq_a, 0.99 * IDSS)
        self.assertTrue(VP <= q.vgsq_v <= 0.0)

    def test_small_rs_residual_matches_spec(self):
        q = solve_qpoint(IDSS, VP, 15.0, RD, 1.0)
        residual = abs(q.idq_a - IDSS * (1 - q.vgsq_v / VP) ** 2)
        self.assertLess(residual, 1e-12 * IDSS)

    def test_tiny_rs_does_not_crash(self):
        q = solve_qpoint(IDSS, VP, 15.0, RD, 0.01)
        self.assertTrue(q.idq_a > 0.0)
        self.assertLess(q.idq_a, IDSS)
        self.assertTrue(VP <= q.vgsq_v <= 0.0)


class TestRegionStatus(unittest.TestCase):
    def test_boundaries(self):                     # AC-04/05/06 edges
        self.assertEqual(region_status(0.0, -2.0, -4.0), "NO_HEADROOM")
        self.assertEqual(region_status(-0.001, -2.0, -4.0), "NO_HEADROOM")
        self.assertEqual(region_status(1.0, -2.0, -4.0), "TRIODE")
        self.assertEqual(region_status(2.0, -2.0, -4.0), "SATURATION")
