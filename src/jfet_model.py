"""แบบจำลอง Transfer Characteristic ของ N-channel JFET ตามสมการ Shockley

ทุกฟังก์ชันในโมดูลนี้รับ/คืนค่าเป็น SI (A, V) เท่านั้น
การแปลงหน่วย mA/kΩ เป็นความรับผิดชอบของ main.py
"""

from __future__ import annotations

MSG_IDSS = "IDSS ต้องมากกว่า 0 mA"
MSG_VP = "VP ต้องติดลบ (VP < 0)"
MSG_VDD = "VDD ต้องมากกว่า 0 V"
MSG_RD = "RD ต้องมากกว่า 0 kΩ"
MSG_RS = "RS ต้องมากกว่า 0 kΩ"
MSG_VGS_POSITIVE = "VGS ต้องไม่มากกว่า 0 V (อยู่นอกขอบเขตแบบจำลอง Shockley)"


class ModelError(ValueError):
    """อินพุตหรือเงื่อนไขอยู่นอกขอบเขตแบบจำลอง Shockley"""


def validate_params(
    idss_a: float,
    vp_v: float,
    vdd_v: float,
    rd_ohm: float,
    rs_ohm: float,
) -> None:
    """ตรวจขอบเขตของพารามิเตอร์ทั้งหมด; โยน ModelError ที่ค่าผิดตัวแรก"""
    if not idss_a > 0:
        raise ModelError(MSG_IDSS)
    if not vp_v < 0:
        raise ModelError(MSG_VP)
    if not vdd_v > 0:
        raise ModelError(MSG_VDD)
    if not rd_ohm > 0:
        raise ModelError(MSG_RD)
    if not rs_ohm > 0:
        raise ModelError(MSG_RS)


def id_at_vgs(idss_a: float, vp_v: float, vgs_v: float) -> tuple[float, str]:
    """คืน (i_d ในหน่วย A, "OK" หรือ "CUTOFF") ที่ค่า vgs ที่กำหนด

    V_P <= VGS <= 0 ใช้สมการ Shockley, VGS <= V_P ถือเป็น cutoff (i_d = 0)
    VGS > 0 อยู่นอกขอบเขตแบบจำลองและโยน ModelError
    """
    if vgs_v > 0:
        raise ModelError(MSG_VGS_POSITIVE)
    if vgs_v <= vp_v:
        return 0.0, "CUTOFF"
    return idss_a * (1.0 - vgs_v / vp_v) ** 2, "OK"


def transfer_curve_samples(
    idss_a: float,
    vp_v: float,
    n: int = 101,
) -> tuple[list[float], list[float]]:
    """สร้างชุดจุด (vgs_v, i_d) จำนวน n จุดแบบ inclusive ตั้งแต่ vp_v ถึง 0 V"""
    if n < 2:
        raise ValueError("n ต้องมีค่าอย่างน้อย 2 จุด")
    vgs_list = [vp_v + (0.0 - vp_v) * i / (n - 1) for i in range(n)]
    id_list = [id_at_vgs(idss_a, vp_v, vgs)[0] for vgs in vgs_list]
    return vgs_list, id_list
