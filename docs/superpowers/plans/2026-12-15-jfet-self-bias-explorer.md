# JFET Self-Bias Explorer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CLI Python ที่รับค่า I_DSS, V_P, V_DD, R_D, R_S แล้วคำนวณ Q-point ของ N-channel JFET Self-Bias ตามแบบจำลอง Shockley พร้อมกราฟ Transfer ที่ปักหมุดจุด Q และคำเตือนเมื่อแบบจำลองไม่ครอบคลุม

**Architecture:** core 2 โมดูลบริสุทธิ์ (`src/jfet_model.py` = validation + Shockley + ข้อมูลกราฟ, `src/self_bias.py` = แก้สมการ Self-Bias + ตัดสินบริเวณการทำงาน) และ `main.py` เป็นชั้น CLI ที่แปลงหน่วย mA/kΩ → SI, ประกอบข้อความ, วาดกราฟ และกำหนด exit code — `src/` ไม่ import matplotlib

**Tech Stack:** Python 3.10+, stdlib (`argparse`, `dataclasses`, `unittest`), `matplotlib` (เฉพาะ `main.py`)

**Spec:** `docs/design.md` (อนุมัติแล้ว) และ `docs/ideas.md` (Before AI + AI Review)

## Global Constraints

- core (`src/`) รับ **SI เท่านั้น**: A, Ω, V — แปลงหน่วยที่ `main.py` จุดเดียว (`mA → A`: ÷1e3, `kΩ → Ω`: ×1e3)
- รันคำสั่งได้จาก repo root ด้วย `python main.py ...` และเทสต์ด้วย `python -m unittest discover -s tests -t . -v`
- ห้ามเพิ่ม dependency นอกจาก `matplotlib`; ห้าม Flask/web/SPICE/Jupyter; ห้ามทำ sweep หลายค่าต่อการรันครั้งเดียว
- ค่าที่แสดงทุกตัวใช้ทศนิยม 3 ตำแหน่ง และมีหน่วยกำกับ (mA, V, kΩ)
- ข้อความ error/warning ที่ผู้ใช้เห็นเป็นภาษาไทยตามสตริงที่กำหนดใน Task 1 (เทสต์อ้างสตริงเหล่านี้)
- สถานะที่อนุญาต: `SATURATION`, `TRIODE`, `NO_HEADROOM`, `CUTOFF`, `OK`
- exit code: `0` = แสดงผลได้ (รวมกรณีมี WARNING), `2` = อินพุตไม่ผ่าน / นอกขอบเขตแบบจำลองจนคำนวณไม่ได้
- ค่าขอบ: ต้องผ่าน `I_DSS > 0`, `V_P < 0`, `V_DD > 0`, `R_D > 0`, `R_S > 0` (ไม่รับค่าเท่ากับ 0 หรือติดลบ)

## Review Focus

1. `--vp -4` และ `--rs -1`: ค่าติดลบต้องถูกมองเป็นค่าตัวเลข (ไม่ใช่ option แปลกปลอม) — `--rs -1` ต้องจบด้วย validation error ของ RS
2. V_DS = 0 จากความคลาดเคลื่อนทศนิยม (J5, V_DD = 6 V): ต้องเป็น `NO_HEADROOM` และพิมพ์ `0.000` ไม่ใช่ `-0.000`
3. R_S ใหญ่มาก (100 kΩ): ยังต้องเลือกรากที่อยู่ในช่วง V_P…0 และ I_DQ > 0 ไม่กลายเป็น NaN/ลบ
4. R_S เล็กมาก (0.001 kΩ): I_DQ เกือบเท่า I_DSS และ V_GSQ เกือบ 0 แต่ต้องไม่หลุดช่วง (V_GSQ ≤ 0)
5. `--vgs` เท่ากับ V_P พอดี: ต้องได้ CUTOFF (I_D = 0) ไม่ใช่ error — ขอบเขตช่วงเป็นแบบ inclusive

---

### Task 1: Core transfer model + input validation

**Files:**
- Create: `src/__init__.py` (ว่าง), `src/jfet_model.py`
- Create: `tests/__init__.py` (ว่าง), `tests/test_jfet_model.py`
- Create: `.gitignore` (`__pycache__/`, `*.pyc`, `outputs/*.png` **ไม่** ignore — กราฟเป็นหลักฐาน จึงใส่เฉพาะ `__pycache__/` และ `*.pyc`)
- Modify: `docs/design.md` §13 (เติมบรรทัดอนุมัติ)

