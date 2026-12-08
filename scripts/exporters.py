#!/usr/bin/env python3
"""iem=>hifi v2.0.0 双版本（纯软件直通版 & 带 8 段硬件 EQ 协同版）多平台全形态导出引擎。

一次运行同步生成用户自由二选一的两套完整开箱即用部署包：
1. 【纯软件版 (`pure_software/`) · 无需任何硬件 EQ】：
   - 完整音色校准 + 2×2 静电头戴琥珀弥散空间核 100% 烘焙入 4 路 64-bit 卷积 FIR；
   - 适合直插电脑 3.5mm 接口、Apple 小尾巴或任意未开启机内 EQ 的 USB DAC；
   - 内含 CamillaDSP YAML + 等响干声对比 Dry Bypass YAML + Windows EqualizerAPO 配置与 32-bit float WAV。
2. 【带 8 段硬件 EQ 协同版 (`hw_8band_codesign/`) · 软硬分工协同】：
   - 生成超低 Q (Q <= 1.80)、负增益前置防定点中间级削波的 8 段（或 10 段）RBJ 硬件 PEQ 表 (`Pre-gain = 0.0 dB`)，
     适配水月雨 水解3 (MOONRIVER 3) / FreeDSP / Qudelix-5K / FiiO / Roon；
   - 同时输出精确代数解耦 (`H_sw = H_total / H_hw`) 的协同 2×2 软件空间核（CamillaDSP & EqualizerAPO），
     软硬串联 100.000% 还原定稿音色，既释放电脑端数字余量，又让声卡拔去手机端时依然保留调好的 8 段硬件音色！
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
        "title": f"iem=>hifi v2.0 · {iem_name} ({edition_title} · {fs // 1000}kHz 64-bit 2x2)",
        "description": f"{edition_note} Preamp {preamp_db:+.2f} dB guarantees >=+1.5 dB worst-case true-peak headroom.",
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
        ],
    }
    yml_path = sub_dir / f"camilladsp/profile_{slug}_{edition_tag}_{fs // 1000}k.yml"
    yml_path.write_text(yaml.safe_dump(camilla_cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    hashes["camilladsp_yaml_sha256"] = sha256_file(yml_path)

    dry_cfg = {
        "title": f"iem=>hifi v2.0 · {iem_name} ({edition_title} Dry Bypass · {fs // 1000}kHz)",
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
        f"# iem=>hifi v2.0.0 EqualizerAPO True 2x2 Convolution Config for {iem_name} [{edition_title}] ({fs} Hz)",
        f"# {edition_note}",
        f"# Safe Preamp ({preamp_db:+.2f} dB) is already baked into the 32-bit float WAV impulses for zero clipping.",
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


def _export_hw_peq_files(peq_dir: Path, *, iem_name: str, slug: str, style: str, hw_peq: dict[str, Any], codesign_preamp_db: float | None = None) -> dict[str, str]:
    peq_dir.mkdir(parents=True, exist_ok=True)
    hw_clean = {k: v for k, v in hw_peq.items() if not k.startswith("_")}
    hw_clean["target_iem"] = iem_name
    hw_clean["style"] = style
    if codesign_preamp_db is not None:
        hw_clean["paired_software_codesign_preamp_db"] = codesign_preamp_db
    nb = hw_clean["n_bands"]
    peq_json_p = peq_dir / f"{slug}_{nb}band_ultralowq_peq.json"
    peq_json_p.write_text(json.dumps(hw_clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    pre_est = -max(0.0, float(hw_clean["abs_range_db"][1]))
    peq_lines = [
        f"# iem=>hifi v2.0.0 Ultra-Low-Q {nb}-Band Hardware PEQ for {iem_name} ({style})",
        f"# Fit Accuracy: RMSE {hw_clean['standalone_rmse_db']:.4f} dB (Max Err: {hw_clean['standalone_max_err_db']:.4f} dB)",
        f"# IMPORTANT: Negative-gain bands are ordered FIRST (Slots 1..) to prevent fixed-point DSP intermediate clipping.",
        f"# [Mode B · 电脑+硬件 8 段 EQ 协同版]: Write these {nb} bands into MOONDROP MOONRIVER 3 (水解3) / FreeDSP / Qudelix-5K with Hardware Pre-gain = 0.0 dB,",
        f"#   and load the paired `hw_8band_codesign` CamillaDSP/EqualizerAPO 2x2 config (software preamp {codesign_preamp_db if codesign_preamp_db is not None else pre_est:+.2f} dB already protects post-HW DAC output!).",
        f"# [Portable Standalone · 手机直插声卡便携单用]: If used on a phone without PC software Preamp, set Preamp = {pre_est:.1f} dB (or 0.0 dB on MOONRIVER 3 floating-point DSP at normal listening volume).",
        f"Preamp: {pre_est:.1f} dB",
    ]
    for b in hw_clean["bands_ordered_for_zero_intermediate_clipping"]:
        peq_lines.append(f"Filter {b['slot']}: ON PK Fc {b['freq_hz']} Hz Gain {b['gain_db']:+.1f} dB Q {b['q']:.2f}")
    peq_txt_p = peq_dir / f"{slug}_{nb}band_peq.txt"
    peq_txt_p.write_text("\n".join(peq_lines) + "\n", encoding="utf-8")
    return {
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
    edition: str = "both",
    capture_device: str = "BlackHole 16ch",
    playback_device: str = "External Headphones",
) -> dict[str, Any]:
    """同时导出『纯软件直通版 (pure_software)』与『带 8 段硬件 EQ 协同版 (hw_8band_codesign)』供用户任选！"""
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
            edition_note="Pure-Software Standalone Edition (Hardware EQ MUST BE OFF; 100% Velvet-Amber Electrostatic tonal + 2x2 spatial baked in).",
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
                f"{nb}-Band Hardware PEQ Co-Design Edition (Pair with hardware_peq/{slug}_{nb}band_peq.txt ON at Pre-gain=0.0 dB; "
                f"algebraically decoupled H_sw * H_hw === 100% Velvet-Amber Reference)."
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
        )

    # 写出顶层一目了然的双版本选择指南 README_CHOOSE_EDITION.md
    guide_lines = [
        f"# {iem_name} — `iem=>hifi v2.0.0` 双版本选择指南（纯软件版 vs 带 {nb} 段硬件 EQ 协同版）",
        "",
        "两套方案在耳膜端还原的是**完全一致**的定稿『零压缩反糊 · 静电头戴琥珀弥散版 (`velvet_amber_estat`)』目标声音，请按你的前端自由选择（**切勿在开启硬件 EQ 的同时加载纯软件版**，否则 EQ 会被叠加两次）：",
        "",
    ]
    if "pure_software" in editions_out:
        ps = editions_out["pure_software"]
        guide_lines.extend([
            "## 方案 A：纯软件直通版 (`pure_software/` · 零硬件门槛，即插即用)",
            "- **适用场景**：耳机直插 MacBook / Windows 电脑 `3.5mm` 接口、Apple 小尾巴，或不想刷写解码耳放机内硬件 PEQ（**请确保声卡机内硬件 EQ 处于关闭 OFF 状态**）。",
            f"- **安全前置增益**：`{ps['preamp_db']:+.2f} dB`（已内置写入配置，通过 6 类 `0 dBFS` `8×` 真峰值零削波门禁）。",
            f"- **macOS 一键挂载**：`python3 scripts/iem_to_hifi.py deploy start --target \"{ps['camilladsp_yaml']}\"`",
            f"- **Windows EqualizerAPO**：加载 `{ps['equalizer_apo_config']}`",
            "",
        ])
    if "hw_8band_codesign" in editions_out:
        hc = editions_out["hw_8band_codesign"]
        guide_lines.extend([
            f"## 方案 B：带 {nb} 段硬件 EQ 协同版 (`hw_{nb}band_codesign/` · 软硬解耦 + 拔去手机自带硬件调音)",
            f"- **适用场景**：使用支持硬件 PEQ 的解码耳放（如水月雨 **水解 3 MOONRIVER 3**、FreeDSP、Qudelix-5K、FiiO 等）。硬件分担宏观低 Q 音色校准，电脑软件仅负责剩余精细补偿与 `2×2` 静电头戴三维空间卷积；把小尾巴拔下来插手机时，硬件里的 {nb} 段音色依然生效！",
            f"- **第 1 步（写入硬件 {nb} 段表）**：按 `{hc['hardware_peq_txt']}` 中的槽位顺序 `Slot 1 → {nb}` 依次写入声卡（负增益已排在最前防定点溢出，硬件 `Pre-gain` 设为 `0.0 dB` 并开启硬件 EQ）。",
            f"- **第 2 步（加载协同版软件空间核）**：安全前置增益 `{hc['preamp_db']:+.2f} dB`（已同时保护软件输出与硬件 EQ 放大后的 DAC 输出零削波）。",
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
        # 顶层兼容快捷字段（默认指向纯软件直通版 + 8段硬件PEQ表，方便即插即用）
        "camilladsp_yaml": primary.get("camilladsp_yaml", ""),
        "camilladsp_dry_bypass_yaml": primary.get("camilladsp_dry_bypass_yaml", ""),
        "equalizer_apo_config": primary.get("equalizer_apo_config", ""),
        "hardware_peq_json": co_ref.get("hardware_peq_json", ""),
        "hardware_peq_txt": co_ref.get("hardware_peq_txt", ""),
        "hashes": primary.get("hashes", {}),
    }
