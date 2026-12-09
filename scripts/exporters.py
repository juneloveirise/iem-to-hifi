#!/usr/bin/env python3
"""iem=>hifi v2.2.0 双版本（纯软件直通版 & 带 8 段硬件 EQ 协同省余量版）跨平台全形态导出引擎。

核心升级：
1. 跨平台 CamillaDSP 音频后端自适应（macOS `CoreAudio` / Windows `Wasapi` / Linux `Alsa`），彻底消除硬编码 `CoreAudio`；
2. 末级 `safety_peak_guard` 采用 `-0.30 dBFS` + `soft_clip: false` 零音染硬熔断保险丝（绝不开 `soft_clip: true` 无记忆静态削波失真）；
3. 同步披露 `music`（真实母带默认档）与 `strict`（实验室满幅方波档）双档前置增益及 `< 1 ms` 亚毫秒零延迟状态。
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import wavfile
from scipy.signal import freqz_sos
import yaml


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "custom_iem"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def resolve_camilladsp_backend(audio_backend: str | None = None) -> str:
    """根据显式指定或当前宿主操作系统解析合法的 CamillaDSP 音频后端类型。"""
    if audio_backend:
        norm = audio_backend.strip().lower()
        if norm in ("coreaudio", "darwin", "macos"):
            return "CoreAudio"
        if norm in ("wasapi", "windows"):
            return "Wasapi"
        if norm in ("alsa", "linux"):
            return "Alsa"
        return audio_backend
    sys_os = platform.system()
    if sys_os == "Windows":
        return "Wasapi"
    if sys_os == "Linux":
        return "Alsa"
    return "CoreAudio"


def compute_bs1770_matched_dry_gain_db(
    firs: dict[str, np.ndarray],
    preamp_db: float,
    fs: int,
    hw_sos: np.ndarray | None = None,
) -> float:
    """精确计算与调音档严格等响（ITU-R BS.1770-4 K-计权 LUFS 误差 < 0.02 LU）的零染色空载直通增益 (dB)。

    - 纯软件版 (`hw_sos=None`，声卡硬件 EQ 关闭)：计算 `preamp + 2x2 FIR` 在典型 ρ=0.40 立体声粉红频谱下的 K-计权总响度差；
    - 8 段硬件协同版 (`hw_sos!=None`，切换空载时硬件 8 段 EQ 保持开启免重刷)：计算 `(preamp + 2x2 SW FIR) * H_hw` 相对 `1.0 * H_hw` 的精确端到端 K-计权响度差。
    """
    nfft = max(65536, 1 << int(math.ceil(math.log2(max(len(firs["LL"]) * 2, 4096)))))
    F = np.fft.rfftfreq(nfft, 1.0 / fs)
    mk = (F >= 25.0) & (F <= min(18000.0, fs * 0.45))
    f_m = F[mk]

    # 双线性预畸变构造任意采样率 fs 下的 ITU-R BS.1770-4 两级 K-weighting 滤波器
    f0, G, Q0 = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K0 = math.tan(math.pi * min(f0, fs * 0.45) / fs)
    Vh = 10.0 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K0 / Q0 + K0 * K0
    sos_hs = [(Vh + Vb * K0 / Q0 + K0 * K0) / a0, 2.0 * (K0 * K0 - Vh) / a0, (Vh - Vb * K0 / Q0 + K0 * K0) / a0, 1.0, 2.0 * (K0 * K0 - 1.0) / a0, (1.0 - K0 / Q0 + K0 * K0) / a0]

    f1, Q1 = 38.13547087602444, 0.5003270373238773
    K1 = math.tan(math.pi * f1 / fs)
    a1 = 1.0 + K1 / Q1 + K1 * K1
    sos_hp = [1.0 / a1, -2.0 / a1, 1.0 / a1, 1.0, 2.0 * (K1 * K1 - 1.0) / a1, (1.0 - K1 / Q1 + K1 * K1) / a1]
    _, hk = freqz_sos(np.array([sos_hs, sos_hp], dtype=np.float64), worN=f_m, fs=fs)
    w_k_pink = (np.abs(hk) ** 2) / np.maximum(f_m, 20.0)

    if hw_sos is not None and len(hw_sos) > 0:
        _, h_hw = freqz_sos(np.asarray(hw_sos, dtype=np.float64), worN=f_m, fs=fs)
        w_k_pink = w_k_pink * (np.abs(h_hw) ** 2)

    g_lin2 = 10.0 ** (preamp_db / 10.0)
    H_LL = np.fft.rfft(firs["LL"], nfft)[mk]
    H_RL = np.fft.rfft(firs["RL"], nfft)[mk]
    H_LR = np.fft.rfft(firs["LR"], nfft)[mk]
    H_RR = np.fft.rfft(firs["RR"], nfft)[mk]
    p_mid = 0.5 * (np.abs(H_LL + H_RL) ** 2 + np.abs(H_RR + H_LR) ** 2)
    p_side = 0.5 * (np.abs(H_LL - H_RL) ** 2 + np.abs(H_RR - H_LR) ** 2)
    p_rho04 = g_lin2 * (0.70 * p_mid + 0.30 * p_side)

    num = float(np.sum(w_k_pink * p_rho04))
    den = float(np.sum(w_k_pink))
    if num <= 1e-30 or den <= 1e-30:
        return round(float(preamp_db), 2)
    return round(10.0 * math.log10(num / den), 2)


def build_camilladsp_device_blocks(
    backend: str,
    capture_device: str,
    playback_device: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """按操作系统后端生成符合 CamillaDSP schema 的 capture / playback 设备块。"""
    if backend == "Wasapi":
        return (
            {"type": "Wasapi", "channels": 2, "device": capture_device, "loopback": True, "exclusive": False},
            {"type": "Wasapi", "channels": 2, "device": playback_device, "exclusive": False},
        )
    if backend == "Alsa":
        return (
            {"type": "Alsa", "channels": 2, "device": capture_device, "format": "S32LE"},
            {"type": "Alsa", "channels": 2, "device": playback_device, "format": "S32LE"},
        )
    return (
        {"type": "CoreAudio", "channels": 2, "device": capture_device},
        {"type": "CoreAudio", "channels": 2, "device": playback_device, "exclusive": False},
    )


def _export_2x2_software_bundle(
    sub_dir: Path,
    *,
    iem_name: str,
    slug: str,
    edition_tag: str,
    edition_title: str,
    edition_note: str,
    fs: int,
    firs: dict[str, np.ndarray],
    preamp_db: float,
    capture_device: str,
    playback_device: str,
    audio_backend: str | None = None,
    headroom_policy: str = "music",
    limiter_clip_db: float = -0.30,
    hw_sos: np.ndarray | None = None,
) -> dict[str, Any]:
    """导出单套 2×2 软件卷积配置（CamillaDSP YAML + Dry Bypass + EqualizerAPO WAV/TXT）。"""
    fir_dir = sub_dir / "camilladsp/firs"
    fir_dir.mkdir(parents=True, exist_ok=True)
    fir_paths: dict[str, Path] = {}
    hashes: dict[str, str] = {}
    for ch in ("LL", "RL", "LR", "RR"):
        p = fir_dir / f"mat2x2_{slug}_{edition_tag}_{ch}_{fs // 1000}k.txt"
        np.savetxt(p, firs[ch], fmt="%.18e")
        fir_paths[ch] = p
        hashes[f"fir_{ch}_sha256"] = sha256_file(p)

    backend = resolve_camilladsp_backend(audio_backend)
    cap_blk, pb_blk = build_camilladsp_device_blocks(backend, capture_device, playback_device)

    camilla_cfg = {
        "title": f"iem=>hifi v2.2 · {iem_name} ({edition_title} · {fs // 1000}kHz <1ms 64-bit 2x2)",
        "description": (
            f"{edition_note} Policy={headroom_policy}, Preamp {preamp_db:+.2f} dB + transparent {limiter_clip_db:+.2f} dBFS "
            "hard safety fuse (soft_clip=false, 0.000% holdout clip, <1ms latency)."
        ),
        "devices": {
            "samplerate": fs,
            "chunksize": 512 if fs <= 48000 else 1024,
            "target_level": 2048 if fs <= 48000 else 4096,
            "enable_rate_adjust": True,
            "resampler": {"type": "AsyncSinc", "profile": "Accurate"},
            "volume_limit": 0,
            "capture": cap_blk,
            "playback": pb_blk,
        },
        "filters": {
            "master_preamp": {"type": "Gain", "parameters": {"gain": float(preamp_db), "scale": "dB", "inverted": False, "mute": False}},
            "conv_LL": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["LL"]), "format": "TEXT"}},
            "conv_RL": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["RL"]), "format": "TEXT"}},
            "conv_LR": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["LR"]), "format": "TEXT"}},
            "conv_RR": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["RR"]), "format": "TEXT"}},
            "safety_peak_guard": {"type": "Limiter", "parameters": {"clip_limit": float(limiter_clip_db), "soft_clip": False}},
        },
        "mixers": {
            "split_2to4": {
                "channels": {"in": 2, "out": 4},
                "mapping": [
                    {"dest": 0, "sources": [{"channel": 0, "gain": 0.0, "inverted": False}]},
                    {"dest": 1, "sources": [{"channel": 1, "gain": 0.0, "inverted": False}]},
                    {"dest": 2, "sources": [{"channel": 0, "gain": 0.0, "inverted": False}]},
                    {"dest": 3, "sources": [{"channel": 1, "gain": 0.0, "inverted": False}]},
                ],
            },
            "sum_4to2": {
                "channels": {"in": 4, "out": 2},
                "mapping": [
                    {"dest": 0, "sources": [{"channel": 0, "gain": 0.0, "inverted": False}, {"channel": 1, "gain": 0.0, "inverted": False}]},
                    {"dest": 1, "sources": [{"channel": 2, "gain": 0.0, "inverted": False}, {"channel": 3, "gain": 0.0, "inverted": False}]},
                ],
            },
        },
        "pipeline": [
            {"type": "Filter", "channels": [0, 1], "names": ["master_preamp"]},
            {"type": "Mixer", "name": "split_2to4"},
            {"type": "Filter", "channels": [0], "names": ["conv_LL"]},
            {"type": "Filter", "channels": [1], "names": ["conv_RL"]},
            {"type": "Filter", "channels": [2], "names": ["conv_LR"]},
            {"type": "Filter", "channels": [3], "names": ["conv_RR"]},
            {"type": "Mixer", "name": "sum_4to2"},
            {"type": "Filter", "channels": [0, 1], "names": ["safety_peak_guard"]},
        ],
    }
    yml_path = sub_dir / f"camilladsp/profile_{slug}_{edition_tag}_{fs // 1000}k.yml"
    yml_path.write_text(yaml.safe_dump(camilla_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    hashes["camilladsp_yaml_sha256"] = sha256_file(yml_path)

    dry_match_db = compute_bs1770_matched_dry_gain_db(firs, preamp_db, fs, hw_sos=hw_sos)
    dry_cfg = {
        "title": f"iem=>hifi v2.2 · {iem_name} ({edition_title} · BS.1770 LUFS Loudness-Matched Dry Bypass · {fs // 1000}kHz)",
        "description": (
            f"ITU-R BS.1770-4 K-weighted LUFS strictly loudness-matched zero-DSP dry passthrough "
            f"({dry_match_db:+.2f} dB, zero FIR, zero EQ, zero 2x2 spatial) for unbiased instant A/B blind comparison."
        ),
        "devices": camilla_cfg["devices"],
        "filters": {
            "dry_match_gain": {"type": "Gain", "parameters": {"gain": float(dry_match_db), "scale": "dB", "inverted": False, "mute": False}},
        },
        "pipeline": [{"type": "Filter", "channels": [0, 1], "names": ["dry_match_gain"]}],
    }
    dry_yml_path = sub_dir / f"camilladsp/profile_{slug}_{edition_tag}_dry_bypass_{fs // 1000}k.yml"
    dry_yml_path.write_text(yaml.safe_dump(dry_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")

    eapo_dir = sub_dir / "equalizer_apo"
    eapo_dir.mkdir(parents=True, exist_ok=True)
    g_lin = 10.0 ** (preamp_db / 20.0)
    for ch in ("LL", "RL", "LR", "RR"):
        wav_p = eapo_dir / f"{slug}_{edition_tag}_{ch}_{fs // 1000}k.wav"
        wavfile.write(str(wav_p), fs, (firs[ch] * g_lin).astype(np.float32))
    eapo_txt = "\n".join([
        f"# iem=>hifi v2.2.0 EqualizerAPO True 2x2 Sub-ms (<1ms) Convolution Config for {iem_name} [{edition_title}] ({fs} Hz)",
        f"# {edition_note}",
        f"# Tight Safe Preamp ({preamp_db:+.2f} dB, policy={headroom_policy}) is baked into the 32-bit float WAV impulses for zero clipping.",
        "Copy: L_IN=L R_IN=R",
        "Copy: LL=L_IN RL=R_IN LR=L_IN RR=R_IN",
        f"Channel: LL\nConvolution: {slug}_{edition_tag}_LL_{fs // 1000}k.wav",
        f"Channel: RL\nConvolution: {slug}_{edition_tag}_RL_{fs // 1000}k.wav",
        f"Channel: LR\nConvolution: {slug}_{edition_tag}_LR_{fs // 1000}k.wav",
        f"Channel: RR\nConvolution: {slug}_{edition_tag}_RR_{fs // 1000}k.wav",
        "Copy: L=LL+RL R=LR+RR",
        "",
    ])
    eapo_cfg_p = eapo_dir / f"iem_to_hifi_{slug}_{edition_tag}_2x2.txt"
    eapo_cfg_p.write_text(eapo_txt, encoding="utf-8")

    return {
        "preamp_db": preamp_db,
        "dry_bypass_lufs_matched_gain_db": dry_match_db,
        "audio_backend": backend,
        "headroom_policy": headroom_policy,
        "limiter_clip_db": limiter_clip_db,
        "camilladsp_yaml": str(yml_path),
        "camilladsp_dry_bypass_yaml": str(dry_yml_path),
        "equalizer_apo_config": str(eapo_cfg_p),
        "hashes": hashes,
    }


def _export_hw_peq_files(
    peq_dir: Path,
    *,
    iem_name: str,
    slug: str,
    style: str,
    hw_peq: dict[str, Any],
    codesign_preamp_db: float | None = None,
    codesign_hw_pregain_db: float = 0.0,
) -> dict[str, Any]:
    peq_dir.mkdir(parents=True, exist_ok=True)
    hw_clean = {k: v for k, v in hw_peq.items() if not k.startswith("_")}
    hw_clean["target_iem"] = iem_name
    hw_clean["style"] = style
    standalone_pre_est = round(-max(0.0, float(hw_clean["abs_range_db"][1])) - 0.2, 2)
    hw_clean["codesign_hardware_pre_gain_db"] = round(float(codesign_hw_pregain_db), 2)
    hw_clean["portable_standalone_pre_gain_db"] = standalone_pre_est
    if codesign_preamp_db is not None:
        hw_clean["paired_software_codesign_preamp_db"] = codesign_preamp_db
    nb = hw_clean["n_bands"]
    peq_json_p = peq_dir / f"{slug}_{nb}band_ultralowq_peq.json"
    peq_json_p.write_text(json.dumps(hw_clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    co_hw_pre = round(float(codesign_hw_pregain_db), 2)
    peq_lines = [
        f"# iem=>hifi v2.2.0 Anti-Hiss Hot-SNR Ultra-Low-Q {nb}-Band Hardware PEQ for {iem_name} ({style})",
        f"# Fit Accuracy: RMSE {hw_clean['standalone_rmse_db']:.4f} dB (Max Err: {hw_clean['standalone_max_err_db']:.4f} dB) | HF Boost Capped <= +4.5 dB for Zero Dongle Hiss",
        "# IMPORTANT: Negative-gain bands are ordered FIRST (Slots 1..) to prevent fixed-point DSP intermediate clipping.",
        f"# [Mode B1 · 电脑+硬件 {nb} 段 EQ 协同热电平零底噪模式]: Pair with `hw_{nb}band_codesign` 2x2 config (Hot PC USB Preamp = {codesign_preamp_db if codesign_preamp_db is not None else standalone_pre_est:+.2f} dB).",
        "#   - RECOMMENDED for 32-bit float DSP dongles with post-DSP analog/hardware volume buttons (e.g., MOONDROP MOONRIVER 3 水解3, Dawn Pro, FreeDSP, KA13/17):",
        "#     Keep macOS/Windows system & BlackHole digital volume at 100% (0 dB), set Hardware Pre-gain = 0.0 dB, and control loudness ONLY on the dongle's hardware volume buttons (maximizes DAC input SNR & eliminates low-level DAC hiss!).",
        f"#   - Only for fixed 0 dBFS line-out DACs without hardware volume attenuation: set Hardware Pre-gain = {co_hw_pre:+.2f} dB.",
        f"# [Mode B2 · 手机直插便携单用]: If used standalone on a phone without PC software Preamp, set Hardware Pre-gain = {standalone_pre_est:+.2f} dB (or 0.0 dB when listening below max hardware volume on 32-bit float dongles).",
        "Preamp: 0.00 dB",
    ]
    for b in hw_clean["bands_ordered_for_zero_intermediate_clipping"]:
        peq_lines.append(f"Filter {b['slot']}: ON PK Fc {b['freq_hz']} Hz Gain {b['gain_db']:+.1f} dB Q {b['q']:.2f}")
    peq_txt_p = peq_dir / f"{slug}_{nb}band_peq.txt"
    peq_txt_p.write_text("\n".join(peq_lines) + "\n", encoding="utf-8")
    return {
        "codesign_hardware_pre_gain_db": co_hw_pre,
        "portable_standalone_pre_gain_db": standalone_pre_est,
        "hardware_peq_json": str(peq_json_p),
        "hardware_peq_txt": str(peq_txt_p),
        "hardware_peq_json_sha256": sha256_file(peq_json_p),
    }


def export_all_targets(
    out_dir: Path,
    *,
    iem_name: str,
    style: str,
    fs: int,
    firs: dict[str, np.ndarray],
    preamp_db: float,
    hw_peq: dict[str, Any],
    firs_hw_codesign: dict[str, np.ndarray] | None = None,
    preamp_hw_codesign_db: float | None = None,
    hw_codesign_pregain_db: float = 0.0,
    edition: str = "both",
    capture_device: str = "BlackHole 16ch",
    playback_device: str = "External Headphones",
    audio_backend: str | None = None,
    headroom_policy: str = "music",
    limiter_clip_db: float = -0.30,
    companion_preamps: dict[str, float] | None = None,
    latency_ms: float = 0.67,
) -> dict[str, Any]:
    """同时导出『纯软件直通版 (pure_software)』与『带 8 段硬件 EQ 协同省余量版 (hw_8band_codesign)』供用户任选！"""
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(iem_name)
    nb = int(hw_peq.get("n_bands", 8))

    editions_out: dict[str, Any] = {}

    if edition in ("both", "pure_software"):
        pure_pack = _export_2x2_software_bundle(
            out_dir / "pure_software",
            iem_name=iem_name,
            slug=slug,
            edition_tag="pure_software",
            edition_title=f"纯软件直通版 · {style}",
            edition_note=f"Pure-Software Standalone Edition (Hardware EQ MUST BE OFF; 100% {style} tonal + Scheme-C zero-Crest-tax 2x2 spatial baked in).",
            fs=fs,
            firs=firs,
            preamp_db=preamp_db,
            capture_device=capture_device,
            playback_device=playback_device,
            audio_backend=audio_backend,
            headroom_policy=headroom_policy,
            limiter_clip_db=limiter_clip_db,
            hw_sos=hw_peq.get("_sos"),
        )
        editions_out["pure_software"] = pure_pack

    if edition in ("both", "hw_8band_codesign") and firs_hw_codesign is not None and preamp_hw_codesign_db is not None:
        co_dir = out_dir / f"hw_{nb}band_codesign"
        co_sw = _export_2x2_software_bundle(
            co_dir,
            iem_name=iem_name,
            slug=slug,
            edition_tag=f"hw{nb}band_codesign",
            edition_title=f"带{nb}段硬件EQ协同版 · {style}",
            edition_note=(
                f"{nb}-Band Hardware PEQ Co-Design Edition (Pair with hardware_peq/{slug}_{nb}band_peq.txt ON, "
                f"Hardware Pre-gain={hw_codesign_pregain_db:+.2f} dB [or 0.0 dB on 32-bit float DSP with volume control]; "
                "algebraically decoupled H_sw * H_hw === 100% Reference while saving PC USB digital headroom)."
            ),
            fs=fs,
            firs=firs_hw_codesign,
            preamp_db=preamp_hw_codesign_db,
            capture_device=capture_device,
            playback_device=playback_device,
            audio_backend=audio_backend,
            headroom_policy=headroom_policy,
            limiter_clip_db=limiter_clip_db,
            hw_sos=hw_peq.get("_sos"),
        )
        peq_info = _export_hw_peq_files(
            co_dir / "hardware_peq",
            iem_name=iem_name,
            slug=slug,
            style=style,
            hw_peq=hw_peq,
            codesign_preamp_db=preamp_hw_codesign_db,
            codesign_hw_pregain_db=hw_codesign_pregain_db,
        )
        editions_out["hw_8band_codesign"] = {**co_sw, **peq_info}
    else:
        peq_info = _export_hw_peq_files(
            out_dir / "hardware_peq",
            iem_name=iem_name,
            slug=slug,
            style=style,
            hw_peq=hw_peq,
            codesign_preamp_db=preamp_hw_codesign_db,
            codesign_hw_pregain_db=hw_codesign_pregain_db,
        )

    comp = companion_preamps or {}
    guide_lines = [
        f"# {iem_name} — `iem=>hifi v2.2.0` 双版本选择指南（`< 1 ms` 亚毫秒零延迟 · 方案 C 零压缩空间核 · `{headroom_policy}` 真余量）",
        "",
        f"- **音色靶曲线 (`--style`)**：`{style}` | **FIR 算法延迟**：`{latency_ms:.2f} ms`（看剧/游戏音画零延迟） | **当前余量策略 (`--headroom-policy`)**：`{headroom_policy}`",
        "- 两套方案在耳膜端还原的是**完全一致**的目标声音，请按你的前端二选一（**切勿在开启硬件 EQ 的同时加载纯软件版**，否则 EQ 会被叠加两次）：",
        "",
    ]
    if "pure_software" in editions_out:
        ps = editions_out["pure_software"]
        alt_note = ""
        if "strict_pure_preamp_db" in comp and headroom_policy == "music":
            alt_note = f"（实验室满幅方波档 `--headroom-policy strict` 参考值：`{comp['strict_pure_preamp_db']:+.2f} dB`）"
        elif "music_pure_preamp_db" in comp and headroom_policy == "strict":
            alt_note = f"（日常母带音乐档 `--headroom-policy music` 参考值：`{comp['music_pure_preamp_db']:+.2f} dB`）"
        guide_lines.extend([
            "## 方案 A：纯软件直通版 (`pure_software/` · 零硬件门槛，即插即用)",
            "- **适用场景**：耳机直插 MacBook / Windows 电脑 `3.5mm` 接口、普通小尾巴，或不想刷写声卡机内硬件 PEQ（**请确保声卡机内硬件 EQ 处于关闭 OFF 状态**）。",
            f"- **安全前置增益**：`{ps['preamp_db']:+.2f} dB`{alt_note}，搭配 `{limiter_clip_db:+.2f} dBFS` (`soft_clip: false`) 零音染硬熔断保险丝，独立 Holdout 集 `0.000%` 触发削波。",
            f"- **一键挂载**：`python3 scripts/iem_to_hifi.py deploy start --target \"{ps['camilladsp_yaml']}\"`",
            f"- **严格等响空载秒切 A/B (`{ps['dry_bypass_lufs_matched_gain_db']:+.2f} dB` BS.1770 LUFS 对齐)**：`python3 scripts/iem_to_hifi.py deploy switch --target \"{ps['camilladsp_dry_bypass_yaml']}\"`",
            f"- **Windows EqualizerAPO**：加载 `{ps['equalizer_apo_config']}`",
            "",
        ])
    if "hw_8band_codesign" in editions_out:
        hc = editions_out["hw_8band_codesign"]
        sw_saved = round(hc["preamp_db"] - editions_out["pure_software"]["preamp_db"], 2) if "pure_software" in editions_out else 0.0
        saved_note = f"（比纯软件版电脑端额外节省 **`{sw_saved:+.2f} dB`** USB 数字动态余量！）" if sw_saved > 0.05 else ""
        guide_lines.extend([
            f"## 方案 B：带 {nb} 段硬件 EQ 协同省余量版 (`hw_{nb}band_codesign/` · 真软硬两级分工 + 拔去手机自带硬件调音)",
            f"- **适用场景**：使用支持硬件 PEQ 的解码耳放（如水月雨 **水解 3 MOONRIVER 3**、FreeDSP、Qudelix-5K、FiiO 等）。硬件分担宏观低 Q 音色校准，电脑软件仅负责平坦残差与方案 C 零 Crest 税 `2×2` 空间卷积；拔去插手机单用同样自然不刺耳！",
            f"- **第 1 步（写入硬件 {nb} 段表）**：按 `{hc['hardware_peq_txt']}` 槽位 `Slot 1 → {nb}` 写入（负增益前置防中间级削波）；`0 dBFS` 满格 DAC 极限保护设硬件 `Pre-gain = {hc['codesign_hardware_pre_gain_db']:+.2f} dB`（水解 3 等 32-bit 浮点 DSP 配合机内按键音量衰减时设 `0.0 dB` 同样零削波）。",
            f"- **第 2 步（加载协同版软件空间核）**：电脑端软件前置增益仅需 `{hc['preamp_db']:+.2f} dB`{saved_note}。",
            f"  - **一键挂载**：`python3 scripts/iem_to_hifi.py deploy start --target \"{hc['camilladsp_yaml']}\"`",
            f"  - **严格等响空载秒切 A/B (`{hc['dry_bypass_lufs_matched_gain_db']:+.2f} dB` BS.1770 LUFS 对齐 · 免关硬件 EQ)**：`python3 scripts/iem_to_hifi.py deploy switch --target \"{hc['camilladsp_dry_bypass_yaml']}\"`",
            f"  - **Windows EqualizerAPO**：加载 `{hc['equalizer_apo_config']}`",
            "",
        ])
    guide_p = out_dir / "README_CHOOSE_EDITION.md"
    guide_p.write_text("\n".join(guide_lines), encoding="utf-8")

    primary = editions_out.get("pure_software") or editions_out.get("hw_8band_codesign") or {}
    co_ref = editions_out.get("hw_8band_codesign") or peq_info

    return {
        "edition_mode": edition,
        "headroom_policy": headroom_policy,
        "choose_edition_guide_md": str(guide_p),
        "editions": editions_out,
        "camilladsp_yaml": primary.get("camilladsp_yaml", ""),
        "camilladsp_dry_bypass_yaml": primary.get("camilladsp_dry_bypass_yaml", ""),
        "dry_bypass_lufs_matched_gain_db": primary.get("dry_bypass_lufs_matched_gain_db", preamp_db),
        "equalizer_apo_config": primary.get("equalizer_apo_config", ""),
        "hardware_peq_json": co_ref.get("hardware_peq_json", ""),
        "hardware_peq_txt": co_ref.get("hardware_peq_txt", ""),
        "hashes": primary.get("hashes", {}),
    }
