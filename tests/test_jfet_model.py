import unittest

from src.jfet_model import ModelError, id_at_vgs, transfer_curve_samples, validate_params

IDSS, VP = 8e-3, -4.0


class TestIdAtVgs(unittest.TestCase):
    def test_vgs_zero_equals_idss(self):          # AC-01 / J1
        id_a, status = id_at_vgs(IDSS, VP, 0.0)
        self.assertAlmostEqual(id_a, IDSS, places=12)
        self.assertEqual(status, "OK")

    def test_vgs_at_pinch_off_is_cutoff(self):    # AC-02 / J2
        self.assertEqual(id_at_vgs(IDSS, VP, VP), (0.0, "CUTOFF"))

    def test_vgs_below_pinch_off_is_cutoff(self):
        self.assertEqual(id_at_vgs(IDSS, VP, -6.0), (0.0, "CUTOFF"))

    def test_shockley_at_minus_two_volts(self):   # AC-03 / J3
        id_a, status = id_at_vgs(IDSS, VP, -2.0)
        self.assertAlmostEqual(id_a, 2e-3, places=12)
        self.assertEqual(status, "OK")

    def test_positive_vgs_raises(self):           # AC-08
        with self.assertRaises(ModelError) as ctx:
            id_at_vgs(IDSS, VP, 1.0)
        self.assertIn("VGS", str(ctx.exception))

    def test_non_finite_vgs_raises(self):
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ModelError):
                id_at_vgs(IDSS, VP, bad)


class TestValidateParams(unittest.TestCase):
    def test_valid_passes(self):
        validate_params(IDSS, VP, 15.0, 2e3, 1e3)

    def test_rejects_non_negative_vp(self):       # AC-07
        for vp in (0.0, 1.0):
            with self.assertRaises(ModelError) as ctx:
                validate_params(IDSS, vp, 15.0, 2e3, 1e3)
            self.assertIn("VP", str(ctx.exception))

    def test_rejects_non_positive_supply_and_parts(self):  # AC-09
        cases = [
            ("IDSS", dict(idss_a=0.0)),
            ("VDD", dict(vdd_v=0.0)),
            ("RD", dict(rd_ohm=-1.0)),
            ("RS", dict(rs_ohm=0.0)),
        ]
        base = dict(idss_a=IDSS, vp_v=VP, vdd_v=15.0, rd_ohm=2e3, rs_ohm=1e3)
        for name, override in cases:
            with self.assertRaises(ModelError) as ctx:
                validate_params(**{**base, **override})
            self.assertIn(name, str(ctx.exception))

    def test_rejects_non_finite_values(self):
        base = dict(idss_a=IDSS, vp_v=VP, vdd_v=15.0, rd_ohm=2e3, rs_ohm=1e3)
        cases = [
            ("IDSS", dict(idss_a=float("nan"))),
            ("VDD", dict(vdd_v=float("inf"))),
            ("RS", dict(rs_ohm=float("nan"))),
        ]
        for name, override in cases:
            with self.assertRaises(ModelError) as ctx:
                validate_params(**{**base, **override})
            self.assertIn(name, str(ctx.exception))


class TestTransferCurveSamples(unittest.TestCase):
    def test_range_and_endpoints(self):
        vgs, ids = transfer_curve_samples(IDSS, VP)
        self.assertEqual(len(vgs), 101)
        self.assertEqual(len(ids), 101)
        self.assertAlmostEqual(vgs[0], VP, places=12)
        self.assertAlmostEqual(vgs[-1], 0.0, places=12)
        self.assertAlmostEqual(ids[0], 0.0, places=12)
        self.assertAlmostEqual(ids[-1], IDSS, places=12)
        self.assertTrue(all(VP <= v <= 0 for v in vgs))
        self.assertTrue(all(ids[i] <= ids[i + 1] + 1e-15 for i in range(100)))
