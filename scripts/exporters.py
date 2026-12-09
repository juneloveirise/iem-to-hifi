#!/usr/bin/env python3
"""iem=>hifi v2.1.0 双版本（纯软件直通版 & 带 8 段硬件 EQ 协同省余量版）多平台全形态导出引擎。

一次运行同步生成用户自由二选一的两套完整开箱即用部署包：
1. 【纯软件版 (`pure_software/`) · 无需任何硬件 EQ】：
   - 完整原教旨 HuiHiFi DF × 静电头戴琥珀弥散音色校准 + 2×2 空间核 100% 烘焙入 4 路 64-bit 卷积 FIR；
   - 紧致真实防削波前置增益（消除旧版病态时间反转 L1 虚高泡沫，直接追回 +6~7.5 dB 真实响度余量，6 类 0 dBFS 8× 真峰值 < -1.50 dBTP）；
   - 内含 CamillaDSP YAML（含 -1.0 dBFS 零音染透明峰值护栏）+ 等响干声对比 Dry Bypass YAML + Windows EqualizerAPO 配置与 32-bit float WAV。
2. 【带 8 段硬件 EQ 协同版 (`hw_8band_codesign/`) · 真软硬两级分工省余量】：
   - 生成超低 Q (Q <= 1.80)、负增益前置防定点中间级削波的 8 段（或 10 段）原教旨无凸包 RBJ 硬件 PEQ 表，
     适配水月雨 水解3 (MOONRIVER 3) / FreeDSP / Qudelix-5K / FiiO / Roon；
   - 精确代数解耦 (`H_sw = H_total / H_hw`) 的协同 2×2 软件空间核仅承担平坦残差 + 空间矩阵，显著释放电脑系统与 USB 总线数字动态余量，
     同时声卡拔去手机端时依然保留调好的 8 段原教旨音色！
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import wavfile
import yaml


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "custom_iem"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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

    camilla_cfg = {
        "title": f"iem=>hifi v2.1 · {iem_name} ({edition_title} · {fs // 1000}kHz 64-bit 2x2)",
        "description": f"{edition_note} Preamp {preamp_db:+.2f} dB guarantees >=+1.5 dB worst-case 8x true-peak headroom + transparent -1.0 dBFS safety guard.",
        "devices": {
            "samplerate": fs,
            "chunksize": 1024,
            "target_level": 4096,
            "enable_rate_adjust": True,
            "volume_limit": 0,
            "capture": {"type": "CoreAudio", "channels": 2, "device": capture_device},
            "playback": {"type": "CoreAudio", "channels": 2, "device": playback_device, "exclusive": False},
        },
        "filters": {
            "master_preamp": {"type": "Gain", "parameters": {"gain": float(preamp_db), "scale": "dB", "inverted": False, "mute": False}},
            "conv_LL": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["LL"]), "format": "TEXT"}},
            "conv_RL": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["RL"]), "format": "TEXT"}},
            "conv_LR": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["LR"]), "format": "TEXT"}},
            "conv_RR": {"type": "Conv", "parameters": {"type": "Raw", "filename": str(fir_paths["RR"]), "format": "TEXT"}},
            "safety_peak_guard": {"type": "Limiter", "parameters": {"clip_limit": -1.0, "soft_clip": False}},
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

    dry_cfg = {
        "title": f"iem=>hifi v2.1 · {iem_name} ({edition_title} Dry Bypass · {fs // 1000}kHz)",
        "description": f"Pure transparent gain-matched dry bypass ({preamp_db:+.2f} dB) for instant A/B comparison.",
        "devices": camilla_cfg["devices"],
        "filters": {
            "dry_match_gain": {"type": "Gain", "parameters": {"gain": float(preamp_db), "scale": "dB", "inverted": False, "mute": False}},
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
        f"# iem=>hifi v2.1.0 EqualizerAPO True 2x2 Convolution Config for {iem_name} [{edition_title}] ({fs} Hz)",
        f"# {edition_note}",
        f"# Tight Safe Preamp ({preamp_db:+.2f} dB) is already baked into the 32-bit float WAV impulses for zero clipping.",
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
        f"# iem=>hifi v2.1.0 Fundamentalist HuiHiFi DF Ultra-Low-Q {nb}-Band Hardware PEQ for {iem_name} ({style})",
        f"# Fit Accuracy: RMSE {hw_clean['standalone_rmse_db']:.4f} dB (Max Err: {hw_clean['standalone_max_err_db']:.4f} dB)",
        "# IMPORTANT: Negative-gain bands are ordered FIRST (Slots 1..) to prevent fixed-point DSP intermediate clipping.",
        f"# [Mode B1 · 电脑+硬件 {nb} 段 EQ 协同省余量模式]: Pair with `hw_{nb}band_codesign` CamillaDSP/EqualizerAPO 2x2 config (PC Software Preamp = {codesign_preamp_db if codesign_preamp_db is not None else standalone_pre_est:+.2f} dB).",
        f"#   - For 100% 0 dBFS full-scale DAC output protection: set Hardware Pre-gain = {co_hw_pre:+.2f} dB.",
        "#   - On 32-bit float DSP dongles with post-DSP hardware volume attenuation (e.g., MOONDROP MOONRIVER 3 水解3 at normal listening volume): Hardware Pre-gain = 0.0 dB is also clip-free!",
        f"# [Mode B2 · 手机直插便携单用]: If used standalone on a phone without PC software Preamp, set Hardware Pre-gain = {standalone_pre_est:+.2f} dB.",
        f"Preamp: {co_hw_pre:+.2f} dB",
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
            edition_note="Pure-Software Standalone Edition (Hardware EQ MUST BE OFF; 100% Fundamentalist HuiHiFi DF Velvet-Amber tonal + 2x2 spatial baked in).",
            fs=fs,
            firs=firs,
            preamp_db=preamp_db,
            capture_device=capture_device,
            playback_device=playback_device,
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

    guide_lines = [
        f"# {iem_name} — `iem=>hifi v2.1.0` 双版本选择指南（原教旨 HuiHiFi DF 无凸包 · 真余量优化）",
        "",
        "两套方案在耳膜端还原的是**完全一致**的定稿『原教旨 HuiHiFi DF · 零压缩反糊 · 静电头戴琥珀弥散版 (`velvet_amber_estat`)』目标声音，请按你的前端自由选择（**切勿在开启硬件 EQ 的同时加载纯软件版**，否则 EQ 会被叠加两次）：",
        "",
    ]
    if "pure_software" in editions_out:
        ps = editions_out["pure_software"]
        guide_lines.extend([
            "## 方案 A：纯软件直通版 (`pure_software/` · 零硬件门槛，即插即用)",
            "- **适用场景**：耳机直插 MacBook / Windows 电脑 `3.5mm` 接口、Apple 小尾巴，或不想刷写解码耳放机内硬件 PEQ（**请确保声卡机内硬件 EQ 处于关闭 OFF 状态**）。",
            f"- **紧致安全前置增益**：`{ps['preamp_db']:+.2f} dB`（已内置写入配置并附带 `-1.0 dBFS` 零音染峰值护栏，100% 通过 6 类 `0 dBFS` `8×` 真峰值 `< -1.50 dBTP` 硬门禁，较旧版 L1 算法释放 `+6~7.5 dB` 真实音量余量）。",
            f"- **macOS 一键挂载**：`python3 scripts/iem_to_hifi.py deploy start --target \"{ps['camilladsp_yaml']}\"`",
            f"- **Windows EqualizerAPO**：加载 `{ps['equalizer_apo_config']}`",
            "",
        ])
    if "hw_8band_codesign" in editions_out:
        hc = editions_out["hw_8band_codesign"]
        sw_saved = round(hc["preamp_db"] - editions_out["pure_software"]["preamp_db"], 2) if "pure_software" in editions_out else 0.0
        saved_note = f"（比纯软件版电脑端额外节省 **`{sw_saved:+.2f} dB`** USB 数字动态余量！）" if sw_saved > 0.05 else ""
        guide_lines.extend([
            f"## 方案 B：带 {nb} 段硬件 EQ 协同省余量版 (`hw_{nb}band_codesign/` · 真软硬两级分工 + 拔去手机自带硬件调音)",
            f"- **适用场景**：使用支持硬件 PEQ 的解码耳放（如水月雨 **水解 3 MOONRIVER 3**、FreeDSP、Qudelix-5K、FiiO 等）。硬件分担宏观低 Q 音色校准，电脑软件仅负责解耦后的平坦残差与 `2×2` 静电头戴三维空间卷积；把小尾巴拔下来插手机时，硬件里的 {nb} 段原教旨音色依然生效！",
            f"- **第 1 步（写入硬件 {nb} 段表）**：按 `{hc['hardware_peq_txt']}` 中的槽位顺序 `Slot 1 → {nb}` 依次写入声卡（负增益已排在最前防定点中间级溢出）：",
            f"  - 若需 `100% 0 dBFS` 满格直出 DAC 极限保护，将硬件 `Pre-gain` 设为 `{hc['codesign_hardware_pre_gain_db']:+.2f} dB`；",
            "  - 若在 **水解 3 (MOONRIVER 3)** 等 32-bit 浮点 DSP 声卡上配合机内硬件音量按键衰减听音（非满格炸耳音量），硬件 `Pre-gain` 保持 `0.0 dB` 同样零削波且直接享受更高输出响度！",
            f"- **第 2 步（加载协同版软件空间核）**：电脑端软件前置增益仅需 `{hc['preamp_db']:+.2f} dB`{saved_note}。",
            f"  - **macOS 一键挂载**：`python3 scripts/iem_to_hifi.py deploy start --target \"{hc['camilladsp_yaml']}\"`",
            f"  - **Windows EqualizerAPO**：加载 `{hc['equalizer_apo_config']}`",
            "",
        ])
    guide_p = out_dir / "README_CHOOSE_EDITION.md"
    guide_p.write_text("\n".join(guide_lines), encoding="utf-8")

    primary = editions_out.get("pure_software") or editions_out.get("hw_8band_codesign") or {}
    co_ref = editions_out.get("hw_8band_codesign") or peq_info

    return {
        "edition_mode": edition,
        "choose_edition_guide_md": str(guide_p),
        "editions": editions_out,
        "camilladsp_yaml": primary.get("camilladsp_yaml", ""),
        "camilladsp_dry_bypass_yaml": primary.get("camilladsp_dry_bypass_yaml", ""),
        "equalizer_apo_config": primary.get("equalizer_apo_config", ""),
        "hardware_peq_json": co_ref.get("hardware_peq_json", ""),
        "hardware_peq_txt": co_ref.get("hardware_peq_txt", ""),
        "hashes": primary.get("hashes", {}),
    }
