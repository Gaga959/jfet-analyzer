# jfet-analyzer — JFET Self-Bias Explorer

โปรแกรม Python CLI สำหรับคำนวณจุดทำงาน (Q-point) ของ **N-channel JFET แบบ Self-Bias**
ตามแบบจำลอง Shockley และแสดงผลของค่า R_S กับ V_DD ที่มีต่อ I_DQ, V_GSQ, V_DSQ
พร้อมกราฟ Transfer Characteristic ที่ปักหมุดจุด Q และคำเตือนเมื่อแบบจำลองไม่ครอบคลุม

- โครงงานเดี่ยว วิชา ENG29 2121 (Lab 05)
- เอกสารประกอบ: [`docs/ideas.md`](docs/ideas.md) · [`docs/design.md`](docs/design.md) · [`docs/validation.md`](docs/validation.md)

## ขอบเขตของแบบจำลอง

- N-channel JFET, DC อุดมคติ, สมการ Shockley: `I_D = I_DSS (1 - V_GS/V_P)^2`
- ใช้ได้เมื่อ `V_P <= V_GS <= 0` โดย `V_P = V_GS(off) < 0`
- Self-Bias: `V_G ≈ 0`, `I_G ≈ 0` → `V_GS = -I_D·R_S`, `V_DS = V_DD - I_D(R_D + R_S)`
- ไม่ทำ AC analysis, MOSFET/BJT/P-channel, Web UI, SPICE และไม่กวาดค่าหลายชุดต่อการรันครั้งเดียว

## ความต้องการของระบบ

- Python 3.10 ขึ้นไป
- `matplotlib` (ใช้เฉพาะการวาดกราฟ; ถ้าไม่ติดตั้ง โปรแกรมยังคำนวณด้วย `--no-plot` ได้)

```bash
python --version
python -m pip install matplotlib
```

## วิธีใช้

```
python main.py --idss <mA> --vp <V> --vdd <V> --rd <kΩ> --rs <kΩ> [--vgs <V>] [--out <ไฟล์ PNG>] [--no-plot]
```

| อาร์กิวเมนต์ | หน่วย | เงื่อนไข |
|---|---|---|
| `--idss` | mA | > 0 |
| `--vp` | V | < 0 (ต้องติดลบ) |
| `--vdd` | V | > 0 |
| `--rd` | kΩ | > 0 |
| `--rs` | kΩ | > 0 |
| `--vgs` | V | optional; `V_P <= V_GS <= 0` คำนวณด้วย Shockley, `V_GS <= V_P` = CUTOFF |
| `--out` | path | ค่าเริ่มต้น `outputs/transfer_curve.png` |
| `--no-plot` | — | ไม่สร้างกราฟ (ใช้เมื่อยังไม่ติดตั้ง matplotlib) |

ค่าเริ่มต้นของทุกพารามิเตอร์ไฟฟ้าไม่มี — ต้องระบุครบเพื่อกันผลลัพธ์ที่ผู้ใช้ไม่ได้ตั้งใจ

### ตัวอย่างที่ 1 (J4): จุดทำงานปกติ

```bash
python main.py --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1
```

```
JFET SELF-BIAS ANALYSIS
Inputs : IDSS = 8.000 mA   VP = -4.000 V   VDD = 15.000 V   RD = 2.000 kΩ   RS = 1.000 kΩ
Q-point: IDQ = 2.000 mA    VGSQ = -2.000 V   VDSQ = 9.000 V
Check  : VGS - VP = 2.000 V  ->  VDS >= VGS - VP : PASS
VDS > 0: PASS
STATUS : SATURATION
Plot   : outputs/transfer_curve.png
```

### ตัวอย่างที่ 2 (J5): V_DD ต่ำจนไฟเลี้ยงไม่พอ sustain จุดทำงาน

```bash
python main.py --idss 8 --vp -4 --vdd 6 --rd 2 --rs 1
```

