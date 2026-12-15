"""หน้าเว็บสำหรับ JFET Self-Bias Explorer (Flask UI)

เรียกใช้ฟังก์ชันคำนวณและตรวจเงื่อนไขจาก src/jfet_model.py และ src/self_bias.py
โดยแปลงหน่วย mA / kΩ / V <-> SI (A / Ω / V) ที่ขอบของเว็บแอปพลิเคชัน
"""

from __future__ import annotations

import base64
import io
from typing import Any

from flask import Flask, render_template, request

from src.jfet_model import ModelError, id_at_vgs, transfer_curve_samples, validate_params
from src.self_bias import QPoint, solve_qpoint

MA_TO_A = 1e-3
KOHM_TO_OHM = 1e3

DEFAULT_FORM = {
    "idss": "8",
    "vp": "-4",
    "vdd": "15",
    "rd": "2",
    "rs": "1",
    "vgs": "",
}

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True


def fmt3(value: float) -> str:
    """จัดรูปทศนิยม 3 ตำแหน่ง และกันค่า -0.000 จากความคลาดเคลื่อนทศนิยม"""
    if abs(value) < 5e-4:
        value = 0.0
    return f"{value:.3f}"


def _parse_float(raw: str, label: str) -> float:
    """แปลงข้อความจากฟอร์มเป็น float โดยปฏิเสธค่าว่างหรือข้อความที่ไม่ใช่ตัวเลข"""
    text = raw.strip()
    if not text:
        raise ModelError(f"กรุณากรอกค่า {label}")
    try:
        return float(text)
    except ValueError as exc:
        raise ModelError(f"{label} ต้องเป็นตัวเลขที่ถูกต้อง") from exc


def _build_warnings(
    qpoint: QPoint,
    vp_v: float,
    vgs_check: tuple[float, float, str] | None,
) -> list[dict[str, str]]:
    """สร้างรายการข้อความเตือนภาษาไทยเมื่อไม่ผ่านเงื่อนไขหรืออยู่ในสถานะ CUTOFF"""
    alerts: list[dict[str, str]] = []
    if qpoint.status == "TRIODE":
        alerts.append({
            "level": "warning",
            "title": "WARNING — แบบจำลอง Shockley ไม่ครอบคลุมกรณีนี้ (TRIODE)",
            "message": (
                f"VDS ({fmt3(qpoint.vdsq_v)} V) < VGS - VP ({fmt3(qpoint.vgsq_v - vp_v)} V) "
                "— อุปกรณ์อยู่ในบริเวณ TRIODE; ค่าที่แสดงด้านล่างไม่ใช่ Q-point ที่ใช้งานได้"
            ),
        })
    elif qpoint.status == "NO_HEADROOM":
        alerts.append({
            "level": "warning",
            "title": "WARNING — ไฟเลี้ยงไม่พอ (NO_HEADROOM)",
            "message": (
                f"VDS ({fmt3(qpoint.vdsq_v)} V) <= 0 V — ไฟเลี้ยง VDD จ่ายไม่พอ sustain จุดทำงานนี้; "
                "แบบจำลองไม่ครอบคลุมกรณีนี้ และค่าที่แสดงด้านล่างไม่ใช่ Q-point ที่ใช้งานได้"
            ),
        })

    if vgs_check is not None and vgs_check[2] == "CUTOFF":
        vgs_val, _, _ = vgs_check
        alerts.append({
            "level": "cutoff",
            "title": "CUTOFF — ค่า VGS ที่ตรวจเทียบอยู่ในบริเวณปิดกั้น",
            "message": (
                f"ที่ VGS = {fmt3(vgs_val)} V (VGS <= VP = {fmt3(vp_v)} V) "
                "กระแส ID = 0.000 mA (คำตอบทางฟิสิกส์ที่ถูกต้อง ไม่ใช่ error)"
            ),
        })
    return alerts


