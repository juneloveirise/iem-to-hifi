#!/usr/bin/env python3
"""iem=>hifi 通用「原生顺应」低 Q 电学瞬态与 5,000 模拟陌生耳道耳蜗非对称掩蔽优化引擎。

核心设计哲学（适用于任意 IEM × B&K 5128 / IEC 711 / B&K 4128C）：
1. 拒做高 Q 暴力拉平到严格 DF：仅对 0.45 Oct 宏观频段做低 Q 柔和顺应（软限幅 <= ±4.8 dB），
   完整保留目标 IEM 单元本征的高频谐振速度与极低群延迟；
2. 711 耦合腔 7.2–9.4 kHz 假峰免疫：自动识别测台类型，利用 MIT 开源 5128 DF / 711-to-5128 变换
   对准真实听感参考系，绝不把 711 夹具谐振假峰误当刺耳齿音挖坑；
3. 5,000 模拟陌生耳道耳蜗非对称掩蔽模型（Moore & Glasberg ERB）：联合优化 8–16.2 kHz 非对称掩蔽
   信噪比 (HiSMR 均值与 P10 最差耳)、6.35–7.55 kHz 真齿音 P95、激发曲率粗糙度与纯最小相位瞬态
   (CSD T30 / 4–16 kHz GDstd / 60 Hz & 221 Hz 群延迟)；
4. 同步拟合通用 8 段 / 10 段超低 Q (Q <= 1.80) 硬件 PEQ（Pre-gain = 0.0 dB，负增益前置防中间级削波）。
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import differential_evolution, minimize
from scipy.signal import butter, freqz_sos, sosfilt

REPO_ROOT = Path(__file__).resolve().parents[1]
TARGETS_DIR = REPO_ROOT / "resources/targets"


def db_amp(x: np.ndarray) -> np.ndarray:
    return 20.0 * np.log10(np.maximum(np.abs(x), 1e-30))


def quintic_step(x: np.ndarray) -> np.ndarray:
    t = np.clip(x, 0.0, 1.0)
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def rbj_pk_sos(fc: float, q: float, gain_db: float, fs: int) -> np.ndarray:
    if abs(gain_db) < 1e-9:
        return np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]], dtype=np.float64)
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / fs
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * cw
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * cw
    a2 = 1.0 - alpha / A
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def min_phase_spec(
    mag_db: np.ndarray,
    F: np.ndarray,
    nfft: int,
    *,
    us_cut_hz: float = 20500.0,
    us_bw_hz: float = 13500.0,
    us_att_db: float = -28.0,
) -> np.ndarray:
    """从频域增益（dB）经实倒谱精确构造纯最小相位复频响，可选平滑超声安全滚降。"""
    m = mag_db.copy()
    nyq = float(F[-1])
    if us_cut_hz < nyq * 0.96:
        v_cut = float(np.interp(min(us_cut_hz - 500.0, nyq * 0.92), F, m))
        wf = quintic_step((us_cut_hz - F) / 500.0)
        m = m * wf + v_cut * (1.0 - wf)
        if us_att_db < -0.1:
            wlp = quintic_step((F - us_cut_hz) / min(us_bw_hz, max(1500.0, nyq - us_cut_hz)))
            m = m * (1.0 - wlp) + us_att_db * wlp
    ceps = np.fft.irfft(m * (math.log(10.0) / 20.0), nfft)
    w = np.zeros(nfft, dtype=np.float64)
    w[0] = 1.0
    w[1 : nfft // 2] = 2.0
    w[nfft // 2] = 1.0
    return np.exp(np.fft.rfft(ceps * w, nfft))


def _load_target_csv(name: str, f_eval: np.ndarray) -> np.ndarray:
    p = TARGETS_DIR / name
    fs, ys = [], []
    with p.open("r", encoding="utf-8") as fh:
        rdr = csv.reader(fh)
        for row in rdr:
            if len(row) < 2:
                continue
            try:
                f, y = float(row[0]), float(row[1])
                fs.append(f)
                ys.append(y)
            except ValueError:
                continue
    arr_f = np.asarray(fs, dtype=np.float64)
    arr_y = np.asarray(ys, dtype=np.float64)
    y_i = np.interp(np.log10(f_eval), np.log10(arr_f), arr_y)
    return y_i - float(np.interp(math.log10(500.0), np.log10(f_eval), y_i))


def hz_to_cam(f: np.ndarray) -> np.ndarray:
    return 21.4 * np.log10(0.00437 * f + 1.0)


def cam_to_hz(c: np.ndarray) -> np.ndarray:
    return (10.0 ** (c / 21.4) - 1.0) / 0.00437


def build_asymmetric_cochlear_matrix(f_eval: np.ndarray, cam_g: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """构建 Moore & Glasberg 风格的 ERB 非对称耳蜗激发与向上掩蔽矩阵（W_tot, W_sig, W_up）。"""
    df_log = np.gradient(np.log(f_eval))
    f_col = f_eval[None, :]  # (1, Nf)
    fc = cam_to_hz(cam_g)[:, None]  # (Nc, 1)
    erb = 24.7 * (4.37 * fc / 1000.0 + 1.0)
    g = (f_col - fc) / np.maximum(fc, 1.0)
    # 典型高声压下的耳蜗滤波器非对称斜率：低频侧更宽（向上掩蔽），高频侧更陡
    p_lo = 4.0 * fc / (erb * 1.48)
    p_hi = 4.0 * fc / (erb * 0.92)
    p = np.where(g < 0.0, p_lo, p_hi)
    ag = np.abs(g)
    w_raw = (1.0 + p * ag) * np.exp(-p * ag) * df_log[None, :]
    w_tot = w_raw / np.maximum(np.sum(w_raw, axis=1, keepdims=True), 1e-30)

    # 信号窄带核 vs 低频向上掩蔽带
    w_sig_raw = np.where(np.abs(f_col - fc) <= 0.65 * erb, w_raw, 0.0)
    w_up_raw = np.where((f_col < fc - 0.55 * erb) & (f_col >= fc * 0.35), w_raw, 0.0)
    w_sig = w_sig_raw / np.maximum(np.sum(w_tot, axis=1, keepdims=True), 1e-30)
    w_up = w_up_raw / np.maximum(np.sum(w_tot, axis=1, keepdims=True), 1e-30) + 1e-6 * w_tot
    return w_tot, w_sig, w_up


def build_virtual_ears(
    f_eval: np.ndarray,
    curves_5128_aligned: list[tuple[float, np.ndarray]],
    *,
    n_ears: int,
    seed: int,
) -> np.ndarray:
    """在多源实测曲线族上施加真实生理耳道插入深度、耳套声阻与个体耳廓波动，构造模拟人耳群。"""
    rng = np.random.default_rng(seed)
    weights = np.array([w for w, _ in curves_5128_aligned], dtype=np.float64)
    weights /= np.sum(weights)
    mat = np.vstack([c for _, c in curves_5128_aligned])
    idx = rng.choice(len(curves_5128_aligned), size=n_ears, p=weights)
    ears = mat[idx].copy()

    lf = np.log2(f_eval)
    # 1. 插入深度波动引起的 6.8–10.8 kHz 1/4 波长耳道谐振漂移
    f_res = rng.uniform(6800.0, 10800.0, size=(n_ears, 1))
    g_res = rng.normal(0.0, 1.55, size=(n_ears, 1))
    bw_res = rng.uniform(0.14, 0.28, size=(n_ears, 1))
    ears += g_res * np.exp(-0.5 * ((lf[None, :] - np.log2(f_res)) / bw_res) ** 2)

    # 2. 个体耳廓 2.4–4.8 kHz 增益微差
    f_pin = rng.uniform(2400.0, 4800.0, size=(n_ears, 1))
    g_pin = rng.normal(0.0, 1.05, size=(n_ears, 1))
    ears += g_pin * np.exp(-0.5 * ((lf[None, :] - np.log2(f_pin)) / 0.42) ** 2)

    # 3. 佩戴气密性与耳套声阻引起的低频轻度漏气波动 + 高频微阻尼倾斜
    leak = rng.normal(0.0, 0.90, size=(n_ears, 1))
    ears += leak * quintic_step((120.0 - f_eval[None, :]) / 95.0)
    tilt = rng.normal(0.0, 0.45, size=(n_ears, 1))
    ears += tilt * ((lf[None, :] - math.log2(1000.0)) / 3.5)

    ref_m = (f_eval >= 400.0) & (f_eval <= 1000.0)
    ears -= np.mean(ears[:, ref_m], axis=1, keepdims=True)
    return ears


def evaluate_eq_transients(eq_F: np.ndarray, F: np.ndarray, fs: int, nfft: int) -> dict[str, float]:
    """测量纯最小相位电学曲线的高频 CSD T30、泛音群延迟抖动 GDstd、60 Hz / 221 Hz 群延迟与低频紧致度。"""
    H = min_phase_spec(eq_F, F, nfft, us_cut_hz=min(20500.0, fs * 0.44), us_att_db=-28.0)
    ir = np.fft.irfft(H, nfft)[:4096]

    # 4–16 kHz 高频静电衰减 CSD T30
    hi_cut = min(16000.0, fs * 0.42)
    sos_hf = butter(4, [4000.0 / (fs / 2.0), hi_cut / (fs / 2.0)], btype="bandpass", output="sos")
    ir_hf = sosfilt(sos_hf, ir)
    pk_hf = int(np.argmax(np.abs(ir_hf)))
    env_hf = np.abs(ir_hf[pk_hf : pk_hf + 512])
    env_db = 20.0 * np.log10(np.maximum(np.maximum.accumulate(env_hf[::-1])[::-1], 1e-12) / max(float(env_hf[0]), 1e-12))
    idx_m30 = np.where(env_db <= -30.0)[0]
    csd_us = float(idx_m30[0] / fs * 1e6) if len(idx_m30) else 999.0

    # 4–16 kHz 泛音群延迟标准差 GDstd (us)
    ph = np.unwrap(np.angle(H))
    df = float(F[1] - F[0])
    gd_s = -np.gradient(ph, 2.0 * math.pi * df)
    m_ov = (F >= 4000.0) & (F <= hi_cut)
    gd_std_us = float(np.std(gd_s[m_ov]) * 1e6)

    # 60 Hz & 221 Hz 低频群延迟 (ms)
    gd60_ms = float(np.interp(60.0, F, gd_s) * 1000.0)
    gd221_ms = float(np.interp(221.0, F, gd_s) * 1000.0)

    # 30–140 Hz 低频 6 ms 能量紧致度与 T20
    sos_lf = butter(4, [30.0 / (fs / 2.0), 140.0 / (fs / 2.0)], btype="bandpass", output="sos")
    ir_lf = sosfilt(sos_lf, ir)
    pk_lf = int(np.argmax(np.abs(ir_lf)))
    n6ms = max(1, int(round(0.006 * fs)))
    tail_lf = ir_lf[max(0, pk_lf - 8) : pk_lf + int(0.04 * fs)]
    e_6ms = float(np.sum(ir_lf[max(0, pk_lf - 8) : pk_lf + n6ms] ** 2) / max(float(np.sum(tail_lf**2)), 1e-30) * 100.0)

    # 10%-90% 阶跃上升时间 (us)
    step = np.cumsum(ir[:1024])
    step /= max(float(step[-1]), 1e-12)
    i10 = np.where(step >= 0.10)[0]
    i90 = np.where(step >= 0.90)[0]
    rise_us = float((i90[0] - i10[0]) / fs * 1e6) if (len(i10) and len(i90)) else 99.0

    return {
        "csd_t30_hf_us": round(csd_us, 1),
        "overtone_gd_std_4k_16k_us": round(gd_std_us, 2),
        "step_rise_10_90_us": round(rise_us, 1),
        "gd_60hz_ms": round(gd60_ms, 3),
        "gd_221hz_ms": round(gd221_ms, 3),
        "bass_6ms_tightness_pct": round(e_6ms, 2),
        "eq_l1_db": round(float(20.0 * math.log10(max(float(np.sum(np.abs(ir))), 1e-12))), 2),
    }


def _smooth_log_gaussian(f_grid: np.ndarray, y: np.ndarray, sigma_oct: float) -> np.ndarray:
    lf = np.log2(f_grid)
    W = np.exp(-0.5 * ((lf[:, None] - lf[None, :]) / sigma_oct) ** 2)
    W /= np.sum(W, axis=1, keepdims=True)
    return W @ y


def build_apex_target_5128(f_eval: np.ndarray, style: str = "apex_tactile") -> np.ndarray:
    """基于开源 B&K 5128 DF -1 dB/oct 构建『大耳实体体积 × 极速低频 × 静电空气』自然参考目标。"""
    base = _load_target_csv("df_5128_minus1db_oct.csv", f_eval)
    lf = np.log2(f_eval)

    # 扑面气浪（45 Hz 耐听弹性，避免久听轰头） + 145 Hz 清晰去糊 + 290 Hz 克制胸腔 + 1.55 kHz 舞台自然退步 + 12.5 kHz 静电空气微光
    if style == "apex_neutral":
        sub_g, mud_g, chest_g, stage_g, air_g = 1.6, -1.0, 0.0, -0.5, 0.6
    elif style == "apex_warm":
        sub_g, mud_g, chest_g, stage_g, air_g = 3.2, -0.8, 0.5, -0.7, 0.3
    else:  # apex_tactile (默认旗舰 · v1.1 CleanBass 耐听版：久听不轰头且弹性十足)
        sub_g, mud_g, chest_g, stage_g, air_g = 2.4, -1.2, 0.15, -0.7, 1.0

    shaping = (
        sub_g * quintic_step((115.0 - f_eval) / 75.0)
        + mud_g * np.exp(-0.5 * ((lf - math.log2(145.0)) / 0.38) ** 2)
        + chest_g * np.exp(-0.5 * ((lf - math.log2(290.0)) / 0.35) ** 2)
        + stage_g * np.exp(-0.5 * ((lf - math.log2(1550.0)) / 0.42) ** 2)
        + air_g * np.exp(-0.5 * ((lf - math.log2(12800.0)) / 0.48) ** 2)
    )
    tgt = base + shaping
    return tgt - float(np.interp(math.log10(500.0), np.log10(f_eval), tgt))


def diagnose_iem_profile(f_eval: np.ndarray, fr_fused: np.ndarray, target_5128: np.ndarray) -> dict[str, Any]:
    """对目标 IEM 实测曲线做六维本征声学诊断，避免把某一副耳机的固定参数死套给性格迥异的其他耳塞。"""
    diff = fr_fused - target_5128

    def band_mean(lo: float, hi: float) -> float:
        m = (f_eval >= lo) & (f_eval <= hi)
        return round(float(np.mean(diff[m])), 2)

    sub = band_mean(30.0, 75.0)
    mud = band_mean(120.0, 185.0)
    chest = band_mean(220.0, 380.0)
    vocal = band_mean(1300.0, 2400.0)
    pinna = band_mean(2500.0, 4800.0)
    sib = band_mean(6200.0, 7800.0)
    air = band_mean(10000.0, 15500.0)

    tags: list[str] = []
    if sub < -2.5:
        tags.append("bass_lean_needs_tactile_lift")
    elif sub > 3.0:
        tags.append("bass_heavy_needs_tight_control")
    if mud > 1.2:
        tags.append("lowmid_mud_cleanup")
    elif mud < -1.5:
        tags.append("lowmid_already_clean_preserve")
    if vocal > 1.5 or pinna > 2.2:
        tags.append("forward_shouty_uppermid_tame")
    if sib > 1.8:
        tags.append("sibilant_6k8_guard")
    if air < -2.0:
        tags.append("dark_treble_air_extension")
    if not tags:
        tags.append("well_balanced_native_preserve")

    return {
        "deviation_vs_target_db": {
            "sub_30_75hz": sub,
            "mud_120_185hz": mud,
            "chest_220_380hz": chest,
            "vocal_1k3_2k4": vocal,
            "pinna_2k5_4k8": pinna,
            "sibilance_6k2_7k8": sib,
            "air_10k_15k5": air,
        },
        "adaptive_diagnosis_tags": tags,
    }


def optimize_native_sovereign_eq(
    bundle: dict[str, Any],
    *,
    fs: int = 96_000,
    nfft: int = 262_144,
    style: str = "apex_tactile",
    n_virtual_ears: int = 5000,
    hw_bands: int = 8,
    seed: int = 20261203,
) -> dict[str, Any]:
    """对任意 IEM 实测曲线簇执行全自动「本征诊断 → 原生顺应低 Q 瞬态迭代 → 5000 耳耳蜗掩蔽精调 → 硬件 PEQ 拟合」。"""
    F = np.fft.rfftfreq(nfft, 1.0 / fs)
    f_eval = np.geomspace(21.0, min(18500.0, fs * 0.44), 900)
    grid_hz = np.asarray(bundle["grid_hz"], dtype=np.float64)

    # 加载 711 -> 5128 跨测台物理补偿表（用于将 IEC 711 曲线映射到统一 5128 听感参考系）
    delta_711_5128 = _load_target_csv("delta_711_to_5128.csv", f_eval)
    target_5128 = build_apex_target_5128(f_eval, style=style)

    # 1. 将所有实测曲线对齐到 5128 统一听感参考系，同时标记是否来自 711（开启 7.2–9.4 kHz 耦合腔假峰免疫）
    aligned_curves: list[tuple[float, np.ndarray]] = []
    any_5128 = any(c["rig"] == "5128" for c in bundle["curves"])
    all_711 = all(c["rig"] == "711" for c in bundle["curves"])

    for c in bundle["curves"]:
        y_raw = np.interp(np.log10(f_eval), np.log10(grid_hz), np.asarray(c["fr_db_on_grid"], dtype=np.float64))
        rig = c["rig"]
        if rig == "711":
            y_al = y_raw + delta_711_5128
            # 711 耦合腔在 7.2–9.4 kHz 存在典型半波长驻波尖峰，做温和局部平滑免疫，避免误杀空气感
            y_sm_c = _smooth_log_gaussian(f_eval, y_al, 0.28)
            w_guard = np.exp(-0.5 * ((np.log2(f_eval) - math.log2(8150.0)) / 0.22) ** 2) * (0.75 if any_5128 else 0.55)
            y_al = y_al * (1.0 - w_guard) + y_sm_c * w_guard
        elif rig == "4128c":
            y_al = y_raw + 0.35 * delta_711_5128
        else:
            y_al = y_raw.copy()
        y_al -= float(np.interp(math.log10(500.0), np.log10(f_eval), y_al))
        aligned_curves.append((float(c["weight"]), y_al))

    # 融合主曲线与六维声学诊断
    w_arr = np.array([w for w, _ in aligned_curves], dtype=np.float64)
    w_arr /= np.sum(w_arr)
    fr_fused = np.sum(w_arr[:, None] * np.vstack([y for _, y in aligned_curves]), axis=0)
    diagnosis = diagnose_iem_profile(f_eval, fr_fused, target_5128)
    dev = diagnosis["deviation_vs_target_db"]

    # 2. Stage 1：基于六维诊断的自适应低 Q 宽带「原生顺应」底座（绝不死套单一耳机参数！）
    raw_err = target_5128 - fr_fused
    macro_err = _smooth_log_gaussian(f_eval, raw_err, sigma_oct=0.44)

    # 按具体耳塞短板自适应调整各频段顺应权重与柔性限幅（瘦低频塞给足低频气浪，厚低频塞控糊不加炸，高频始终温和保瞬态）
    sub_w = 0.86 if abs(dev["sub_30_75hz"]) > 2.5 else 0.78
    mid_w = 0.74 if (abs(dev["vocal_1k3_2k4"]) > 1.8 or abs(dev["pinna_2k5_4k8"]) > 2.2) else 0.66
    hi_w = 0.56 if (dev["sibilance_6k2_7k8"] > 2.0 or dev["air_10k_15k5"] < -2.5) else 0.48
    w_band = (
        sub_w * quintic_step((260.0 - f_eval) / 140.0)
        + mid_w * (1.0 - quintic_step((260.0 - f_eval) / 140.0)) * quintic_step((4500.0 - f_eval) / 1800.0)
        + hi_w * (1.0 - quintic_step((4500.0 - f_eval) / 1800.0))
    )
    if all_711:
        w_band *= 1.0 - 0.45 * np.exp(-0.5 * ((np.log2(f_eval) - math.log2(8150.0)) / 0.20) ** 2)

    # 低频柔和限幅按需扩至 ±6.2 dB（照顾 ER2SE/Hexa 等低频偏瘦耳塞），中高频严格锁在 ±4.8 dB 内保护瞬态与余量
    cap_vec = 6.2 * quintic_step((160.0 - f_eval) / 90.0) + 4.8 * (1.0 - quintic_step((160.0 - f_eval) / 90.0))
    eq_stage1_ev = cap_vec * np.tanh((macro_err * w_band) / cap_vec)
    eq_stage1_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_stage1_ev))

    # 3. Stage 2：5,000 模拟陌生耳道（3,000 设计 + 2,000 独立留出）耳蜗非对称掩蔽 × 瞬态联合精调！
    n_des = int(round(n_virtual_ears * 0.6))
    n_hold = max(1000, n_virtual_ears - n_des)
    ears_des = build_virtual_ears(f_eval, aligned_curves, n_ears=n_des, seed=seed)
    ears_hold = build_virtual_ears(f_eval, aligned_curves, n_ears=n_hold, seed=seed + 777777)

    cam_g = np.arange(2.5, 40.2, 0.16)
    cfs_g = cam_to_hz(cam_g)
    W_tot, W_sig, W_up = build_asymmetric_cochlear_matrix(f_eval, cam_g)
    WT_T, WS_T, WU_T = W_tot.T, W_sig.T, W_up.T

    ref_m = (f_eval >= 400.0) & (f_eval <= 1000.0)
    smooth_m = (cfs_g[1:-1] >= 320.0) & (cfs_g[1:-1] <= min(17000.0, fs * 0.42))
    det_all_m = (
        ((cfs_g >= 1350.0) & (cfs_g <= 1800.0))
        | ((cfs_g >= 2850.0) & (cfs_g <= 3850.0))
        | ((cfs_g >= 8250.0) & (cfs_g <= 9350.0))
        | ((cfs_g >= 11200.0) & (cfs_g <= min(15800.0, fs * 0.41)))
    )
    det_treble_m = (cfs_g >= 8000.0) & (cfs_g <= min(16200.0, fs * 0.42))
    true_sib_m = (cfs_g >= 6350.0) & (cfs_g <= 7550.0)
    mid_m = (cfs_g >= 1000.0) & (cfs_g <= 4000.0)

    def eval_ears(eq_ev: np.ndarray, ears_m: np.ndarray) -> dict[str, float]:
        tot = ears_m + eq_ev[None, :]
        tot -= np.mean(tot[:, ref_m], axis=1, keepdims=True)
        pw = 10.0 ** (tot / 10.0)
        ex = 10.0 * np.log10(np.maximum(pw @ WT_T, 1e-30))
        d2 = np.diff(ex, n=2, axis=1)
        rough95 = float(np.percentile(np.sqrt(np.mean(d2[:, smooth_m] ** 2, axis=1)), 95))
        tsib95 = float(np.percentile(np.max(ex[:, true_sib_m], axis=1) - np.mean(ex[:, mid_m], axis=1), 95))
        smr = 10.0 * np.log10(np.maximum(pw @ WS_T, 1e-20) / np.maximum(pw @ WU_T, 1e-20))
        return {
            "roughness_p95": round(rough95, 6),
            "true_sibilance_p95_db": round(tsib95, 4),
            "smr_all_mean_db": round(float(np.mean(smr[:, det_all_m])), 4),
            "smr_all_p10_db": round(float(np.percentile(np.percentile(smr[:, det_all_m], 15, axis=1), 10)), 4),
            "smr_treble_8k_16k2_mean_db": round(float(np.mean(smr[:, det_treble_m])), 4),
            "smr_treble_8k_16k2_p10_db": round(float(np.percentile(np.percentile(smr[:, det_treble_m], 15, axis=1), 10)), 4),
        }

    # 8 维超低 Q 宽带精调基函数（从超低气浪到 15.5 kHz 静电泛音）
    centers_8 = np.array([45.0, 145.0, 310.0, 1550.0, 3200.0, 6800.0, 10800.0, 15200.0], dtype=np.float64)
    lf_ev = np.log2(f_eval)
    B8_ev = np.vstack([np.exp(-0.5 * ((lf_ev - math.log2(fc)) / 0.44) ** 2) for fc in centers_8])

    def _ev_to_F(eq_ev: np.ndarray) -> np.ndarray:
        out = np.interp(np.log10(np.maximum(F, f_eval[0])), np.log10(f_eval), eq_ev)
        out[0] = out[1]
        out -= float(np.interp(500.0, F, out))
        return out

    baseline_hold = eval_ears(np.zeros_like(f_eval), ears_hold)
    stage1_hold = eval_ears(eq_stage1_ev, ears_hold)

    # 快速粗评估（用 600 耳子集跑 Powell 精调，再在完整 2,000 独立留出耳上验收）
    ears_opt = ears_des[:600]

    def obj(th: np.ndarray) -> float:
        eq_ev = eq_stage1_ev + (th @ B8_ev)
        eq_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_ev))
        em = eval_ears(eq_ev, ears_opt)
        # 目标对齐偏差护栏（防止为了刷 SMR 把听感音色拉偏）
        res_tgt = (fr_fused + eq_ev) - target_5128
        m_core = (f_eval >= 40.0) & (f_eval <= 14000.0)
        tgt_rmse = float(np.sqrt(np.mean(res_tgt[m_core] ** 2)))
        # 平滑度与动态幅度温和约束（保证低 Q 与低群延迟）
        eq_ptp = float(np.max(eq_ev) - np.min(eq_ev))
        pen_ptp = max(0.0, eq_ptp - 7.5) ** 2 * 2.5
        pen_sib = max(0.0, em["true_sibilance_p95_db"] - (-0.8)) ** 2 * 8.0
        return (
            -4.2 * em["smr_treble_8k_16k2_mean_db"]
            - 2.8 * em["smr_treble_8k_16k2_p10_db"]
            - 1.8 * em["smr_all_mean_db"]
            + 2.4 * em["true_sibilance_p95_db"]
            + 120.0 * em["roughness_p95"]
            + 0.75 * tgt_rmse
            + 0.20 * float(np.sum(th**2))
            + pen_ptp
            + pen_sib
        )

    bnds_8 = [(-1.2, 1.5), (-1.4, 0.8), (-0.8, 1.2), (-1.2, 0.8), (-1.0, 1.0), (-1.8, 0.4), (-0.8, 1.6), (-1.2, 1.8)]
    res = minimize(obj, np.zeros(8, dtype=np.float64), method="Powell", bounds=bnds_8, options={"maxiter": 45, "ftol": 1e-3})
    eq_final_ev = eq_stage1_ev + (res.x @ B8_ev)
    eq_final_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_final_ev))

    eq_final_F = _ev_to_F(eq_final_ev)
    tm_stage1 = evaluate_eq_transients(_ev_to_F(eq_stage1_ev), F, fs, nfft)
    tm_final = evaluate_eq_transients(eq_final_F, F, fs, nfft)
    hold_final = eval_ears(eq_final_ev, ears_hold)

    # 4. Stage 3：拟合通用超低 Q 硬件 PEQ（8 段或 10 段，Pre-gain = 0.0 dB，负增益前置零中间级削波）
    hw_peq = fit_ultralowq_hardware_peq(eq_final_F, F, fs=fs, n_bands=hw_bands, seed=seed)

    return {
        "style": style,
        "dominant_rig": bundle["dominant_rig"],
        "rigs_present": bundle["rigs_present"],
        "coupler_711_guard_active": all_711 or any(c["rig"] == "711" for c in bundle["curves"]),
        "iem_diagnosis": diagnosis,
        "iteration_trace": [
            {"stage": "R0_raw_iem_baseline", "holdout_ears": baseline_hold},
            {"stage": "R1_adaptive_native_lowq_base", "transients": tm_stage1, "holdout_ears": stage1_hold},
            {"stage": "R2_5000ear_cochlear_unmasking_apex", "transients": tm_final, "holdout_ears": hold_final},
        ],
        "f_eval": f_eval,
        "fr_fused_5128_ev": fr_fused,
        "target_5128_ev": target_5128,
        "eq_stage1_ev": eq_stage1_ev,
        "eq_final_ev": eq_final_ev,
        "eq_final_F": eq_final_F,
        "theta_8": [round(float(v), 4) for v in res.x],
        "transients": tm_final,
        "holdout_ears_raw_iem": baseline_hold,
        "holdout_ears_stage1": stage1_hold,
        "holdout_ears_final": hold_final,
        "hardware_peq": hw_peq,
    }


def fit_ultralowq_hardware_peq(
    eq_F: np.ndarray,
    F: np.ndarray,
    *,
    fs: int = 96_000,
    n_bands: int = 8,
    seed: int = 20261203,
) -> dict[str, Any]:
    """将最终电学曲线无损拟合为通用超低 Q 硬件 PEQ（Q <= 1.80，Pre-gain = 0.0 dB，防中间级削波排序）。"""
    f_hi = min(18000.0, fs * 0.42)
    f_fit = np.geomspace(24.0, f_hi, 260)
    t_eq = np.interp(f_fit, F, eq_F)

    if n_bands == 10:
        f_ranges = [
            (25, 58), (60, 125), (120, 220), (220, 460), (480, 1050),
            (1050, 2300), (2300, 4400), (4600, 7600), (7800, 12200), (12200, min(17500, int(f_hi))),
        ]
    else:
        n_bands = 8
        f_ranges = [
            (25, 68), (85, 200), (210, 480), (900, 2300),
            (2400, 4800), (5200, 8200), (8500, 13200), (13200, min(17600, int(f_hi))),
        ]

    b_flat: list[tuple[float, float]] = []
    for flo, fhi in f_ranges:
        b_flat.extend([(math.log(flo), math.log(fhi)), (0.45, 1.80), (-5.0, 5.0)])

    def hw_obj(p: np.ndarray) -> float:
        sos = np.vstack([rbj_pk_sos(math.exp(p[3 * k]), p[3 * k + 1], p[3 * k + 2], fs) for k in range(n_bands)])
        _, h = freqz_sos(sos, worN=f_fit, fs=fs)
        m = db_amp(h)
        off = float(np.interp(500.0, f_fit, m))
        err = (m - off) - t_eq
        # 约束峰值不过高并保持 500 Hz 零点稳定，方便 Pre-gain=0.0 dB 硬件写入
        pen = max(0.0, float(np.max(m)) - 4.8) ** 2 * 3.0 + max(0.0, abs(off) - 0.8) ** 2 * 1.0
        return float(np.sqrt(np.mean(err**2))) + 0.15 * float(np.max(np.abs(err))) + pen

    res = differential_evolution(hw_obj, b_flat, seed=seed, maxiter=110, popsize=8, tol=1e-4, polish=True)
    bands: list[dict[str, Any]] = []
    for k in range(n_bands):
        bands.append({
            "type": "PK",
            "freq_hz": int(round(math.exp(res.x[3 * k]))),
            "q": round(round(res.x[3 * k + 1] / 0.05) * 0.05, 2),
            "gain_db": round(round(res.x[3 * k + 2] / 0.1) * 0.1, 1),
        })
    # 关键声学护栏：所有负增益（衰减）槽位严格排在正增益（提升）之前，防止定点硬件 DSP 中间级削波！
    bands.sort(key=lambda b: (0 if b["gain_db"] < 0 else 1, b["gain_db"], b["freq_hz"]))
    for i, b in enumerate(bands, start=1):
        b["slot"] = i

    sos_fin = np.vstack([rbj_pk_sos(b["freq_hz"], b["q"], b["gain_db"], fs) for b in bands])
    _, h_fit = freqz_sos(sos_fin, worN=f_fit, fs=fs)
    m_fit = db_amp(h_fit)
    off500 = float(np.interp(500.0, f_fit, m_fit))
    rmse = float(np.sqrt(np.mean(((m_fit - off500) - t_eq) ** 2)))
    maxe = float(np.max(np.abs((m_fit - off500) - t_eq)))

    _, H_full = freqz_sos(sos_fin, worN=F, fs=fs)
    mag_full = db_amp(H_full) - float(np.interp(500.0, F, db_amp(H_full)))

    return {
        "n_bands": n_bands,
        "sample_rate_hz": fs,
        "hardware_pre_gain_db": 0.0,
        "standalone_rmse_db": round(rmse, 4),
        "standalone_max_err_db": round(maxe, 4),
        "abs_range_db": [round(float(m_fit.min()), 3), round(float(m_fit.max()), 3)],
        "bands_ordered_for_zero_intermediate_clipping": bands,
        "_mag_full_rel500": mag_full,  # 仅供内存绘图，导出 JSON 前剔除
    }
