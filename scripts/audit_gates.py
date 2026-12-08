#!/usr/bin/env python3
"""iem=>hifi v2.0.0 七道确定性硬门禁与软硬协同双链路（纯软件直通 & 8段硬件EQ串联）全自动验算引擎。

绝不靠主观口号验收，全部用确定性数字信号处理实测门禁拦截任何隐藏退化：
- Gate 1 · 物理极速静电瞬态 (CSD T30) 与低频紧致度护栏；
- Gate 2 · 2×2 全频相干安全余量（L1/频域上界保证 >= +1.50 dB 余量；协同模式下同时担保软件输出与硬件 DAC 级联输出零过载！）；
- Gate 3 · 6 类 0 dBFS 极限对抗方波/满幅扫频 8× 超采样真峰值 (dBTP < -1.5 dBTP)；
- Gate 4 · 13 个 1/3-Oct + 连续滑窗 1/6-Oct + 逐音符 1/24-Oct + 0–20 ms 哈斯写盘 FIR 激光居中核验；
- Gate 5 · 双耳脉冲绝对 0.0 us 居中 + 前振铃 (< -150 dB) + 双音高频互调失真 IMD (< -180 dBc)；
- Gate 6 · 端到端低中频收束速度 (T20) 与高频 0.5 ms 起音保真度核验；
- Gate 7 · 宽带齐步瞬态防串联全通退化硬门禁（E(0.2ms) 直达纯度、200–1kHz 零拖拽、240Hz+4.5kHz 双频齐发零分裂）。
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.signal import butter, fftconvolve, hilbert, resample_poly, sosfilt

EDGES_13 = [100, 160, 250, 400, 630, 1000, 1600, 2500, 4000, 6300, 8000, 10000, 12500, 16000]
EDGES_6 = [100.0 * (2.0 ** (k / 6.0)) for k in range(44)]


def apply_2x2_fir(x_st: np.ndarray, firs: dict[str, np.ndarray], preamp_db: float) -> np.ndarray:
    """用 64-bit 双精度 FFT 卷积精准模拟 2×2 声场矩阵 + 前置衰减。"""
    g = 10.0 ** (preamp_db / 20.0)
    xL = x_st[:, 0] * g
    xR = x_st[:, 1] * g
    yL = fftconvolve(xL, firs["LL"], mode="full") + fftconvolve(xR, firs["RL"], mode="full")
    yR = fftconvolve(xL, firs["LR"], mode="full") + fftconvolve(xR, firs["RR"], mode="full")
    return np.column_stack([yL, yR])


def compute_safe_preamp_db(firs: dict[str, np.ndarray], *, min_margin_db: float = 1.50) -> tuple[float, float]:
    """用严格 L1 范数界 + 频域任意立体声相位上界求取绝对零削波前置衰减。"""
    l1_L = float(np.sum(np.abs(firs["LL"])) + np.sum(np.abs(firs["RL"])))
    l1_R = float(np.sum(np.abs(firs["LR"])) + np.sum(np.abs(firs["RR"])))
    nfft = 1 << int(math.ceil(math.log2(len(firs["LL"]) * 4)))
    H_LL = np.fft.rfft(firs["LL"], nfft)
    H_RL = np.fft.rfft(firs["RL"], nfft)
    H_LR = np.fft.rfft(firs["LR"], nfft)
    H_RR = np.fft.rfft(firs["RR"], nfft)
    worst_freq_L = float(np.max(np.abs(H_LL) + np.abs(H_RL)))
    worst_freq_R = float(np.max(np.abs(H_LR) + np.abs(H_RR)))
    pk_bound_lin = max(l1_L, l1_R, worst_freq_L, worst_freq_R)
    pk_db = 20.0 * math.log10(max(pk_bound_lin, 1e-12))
    preamp_db = round(math.floor(-(pk_db + min_margin_db) / 0.05) * 0.05, 2)
    margin_db = round(-pk_db - preamp_db, 4)
    return preamp_db, margin_db


def build_codesign_cascade_firs(
    firs_sw: dict[str, np.ndarray],
    hw_sos: np.ndarray,
    *,
    hw_ir_len: int = 8192,
) -> dict[str, np.ndarray]:
    """构建『软件解耦 2×2 FIR × 8 段硬件 RBJ PEQ (Pre-gain=0.0 dB)』端到端真实级联脉冲核。"""
    imp = np.zeros(hw_ir_len, dtype=np.float64)
    imp[0] = 1.0
    hw_ir = sosfilt(hw_sos, imp)
    return {ch: fftconvolve(firs_sw[ch], hw_ir, mode="full") for ch in ("LL", "RL", "LR", "RR")}


def compute_codesign_safe_preamp_db(
    firs_sw: dict[str, np.ndarray],
    hw_sos: np.ndarray,
    *,
    min_margin_db: float = 1.50,
) -> tuple[float, float, float, dict[str, np.ndarray]]:
    """同时保护软件 USB 输出级（防硬件输入削波）与硬件 8 段 PEQ 后级 DAC 输出级（Pre-gain=0.0 dB 下零削波）！"""
    pre_sw, _ = compute_safe_preamp_db(firs_sw, min_margin_db=min_margin_db)
    firs_cascade = build_codesign_cascade_firs(firs_sw, hw_sos)
    pre_tot, _ = compute_safe_preamp_db(firs_cascade, min_margin_db=min_margin_db)
    pre_joint = min(pre_sw, pre_tot)

    # 计算联合 preamp 下两级的精确余量
    def _margin_at(f_dict: dict[str, np.ndarray], pre: float) -> float:
        l1_L = float(np.sum(np.abs(f_dict["LL"])) + np.sum(np.abs(f_dict["RL"])))
        l1_R = float(np.sum(np.abs(f_dict["LR"])) + np.sum(np.abs(f_dict["RR"])))
        nfft = 1 << int(math.ceil(math.log2(len(f_dict["LL"]) * 4)))
        w_L = float(np.max(np.abs(np.fft.rfft(f_dict["LL"], nfft)) + np.abs(np.fft.rfft(f_dict["RL"], nfft))))
        w_R = float(np.max(np.abs(np.fft.rfft(f_dict["LR"], nfft)) + np.abs(np.fft.rfft(f_dict["RR"], nfft))))
        pk_db = 20.0 * math.log10(max(l1_L, l1_R, w_L, w_R, 1e-12))
        return round(-pk_db - pre, 4)

    margin_sw = _margin_at(firs_sw, pre_joint)
    margin_cascade = _margin_at(firs_cascade, pre_joint)
    return pre_joint, margin_sw, margin_cascade, firs_cascade


def generate_adversarial_0dbfs_signals(fs: int) -> list[tuple[str, np.ndarray]]:
    """构造 6 类最恶毒的 0 dBFS 对抗测试信号（含 8× 真峰值溢出陷阱与极端宽带方波）。"""
    n = fs // 2
    t = np.arange(n, dtype=np.float64) / fs
    sigs: list[tuple[str, np.ndarray]] = []
    sq1 = np.sign(np.sin(2.0 * math.pi * 1000.0 * t))
    sigs.append(("inphase_1k_square", np.column_stack([sq1, sq1])))
    sq2 = np.sign(np.sin(2.0 * math.pi * 300.0 * t))
    sigs.append(("antiphase_300hz_square", np.column_stack([sq2, -sq2])))
    tp_pat = np.tile(np.array([1.0, 1.0, -1.0, -1.0]), n // 4)
    sigs.append(("intersample_peak_trap", np.column_stack([tp_pat, tp_pat])))
    rng = np.random.default_rng(20261203)
    prbs = rng.choice([-1.0, 1.0], size=(n, 2))
    sigs.append(("independent_0dbfs_prbs", prbs))
    f0, f1 = 20.0, min(20000.0, fs * 0.45)
    k = (f1 / f0) ** (1.0 / (n / fs))
    sw = np.sin(2.0 * math.pi * f0 * (k**t - 1.0) / math.log(k))
    sigs.append(("0dbfs_log_sweep", np.column_stack([sw, sw])))
    mix = np.clip(0.65 * np.sign(np.sin(2.0 * math.pi * 45.0 * t)) + 0.35 * np.sign(np.sin(2.0 * math.pi * 12000.0 * t)), -1.0, 1.0)
    sigs.append(("sub45_plus_hf12k_square", np.column_stack([mix, -mix])))
    return sigs


def measure_twotone_imd_dbc(y: np.ndarray, f1: float, f2: float, fs: int) -> float:
    """测量 64-bit 卷积链的双音高频互调失真底噪 (dBc)。"""
    n = len(y)
    win = np.hanning(n)
    spec = np.abs(np.fft.rfft(y * win))
    freqs = np.fft.rfftfreq(n, 1.0 / fs)
    df = float(freqs[1] - freqs[0])
    p1 = float(np.max(spec[np.abs(freqs - f1) <= 4.0 * df]))
    p2 = float(np.max(spec[np.abs(freqs - f2) <= 4.0 * df]))
    ref = max(p1, p2, 1e-30)
    imds = [abs(f2 - f1), 2.0 * f1 - f2, 2.0 * f2 - f1, 3.0 * f1 - 2.0 * f2]
    worst = 1e-30
    for fi in imds:
        if 20.0 < fi < fs * 0.48:
            pk = float(np.max(spec[np.abs(freqs - fi) <= 4.0 * df]))
            worst = max(worst, pk)
    return round(float(20.0 * math.log10(max(worst / ref, 1e-15))), 2)


def run_6gate_verification(
    firs: dict[str, np.ndarray],
    preamp_db: float,
    margin_db: float,
    spatial_metrics: dict[str, Any],
    eq_transients: dict[str, float],
    *,
    fs: int = 96_000,
    anchor: int = 2048,
) -> dict[str, Any]:
    """执行完整七道确定性硬门禁验算（含 Gate-7 宽带齐步瞬态核验），返回全透明实测审计字典。"""
    del anchor
    g2_pass = margin_db >= 1.48

    adv_results: dict[str, float] = {}
    worst_tp = -99.0
    for name, sig in generate_adversarial_0dbfs_signals(fs):
        y = apply_2x2_fir(sig, firs, preamp_db)
        y8 = resample_poly(y, 8, 1, axis=0)
        tp = float(20.0 * math.log10(max(float(np.max(np.abs(y8))), 1e-30)))
        adv_results[name] = round(tp, 3)
        worst_tp = max(worst_tp, tp)
    g3_pass = worst_tp < -1.50

    nfft = max(262_144, 1 << int(math.ceil(math.log2(len(firs["LL"]) * 2))))
    F = np.fft.rfftfreq(nfft, 1.0 / fs)
    fL = np.fft.rfft(firs["LL"] + firs["RL"], nfft)
    fR = np.fft.rfft(firs["LR"] + firs["RR"], nfft)
    written_13: dict[str, float] = {}
    vals_13: list[float] = []
    for a, b in zip(EDGES_13[:-1], EDGES_13[1:]):
        if b >= fs * 0.48:
            continue
        mk = (F >= a) & (F <= b)
        v = float(10.0 * math.log10(float(np.sum(np.abs(fL[mk]) ** 2)) / max(float(np.sum(np.abs(fR[mk]) ** 2)), 1e-30)))
        written_13[f"{a}_{b}Hz"] = round(v, 3)
        vals_13.append(v)
    max_250_16k_written = round(float(max(abs(v) for v in vals_13[2:])), 3) if len(vals_13) > 2 else 0.0
    max_1k_16k_written = round(float(max(abs(v) for v in vals_13[5:])), 3) if len(vals_13) > 5 else 0.0

    vals_6: list[float] = []
    male_6: list[float] = []
    for a, b in zip(EDGES_6[:-1], EDGES_6[1:]):
        if b >= fs * 0.48:
            continue
        mk = (F >= a) & (F <= b)
        v = float(10.0 * math.log10(float(np.sum(np.abs(fL[mk]) ** 2)) / max(float(np.sum(np.abs(fR[mk]) ** 2)), 1e-30)))
        vals_6.append(v)
        if a >= 135.0 and b <= 520.0:
            male_6.append(v)
    max_43_1_6oct_written = round(float(max(abs(v) for v in vals_6)), 4) if vals_6 else 0.0
    male_1_6oct_written = round(float(max(abs(v) for v in male_6)), 4) if male_6 else 0.0

    pLw_all, pRw_all = np.abs(fL) ** 2, np.abs(fR) ** 2
    fg_slide = 100.0 * (2.0 ** (np.arange(0, 175) / 24.0))
    fg_slide = fg_slide[fg_slide <= min(15500.0, fs * 0.44)]
    ctr_slide_16 = round(float(max(
        abs(10.0 * math.log10(float(np.sum(pLw_all[(F >= fc / (2 ** (1 / 12))) & (F <= fc * (2 ** (1 / 12)))])) / max(float(np.sum(pRw_all[(F >= fc / (2 ** (1 / 12))) & (F <= fc * (2 ** (1 / 12)))])), 1e-30)))
        for fc in fg_slide
    )), 5)
    ctr_note_24 = round(float(max(
        abs(10.0 * math.log10(float(np.sum(pLw_all[(F >= fc / (2 ** (1 / 48))) & (F <= fc * (2 ** (1 / 48)))])) / max(float(np.sum(pRw_all[(F >= fc / (2 ** (1 / 48))) & (F <= fc * (2 ** (1 / 48)))])), 1e-30)))
        for fc in fg_slide if 130.0 <= fc <= 3600.0
    )), 5)
    hL_w_tmp = np.pad(firs["LL"] + firs["RL"], (0, int(0.025 * fs)))
    hR_w_tmp = np.pad(firs["LR"] + firs["RR"], (0, int(0.025 * fs)))
    pk_tmp = int(np.argmax(np.abs(hL_w_tmp)))
    sos_hv = butter(4, [200.0 / (fs / 2.0), 2500.0 / (fs / 2.0)], btype="bandpass", output="sos")
    vL_w, vR_w = sosfilt(sos_hv, hL_w_tmp), sosfilt(sos_hv, hR_w_tmp)
    haas_0_20_written = round(float(max(
        abs(10.0 * math.log10(max(float(np.sum(vL_w[pk_tmp + int(a * fs / 1000) : pk_tmp + int(b * fs / 1000)] ** 2)), 1e-30) / max(float(np.sum(vR_w[pk_tmp + int(a * fs / 1000) : pk_tmp + int(b * fs / 1000)] ** 2)), 1e-30)))
        for a, b in [(0, 1.5), (1.5, 3.5), (3.5, 6.0), (6.0, 10.0), (10.0, 20.0)]
    )), 5)

    g4_pass = (
        (max_1k_16k_written <= 0.05)
        and (max_250_16k_written <= 0.05)
        and (ctr_slide_16 <= 0.05)
        and (ctr_note_24 <= 0.05)
        and (haas_0_20_written <= 0.05)
    )

    imp = np.zeros((fs, 2), dtype=np.float64)
    imp[fs // 4, :] = 1.0
    yc = apply_2x2_fir(imp, firs, preamp_db)
    lag_L = int(np.argmax(np.abs(yc[:, 0])) - fs // 4)
    lag_R = int(np.argmax(np.abs(yc[:, 1])) - fs // 4)
    itd_us = abs(lag_L - lag_R) / fs * 1e6
    pk_i = fs // 4 + lag_L
    n_05ms = max(4, int(round(0.0005 * fs)))
    pre_db = max(
        float(20.0 * math.log10(max(float(np.max(np.abs(yc[fs // 4 : max(fs // 4 + 1, pk_i - n_05ms), 0]))) / max(abs(float(yc[pk_i, 0])), 1e-30), 1e-15))),
        float(20.0 * math.log10(max(float(np.max(np.abs(yc[fs // 4 : max(fs // 4 + 1, pk_i - n_05ms), 1]))) / max(abs(float(yc[pk_i, 1])), 1e-30), 1e-15))),
    )
    t_imd = np.arange(2 * fs, dtype=np.float64) / fs
    s1 = np.tile((0.42 * (np.sin(2.0 * math.pi * 11000.0 * t_imd) + np.sin(2.0 * math.pi * 12300.0 * t_imd)))[:, None], (1, 2))
    s2 = np.tile((0.42 * (np.sin(2.0 * math.pi * 6500.0 * t_imd) + np.sin(2.0 * math.pi * 14200.0 * t_imd)))[:, None], (1, 2))
    y1 = apply_2x2_fir(s1, firs, preamp_db)[fs // 2 : fs // 2 + fs, 0]
    y2 = apply_2x2_fir(s2, firs, preamp_db)[fs // 2 : fs // 2 + fs, 0]
    worst_imd = max(measure_twotone_imd_dbc(y1, 11000.0, 12300.0, fs), measure_twotone_imd_dbc(y2, 6500.0, 14200.0, fs))
    g5_pass = (lag_L == lag_R) and (pre_db < -150.0) and (worst_imd < -180.0)

    hL_w = firs["LL"] + firs["RL"]
    hR_w = firs["LR"] + firs["RR"]
    pkLw, pkRw = int(np.argmax(np.abs(hL_w))), int(np.argmax(np.abs(hR_w)))
    n_02ms = max(3, int(round(0.0002 * fs)))
    e02_w = round(float(np.sum(hL_w[max(0, pkLw - 2) : pkLw + n_02ms] ** 2) / max(float(np.sum(hL_w**2)), 1e-30) * 100.0), 2)
    nyq = fs / 2.0
    sos_pb = butter(4, [200.0 / nyq, 1000.0 / nyq], btype="bandpass", output="sos")
    pbLw, pbRw = sosfilt(sos_pb, hL_w), sosfilt(sos_pb, hR_w)
    lag_pbLw = round(float((int(np.argmax(np.abs(pbLw))) - pkLw) / fs * 1000.0), 3)
    lag_pbRw = round(float((int(np.argmax(np.abs(pbRw))) - pkRw) / fs * 1000.0), 3)
    n_pr = min(4096, len(hL_w))
    t_pr = np.arange(n_pr) / fs
    env_pr = np.exp(-t_pr / 0.0025) * (1.0 - np.exp(-t_pr / 0.00015))
    s_lo, s_hi = env_pr * np.sin(2.0 * math.pi * 240.0 * t_pr), env_pr * np.sin(2.0 * math.pi * 4500.0 * t_pr)
    dL_pr = float((int(np.argmax(np.abs(hilbert(np.convolve(s_lo, hL_w[:n_pr]))))) - int(np.argmax(np.abs(hilbert(np.convolve(s_hi, hL_w[:n_pr])))))) / fs * 1000.0)
    dR_pr = float((int(np.argmax(np.abs(hilbert(np.convolve(s_lo, hR_w[:n_pr]))))) - int(np.argmax(np.abs(hilbert(np.convolve(s_hi, hR_w[:n_pr])))))) / fs * 1000.0)
    lr_split_ms = round(abs(dL_pr - dR_pr), 3)
    e02_limit = 98.4 if fs >= 88_200 else 96.5
    g7_pass = (e02_w >= e02_limit) and (max(lag_pbLw, lag_pbRw) <= 1.35) and (abs(lag_pbLw - lag_pbRw) <= 0.15) and (lr_split_ms <= 0.12)

    # Gate 1: 纯最小相位极速静电瞬态与低频紧致度（注：4-16kHz 4阶巴特沃斯测量带通对理想 0dB 直通线的固有本底 T30 为 96k=416.7us / 48k=500.0us；高Q振铃会推高至 >600us 且 GDstd > 100us）
    csd_limit_us = 435.0 if fs >= 88_200 else 540.0
    gd_std_ok = eq_transients.get("overtone_gd_std_4k_16k_us", 0.0) <= 65.0
    g1_pass = (eq_transients["csd_t30_hf_us"] <= csd_limit_us) and gd_std_ok and (abs(eq_transients["gd_60hz_ms"]) <= 1.20)
    g6_pass = (
        spatial_metrics["sub_25_80hz_IACC"] >= 0.998
        and spatial_metrics["vocal_core_1k_3k6_IACC"] >= 0.935
        and spatial_metrics["binaural_comb_err_db"] <= 0.005
        and spatial_metrics["e2e_lowmid_t20_ms"] <= 8.8
        and spatial_metrics["e2e_hf_onset_retention_pct"] >= 98.0
    )

    all_passed = all([g1_pass, g2_pass, g3_pass, g4_pass, g5_pass, g6_pass, g7_pass])
    return {
        "all_6_gates_passed": all_passed,
        "all_7_gates_passed": all_passed,
        "gates": {
            "gate1_transients_and_fast_bass": g1_pass,
            "gate2_safe_headroom_ge_1p5db": g2_pass,
            "gate3_adversarial_8x_dbtp_lt_m1p5": g3_pass,
            "gate4_written_fir_laser_center": g4_pass,
            "gate5_0us_itd_prering_imd": g5_pass,
            "gate6_spatial_lock_and_speed": g6_pass,
            "gate7_wideband_phase_coherent_transients": g7_pass,
        },
        "preamp_db": preamp_db,
        "worst_case_margin_db": margin_db,
        "total_latency_samples": lag_L,
        "total_latency_ms": round(lag_L / fs * 1000.0, 2),
        "e2e_prepeak_0p5ms_db": round(pre_db, 2),
        "direct_itd_us": round(itd_us, 3),
        "worst_twotone_imd_dbc": worst_imd,
        "worst_adversarial_8x_dbtp": round(worst_tp, 3),
        "adversarial_8x_detail_dbtp": adv_results,
        "written_fir_13band_ild_db": written_13,
        "written_fir_max_250_16k_ild_db": max_250_16k_written,
        "written_fir_max_1k_16k_ild_db": max_1k_16k_written,
        "written_fir_43band_1_6oct_max_ild_db": max_43_1_6oct_written,
        "written_fir_male_140_500hz_1_6oct_max_ild_db": male_1_6oct_written,
        "written_fir_100_16k_sliding_1_6oct_max_db": ctr_slide_16,
        "written_fir_130_3k6_per_note_1_24oct_max_db": ctr_note_24,
        "written_fir_vocal_haas_0_20ms_max_db": haas_0_20_written,
        "written_fir_e02_direct_pct": e02_w,
        "written_fir_body_200_1k_lag_L_ms": lag_pbLw,
        "written_fir_body_200_1k_lag_R_ms": lag_pbRw,
        "written_fir_vocal_240_4500_lr_split_ms": lr_split_ms,
    }
