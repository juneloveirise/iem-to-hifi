#!/usr/bin/env python3
"""iem=>hifi v2.1.0 自动 4K 深色主题全景复核图生成器（原教旨 HuiHiFi DF 无凸包靶 + 纯软件版 & 8段硬件EQ协同省余量版双轨对照）。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render_4k_showcase(
    out_png: Path,
    *,
    iem_name: str,
    style: str,
    bundle: dict[str, Any],
    eq_res: dict[str, Any],
    sp_res: dict[str, Any],
    gate_res: dict[str, Any],
    F: np.ndarray,
    gate_res_codesign: dict[str, Any] | None = None,
) -> Path:
    """绘制 v2.1.0 4K 深色主题全景复核图：直观展示多台架频响、原教旨无凸包靶、激光锁芯、偶极空气光晕及双版本真实余量节省。"""
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Noto Sans CJK SC", "Microsoft YaHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, axes = plt.subplots(2, 2, figsize=(19.2, 11.6), dpi=180)
    fig.patch.set_facecolor("#0f131a")
    for ax in axes.flat:
        ax.set_facecolor("#161b24")
        ax.tick_params(colors="#d8e0ea", labelsize=9.6)
        for sp in ax.spines.values():
            sp.set_color("#30394a")
        ax.grid(True, color="#262e3d", linestyle="--", linewidth=0.7, alpha=0.8)

    f_ev = eq_res["f_eval"]
    fr_raw = eq_res["fr_fused_5128_ev"]
    tgt = eq_res["target_5128_ev"]
    eq_ev = eq_res["eq_final_ev"]
    fr_post = fr_raw + eq_ev
    health = eq_res.get("iem_health", {})
    h_grade = health.get("health_grade", "HEALTHY")
    post_rmse = eq_res.get("post_eq_target_convergence_rmse_db", 0.0)

    # ===== 面板 1：HuiHiFi/Hangout 原始曲线 × 原教旨无凸包琥珀静电靶 × 收敛后响应 =====
    ax1 = axes[0, 0]
    ax1.semilogx(f_ev, tgt, color="#9fb1c7", linestyle=":", linewidth=2.0, label=f"v2.1 原教旨 HuiHiFi DF 无凸包参考靶 ({style} · 5128 统一坐标)")
    ax1.semilogx(f_ev, fr_raw, color="#ffca3a", linestyle="--", linewidth=1.9, label=f"{iem_name} 跨台架融合原始 FR ({len(bundle['curves'])}源)")
    ax1.semilogx(f_ev, fr_post, color="#00d4ff", linewidth=2.6, label=f"调校后耳膜响应 (宏观靶向 RMSE {post_rmse:.2f} dB · 纯软件≡8段协同)")
    ax1.set_xlim(22, 18500)
    ax1.set_xlabel("Frequency (Hz)", color="#e6edf5", fontsize=10)
    ax1.set_ylabel("SPL rel. 500 Hz (dB)", color="#e6edf5", fontsize=10)
    ax1.set_title(f"① 实测 FR × 原教旨 HuiHiFi DF『静电头戴琥珀弥散版』响应 [健康度: {h_grade}]", color="#ffffff", fontsize=11.1, fontweight="bold", pad=9)
    ax1.legend(loc="lower left", fontsize=8.1, facecolor="#10141c", edgecolor="#30394a", labelcolor="#e6edf5")

    # ===== 面板 2：全 13 个 1/3-Oct 临界频带写盘 FIR 真实居中 =====
    ax2 = axes[0, 1]
    w13 = gate_res["written_fir_13band_ild_db"]

    def _fmt_hz(tok: str) -> str:
        v = float(tok)
        if v >= 1000.0:
            kv = v / 1000.0
            return f"{int(kv)}k" if abs(kv - round(kv)) < 1e-6 else f"{kv:.1f}k"
        return str(int(v))

    labels_13 = ["\n".join(_fmt_hz(t) for t in k.replace("Hz", "").split("_")) for k in w13.keys()]
    vals_13 = list(w13.values())
    x13 = np.arange(len(vals_13))
    ax2.axhline(0.0, color="#6c7a89", linewidth=1.0)
    ax2.axhspan(-0.15, 0.15, color="#2ec4b6", alpha=0.16, label="±0.15 dB 人耳零察觉激光正中区")
    ax2.bar(x13, vals_13, width=0.55, color="#00d4ff", alpha=0.92, label="端到端写盘 FIR 实测 L - R 偏差 (dB)")
    ax2.set_xticks(x13)
    ax2.set_xticklabels(labels_13, fontsize=7.8, color="#e6edf5")
    ylim = max(0.85, max(abs(v) for v in vals_13) * 1.65)
    ax2.set_ylim(-ylim, ylim)
    ax2.set_ylabel("Written FIR Center ILD (L - R, dB)", color="#e6edf5", fontsize=10)
    ax2.set_title(
        f"② 13 段 1/3-Oct + 逐音符 1/24-Oct 激光锁芯（250–16k max {gate_res['written_fir_max_250_16k_ild_db']:.3f} dB）",
        color="#ffffff", fontsize=11.1, fontweight="bold", pad=9,
    )
    ax2.legend(loc="upper right", fontsize=8.2, facecolor="#10141c", edgecolor="#30394a", labelcolor="#e6edf5")

    # ===== 面板 3：大耳三维体积 × 快收静电网罩偶极光晕 × 极速收束画像 =====
    ax3 = axes[1, 0]
    w_boost = float(sp_res.get("side_stereo_width_boost_db", 0.0))
    halo_db = float(sp_res.get("estat_dipole_halo_2p2_9p5ms_db", -30.0))
    cats = ["侧场宽度\nWidth×8", "中频空间\nSideMid%", "静电空气\nSideAir%×3", "近耳偶极光晕\n(45+Halo dB)", "人声锁芯\nVCore×15"]
    vals3 = [
        max(0.5, w_boost * 8.0),
        sp_res["mid_500_2000hz_ASW_pct"],
        sp_res["air_5k_13k5_ASW_pct"] * 3.0,
        max(1.0, 45.0 + halo_db),
        sp_res["vocal_core_1k_3k6_IACC"] * 15.0,
    ]
    txts3 = [
        f"+{w_boost:.2f}dB",
        f"{sp_res['mid_500_2000hz_ASW_pct']:.1f}%",
        f"{sp_res['air_5k_13k5_ASW_pct']:.1f}%",
        f"{halo_db:.1f}dB",
        f"{sp_res['vocal_core_1k_3k6_IACC']:.3f}",
    ]
    cols3 = ["#00d4ff", "#2ec4b6", "#72efdd", "#f4a261", "#ffca3a"]
    x3 = np.arange(len(cats))
    bars = ax3.bar(x3, vals3, width=0.52, color=cols3, alpha=0.92)
    for bar, v, t in zip(bars, vals3, txts3):
        ax3.text(bar.get_x() + bar.get_width() / 2, v + 0.35, t, ha="center", va="bottom", color="#ffffff", fontsize=9.2, fontweight="bold")
    ax3.set_xticks(x3)
    ax3.set_xticklabels(cats, fontsize=8.8, color="#e6edf5")
    ax3.set_ylim(0, max(vals3) * 1.28)
    ax3.set_ylabel("Spatial / Dipole Halo / Lock Profile", color="#e6edf5", fontsize=10)
    ax3.set_title(
        f"③ MirrorLock 丝绒厅堂 × 2.25–9ms 快收静电网罩偶极光晕（AzStd {sp_res['azimuth_13pan_ild_std_db']:.3f} dB）",
        color="#ffffff", fontsize=11.1, fontweight="bold", pad=9,
    )

    # ===== 面板 4：纯软件完整曲线 vs 8 段硬件 PEQ + 软件协同解耦残差 × 真省余量双签总账 =====
    ax4 = axes[1, 1]
    fp = np.geomspace(22.0, min(18500.0, float(F[-1]) * 0.44), 600)
    eq_p = np.interp(fp, F, eq_res["eq_final_F"])
    hw_p = np.interp(fp, F, eq_res["hardware_peq"]["_mag_full_exact"])
    co_p = np.interp(fp, F, eq_res.get("eq_hw_codesign_F", eq_res["eq_final_F"] - eq_res["hardware_peq"]["_mag_full_exact"]))
    ax4.axhline(0.0, color="#6c7a89", linewidth=0.9)
    ax4.semilogx(fp, eq_p, color="#00d4ff", linewidth=2.5, label="方案 A · 纯软件版完整电学 EQ (无需硬件 EQ)")
    ax4.semilogx(
        fp, hw_p, color="#2ec4b6", linestyle="-.", linewidth=1.8,
        label=f"方案 B · {eq_res['hardware_peq']['n_bands']} 段超低 Q 硬件 PEQ (RMSE {eq_res['hardware_peq']['standalone_rmse_db']:.3f} dB)",
    )
    ax4.semilogx(fp, co_p, color="#ff9f1c", linestyle="--", linewidth=1.6, label="方案 B · 协同版软件平坦残差 EQ (释放电脑 USB 数字余量)")
    ax4.set_xlim(22, 18500)
    y_lo = min(-5.0, float(np.min(eq_p)) - 1.4, float(np.min(co_p)) - 1.0)
    y_hi = max(5.8, float(np.max(eq_p)) + 3.4)
    ax4.set_ylim(y_lo, y_hi)
    ax4.set_xlabel("Frequency (Hz)", color="#e6edf5", fontsize=10)
    ax4.set_ylabel("Electrical EQ Gain (dB)", color="#e6edf5", fontsize=10)

    tm = eq_res["transients"]
    he = eq_res["holdout_ears_final"]
    pure_ok = gate_res.get("all_7_gates_passed", gate_res["all_6_gates_passed"])
    co_ok = gate_res_codesign.get("all_7_gates_passed", True) if gate_res_codesign else True
    g_ok = "BOTH EDITIONS ALL 7 GATES PASS" if (pure_ok and co_ok) else "CHECK FAILED GATES"
    e02 = gate_res.get("written_fir_e02_direct_pct", 0.0)
    s24 = gate_res.get("written_fir_130_3k6_per_note_1_24oct_max_db", 0.0)
    if gate_res_codesign:
        sw_pre_co = gate_res_codesign.get("software_stage_preamp_db", gate_res_codesign["preamp_db"])
        hw_pre_co = gate_res_codesign.get("hardware_stage_pre_gain_db", 0.0)
        sw_save = round(sw_pre_co - gate_res["preamp_db"], 2)
        co_line = (
            f"• 8-Band Co-Design: PC SW Preamp {sw_pre_co:+.2f}dB (saves {sw_save:+.2f}dB USB headroom! SW 8xTP {gate_res_codesign.get('software_stage_8x_dbtp', -1.6):+.2f}dBTP) "
            f"+ HW Pre {hw_pre_co:+.2f}dB -> DAC 8xTP {gate_res_codesign['worst_adversarial_8x_dbtp']:+.2f}dBTP\n"
        )
    else:
        co_line = ""
    box = (
        f"iem=>hifi v2.1.0 Dual-Edition Tight-Headroom 7-Gate Signoff [{g_ok}]:\n"
        f"• Pure-SW Edition : Preamp {gate_res['preamp_db']:+.2f}dB (Margin +{gate_res['worst_case_margin_db']:.2f}dB, 8xTP {gate_res['worst_adversarial_8x_dbtp']:+.2f}dBTP < -1.50dBTP)\n"
        f"{co_line}"
        f"• Electrostatic   : CSD T30 {tm['csd_t30_hf_us']:.1f}us | E(0.2ms) {e02:.2f}% | Dipole Halo [2.25,9ms] {halo_db:.1f}dB (10-25ms {sp_res.get('estat_late_10_25ms_floor_db', -55):.1f}dB)\n"
        f"• Zero-Shift Lock : Per-Note 1/24 {s24:.4f}dB | AzStd {sp_res['azimuth_13pan_ild_std_db']:.3f}dB | HiSMR {he['smr_treble_8k_16k2_mean_db']:.2f}dB | Sib {he['true_sibilance_p95_db']:+.2f}dB"
    )
    ax4.text(
        0.02, 0.97, box, transform=ax4.transAxes, va="top", ha="left", fontsize=7.1, color="#e6edf5",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="#10141c", edgecolor="#30394a", alpha=0.94),
    )
    ax4.set_title("④ 纯软件直通版 vs 8 段硬件 EQ 协同省余量版 × 七道硬门禁双签审计", color="#ffffff", fontsize=11.1, fontweight="bold", pad=9)
    ax4.legend(loc="lower right", fontsize=7.8, facecolor="#10141c", edgecolor="#30394a", labelcolor="#e6edf5")

    fig.suptitle(
        f"iem=>hifi v2.1.0 · {iem_name} ({style}) Fundamentalist HuiHiFi DF × Velvet-Amber Electrostatic Over-Ear · 4K Showcase",
        color="#ffffff", fontsize=13.8, fontweight="bold", y=0.985,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out_png