**Interfaces:**
- Produces: `class ModelError(ValueError)`; `validate_params(idss_a: float, vp_v: float, vdd_v: float, rd_ohm: float, rs_ohm: float) -> None`; `id_at_vgs(idss_a: float, vp_v: float, vgs_v: float) -> tuple[float, str]` (คืน `(id_a, "OK"|"CUTOFF")`); `transfer_curve_samples(idss_a: float, vp_v: float, n: int = 101) -> tuple[list[float], list[float]]`

สตริง error ที่ต้องใช้ (คงที่): `"IDSS ต้องมากกว่า 0 mA"`, `"VP ต้องติดลบ (VP < 0)"`, `"VDD ต้องมากกว่า 0 V"`, `"RD ต้องมากกว่า 0 kΩ"`, `"RS ต้องมากกว่า 0 kΩ"`, `"VGS ต้องไม่มากกว่า 0 V (อยู่นอกขอบเขตแบบจำลอง Shockley)"`

- [ ] **Step 1: เติมบรรทัดอนุมัติใน `docs/design.md` §13**

เขียนว่า `Design reviewed and approved by me — เลือก 1 รัน = 1 Q-point เพราะเวลา 3 ชม. ต้องเผื่อตรวจ J1–J6, เพิ่ม VDS > 0 แยกสถานะเพราะต้องการแยกสาเหตุ triode กับไฟเลี้ยงไม่พอ, แยก core 2 โมดูลให้ diagram ตรงกับโค้ด` แล้ว commit เอกสาร

```bash
git add docs/design.md docs/ideas.md .gitignore && git commit -m "docs: add approved design and AI review"
```

- [ ] **Step 2: เขียนเทสต์ที่ยังไม่ผ่าน**

```python
# tests/test_jfet_model.py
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

class TestTransferCurveSamples(unittest.TestCase):
    def test_range_and_endpoints(self):
        vgs, ids = transfer_curve_samples(IDSS, VP)
        self.assertEqual(len(vgs), 101)
        self.assertEqual(len(ids), 101)
        self.assertAlmostEqual(vgs[0], VP, places=12)
        self.assertAlmostEqual(vgs[-1], 0.0, places=12)
        self.assertAlmostEqual(ids[0], 0.0, places=12)
        self.assertAlmostEqual(ids[-1], IDSS, places=12)
        self.assertTrue(all(vp <= v <= 0 for v in vgs))
        self.assertTrue(all(ids[i] <= ids[i + 1] + 1e-15 for i in range(100)))
```

- [ ] **Step 3: รันเทสต์ให้เห็นว่า FAIL**

Run: `python -m unittest discover -s tests -t . -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'src'`

- [ ] **Step 4: เขียน `src/jfet_model.py` ให้ผ่านเทสต์**

สร้าง `src/__init__.py` และ `tests/__init__.py` เป็นไฟล์ว่างก่อน ฟังก์ชัน `id_at_vgs` ใช้สูตร Shockley เมื่อ `vp_v <= vgs_v <= 0`, คืน `(0.0, "CUTOFF")` เมื่อ `vgs_v <= vp_v`, โยน `ModelError` เมื่อ `vgs_v > 0` — `validate_params` ตรวจทีละพารามิเตอร์และโยน `ModelError` ด้วยสตริงที่กำหนดข้างบน, `transfer_curve_samples` ใช้ `n` จุดแบบ inclusive ระหว่าง `vp_v` ถึง `0.0`

- [ ] **Step 5: รันเทสต์ให้ผ่าน**

Run: `python -m unittest discover -s tests -t . -v`
Expected: PASS ทั้งหมด (OK, 10 tests)

- [ ] **Step 6: Commit**

```bash
git add src/ tests/ && git commit -m "feat: add Shockley transfer model with input validation"
```

---

### Task 2: Self-bias solver + operating region status

**Files:**
- Create: `src/self_bias.py`
- Create: `tests/test_self_bias.py`