```
JFET SELF-BIAS ANALYSIS
Inputs : IDSS = 8.000 mA   VP = -4.000 V   VDD = 6.000 V   RD = 2.000 kΩ   RS = 1.000 kΩ
Q-point: IDQ = 2.000 mA    VGSQ = -2.000 V   VDSQ = 0.000 V
Check  : VGS - VP = 2.000 V  ->  VDS >= VGS - VP : FAIL
VDS > 0: FAIL
STATUS : NO_HEADROOM
WARNING: VDS (0.000 V) <= 0 V — ไฟเลี้ยง VDD จ่ายไม่พอ sustain จุดทำงานนี้; แบบจำลองไม่ครอบคลุมกรณีนี้ และค่าด้านบนไม่ใช่ Q-point ที่ใช้งานได้
Plot   : outputs/transfer_curve.png
```

### ตัวอย่างที่ 3 (J3): ตรวจเทียบสมการ Shockley ที่ V_GS ค่าเดียว

```bash
python main.py --idss 8 --vp -4 --vdd 15 --rd 2 --rs 1 --vgs -2
```

บรรทัดที่เพิ่มขึ้นมาต่อจากบรรทัด `STATUS` (นอกเหนือจากบล็อกในตัวอย่างที่ 1):

```
At VGS = -2.000 V: ID = 2.000 mA (OK)
```

## ความหมายของ STATUS

| STATUS | เงื่อนไข | ผลลัพธ์ที่ผู้ใช้ได้ |
|---|---|---|
| `SATURATION` | `V_DS >= V_GS - V_P` และ `V_DS > 0` | Q-point ใช้ได้ภายใต้แบบจำลอง |
| `TRIODE` | `0 < V_DS < V_GS - V_P` | มีค่าตัวเลข + WARNING ว่าแบบจำลองไม่ครอบคลุม (ไม่ใช่ Q-point ที่ใช้งานได้) |
| `NO_HEADROOM` | `V_DS <= 0` | มีค่าตัวเลข + WARNING ว่าไฟเลี้ยงจ่ายไม่พอ sustain จุดนั้น |
| `CUTOFF` | `V_GS <= V_P` | `I_D = 0` (คำตอบทางฟิสิกส์ที่ถูก ไม่ใช่ error) |
| error (exit code 2) | อินพุตผิดเงื่อนไข หรือ `V_GS > 0` | ข้อความ `ERROR:` ภาษาไทย ไม่คำนวณต่อ |

## โครงสร้างไฟล์

```
jfet-analyzer/
├── main.py                  # CLI, แปลงหน่วย mA/kΩ → SI, ประกอบผล, วาดกราฟ
├── src/
│   ├── jfet_model.py        # validate_params, id_at_vgs, transfer_curve_samples
│   └── self_bias.py         # solve_qpoint, region_status, QPoint
├── tests/                   # unittest (stdlib) ของ core, CLI และกราฟ
├── outputs/transfer_curve.png
├── docs/                    # ideas.md, design.md, validation.md (+ แผนงาน)
└── README.md
```

## การรันเทสต์

```bash
python -m unittest discover -s tests -t . -v
```

## หมายเหตุ

- **1 การรัน = 1 Q-point** การดูผลของ R_S/V_DD ทำได้โดยแก้ค่าแล้วรันใหม่ (ไม่มีฟีเจอร์กวาดค่าหลายชุดในลูปเดียว — ดูเหตุผลใน `docs/ideas.md` R1)
- ค่าที่แสดงใช้ทศนิยม 3 ตำแหน่งทุกตัว และมีหน่วยกำกับเสมอ (mA, V, kΩ)
- core ใน `src/` รับค่า SI (A, Ω, V) เท่านั้น การแปลงหน่วยเกิดที่ `main.py` จุดเดียว
- ถ้าพิมพ์ผลลัพธ์ผ่าน pipe แล้วภาษาไทยเพี้ยน ให้สั่ง `chcp 65001` ก่อน (โปรแกรมเขียน UTF-8 เมื่อไม่ใช่ console โดยตรง)
- ข้อความในกราฟเป็นภาษาอังกฤษ เพราะฟอนต์เริ่มต้นของ matplotlib ไม่มีสระ/พยัญชนะไทย
