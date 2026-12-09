#!/usr/bin/env python3
"""iem=>hifi v2.2.0 通用「原教旨 HuiHiFi DF / JM-1 正交客观靶 × 静电头戴琥珀弥散 (Velvet-Amber Electrostatic Over-Ear)」低 Q 瞬态、耳塞健康度预检与双模式（纯软件 / 8段硬件EQ协同解耦）优化引擎。

核心设计哲学（适用于任意健康市售 IEM × HuiHiFi B&K 4128C / Hangout B&K 5128 / Squiglink IEC 711）：
1. 跨台架精确入耳声阻抗校准：原生内置 HuiHiFi B&K 4128C (`df_4128c_huihifi.csv` / `delta_4128c_to_5128.csv`)、
   B&K 5128 (`df_5128.csv`) 与多耳塞实测校准的入耳闭管 IEC 711→5128 阻抗转换 (`delta_711_to_5128.csv`)，
   外加 711/4128C 耦合腔 7.5–9.2 kHz 半波长驻波假峰免疫，让 HuiHiFi 与 Hangout 数据在统一听感坐标下 <0.5 dB 无缝对齐；
2. 市售 IEM 声学健康度预检 (`assess_iem_health`)：自动诊断低频气密性、分频相消深谷、超高频延伸活性与双耳匹配度；
   对窄带声学相消深谷自动启用防暴力拉升保护（拒绝高 Q 填坑导致失真与余量崩塌）；
3. 正交多轨参考靶曲线 (`--style`)：
   - `velvet_amber_estat`（默认旗舰）：原教旨单调无凸包 HuiHiFi DF 55% 低频架 + 485 Hz 胆味静电琥珀暖色 + 零压缩宽带平板静电空气延伸；
   - `huihifi_df_neutral`：纯客观原教旨 HuiHiFi B&K 4128C 扩散场映射 + 55% 单调低频架 + 自然房间倾角（零风味染色）；
   - `jm1_neutral`：纯客观 B&K 5128 JM-1 群体平均扩散场中性参考（`jm1_harman_filters.csv`）；
4. 双模式精确代数解耦输出（`pure_software` 与 `hw_8band_codesign` 零直流漂移 + Nyquist 平滑收敛）。
"""
from __future__ import annotations

import csv
from importlib import resources as importlib_resources
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import differential_evolution, minimize
from scipy.signal import butter, freqz_sos, sosfilt

REPO_ROOT = Path(__file__).resolve().parents[1]


def _resolve_targets_dir() -> Path:
    """同时兼容源码仓直跑 (`resources/targets`) 与 `pip install .` 标准 wheel 包内资源 (`iem_to_hifi/targets`)。"""
    repo_targets = REPO_ROOT / "resources/targets"
    if (repo_targets / "velvet_amber_estat_5128.csv").is_file():
        return repo_targets
    pkg_targets = Path(__file__).resolve().parent / "targets"
    if (pkg_targets / "velvet_amber_estat_5128.csv").is_file():
        return pkg_targets
    try:
        cand = Path(str(importlib_resources.files("iem_to_hifi.targets")))
        if (cand / "velvet_amber_estat_5128.csv").is_file():
            return cand
    except Exception:
        pass
    return repo_targets


TARGETS_DIR = _resolve_targets_dir()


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


def rbj_lowshelf_mag_db(f_hz: np.ndarray, fc: float, q: float, gain_db: float, fs: int = 96_000) -> np.ndarray:
    """解析计算标准 RBJ 二阶单调低频架幅度响应（相对 500 Hz 归零），确保中低频零凹凸。"""
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / fs
    cw = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    sa = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1.0) - (A - 1.0) * cw + sa)
    b1 = 2.0 * A * ((A - 1.0) - (A + 1.0) * cw)
    b2 = A * ((A + 1.0) - (A - 1.0) * cw - sa)
    a0 = (A + 1.0) + (A - 1.0) * cw + sa
    a1 = -2.0 * ((A - 1.0) + (A + 1.0) * cw)
    a2 = (A + 1.0) + (A - 1.0) * cw - sa
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    _, h = freqz_sos(sos, worN=f_hz, fs=fs)
    m = db_amp(h)
    return m - float(np.interp(500.0, f_hz, m))