**Interfaces:**
- Consumes: `src.jfet_model.ModelError`
- Produces: `@dataclass(frozen=True) class QPoint` มีฟิลด์ `idq_a: float`, `vgsq_v: float`, `vdsq_v: float`, `status: str`, `vds_margin_v: float`; `solve_qpoint(idss_a: float, vp_v: float, vdd_v: float, rd_ohm: float, rs_ohm: float) -> QPoint`; `region_status(vds_v: float, vgs_v: float, vp_v: float) -> str`

แนวทางแก้สมการ (closed form): ให้ `k = rs_ohm / vp_v` แล้วแก้ `idss_a*k**2*ID**2 - (1 - 2*k*idss_a)*ID + idss_a = 0` ได้ราก 2 ค่า — แปลงรากเป็น `vgs = -ID*rs_ohm`, เก็บรากที่ `vp_v <= vgs <= 0`, ตรวจ residual `abs(ID - idss_a*(1 - vgs/vp_v)**2) < 1e-12*idss_a`; ถ้าไม่มีรากที่ผ่านให้โยน `ModelError("ไม่พบรากที่อยู่ในช่วง VP <= VGS <= 0")`; `region_status` คืน `"NO_HEADROOM"` เมื่อ `vds_v <= 1e-9`, `"TRIODE"` เมื่อ `vds_v < vgs_v - vp_v`, นอกนั้น `"SATURATION"`; `vds_margin_v = vdsq_v - (vgsq_v - vp_v)`

- [ ] **Step 1: เขียนเทสต์ที่ยังไม่ผ่าน**

```python
# tests/test_self_bias.py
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

class TestRegionStatus(unittest.TestCase):
    def test_boundaries(self):                     # AC-04/05/06 edges
        self.assertEqual(region_status(0.0, -2.0, -4.0), "NO_HEADROOM")
        self.assertEqual(region_status(-0.001, -2.0, -4.0), "NO_HEADROOM")
        self.assertEqual(region_status(1.0, -2.0, -4.0), "TRIODE")
        self.assertEqual(region_status(2.0, -2.0, -4.0), "SATURATION")
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่า FAIL**

Run: `python -m unittest tests.test_self_bias -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'src.self_bias'`

- [ ] **Step 3: เขียน `src/self_bias.py` ให้ผ่านเทสต์** ตามแนวทางใน Interfaces

- [ ] **Step 4: รันเทสต์ทั้งหมด**

Run: `python -m unittest discover -s tests -t . -v`
Expected: PASS (19 tests)

- [ ] **Step 5: Commit**

```bash
git add src/self_bias.py tests/test_self_bias.py && git commit -m "feat: solve self-bias Q-point and classify operating region"
```

---

### Task 3: CLI, unit conversion, output contract

**Files:**
- Create: `main.py`
- Create: `tests/test_cli.py`

**Interfaces:**
- Consumes: `validate_params`, `id_at_vgs`, `solve_qpoint`, `ModelError`
- Produces: `main(argv: list[str] | None = None) -> int`; `def fmt3(x: float) -> str` (ปัดเศษทิ้งค่าที่ใกล้ศูนย์ให้เป็น `"0.000"`); แฟล็ก `--idss --vp --vdd --rd --rs [--vgs] [--out] [--no-plot]`

รูปแบบ stdout ที่ต้องได้ (สตริงเหล่านี้ถูก assert ในเทสต์):

```
JFET SELF-BIAS ANALYSIS
Inputs : IDSS = 8.000 mA   VP = -4.000 V   VDD = 15.000 V   RD = 2.000 kΩ   RS = 1.000 kΩ
Q-point: IDQ = 2.000 mA    VGSQ = -2.000 V   VDSQ = 9.000 V
Check  : VGS - VP = 2.000 V  ->  VDS >= VGS - VP : PASS
VDS > 0: PASS
STATUS : SATURATION
```

- [ ] **Step 1: เขียนเทสต์ที่ยังไม่ผ่าน**

```python
# tests/test_cli.py
import subprocess, sys, unittest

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
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่า FAIL**

Run: `python -m unittest tests.test_cli -v`
Expected: FAIL — exit code 2 จาก `can't open file 'main.py'`

- [ ] **Step 3: เขียน `main.py`** — `argparse` (ทุกแฟล็กเป็น `required` ยกเว้น `--vgs`, `--out`, `--no-plot`), แปลงหน่วยที่จุดเดียว, เรียก `validate_params` → `solve_qpoint` → (ถ้ามี `--vgs`) `id_at_vgs`, พิมพ์บล็อกตามรูปแบบ, `ModelError` → พิมพ์ `ERROR: <ข้อความ>` ไป stderr และคืน `2`, `WARNING` เมื่อ status ไม่ใช่ `SATURATION` (ข้อความต้องมีคำว่า `WARNING` และ `แบบจำลองไม่ครอบคลุม`), คืน `0` เมื่อสำเร็จ