def _render_transfer_plot_base64(
    vgs_v: list[float],
    id_a: list[float],
    qpoint: QPoint,
    vgs_check: tuple[float, float, str] | None = None,
) -> str:
    """วาดกราฟ Transfer Characteristic พร้อมจุด Q แล้วเข้ารหัสเป็น PNG base64"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    id_ma = [value * 1e3 for value in id_a]
    q_id_ma = qpoint.idq_a * 1e3

    fig, ax = plt.subplots(figsize=(7.4, 4.7))
    ax.plot(
        vgs_v,
        id_ma,
        color="#07766e",
        linewidth=2.5,
        label="Shockley model (VP <= VGS <= 0)",
    )
    ax.plot(
        [qpoint.vgsq_v],
        [q_id_ma],
        "o",
        markersize=9,
        color="#a65a2c",
        zorder=5,
        label=f"Q-point: {qpoint.status}",
    )
    ax.hlines(q_id_ma, 0.0, qpoint.vgsq_v, colors="#a65a2c", linestyles="--", linewidth=1.2)
    ax.vlines(qpoint.vgsq_v, 0.0, q_id_ma, colors="#a65a2c", linestyles="--", linewidth=1.2)
    ax.annotate(
        "Q",
        (qpoint.vgsq_v, q_id_ma),
        textcoords="offset points",
        xytext=(8, 6),
        color="#815025",
        fontsize=12,
        fontweight="bold",
    )

    if vgs_check is not None:
        check_vgs, check_id_a, check_status = vgs_check
        check_id_ma = check_id_a * 1e3
        if check_vgs >= min(vgs_v):
            ax.plot(
                [check_vgs],
                [check_id_ma],
                "D",
                markersize=7,
                color="#103658",
                zorder=6,
                label=f"VGS check ({check_status})",
            )

    ax.set_xlabel("V_GS (V)")
    ax.set_ylabel("I_D (mA)")
    ax.set_title("N-channel JFET Transfer Characteristic with Self-Bias Q-point")
    ax.set_xlim(min(vgs_v), 0.0)
    ax.set_ylim(0.0, max(id_ma) * 1.1)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.text(
        0.53,
        0.06,
        "VGS <= VP : CUTOFF (ID = 0)",
        transform=ax.transAxes,
        fontsize=9,
        color="#486275",
    )
    ax.legend(loc="upper left")
    fig.tight_layout()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150)
    plt.close(fig)
    buffer.seek(0)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def analyze_from_form(form_data: dict[str, str]) -> dict[str, Any]:
    """แปลงอินพุตจากเว็บฟอร์มเป็น SI, เรียก core จาก src/, และจัดรูปแบบผลลัพธ์"""
    idss_ma = _parse_float(form_data["idss"], "IDSS (mA)")
    vp_v = _parse_float(form_data["vp"], "VP (V)")
    vdd_v = _parse_float(form_data["vdd"], "VDD (V)")
    rd_kohm = _parse_float(form_data["rd"], "RD (kΩ)")
    rs_kohm = _parse_float(form_data["rs"], "RS (kΩ)")

    vgs_raw = form_data["vgs"].strip()
    vgs_input = _parse_float(vgs_raw, "VGS (V)") if vgs_raw else None

    idss_a = idss_ma * MA_TO_A
    rd_ohm = rd_kohm * KOHM_TO_OHM
    rs_ohm = rs_kohm * KOHM_TO_OHM

    validate_params(idss_a, vp_v, vdd_v, rd_ohm, rs_ohm)
    qpoint = solve_qpoint(idss_a, vp_v, vdd_v, rd_ohm, rs_ohm)

    vgs_check: tuple[float, float, str] | None = None
    if vgs_input is not None:
        id_at_point, vgs_status = id_at_vgs(idss_a, vp_v, vgs_input)
        vgs_check = (vgs_input, id_at_point, vgs_status)

    vgs_list, id_list = transfer_curve_samples(idss_a, vp_v)
    plot_b64 = _render_transfer_plot_base64(vgs_list, id_list, qpoint, vgs_check)

    vgs_minus_vp = qpoint.vgsq_v - vp_v
    saturation_pass = qpoint.vds_margin_v >= 0.0
    vds_positive_pass = qpoint.vdsq_v > 0.0

    return {
        "inputs": {
            "idss": fmt3(idss_ma),
            "vp": fmt3(vp_v),
            "vdd": fmt3(vdd_v),
            "rd": fmt3(rd_kohm),
            "rs": fmt3(rs_kohm),
        },
        "qpoint": {
            "idq": fmt3(qpoint.idq_a * 1e3),
            "vgsq": fmt3(qpoint.vgsq_v),
            "vdsq": fmt3(qpoint.vdsq_v),
            "vgs_minus_vp": fmt3(vgs_minus_vp),
            "vds_margin": fmt3(qpoint.vds_margin_v),
            "saturation_pass": saturation_pass,
            "vds_positive_pass": vds_positive_pass,
            "status": qpoint.status,
            "usable": qpoint.status == "SATURATION",
        },
        "vgs_check": (
            {
                "vgs": fmt3(vgs_check[0]),
                "id": fmt3(vgs_check[1] * 1e3),
                "status": vgs_check[2],
            }
            if vgs_check is not None
            else None
        ),
        "alerts": _build_warnings(qpoint, vp_v, vgs_check),
        "plot_b64": plot_b64,
    }


@app.route("/", methods=["GET", "POST"])
def index() -> str:
    form_values = dict(DEFAULT_FORM)
    result: dict[str, Any] | None = None
    error_message: str | None = None

    if request.method == "POST":
        for key in DEFAULT_FORM:
            form_values[key] = request.form.get(key, "")
        try:
            result = analyze_from_form(form_values)
        except ModelError as exc:
            error_message = str(exc)

    return render_template(
        "index.html",
        form=form_values,
        result=result,
        error_message=error_message,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
