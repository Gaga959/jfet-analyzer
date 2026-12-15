"""จุดทำงาน Self-Bias ของ N-channel JFET และการตัดสินบริเวณการทำงาน

ทุกฟังก์ชันรับ/คืนค่าเป็น SI (A, Ω, V) เท่านั้น
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .jfet_model import ModelError

MSG_NO_PHYSICAL_ROOT = "ไม่พบรากที่อยู่ในช่วง VP <= VGS <= 0"
MSG_RS_TOO_SMALL = "RS เล็กเกินกว่าจะคำนวณได้ด้วยเลขทศนิยม (กรุณาใช้ค่าที่มากขึ้น)"
VDS_EPS = 1e-9
RESIDUAL_EPS = 1e-12


@dataclass(frozen=True)
class QPoint:
    """จุดทำงาน Self-Bias หนึ่งจุดพร้อมสถานะบริเวณการทำงาน"""

    idq_a: float
    vgsq_v: float
    vdsq_v: float
    status: str
    vds_margin_v: float


def region_status(vds_v: float, vgs_v: float, vp_v: float) -> str:
    """คืน "NO_HEADROOM" / "TRIODE" / "SATURATION" ตามเงื่อนไขของแบบจำลอง"""
    if vds_v <= VDS_EPS:
        return "NO_HEADROOM"
    if vds_v < vgs_v - vp_v:
        return "TRIODE"
    return "SATURATION"


def solve_qpoint(
    idss_a: float,
    vp_v: float,
    vdd_v: float,
    rd_ohm: float,
    rs_ohm: float,
) -> QPoint:
    """แก้สมการ Self-Bias ร่วมกับ Shockley และคืนจุด Q ที่อยู่ในช่วง V_P <= VGS <= 0

    แทน VGS = -ID*RS ลง Shockley จะได้สมการกำลังสองใน ID
    โดยมีสมบัติ VGS1*VGS2 = V_P^2 จึงมีรากที่ตกในช่วง (V_P, 0] เพียงรากเดียวเสมอ
    """
    k = rs_ohm / vp_v                      # < 0
    a = idss_a * k * k
    if a == 0.0:
        # R_S เล็กมากจน k² underflow: สมการกำลังสองเสื่อม ไม่สามารถแก้ได้อย่างน่าเชื่อถือ
        raise ModelError(MSG_RS_TOO_SMALL)
    b = -(1.0 - 2.0 * k * idss_a)
    c = idss_a

    discriminant = b * b - 4.0 * a * c
    if discriminant < 0.0:
        raise ModelError(MSG_NO_PHYSICAL_ROOT)

    sqrt_disc = math.sqrt(discriminant)
    # รูปแบบเสถียรเชิงเลข: หลีกเลี่ยงการลบกันของค่าที่ใกล้กัน (catastrophic cancellation)
    # ซึ่งทำให้รากเล็กคลาดเคลื่อนเมื่อ R_S มีค่าน้อย
    stable_q = -0.5 * (b + math.copysign(sqrt_disc, b))
    roots = (stable_q / a, c / stable_q) if stable_q != 0.0 else (
        (-b + sqrt_disc) / (2.0 * a),
        (-b - sqrt_disc) / (2.0 * a),
    )

    physical: list[tuple[float, float]] = []
    for candidate in roots:
        if candidate <= 0.0:
            continue
        vgs_v = -candidate * rs_ohm
        if not (vp_v <= vgs_v <= 0.0):
            continue
        residual = abs(candidate - idss_a * (1.0 - vgs_v / vp_v) ** 2)
        if residual < RESIDUAL_EPS * idss_a:
            physical.append((candidate, vgs_v))

    if not physical:
        raise ModelError(MSG_NO_PHYSICAL_ROOT)

    idq_a, vgsq_v = physical[0]
    vdsq_v = vdd_v - idq_a * (rd_ohm + rs_ohm)
    return QPoint(
        idq_a=idq_a,
        vgsq_v=vgsq_v,
        vdsq_v=vdsq_v,
        status=region_status(vdsq_v, vgsq_v, vp_v),
        vds_margin_v=vdsq_v - (vgsq_v - vp_v),
    )