- [ ] **Step 4: รันเทสต์ทั้งหมด**

Run: `python -m unittest discover -s tests -t . -v`
Expected: PASS (26 tests)

- [ ] **Step 5: รันมือดูผลจริง**

Run: `python main.py --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1 --no-plot`
Expected: บล็อกตามรูปแบบ ขึ้น `STATUS : SATURATION`

- [ ] **Step 6: Commit**

```bash
git add main.py tests/test_cli.py && git commit -m "feat: add CLI with unit conversion and status output"
```

---

### Task 4: Transfer curve plot with Q marker

**Files:**
- Modify: `main.py` (เพิ่ม `render_transfer_plot(...)`)
- Create: `tests/test_plot.py` (smoke test ผ่าน subprocess)

**Interfaces:**
- Produces: `render_transfer_plot(vgs_v: list[float], id_a: list[float], qpoint: QPoint, path: str) -> None` — สร้างโฟลเดอร์ปลายทางถ้ายังไม่มี, แกน x = V_GS (V) ช่วง V_P…0, แกน y = I_D (mA) เริ่มที่ 0, มี marker จุด Q พร้อมเส้นประลงแกน, มี title/legend ระบุว่า `VGS <= VP = CUTOFF (ID = 0)`

- [ ] **Step 1: เขียนเทสต์ smoke ที่ยังไม่ผ่าน**

```python
# tests/test_plot.py
import os, subprocess, sys, unittest

class TestPlot(unittest.TestCase):
    def test_png_is_written(self):                 # AC-04 output contract
        out = os.path.join("outputs", "test_transfer_curve.png")
        r = subprocess.run([sys.executable, "main.py", "--idss", "8", "--vp", "-4",
                            "--vdd", "15", "--rd", "2", "--rs", "1", "--out", out],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(out))
        self.assertGreater(os.path.getsize(out), 5000)
```

- [ ] **Step 2: รันเทสต์ให้เห็นว่า FAIL** — `python -m unittest tests.test_plot -v` → FAIL ที่ `assertTrue(os.path.exists(out))`

- [ ] **Step 3: เพิ่ม `render_transfer_plot` ใน `main.py`** — import `matplotlib` แบบ lazy (ภายในฟังก์ชัน) และเรียก `matplotlib.use("Agg")` ก่อนสร้าง figure; ถ้า import ไม่ได้ให้พิมพ์ `ERROR: ไม่พบ matplotlib — ติดตั้งด้วย python -m pip install matplotlib` แล้วคืน exit code 2 (ไม่ให้ traceback หลุด)

- [ ] **Step 4: รันเทสต์ทั้งหมด** — `python -m unittest discover -s tests -t . -v` → PASS (27 tests)

- [ ] **Step 5: ตรวจกราฟด้วยตา**

Run: `python main.py --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1`
เปิด `outputs/transfer_curve.png` แล้วตรวจ: แกนมีหน่วย (V, mA), เส้นโค้งเริ่มที่ 0 ที่ V_GS = −4 V และจบที่ 8 mA ที่ 0 V, มีจุด Q ที่ (−2 V, 2 mA), จุด Q ไม่ลอยนอกเส้นโค้ง

- [ ] **Step 6: Commit**

```bash
git add main.py tests/test_plot.py outputs/ && git commit -m "feat: plot transfer curve with operating point marker"
```

---

### Task 5: README + reproducibility

**Files:**
- Create: `README.md`
- Modify: ไม่มี

- [ ] **Step 1: เขียน `README.md`** ให้มี: ชื่อโครงงานและขอบเขตแบบจำลอง, วิธีติดตั้ง (`python --version`, `python -m pip install matplotlib`), คำสั่งรันตัวอย่าง J4 และ J5 พร้อมผลลัพธ์ที่คัดจาก stdout จริง, คำอธิบายสถานะทั้ง 5 แบบ, โครงสร้างไฟล์, หมายเหตุเรื่อง Single Q-point ต่อการรัน 1 ครั้ง