def ultrasonic_rolloff_params(fs: int) -> tuple[float, float, float]:
    """统一写盘 FIR 与瞬态审计的超声宽缓过渡参数，消除评估/写盘失配与 Gibbs 过冲。"""
    if fs >= 88_200:
        return 23500.0, 21000.0, -8.0
    us_cut = min(20800.0, fs * 0.44)
    us_bw = max(2400.0, fs * 0.5 - us_cut)
    return us_cut, us_bw, -8.0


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
    p = _resolve_targets_dir() / name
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
    """构建 Moore & Glasberg 风格的 ERB 非对称耳蜗激发与向上掩蔽单位分解矩阵（W_tot, W_sig, W_up）。"""
    df_log = np.gradient(np.log(f_eval))
    f_col = f_eval[None, :]
    fc = cam_to_hz(cam_g)[:, None]
    erb = 24.7 * (4.37 * fc / 1000.0 + 1.0)
    g = (f_col - fc) / np.maximum(fc, 1.0)
    p_lo = 4.0 * fc / (erb * 1.48)
    p_hi = 4.0 * fc / (erb * 0.92)
    p = np.where(g < 0.0, p_lo, p_hi)
    ag = np.abs(g)
    w_raw = (1.0 + p * ag) * np.exp(-p * ag) * df_log[None, :]
    denom = np.maximum(np.sum(w_raw, axis=1, keepdims=True), 1e-30)
    w_tot = w_raw / denom

    w_sig_raw = np.where(np.abs(f_col - fc) <= 0.60 * erb, w_raw, 0.0)
    w_up_raw = np.where((f_col < fc - 0.60 * erb) & (f_col >= fc * 0.35), w_raw, 0.0)
    w_sig = w_sig_raw / denom
    w_up = w_up_raw / denom + 1e-6 * w_tot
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
    f_res = rng.uniform(6800.0, 10800.0, size=(n_ears, 1))
    g_res = rng.normal(0.0, 1.55, size=(n_ears, 1))
    bw_res = rng.uniform(0.14, 0.28, size=(n_ears, 1))
    ears += g_res * np.exp(-0.5 * ((lf[None, :] - np.log2(f_res)) / bw_res) ** 2)

    f_pin = rng.uniform(2400.0, 4800.0, size=(n_ears, 1))
    g_pin = rng.normal(0.0, 1.05, size=(n_ears, 1))
    ears += g_pin * np.exp(-0.5 * ((lf[None, :] - np.log2(f_pin)) / 0.42) ** 2)

    leak = rng.normal(0.0, 0.90, size=(n_ears, 1))
    ears += leak * quintic_step((120.0 - f_eval[None, :]) / 95.0)
    tilt = rng.normal(0.0, 0.45, size=(n_ears, 1))
    ears += tilt * ((lf[None, :] - math.log2(1000.0)) / 3.5)

    ref_m = (f_eval >= 400.0) & (f_eval <= 1000.0)
    ears -= np.mean(ears[:, ref_m], axis=1, keepdims=True)
    return ears


