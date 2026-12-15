"""CLI ของ JFET Self-Bias Explorer

รับค่าจากผู้ใช้เป็น mA / kΩ / V แล้วแปลงเป็น SI ก่อนเรียก core ใน src/
"""

from __future__ import annotations

import argparse
import os
import sys

from src.jfet_model import ModelError, id_at_vgs, transfer_curve_samples, validate_params
from src.self_bias import QPoint, solve_qpoint

MA_TO_A = 1e-3
KOHM_TO_OHM = 1e3
DEFAULT_PLOT_PATH = "outputs/transfer_curve.png"


def _utf8_when_piped() -> None:
    """ให้ผลลัพธ์ภาษาไทยใน pipe/ไฟล์เป็น UTF-8 แต่คง encoding ของ console ไว้ตามระบบ"""
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")


def fmt3(value: float) -> str:
    """จัดรูปทศนิยม 3 ตำแหน่ง และกันค่า -0.000 จากความคลาดเคลื่อนทศนิยม"""
    if abs(value) < 5e-4:
        value = 0.0
    return f"{value:.3f}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jfet-analyzer",
        description="คำนวณจุดทำงาน Self-Bias ของ N-channel JFET ตามแบบจำลอง Shockley",
    )
    parser.add_argument("--idss", type=float, required=True, help="I_DSS [mA] (> 0)")
    parser.add_argument("--vp", type=float, required=True, help="V_P = V_GS(off) [V] (< 0)")
    parser.add_argument("--vdd", type=float, required=True, help="V_DD [V] (> 0)")
    parser.add_argument("--rd", type=float, required=True, help="R_D [kΩ] (> 0)")
    parser.add_argument("--rs", type=float, required=True, help="R_S [kΩ] (> 0)")
    parser.add_argument("--vgs", type=float, default=None,
                        help="V_GS [V] ที่ต้องการตรวจเทียบกับสมการ Shockley (optional)")
    parser.add_argument("--out", default=DEFAULT_PLOT_PATH, help="ไฟล์กราฟปลายทาง (default: %(default)s)")
    parser.add_argument("--no-plot", action="store_true", help="ไม่สร้างกราฟ")
    return parser


def render_transfer_plot(
    vgs_v: list[float],
    id_a: list[float],
    qpoint: QPoint,
    path: str,
) -> None:
    """วาดกราฟ Transfer Curve พร้อมจุด Q แล้วบันทึกเป็น PNG

    ข้อความในกราฟเป็นภาษาอังกฤษทั้งหมด เพราะฟอนต์เริ่มต้นของ matplotlib
    ไม่มีสระ/พยัญชนะไทย
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    id_ma = [value * 1e3 for value in id_a]
    q_id_ma = qpoint.idq_a * 1e3

    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.plot(vgs_v, id_ma, color="#07766e", linewidth=2.5,
            label="Shockley model (VP <= VGS <= 0)")
    ax.plot([qpoint.vgsq_v], [q_id_ma], "o", markersize=9, color="#a65a2c",
            label=f"Q-point: {qpoint.status}")
    ax.hlines(q_id_ma, 0.0, qpoint.vgsq_v, colors="#a65a2c", linestyles="--", linewidth=1.2)
    ax.vlines(qpoint.vgsq_v, 0.0, q_id_ma, colors="#a65a2c", linestyles="--", linewidth=1.2)
    ax.annotate("Q", (qpoint.vgsq_v, q_id_ma), textcoords="offset points", xytext=(8, 6),
                color="#815025", fontsize=12, fontweight="bold")

    ax.set_xlabel("V_GS (V)")
    ax.set_ylabel("I_D (mA)")
    ax.set_title("N-channel JFET Transfer Characteristic with Self-Bias Q-point")
    ax.set_xlim(min(vgs_v), 0.0)
    ax.set_ylim(0.0, max(id_ma) * 1.1)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.text(0.55, 0.06, "VGS <= VP : CUTOFF (ID = 0)", transform=ax.transAxes,
            fontsize=9, color="#486275")
    ax.legend(loc="upper left")
    fig.tight_layout()

    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    _utf8_when_piped()
    args = build_parser().parse_args(argv)

    idss_a = args.idss * MA_TO_A
    vp_v = args.vp
    vdd_v = args.vdd
    rd_ohm = args.rd * KOHM_TO_OHM
    rs_ohm = args.rs * KOHM_TO_OHM

    try:
        validate_params(idss_a, vp_v, vdd_v, rd_ohm, rs_ohm)
        qpoint = solve_qpoint(idss_a, vp_v, vdd_v, rd_ohm, rs_ohm)
        vgs_check = None
        if args.vgs is not None:
            id_at_point, vgs_status = id_at_vgs(idss_a, vp_v, args.vgs)
            vgs_check = (args.vgs, id_at_point, vgs_status)
    except ModelError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("JFET SELF-BIAS ANALYSIS")
    print(
        f"Inputs : IDSS = {fmt3(args.idss)} mA   VP = {fmt3(vp_v)} V   "
        f"VDD = {fmt3(vdd_v)} V   RD = {fmt3(args.rd)} kΩ   RS = {fmt3(args.rs)} kΩ"
    )
    print(
        f"Q-point: IDQ = {fmt3(qpoint.idq_a * 1e3)} mA    "
        f"VGSQ = {fmt3(qpoint.vgsq_v)} V   VDSQ = {fmt3(qpoint.vdsq_v)} V"
    )
    saturation_pass = qpoint.vds_margin_v >= 0.0
    print(
        f"Check  : VGS - VP = {fmt3(qpoint.vgsq_v - vp_v)} V  ->  "
        f"VDS >= VGS - VP : {'PASS' if saturation_pass else 'FAIL'}"
    )
    print(f"VDS > 0: {'PASS' if qpoint.vdsq_v > 0.0 else 'FAIL'}")
    print(f"STATUS : {qpoint.status}")

    if vgs_check is not None:
        vgs_v, id_a, vgs_status = vgs_check
        print(f"At VGS = {fmt3(vgs_v)} V: ID = {fmt3(id_a * 1e3)} mA ({vgs_status})")

    if qpoint.status == "TRIODE":
        print(
            f"WARNING: VDS ({fmt3(qpoint.vdsq_v)} V) < VGS - VP "
            f"({fmt3(qpoint.vgsq_v - vp_v)} V) — แบบจำลอง Shockley ไม่ครอบคลุม"
            "กรณีนี้ (อุปกรณ์อยู่ในบริเวณ TRIODE); ค่าด้านบนไม่ใช่ Q-point ที่ใช้งานได้"
        )
    elif qpoint.status == "NO_HEADROOM":
        print(
            f"WARNING: VDS ({fmt3(qpoint.vdsq_v)} V) <= 0 V — ไฟเลี้ยง VDD จ่ายไม่พอ sustain "
            "จุดทำงานนี้; แบบจำลองไม่ครอบคลุมกรณีนี้ และค่าด้านบนไม่ใช่ Q-point ที่ใช้งานได้"
        )

    if args.no_plot:
        print("Plot   : (ข้ามตาม --no-plot)")
    else:
        try:
            vgs_list, id_list = transfer_curve_samples(idss_a, vp_v)
            render_transfer_plot(vgs_list, id_list, qpoint, args.out)
        except ImportError:
            print("ERROR: ไม่พบ matplotlib — ติดตั้งด้วย python -m pip install matplotlib",
                  file=sys.stderr)
            return 2
        print(f"Plot   : {args.out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
