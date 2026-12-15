# validation.md — ผลตรวจสอบจริงเทียบกับสมการอ้างอิง

- วันที่รัน: 15 ธ.ค. 2569
- Commit ที่รัน: `0fc1773` (`docs: add README with install and run instructions`)
- สภาพแวดล้อม: Python 3.14.2, matplotlib 3.11.2, Windows 10.0.26200
- คำสั่งรันเทสต์ทั้งชุด: `python -m unittest discover -s tests -t . -v` → `Ran 24 tests ... OK`

ค่าอ้างอิงที่ใช้กับทุกเคส: `I_DSS = 8 mA`, `V_P = -4 V`

## 1. ตารางผลการตรวจ (Input → Expected → Observed → PASS/FAIL)

| Case | คำสั่ง / เงื่อนไข | Expected | Observed | ผล |
|---|---|---|---|---|
| **AC-01 (J1)** | `--vgs 0` | `I_D = 8.000 mA` (เท่ากับ I_DSS) | `At VGS = 0.000 V: ID = 8.000 mA (OK)` | **PASS** |
| **AC-02 (J2)** | `--vgs -4` (เท่ากับ V_P) | `I_D = 0.000 mA`, สถานะ CUTOFF | `At VGS = -4.000 V: ID = 0.000 mA (CUTOFF)` | **PASS** |
| **AC-03 (J3)** | `--vgs -2` | `I_D = 2.000 mA` | `At VGS = -2.000 V: ID = 2.000 mA (OK)` | **PASS** |
| **AC-04 (J4)** | `--vdd 15 --rd 2 --rs 1` | `IDQ = 2.000 mA`, `VGSQ = -2.000 V`, `VDSQ = 9.000 V`, `SATURATION` | `Q-point: IDQ = 2.000 mA    VGSQ = -2.000 V   VDSQ = 9.000 V` / `STATUS : SATURATION` | **PASS** |
| **AC-05 (J5)** | เปลี่ยนเฉพาะ `--vdd 6` | `VDSQ = 0.000 V` (ไม่ใช่ `-0.000`), `STATUS = NO_HEADROOM` + WARNING ว่าแบบจำลองไม่ครอบคลุม | `Q-point: ... VDSQ = 0.000 V` / `VDS >= VGS - VP : FAIL` / `VDS > 0: FAIL` / `STATUS : NO_HEADROOM` / `WARNING: VDS (0.000 V) <= 0 V — ไฟเลี้ยง VDD จ่ายไม่พอ sustain จุดทำงานนี้; แบบจำลองไม่ครอบคลุมกรณีนี้ และค่าด้านบนไม่ใช่ Q-point ที่ใช้งานได้` | **PASS** |
| **AC-06** | เปลี่ยนเฉพาะ `--vdd 7` | `VDSQ = 1.000 V`, `STATUS = TRIODE` + WARNING | `Q-point: ... VDSQ = 1.000 V` / `VDS >= VGS - VP : FAIL` / `STATUS : TRIODE` / `WARNING: VDS (1.000 V) < VGS - VP (2.000 V) — แบบจำลอง Shockley ไม่ครอบคลุมกรณีนี้ (อุปกรณ์อยู่ในบริเวณ TRIODE); ค่าด้านบนไม่ใช่ Q-point ที่ใช้งานได้` | **PASS** |
| **AC-07 (J6a)** | `--vp 0` | exit code 2 + error เรื่อง V_P ต้องติดลบ | `ERROR: VP ต้องติดลบ (VP < 0)` และ exit code 2 | **PASS** |
| **AC-08 (J6b)** | `--vgs 1` | exit code 2 + error ว่า V_GS > 0 อยู่นอกแบบจำลอง | `ERROR: VGS ต้องไม่มากกว่า 0 V (อยู่นอกขอบเขตแบบจำลอง Shockley)` และ exit code 2 | **PASS** |
| **AC-09a** | `--rs 0` | exit code 2 + error RS | `ERROR: RS ต้องมากกว่า 0 kΩ` และ exit code 2 | **PASS** |
| **AC-09b** | `--idss 0` | exit code 2 + error IDSS | `ERROR: IDSS ต้องมากกว่า 0 mA` และ exit code 2 | **PASS** |
| **AC-09c** | `--rd -1` | exit code 2 + error RD | `ERROR: RD ต้องมากกว่า 0 kΩ` และ exit code 2 | **PASS** |
| **AC-09d** | `--vdd 0` | exit code 2 + error VDD | `ERROR: VDD ต้องมากกว่า 0 V` และ exit code 2 | **PASS** |

**สรุป: 12/12 PASS, ไม่มี FAIL**

## 2. การคำนวณมืออ้างอิง — Transfer Model (AC-03)

ที่ `I_DSS = 8 mA`, `V_P = -4 V`, `V_GS = -2 V`