- [ ] **Step 2: ตรวจว่า README รันตามได้จริง** — คัดลอกคำสั่งใน README ไปรันใน terminal ใหม่ทั้งสองคำสั่ง แล้วเทียบผลกับที่เขียนไว้ทีละบรรทัด

- [ ] **Step 3: Commit** — `git add README.md && git commit -m "docs: add README with install and run instructions"`

---

### Task 6: Validation evidence + push

**Files:**
- Create: `docs/validation.md`

- [ ] **Step 1: รันทุก AC แล้วจดผลจริง** — AC-01 ถึง AC-09 (J1–J6) ใช้คำสั่งจริงทีละเคส บันทึก Input → Expected → Observed → PASS/FAIL ลง `docs/validation.md` พร้อมแนบการคำนวณมือ 2 กรณี (Transfer ที่ V_GS = −2 V และ Self-Bias ที่ J4 พร้อมอธิบายว่าเลือกรากที่ V_GS = −2 V ไม่ใช่ −8 V เพราะรากหลังอยู่นอกช่วง V_P…0)

- [ ] **Step 2: ตรวจว่าไม่มี FAIL** — ถ้ามี FAIL ให้แก้โค้ด รันซ้ำ และอัปเดตตาราง (ห้ามลบแถว FAIL ทิ้ง)

- [ ] **Step 3: รันเทสต์ทั้งชุดเป็นหลักฐานสุดท้าย** — `python -m unittest discover -s tests -t . -v` → PASS ครบ

- [ ] **Step 4: Commit และ push**

```bash
git add docs/validation.md && git commit -m "docs: record validation cases"
git push -u origin main
git rev-parse HEAD
```

- [ ] **Step 5: รายงาน** — URL repository + SHA จาก `git rev-parse HEAD` สำหรับส่ง Moodle และเช็กว่าไฟล์ครบตาม Submission Checklist ของใบงาน

---

## Self-Review

**1. Spec coverage:** FR-01 → Task 1 (`validate_params`) + Task 3 (exit code 2); FR-02 → Task 1 (`id_at_vgs`, AC-01/02/03/08) ; FR-03 → Task 1 (`transfer_curve_samples`) + Task 4 (plot, หน่วย, จุด Q); FR-04 → Task 2 (`solve_qpoint`, AC-04) ; FR-05 → Task 2 (`region_status`) + Task 3 (WARNING, AC-05/06); NFR-01 → Task 3 (หน่วย/ทศนิยม) ; NFR-02 → Task 3 (STATUS/WARNING ทุกครั้ง) ; NFR-03 → Task 5 (README/คำสั่งเดียว) ; NFR-04 → Task 3 (`fmt3`) ; I/O Contract §4 → Task 1, 3 ; AC-01…AC-09 → Task 1, 2, 3 ; Diagram §9 → โครงสร้าง Task 1–3 ตรงกับ `main.py` / `src/jfet_model.py` / `src/self_bias.py`

**2. Step scan:** ทุก step มีคำสั่งรันหรือผลลัพธ์ที่ตรวจได้ ไม่มี "ทำ validation ให้เหมาะสม" ลอย ๆ; body ของฟังก์ชันถูกแทนด้วย signature + แนวทางเฉพาะจุดที่เทสต์ไม่กำหนด (สูตรกำลังสอง, เงื่อนไขขอบเขต)

**3. Type consistency:** `id_at_vgs` คืน tuple `(float, str)` ทั้ง Task 1 และ Task 3; `QPoint` ฟิลด์ `idq_a/vgsq_v/vdsq_v/status/vds_margin_v` ใช้ตรงกันใน Task 2, 3, 4; `render_transfer_plot` รับ `QPoint` ตรงกับที่ `solve_qpoint` คืน

**4. Review Focus:** ครบทั้ง 5 ข้อ — #1 `test_negative_rs_is_validation_error`, #2 `test_j5_shows_warning_and_zero`, #3 `test_large_rs_stays_physical`, #4 `test_small_rs_stays_in_range`, #5 `test_vgs_at_pinched_off_is_cutoff`

**5. Proportion:** แผนยาวกว่าจุดที่ตัดสินจริงเล็กน้อยเพราะมีเทสต์เป็นโค้ด แต่ไม่มี body ของ implementation ยกเว้นสูตรที่เทสต์กำหนดไม่ได้