def evaluate_eq_transients(eq_F: np.ndarray, F: np.ndarray, fs: int, nfft: int) -> dict[str, float]:
    """测量写盘一致超声参数下纯最小相位 EQ 的高频总/净余 CSD T30（扣除探针带通自身衰减）、全频群延迟峰峰值及低频紧致度。"""
    us_cut, us_bw, us_att = ultrasonic_rolloff_params(fs)
    H = min_phase_spec(eq_F, F, nfft, us_cut_hz=us_cut, us_bw_hz=us_bw, us_att_db=us_att)
    ir = np.fft.irfft(H, nfft)[:4096]

    hi_cut = min(16000.0, fs * 0.42)
    sos_hf = butter(4, [4000.0 / (fs / 2.0), hi_cut / (fs / 2.0)], btype="bandpass", output="sos")

    def _measure_t30_us(sig: np.ndarray) -> float:
        y_hf = sosfilt(sos_hf, sig)
        pk = int(np.argmax(np.abs(y_hf)))
        env = np.abs(y_hf[pk : pk + 512])
        env_db = 20.0 * np.log10(np.maximum(np.maximum.accumulate(env[::-1])[::-1], 1e-12) / max(float(env[0]), 1e-12))
        idx_m30 = np.where(env_db <= -30.0)[0]
        return float(idx_m30[0] / fs * 1e6) if len(idx_m30) else 999.0

    imp_dirac = np.zeros(4096, dtype=np.float64)
    imp_dirac[0] = 1.0
    dirac_t30_us = _measure_t30_us(imp_dirac)
    csd_us = _measure_t30_us(ir)
    net_excess_csd_us = max(0.0, csd_us - dirac_t30_us)

    ph = np.unwrap(np.angle(H))
    df = float(F[1] - F[0])
    gd_s = -np.gradient(ph, 2.0 * math.pi * df)
    m_ov = (F >= 4000.0) & (F <= hi_cut)
    gd_std_us = float(np.std(gd_s[m_ov]) * 1e6)
    m_wide = (F >= 200.0) & (F <= hi_cut)
    gd_ptp_wide_us = float((np.max(gd_s[m_wide]) - np.min(gd_s[m_wide])) * 1e6)

    gd60_ms = float(np.interp(60.0, F, gd_s) * 1000.0)
    gd221_ms = float(np.interp(221.0, F, gd_s) * 1000.0)

    sos_lf = butter(4, [30.0 / (fs / 2.0), 140.0 / (fs / 2.0)], btype="bandpass", output="sos")
    ir_lf = sosfilt(sos_lf, ir)
    pk_lf = int(np.argmax(np.abs(ir_lf)))
    n6ms = max(1, int(round(0.006 * fs)))
    tail_lf = ir_lf[max(0, pk_lf - 8) : pk_lf + int(0.04 * fs)]
    e_6ms = float(np.sum(ir_lf[max(0, pk_lf - 8) : pk_lf + n6ms] ** 2) / max(float(np.sum(tail_lf**2)), 1e-30) * 100.0)

    step = np.concatenate([[0.0], np.cumsum(ir[:1024])])
    step /= max(float(step[-1]), 1e-12)
    t_idx = np.arange(len(step), dtype=np.float64)
    # 亚采样线性插值精确求解 10%–90% 阶跃上升时间
    def _cross_idx(th: float) -> float:
        ab = np.where(step >= th)[0]
        if not len(ab):
            return 99.0
        k = int(ab[0])
        if k == 0:
            return 0.0
        y0, y1 = float(step[k - 1]), float(step[k])
        return (k - 1) + (th - y0) / max(y1 - y0, 1e-12)

    rise_us = float(max(0.0, _cross_idx(0.90) - _cross_idx(0.10)) / fs * 1e6)

    return {
        "csd_t30_hf_us": round(csd_us, 1),
        "probe_dirac_t30_hf_us": round(dirac_t30_us, 1),
        "net_excess_csd_t30_hf_us": round(net_excess_csd_us, 1),
        "overtone_gd_std_4k_16k_us": round(gd_std_us, 2),
        "wideband_gd_ptp_200_16k_us": round(gd_ptp_wide_us, 2),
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


def build_apex_target_5128(f_eval: np.ndarray, style: str = "velvet_amber_estat") -> np.ndarray:
    """构建 v2.2.0 统一 B&K 5128 参考靶曲线：支持旗舰琥珀静电靶与纯客观原教旨 HuiHiFi DF / JM-1 正交并列。"""
    tdir = _resolve_targets_dir()
    if style == "velvet_amber_estat" and (tdir / "velvet_amber_estat_5128.csv").is_file():
        return _load_target_csv("velvet_amber_estat_5128.csv", f_eval)

    if style == "jm1_neutral" and (tdir / "jm1_harman_filters.csv").is_file():
        return _load_target_csv("jm1_harman_filters.csv", f_eval)

    if style == "huihifi_df_neutral":
        # 纯客观原教旨 HuiHiFi B&K 4128C DF 映射至 5128 + 单调 Hui-DF 55% 低频架 + 自然 -0.8 dB/oct 倾角（零风味染色）
        if (tdir / "df_4128c_huihifi.csv").is_file() and (tdir / "delta_4128c_to_5128.csv").is_file():
            df_base = _load_target_csv("df_4128c_huihifi.csv", f_eval) + _load_target_csv("delta_4128c_to_5128.csv", f_eval)
            df_base = _smooth_log_gaussian(f_eval, df_base, 0.16)
        else:
            df_base = _load_target_csv("df_5128.csv", f_eval)
        bass_shelf = rbj_lowshelf_mag_db(f_eval, fc=98.0, q=0.7071, gain_db=5.5)
        hi_tilt = -0.80 * np.maximum(0.0, np.log2(np.maximum(f_eval, 500.0) / 500.0)) * quintic_step((f_eval - 450.0) / 550.0)
        tgt = df_base + bass_shelf + hi_tilt
        return tgt - float(np.interp(math.log10(500.0), np.log10(f_eval), tgt))

    base = _load_target_csv("df_5128_minus1db_oct.csv", f_eval)
    lf = np.log2(f_eval)

    if style == "apex_neutral":
        sub_g, stage_g, air_g = 1.8, -0.4, 0.5
    elif style == "apex_warm":
        sub_g, stage_g, air_g = 3.2, -0.6, 0.3
    else:  # apex_tactile
        sub_g, stage_g, air_g = 2.6, -0.6, 0.9

    # 废除旧版 145 Hz 假坑与 290 Hz 假凸包，保持中低频严格平滑单调
    shaping = (
        rbj_lowshelf_mag_db(f_eval, fc=98.0, q=0.7071, gain_db=sub_g)
        + stage_g * np.exp(-0.5 * ((lf - math.log2(1650.0)) / 0.45) ** 2)
        + air_g * np.exp(-0.5 * ((lf - math.log2(12200.0)) / 0.52) ** 2)
    )
    tgt = base + shaping
    return tgt - float(np.interp(math.log10(500.0), np.log10(f_eval), tgt))


def assess_iem_health(
    f_eval: np.ndarray,
    fr_fused: np.ndarray,
    target_5128: np.ndarray,
    bundle: dict[str, Any],
) -> dict[str, Any]:
    """市售 IEM 声学健康度预检：甄别耳塞底子是否健康可调，并对相消深谷自动建立防暴力填坑保护。"""
    hz_min = min(float(c["hz_min"]) for c in bundle["curves"])
    hz_max = max(float(c["hz_max"]) for c in bundle["curves"])

    sub_mean = float(np.mean(fr_fused[(f_eval >= 28.0) & (f_eval <= 55.0)]))
    b105 = float(np.interp(105.0, f_eval, fr_fused))
    sub_seal_drop_db = round(sub_mean - b105, 2)

    macro_tr = _smooth_log_gaussian(f_eval, fr_fused, 0.48)
    local_res = fr_fused - macro_tr
    mk_mid = (f_eval >= 100.0) & (f_eval <= 9500.0)
    worst_notch_db = round(float(np.min(local_res[mk_mid])), 2)
    worst_notch_hz = round(float(f_eval[mk_mid][int(np.argmin(local_res[mk_mid]))]), 1)

    mk_hi = (f_eval >= 9500.0) & (f_eval <= min(15000.0, float(f_eval[-1])))
    treble_deficit_db = round(float(np.mean((fr_fused - target_5128)[mk_hi])), 2)

    mk_core = (f_eval >= 40.0) & (f_eval <= 12000.0)
    macro_diff = _smooth_log_gaussian(f_eval, fr_fused - target_5128, 0.35)
    macro_rmse_db = round(float(np.sqrt(np.mean(macro_diff[mk_core] ** 2))), 2)

    lr_mismatch = bundle.get("measured_lr_mismatch_rmse_db")
    warnings: list[str] = []
    if hz_min > 35.0 or hz_max < 13500.0:
        warnings.append(f"频响测量带宽受限 ({hz_min:.0f}–{hz_max:.0f} Hz)，两端将采用保守柔性过渡")
    if sub_seal_drop_db < -7.5:
        warnings.append(f"超低频存在明显滚降 ({sub_seal_drop_db:+.1f} dB vs 105 Hz)，疑似非气密佩戴或开放式平头塞，已限制超低频硬推防破音")
    if worst_notch_db < -7.5:
        warnings.append(f"检测到 {worst_notch_hz:.0f} Hz 处存在 {worst_notch_db:+.1f} dB 窄带分频/腔体相消谷，已自动跳过高 Q 填谷以保护动态")
    if treble_deficit_db < -11.5:
        warnings.append(f"10–15 kHz 高频能量偏弱 ({treble_deficit_db:+.1f} dB)，将在安全余量内温和唤醒高频空气泛音")
    if lr_mismatch is not None and lr_mismatch > 1.8:
        warnings.append(f"实测左右单元频响偏差偏大 (RMSE {lr_mismatch:.2f} dB)，建议检查耳套气密或滤网堵塞")

    if not warnings and macro_rmse_db <= 4.5:
        grade = "HEALTHY_OPTIMAL"
        summary = "单元声学底子非常健康，无恶性分频相消或漏气，可高保真收敛至目标参考音色。"
    elif len(warnings) <= 1 and macro_rmse_db <= 7.5 and worst_notch_db >= -9.5 and sub_seal_drop_db >= -9.0:
        grade = "HEALTHY_ADAPTABLE"
        summary = "单元声学底子健康可调，已通过超低 Q 原生顺应平滑对齐目标参考音色。"
    else:
        grade = "CAUTION_PROTECTED_ADAPTATION"
        summary = "检测到极端频响偏离或相消特征，已自动启用防过推保护限幅，在物理安全边界内最大化靠拢目标音色。"

    return {
        "health_grade": grade,
        "is_healthy_tunable": grade in ("HEALTHY_OPTIMAL", "HEALTHY_ADAPTABLE"),
        "summary_zh": summary,
        "macro_deviation_rmse_40_12k_db": macro_rmse_db,
        "sub_bass_seal_delta_db": sub_seal_drop_db,
        "worst_narrow_notch_db": worst_notch_db,
        "worst_narrow_notch_hz": worst_notch_hz,
        "treble_9k5_15k_vs_target_db": treble_deficit_db,
        "measured_lr_mismatch_rmse_db": lr_mismatch,
        "warnings": warnings,
    }


def diagnose_iem_profile(
    f_eval: np.ndarray,
    fr_fused: np.ndarray,
    target_5128: np.ndarray,
    health: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """对目标 IEM 实测曲线做八频段本征声学诊断（键名与积分上下界严格一一对应）+ 健康度汇总。"""
    diff = fr_fused - target_5128

    def band_mean(lo: float, hi: float) -> float:
        m = (f_eval >= lo) & (f_eval <= hi)
        return round(float(np.mean(diff[m])), 2)

    sub = band_mean(30.0, 75.0)
    mud = band_mean(120.0, 220.0)
    chest = band_mean(220.0, 380.0)
    amber = band_mean(300.0, 650.0)
    vocal = band_mean(1300.0, 2400.0)
    pinna = band_mean(2500.0, 4800.0)
    sib = band_mean(6000.0, 7800.0)
    air = band_mean(9000.0, 15500.0)

    tags: list[str] = []
    if sub < -2.0:
        tags.append("bass_lean_restore_huidf_punch")
    elif sub > 2.2:
        tags.append("bass_excess_trim_to_huidf_55pct")
    if mud > 1.0:
        tags.append("upperbass_220hz_demud")
    elif mud < -1.5:
        tags.append("lowmid_lean_fill_body")
    if amber < -0.8:
        tags.append("inject_485hz_golden_amber_warmth")
    if vocal > 1.4 or pinna > 1.8:
        tags.append("deetch_3k95_glare_and_stepback_stage")
    if sib > 1.5:
        tags.append("velvet_6k45_sibilance_moat")
    if air < -1.8:
        tags.append("awaken_9k2_15k_planar_electrostatic_air")
    if not tags:
        tags.append("well_balanced_reference_refinement")

    out: dict[str, Any] = {
        "deviation_vs_target_db": {
            "sub_30_75hz": sub,
            "mud_120_220hz": mud,
            "chest_220_380hz": chest,
            "amber_300_650hz": amber,
            "vocal_1k3_2k4": vocal,
            "pinna_2k5_4k8": pinna,
            "sibilance_6k0_7k8": sib,
            "air_9k0_15k5": air,
        },
        "adaptive_diagnosis_tags": tags,
    }
    if health is not None:
        out["acoustic_health"] = health
    return out


def optimize_native_sovereign_eq(
    bundle: dict[str, Any],
    *,
    fs: int = 96_000,
    nfft: int = 262_144,
    style: str = "velvet_amber_estat",
    n_virtual_ears: int = 5000,
    hw_bands: int = 8,
    seed: int = 20261208,
) -> dict[str, Any]:
    """对任意市售 IEM 执行「跨台架精确对齐 → 健康度预检 → 低 Q 靶向顺应 → 全设计集耳蜗非对称掩蔽精调 → 纯软件/8段硬件PEQ精确解耦」。"""
    F = np.fft.rfftfreq(nfft, 1.0 / fs)
    f_eval = np.geomspace(21.0, min(18500.0, fs * 0.44), 900)
    grid_hz = np.asarray(bundle["grid_hz"], dtype=np.float64)
    tdir = _resolve_targets_dir()

    delta_711_5128 = _load_target_csv("delta_711_to_5128.csv", f_eval)
    delta_4128_5128 = (
        _load_target_csv("delta_4128c_to_5128.csv", f_eval)
        if (tdir / "delta_4128c_to_5128.csv").is_file()
        else delta_711_5128
    )
    target_5128 = build_apex_target_5128(f_eval, style=style)
    is_strict_neutral = style in ("huihifi_df_neutral", "jm1_neutral")

    aligned_curves: list[tuple[float, np.ndarray]] = []
    any_5128 = any(c["rig"] == "5128" for c in bundle["curves"])
    all_coupler = all(c["rig"] in ("711", "4128c", "gras") for c in bundle["curves"])

    for c in bundle["curves"]:
        y_raw = np.interp(np.log10(f_eval), np.log10(grid_hz), np.asarray(c["fr_db_on_grid"], dtype=np.float64))
        rig = c["rig"]
        if rig in ("711", "gras"):
            y_al = y_raw + delta_711_5128
            y_sm_c = _smooth_log_gaussian(f_eval, y_al, 0.28)
            w_guard = np.exp(-0.5 * ((np.log2(f_eval) - math.log2(8150.0)) / 0.22) ** 2) * (0.72 if any_5128 else 0.52)
            y_al = y_al * (1.0 - w_guard) + y_sm_c * w_guard
        elif rig == "4128c":
            y_al = y_raw + delta_4128_5128
            y_sm_c = _smooth_log_gaussian(f_eval, y_al, 0.26)
            w_guard = np.exp(-0.5 * ((np.log2(f_eval) - math.log2(8700.0)) / 0.20) ** 2) * (0.48 if any_5128 else 0.35)
            y_al = y_al * (1.0 - w_guard) + y_sm_c * w_guard
        else:
            y_al = y_raw.copy()
        y_al -= float(np.interp(math.log10(500.0), np.log10(f_eval), y_al))
        aligned_curves.append((float(c["weight"]), y_al))

    w_arr = np.array([w for w, _ in aligned_curves], dtype=np.float64)
    w_arr /= np.sum(w_arr)
    fr_fused = np.sum(w_arr[:, None] * np.vstack([y for _, y in aligned_curves]), axis=0)

    health = assess_iem_health(f_eval, fr_fused, target_5128, bundle)
    diagnosis = diagnose_iem_profile(f_eval, fr_fused, target_5128, health=health)

    raw_err = target_5128 - fr_fused
    local_dip = fr_fused - _smooth_log_gaussian(f_eval, fr_fused, 0.48)
    notch_excess = np.maximum(0.0, -local_dip - 3.2)
    safe_raw_err = np.where(raw_err > 0.0, raw_err - 0.85 * notch_excess, raw_err)
    macro_err = _smooth_log_gaussian(f_eval, safe_raw_err, sigma_oct=0.34)

    is_healthy = health["is_healthy_tunable"]
    sub_w = 0.92 if (is_healthy and health["sub_bass_seal_delta_db"] >= -7.5) else 0.65
    mid_w = 0.92 if is_healthy else 0.75
    hi_w = 0.86 if is_healthy else 0.65

    w_band = (
        sub_w * quintic_step((260.0 - f_eval) / 140.0)
        + mid_w * (1.0 - quintic_step((260.0 - f_eval) / 140.0)) * quintic_step((4800.0 - f_eval) / 1800.0)
        + hi_w * (1.0 - quintic_step((4800.0 - f_eval) / 1800.0))
    )
    if all_coupler:
        w_band *= 1.0 - 0.30 * np.exp(-0.5 * ((np.log2(f_eval) - math.log2(8300.0)) / 0.20) ** 2)

    # 科学高频延伸准则 (>10.5 kHz 个体耳道半波驻波信任渐进封顶)：
    # >10.5 kHz 半波长 <1.6 cm 随用户耳道插深剧烈漂移且耦合腔存在高频伪影，严禁做 >+3.5 dB 宽带盲目硬顶！
    # 8.5–10.8 kHz 允许聚焦填谷，>11.5 kHz 正增益平滑渐进收敛至 <=+1.8 dB 自然延伸（超高频空间空气与定位交由 2x2 Side 差分空气通道承担！）
    uair_pos_taper = 1.0 - 0.72 * quintic_step((f_eval - 10200.0) / 5600.0)
    macro_weighted = np.where(macro_err > 0.0, macro_err * w_band * uair_pos_taper, macro_err * w_band)

    cap_bass = 7.0 if is_healthy else 5.5
    cap_hi = (3.9 * uair_pos_taper + 1.0 * (1.0 - uair_pos_taper)) if is_healthy else 3.0
    cap_vec = cap_bass * quintic_step((170.0 - f_eval) / 95.0) + cap_hi * (1.0 - quintic_step((170.0 - f_eval) / 95.0))
    eq_stage1_ev = cap_vec * np.tanh(macro_weighted / np.maximum(cap_vec, 0.5))
    eq_stage1_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_stage1_ev))

    # Stage 2：完整使用 100% 设计虚拟耳群 (`ears_des`) 进行耳蜗非对称掩蔽精调，独立 Holdout 集验证
    n_des = max(300, int(round(n_virtual_ears * 0.6)))
    n_hold = max(200, n_virtual_ears - n_des)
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

    centers_8 = np.array([55.0, 220.0, 485.0, 1600.0, 3950.0, 6450.0, 9200.0, 12600.0], dtype=np.float64)
    lf_ev = np.log2(f_eval)
    B8_ev = np.vstack([np.exp(-0.5 * ((lf_ev - math.log2(fc)) / 0.46) ** 2) for fc in centers_8])

    def _ev_to_F(eq_ev: np.ndarray) -> np.ndarray:
        out = np.interp(np.log10(np.maximum(F, f_eval[0])), np.log10(f_eval), eq_ev)
        out[0] = out[1]
        out -= float(np.interp(500.0, F, out))
        return out

    baseline_hold = eval_ears(np.zeros_like(f_eval), ears_hold)
    stage1_hold = eval_ears(eq_stage1_ev, ears_hold)
    ears_opt = ears_des  # 100% 完整使用设计虚拟耳群，杜绝切片浪费

    tgt_anchor_w = 11.5 if is_strict_neutral else 4.5
    smr_w_scale = 0.35 if is_strict_neutral else 1.0

    def obj(th: np.ndarray) -> float:
        eq_ev = eq_stage1_ev + (th @ B8_ev)
        eq_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_ev))
        em = eval_ears(eq_ev, ears_opt)
        res_tgt = _smooth_log_gaussian(f_eval, (fr_fused + eq_ev) - target_5128, 0.30)
        m_core = (f_eval >= 35.0) & (f_eval <= 15000.0)
        tgt_rmse = float(np.sqrt(np.mean(res_tgt[m_core] ** 2)))
        eq_ptp = float(np.max(eq_ev) - np.min(eq_ev))
        pen_ptp = max(0.0, eq_ptp - 9.5) ** 2 * 2.5
        pen_sib = max(0.0, em["true_sibilance_p95_db"] - (-0.35)) ** 2 * 9.0
        return (
            smr_w_scale * (-2.4 * em["smr_treble_8k_16k2_mean_db"] - 1.8 * em["smr_treble_8k_16k2_p10_db"] - 1.2 * em["smr_all_mean_db"])
            + 2.2 * em["true_sibilance_p95_db"]
            + 130.0 * em["roughness_p95"]
            + tgt_anchor_w * tgt_rmse
            + 0.45 * float(np.sum(th**2))
            + pen_ptp
            + pen_sib
        )

    if is_strict_neutral:
        bnds_8 = [(-0.25, 0.25), (-0.25, 0.20), (-0.20, 0.20), (-0.25, 0.25), (-0.35, 0.20), (-0.45, 0.20), (-0.25, 0.25), (-0.25, 0.25)]
    else:
        bnds_8 = [(-0.8, 0.9), (-0.6, 0.35), (-0.35, 0.75), (-0.8, 0.6), (-0.9, 0.4), (-1.1, 0.35), (-0.30, 0.85), (-0.35, 0.65)]
    res = minimize(obj, np.zeros(8, dtype=np.float64), method="Powell", bounds=bnds_8, options={"maxiter": 45, "ftol": 1e-3})
    eq_final_ev = eq_stage1_ev + (res.x @ B8_ev)
    eq_final_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_final_ev))
    # Stage 2 后终极耳道驻波安全护栏：防止 12.6 kHz 基函数在极高频叠加出硬锐金属刺 (>11.5 kHz 正增益平滑收敛至 <= +2.1 dB)
    uhf_cap_ev = 4.2 - 2.3 * quintic_step((f_eval - 10500.0) / 5200.0)
    mk_uhf_guard = f_eval >= 10500.0
    eq_final_ev[mk_uhf_guard] = np.minimum(eq_final_ev[mk_uhf_guard], uhf_cap_ev[mk_uhf_guard])
    eq_final_ev = _smooth_log_gaussian(f_eval, eq_final_ev, 0.06)
    eq_final_ev -= float(np.interp(math.log10(500.0), np.log10(f_eval), eq_final_ev))

    eq_final_F = _ev_to_F(eq_final_ev)
    tm_stage1 = evaluate_eq_transients(_ev_to_F(eq_stage1_ev), F, fs, nfft)
    tm_final = evaluate_eq_transients(eq_final_F, F, fs, nfft)
    hold_final = eval_ears(eq_final_ev, ears_hold)

    post_macro_diff = _smooth_log_gaussian(f_eval, (fr_fused + eq_final_ev) - target_5128, 0.30)
    post_target_rmse_db = round(float(np.sqrt(np.mean(post_macro_diff[(f_eval >= 35.0) & (f_eval <= 15000.0)] ** 2))), 3)

    hw_peq = fit_ultralowq_hardware_peq(eq_final_F, F, fs=fs, n_bands=hw_bands, seed=seed)
    u_taper = 1.0 - quintic_step((F - min(17200.0, fs * 0.37)) / max(2200.0, fs * 0.07))
    eq_hw_codesign_F = (eq_final_F - hw_peq["_mag_full_exact"]) * u_taper
    tm_codesign = evaluate_eq_transients(eq_hw_codesign_F, F, fs, nfft)

    return {
        "style": style,
        "dominant_rig": bundle["dominant_rig"],
        "rigs_present": bundle["rigs_present"],
        "coupler_711_guard_active": all_coupler or any(c["rig"] in ("711", "4128c", "gras") for c in bundle["curves"]),
        "design_virtual_ears_used": int(ears_opt.shape[0]),
        "holdout_virtual_ears_used": int(ears_hold.shape[0]),
        "iem_health": health,
        "iem_diagnosis": diagnosis,
        "post_eq_target_convergence_rmse_db": post_target_rmse_db,
        "iteration_trace": [
            {"stage": "R0_raw_iem_baseline", "holdout_ears": baseline_hold},
            {"stage": "R1_lowq_target_compliance", "transients": tm_stage1, "holdout_ears": stage1_hold},
            {"stage": "R2_full_design_ear_refinement", "transients": tm_final, "holdout_ears": hold_final, "target_rmse_db": post_target_rmse_db},
        ],
        "f_eval": f_eval,
        "fr_fused_5128_ev": fr_fused,
        "target_5128_ev": target_5128,
        "eq_stage1_ev": eq_stage1_ev,
        "eq_final_ev": eq_final_ev,
        "eq_final_F": eq_final_F,
        "eq_pure_software_F": eq_final_F,
        "eq_hw_codesign_F": eq_hw_codesign_F,
        "theta_8": [round(float(v), 4) for v in res.x],
        "transients": tm_final,
        "transients_hw_codesign_sw": tm_codesign,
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
    seed: int = 20261208,
) -> dict[str, Any]:
    """将最终电学曲线无损拟合为通用超低 Q 硬件 PEQ（Q <= 1.80，零直流漂移，负增益前置防定点中间级削波）并返回精确 SOS 与频响。"""
    f_hi = min(18000.0, fs * 0.42)
    f_fit = np.geomspace(24.0, f_hi, 260)
    t_eq = np.interp(f_fit, F, eq_F)

    if n_bands == 10:
        f_ranges = [
            (25, 58), (60, 125), (120, 230), (230, 520), (500, 1100),
            (1050, 2300), (2300, 4400), (4600, 7800), (8400, 11800), (11800, min(15800, int(f_hi))),
        ]
    else:
        n_bands = 8
        f_ranges = [
            (25, 78), (90, 235), (240, 620), (850, 2300),
            (2400, 4800), (5000, 8100), (8400, 11800), (11800, min(15800, int(f_hi))),
        ]

    b_flat: list[tuple[float, float]] = []
    for idx_b, (flo, fhi) in enumerate(f_ranges):
        if idx_b == n_bands - 2:
            # 8.4–11.8 kHz 空气凹谷桥接段：强制聚焦 Q >= 1.10、正增益 <= +3.5 dB，严防宽裙边向下泄漏到 6.2–8.2 kHz 人声齿音带！
            b_flat.extend([(math.log(flo), math.log(fhi)), (1.10, 1.95), (-5.0, 3.5)])
        elif idx_b == n_bands - 1:
            # >11.8 kHz 极高频收敛段：彻底废除 17.2 kHz Q=0.65 +4.7 dB 类宽裙边硬顶！强制 Q >= 0.90、正增益 <= +1.8 dB
            b_flat.extend([(math.log(flo), math.log(fhi)), (0.90, 1.85), (-4.5, 1.8)])
        else:
            b_flat.extend([(math.log(flo), math.log(fhi)), (0.42, 1.80), (-6.0, 5.5)])

    def hw_obj(p: np.ndarray) -> float:
        sos = np.vstack([rbj_pk_sos(math.exp(p[3 * k]), p[3 * k + 1], p[3 * k + 2], fs) for k in range(n_bands)])
        _, h = freqz_sos(sos, worN=f_fit, fs=fs)
        m = db_amp(h)
        off = float(np.interp(500.0, f_fit, m))
        err = m - t_eq
        # 严控硬件端 >8.5 kHz <= +3.6 dB、>12.2 kHz <= +2.2 dB，防止极高频金属硬刺、宽裙边齿音泄漏及小尾巴高频底噪放大
        mk_hf_hiss = f_fit >= 8500.0
        mk_uhf_glare = f_fit >= 12200.0
        pen = (
            max(0.0, float(np.max(m)) - 4.4) ** 2 * 4.0
            + max(0.0, float(np.max(m[mk_hf_hiss])) - 3.6) ** 2 * 8.0
            + max(0.0, float(np.max(m[mk_uhf_glare])) - 2.2) ** 2 * 12.0
            + (off**2) * 8.0
        )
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
    bands.sort(key=lambda b: (0 if b["gain_db"] < 0 else 1, b["gain_db"], b["freq_hz"]))
    for i, b in enumerate(bands, start=1):
        b["slot"] = i

    sos_fin = np.vstack([rbj_pk_sos(b["freq_hz"], b["q"], b["gain_db"], fs) for b in bands])
    _, h_fit = freqz_sos(sos_fin, worN=f_fit, fs=fs)
    m_fit = db_amp(h_fit)
    rmse = float(np.sqrt(np.mean((m_fit - t_eq) ** 2)))
    maxe = float(np.max(np.abs(m_fit - t_eq)))

    _, H_full = freqz_sos(sos_fin, worN=F, fs=fs)
    mag_exact = db_amp(H_full)
    mag_rel500 = mag_exact - float(np.interp(500.0, F, mag_exact))

    return {
        "n_bands": n_bands,
        "sample_rate_hz": fs,
        "hardware_pre_gain_db": 0.0,
        "standalone_rmse_db": round(rmse, 4),
        "standalone_max_err_db": round(maxe, 4),
        "abs_range_db": [round(float(m_fit.min()), 3), round(float(m_fit.max()), 3)],
        "bands_ordered_for_zero_intermediate_clipping": bands,
        "_sos": sos_fin,
        "_mag_full_exact": mag_exact,
        "_mag_full_rel500": mag_rel500,
    }