```
I_D = I_DSS (1 - V_GS/V_P)^2
    = 8 mA · (1 - (-2 V)/(-4 V))^2
    = 8 mA · (1 - 0.5)^2
    = 8 mA · 0.25
    = 2.000 mA
```

โปรแกรมให้ `2.000 mA` → ตรงกับมือ (PASS)

## 3. การคำนวณมืออ้างอิง — Self-Bias Q-point และการเลือกราก (AC-04)

ที่ `V_DD = 15 V`, `R_D = 2 kΩ`, `R_S = 1 kΩ`, `I_DSS = 8 mA`, `V_P = -4 V`
(คำนวณในหน่วย mA/kΩ ซึ่งให้แรงดันออกมาเป็น V โดยตรง)

```
V_GS = -I_D·R_S = -I_D            (I_D เป็น mA, R_S = 1 kΩ)
I_D  = 8 (1 - V_GS/(-4))^2 = 8 (1 + V_GS/4)^2
แทน V_GS: I_D = 8 (1 - I_D/4)^2
        I_D = 8 (1 - I_D/2 + I_D^2/16)
        I_D = 8 - 4 I_D + 0.5 I_D^2
0.5 I_D^2 - 5 I_D + 8 = 0   →   I_D^2 - 10 I_D + 16 = 0
(I_D - 2)(I_D - 8) = 0     →   I_D = 2 mA  หรือ  I_D = 8 mA
```

**การเลือกราก:**
- ราก `I_D = 2 mA` → `V_GS = -2 V` อยู่ในช่วง `-4 V <= V_GS <= 0` ✓ ใช้ได้
- ราก `I_D = 8 mA` → `V_GS = -8 V` ซึ่งน้อยกว่า `V_P = -4 V` (ตกในบริเวณ cutoff) ✗ ถูกตัดด้วยเงื่อนไขช่วง ไม่ใช่ด้วยเงื่อนไข `I_D <= I_DSS`

จากนั้น

```
V_D = V_DD - I_D·R_D = 15 - 2(2) = 11 V
V_S = I_D·R_S        = 2(1) = 2 V
V_DS = V_D - V_S = 11 - 2 = 9.000 V      (เท่ากับ V_DD - I_D(R_D+R_S) = 15 - 2(3))

เงื่อนไข Saturation: V_DS >= V_GS - V_P = -2 - (-4) = 2 V
                     9 V >= 2 V  → PASS  →  STATUS = SATURATION
```

โปรแกรมให้ `IDQ = 2.000 mA`, `VGSQ = -2.000 V`, `VDSQ = 9.000 V`, `SATURATION` → ตรงกับมือ (PASS)

## 4. หมายเหตุจากการตรวจ

1. **ทำไมต้องมี AC-06:** ที่ `V_DD = 7 V` ได้ `V_DS = 1 V` ซึ่งยังเป็นค่าบวกแต่ไม่ถึง `V_GS - V_P = 2 V` → โปรแกรมต้องรายงาน `TRIODE` ไม่ใช่ `NO_HEADROOM` และไม่ใช่ `SATURATION` (ยืนยันจากการรันจริงแล้วว่าแยกสถานะถูก)
2. **`-0.000` ไม่ปรากฏ:** เคส AC-05 ให้ `V_DS = 0` จากผลลัพธ์ทศนิยมจริง แต่โปรแกรมจัดรูปเป็น `0.000` (ตรวจด้วยการ assert `-0.000` ไม่มีในเอาต์พุตใน `tests/test_cli.py`)
3. **`V_DS` ไม่ขึ้นกับ `V_DD` ที่ตัว Q-point:** AC-04/05/06 ให้ `I_DQ` และ `V_GSQ` เท่ากันเพราะทั้งคู่ถูกกำหนดโดย `R_S` — `V_DD` มีผลกับ `V_DS` และสถานะบริเวณเท่านั้น
4. **ความเสถียรเชิงเลขของรากสมการ:** เดิมสูตรกำลังสองแบบตรงทำให้กรณี `R_S` เล็กมาก (0.01–1 Ω) รากเล็กคลาดเคลื่อนจากการลบกันของค่าที่ใกล้กัน (residual ~7.5e-14 A จากเกณฑ์ 8e-15 A) จึงเปลี่ยนไปใช้รูปแบบเสถียร (`q`-form) และคงเกณฑ์ residual ตามที่ออกแบบไว้ที่ `1e-12·I_DSS` — หลังแก้แล้วกรณี `--rs 0.01` ให้ผลปกติและไม่ล้มด้วย error ปลอม (commit `7b107e2`)
5. **กรณี `V_GS = V_P` พอดี:** ได้ `CUTOFF` (I_D = 0) ตามที่ออกแบบ — ขอบเขตช่วงเป็นแบบ inclusive
