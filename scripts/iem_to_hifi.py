#!/usr/bin/env python3
"""iem=>hifi v2.2.0 统一命令行入口：HuiHiFi / Hangout / Squiglink 频响获取 → 耳塞健康度预检 → 正交客观靶 / 静电琥珀靶调校 → <1ms 亚毫秒零压缩 2×2 空间核 → 双档真余量与去水分七道硬门禁全平台导出。

使用示例：
  # 1. 搜索耳塞在全网 B&K 5128 / IEC 711 / Hangout 测台的覆盖情况
  python3 scripts/iem_to_hifi.py search "Moondrop Blessing 3"

  # 2. 一键同时生成【纯软件直通版】与【带 8 段硬件 EQ 协同版】（默认 <1ms 延迟 + 方案 C 零压缩空间核 + music 真余量）
  python3 scripts/iem_to_hifi.py run --iem "Moondrop Blessing 3" --out ./outputs/blessing3

  # 3. 切换纯客观原教旨 HuiHiFi DF 中性靶或 JM-1 中性靶（配合零 Crest 税空间核同样动态零压缩）
  python3 scripts/iem_to_hifi.py run --iem "My IEM" --local-fr ./huihifi_iem.json --rig 4128c --style huihifi_df_neutral --out ./outputs/my_iem
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_gates import (
    DEFAULT_LIMITER_CLIP_DB,
    compute_codesign_safe_preamp_db,
    compute_safe_preamp_db,
    run_6gate_verification,
)
from exporters import export_all_targets, slugify
from fr_fetcher import build_fallback_download_guide, fetch_iem_bundle, search_iem
from live_deploy import deploy_start, deploy_stop, deploy_switch, probe_audio_environment
from native_sovereign_eq import optimize_native_sovereign_eq
from plot_showcase import render_4k_showcase
from spatial_apex_2x2 import build_apex_2x2_spatial, default_causal_anchor_samples, synthesize_2x2_firs


def cmd_probe(_: argparse.Namespace) -> None:
    print(json.dumps(probe_audio_environment(), ensure_ascii=False, indent=2))


def cmd_deploy(args: argparse.Namespace) -> None:
    if args.action == "start":
        if not args.target:
            raise SystemExit("deploy start 需要指定 --target <CamillaDSP YAML 或 EqualizerAPO 目录/配置路径>")
        res = deploy_start(
            Path(args.target),
            playback_device=args.playback_device,
            capture_device=args.capture_device,
            samplerate=args.samplerate,
        )
    elif args.action == "switch":
        if not args.target:
            raise SystemExit("deploy switch 需要指定 --target <新 CamillaDSP YAML 路径>")
        res = deploy_switch(Path(args.target))
    elif args.action == "stop":
        res = deploy_stop()
    else:
        raise SystemExit(f"未知 deploy 动作: {args.action}")
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_search(args: argparse.Namespace) -> None:
    res = search_iem(args.query, include_extra_squig=args.all_squig, top_k=args.top_k)
    dl_count = sum(1 for h in res["hits"] if h["direct_downloadable"])
    if dl_count == 0:
        res["fallback_guide"] = build_fallback_download_guide(
            args.query, [h for h in res["hits"] if not h["direct_downloadable"]][:4]
        )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_fetch(args: argparse.Namespace) -> None:
    try:
        bundle = fetch_iem_bundle(
            args.iem,
            local_files=args.local_fr,
            rig_override=args.rig,
            include_extra_squig=args.all_squig,
            max_online_curves=args.max_curves,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)

    out_p = Path(args.out).expanduser().resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "ok": True,
        "saved_to": str(out_p),
        "iem_name": bundle["iem_name"],
        "dominant_rig": bundle["dominant_rig"],
        "curves_count": len(bundle["curves"]),
        "sources": [{"source": c["source_name"], "rig": c["rig"], "pts": c["n_raw_points"], "weight": c["weight"]} for c in bundle["curves"]],
        "hangout_index_matches": len(bundle["hangout_index_matches"]),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def cmd_run(args: argparse.Namespace) -> None:
    t0 = time.time()
    out_dir = Path(args.out).expanduser().resolve() if args.out else (Path.cwd() / "outputs" / slugify(args.iem or "custom_iem"))
    out_dir.mkdir(parents=True, exist_ok=True)

    print("==============================================================================================", flush=True)
    print(
        f"  iem=>hifi v2.2.0 Sub-ms (<1ms) · Scheme-C Zero-Crest-Tax Pipeline | "
        f"Target: {args.iem or 'Local FR'} | Style: {args.style} | Policy: {args.headroom_policy} | Edition: {args.edition}",
        flush=True,
    )
    print("==============================================================================================", flush=True)

    if args.bundle_json:
        bundle = json.loads(Path(args.bundle_json).expanduser().read_text(encoding="utf-8"))
    else:
        try:
            bundle = fetch_iem_bundle(
                args.iem,
                local_files=args.local_fr,
                rig_override=args.rig,
                include_extra_squig=args.all_squig,
                max_online_curves=args.max_curves,
            )
        except RuntimeError as exc:
            print("\n⚠️ 未能自动抓到该耳塞直连曲线，已生成 HuiHiFi / Hangout 下载与本地导入指引：\n", flush=True)
            print(str(exc), flush=True)
            raise SystemExit(2)

    iem_name = args.iem or bundle["iem_name"]
    (out_dir / "measured_fr_bundle.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  [1/5] 已加载 {len(bundle['curves'])} 条实测曲线 | 主导测台: {bundle['dominant_rig']} | 覆盖测台: {bundle['rigs_present']}", flush=True)
    for c in bundle["curves"]:
        print(f"        • {c['source_name']} ({c['rig']}) · {c['label']} · {c['n_raw_points']} pts · w={c['weight']:.2f}", flush=True)

    env_probe = probe_audio_environment()
    if str(args.samplerate) == "auto":
        fs = int(env_probe.get("recommended_samplerate_hz", 96000))
    else:
        fs = int(args.samplerate)
    cap_dev = args.capture_device or env_probe.get("blackhole_device") or "BlackHole 16ch"
    pb_dev = args.playback_device or env_probe.get("recommended_playback_device") or "External Headphones"
    backend_arg = None if args.audio_backend == "auto" else args.audio_backend

    nfft = 262_144 if fs >= 88_200 else 131_072
    taps = 16_385 if fs >= 88_200 else 8_193
    anchor = default_causal_anchor_samples(fs, args.latency_mode)
    F = np.fft.rfftfreq(nfft, 1.0 / fs)

    print(
        f"  [2/5] 耳塞健康度预检 + 正交参考靶低 Q 顺应 + 全设计集 ({int(round(args.virtual_ears * 0.6))} 耳) 掩蔽精调 "
        f"+ {args.hw_bands} 段硬件 PEQ 解耦 (style={args.style}, fs={fs} Hz)...",
        flush=True,
    )
    eq_res = optimize_native_sovereign_eq(
        bundle,
        fs=fs,
        nfft=nfft,
        style=args.style,
        n_virtual_ears=args.virtual_ears,
        hw_bands=args.hw_bands,
    )
    tm = eq_res["transients"]
    he = eq_res["holdout_ears_final"]
    diag = eq_res["iem_diagnosis"]
    hlth = eq_res["iem_health"]
    print(f"        ✓ 健康度评级: {hlth['health_grade']} | {hlth['summary_zh']}", flush=True)
    for w_msg in hlth.get("warnings", []):
        print(f"          ⚠ {w_msg}", flush=True)
    print(f"        ✓ 本征诊断标签: {', '.join(diag['adaptive_diagnosis_tags'])} | 靶向收敛 RMSE={eq_res['post_eq_target_convergence_rmse_db']:.3f}dB", flush=True)
    print(
        f"        ✓ 净余瞬态 ΔCSD={tm.get('net_excess_csd_t30_hf_us', 0):.1f}us (总 {tm['csd_t30_hf_us']}us) | GDstd={tm['overtone_gd_std_4k_16k_us']}us | "
        f"GD60={tm['gd_60hz_ms']}ms | HiSMR={he['smr_treble_8k_16k2_mean_db']:.3f}dB "
        f"| 齿音={he['true_sibilance_p95_db']:+.2f}dB | {args.hw_bands}段硬件PEQ拟合 RMSE={eq_res['hardware_peq']['standalone_rmse_db']:.3f}dB",
        flush=True,
    )

    print(f"  [3/5] 方案 C 零 Crest 税功率守恒 + Kuhn 频变头影 + <9.5 ms 快收偶极光晕 2×2 空间合成 (spatial={args.spatial})...", flush=True)
    M_LL, M_RL, M_LR, M_RR, sp_res = build_apex_2x2_spatial(
        fs=fs,
        nfft=nfft,
        spatial_mode=args.spatial,
        eq_final_F=eq_res["eq_final_F"],
    )
    print(
        f"        ✓ SideChest={sp_res['chest_180_650hz_ASW_pct']:.1f}% | SideMid={sp_res['mid_500_2000hz_ASW_pct']:.1f}% | "
        f"SideAir={sp_res['air_5k_13k5_ASW_pct']:.1f}% | Width={sp_res.get('side_stereo_width_boost_db', 0):+.2f}dB | "
        f"ΔP_0.4={sp_res.get('stereo_rho04_power_max_dev_db', 0):.3f}dB | ΔCrest={sp_res.get('spatial_crest_factor_delta_min_db', 0):+.3f}dB | "
        f"对侧串扰={sp_res.get('antipodal_t0_crosstalk_db', 0):.1f}dB | AzStd={sp_res['azimuth_13pan_ild_std_db']:.3f}dB",
        flush=True,
    )

    print(
        f"  [4/5] 合成亚毫秒因果 FIR (anchor={anchor} samples = {anchor / fs * 1000.0:.2f} ms) "
        f"并执行 `{args.headroom_policy}` 双版本去水分七道硬门禁终审...",
        flush=True,
    )
    pol = args.headroom_policy
    alt_pol = "strict" if pol == "music" else "music"

    # 方案 A：纯软件直通版
    firs_pure = synthesize_2x2_firs(eq_res["eq_pure_software_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=taps, anchor=anchor)
    preamp_pure_db, margin_pure_db = compute_safe_preamp_db(firs_pure, fs=fs, headroom_policy=pol)
    alt_pure_preamp_db, _ = compute_safe_preamp_db(firs_pure, fs=fs, headroom_policy=alt_pol)
    gate_pure = run_6gate_verification(
        firs_pure,
        preamp_pure_db,
        margin_pure_db,
        sp_res,
        tm,
        fs=fs,
        anchor=anchor,
        headroom_policy=pol,
        limiter_clip_db=DEFAULT_LIMITER_CLIP_DB,
    )
    pure_ok = gate_pure.get("all_7_gates_passed", gate_pure["all_6_gates_passed"])

    # 方案 B：带 8 段硬件 EQ 协同省余量解耦版
    firs_codesign = synthesize_2x2_firs(eq_res["eq_hw_codesign_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=taps, anchor=anchor)
    preamp_co_db, margin_co_sw_db, margin_co_tot_db, firs_co_cascade, hw_co_pregain_db = compute_codesign_safe_preamp_db(
        firs_codesign, eq_res["hardware_peq"]["_sos"], fs=fs, headroom_policy=pol
    )
    alt_co_preamp_db, _, _, _, alt_hw_pre_db = compute_codesign_safe_preamp_db(
        firs_codesign, eq_res["hardware_peq"]["_sos"], fs=fs, headroom_policy=alt_pol
    )
    eq_res["hardware_peq"]["codesign_hardware_pre_gain_db"] = hw_co_pregain_db

    gate_codesign_sw = run_6gate_verification(
        firs_codesign,
        preamp_co_db,
        margin_co_sw_db,
        sp_res,
        eq_res["transients_hw_codesign_sw"],
        fs=fs,
        anchor=anchor,
        headroom_policy=pol,
        limiter_clip_db=DEFAULT_LIMITER_CLIP_DB,
    )
    gate_codesign_cascade = run_6gate_verification(
        firs_co_cascade,
        preamp_co_db,
        min(margin_co_sw_db, margin_co_tot_db),
        sp_res,
        tm,
        fs=fs,
        anchor=anchor,
        headroom_policy=pol,
        limiter_clip_db=DEFAULT_LIMITER_CLIP_DB,
        reference_pure_firs=firs_pure,
        reference_pure_gain_offset_db=hw_co_pregain_db,
    )
    gate_codesign_cascade["software_stage_preamp_db"] = preamp_co_db
    gate_codesign_cascade["hardware_stage_pre_gain_db"] = hw_co_pregain_db
    gate_codesign_cascade["usb_headroom_saved_vs_pure_sw_db"] = round(preamp_co_db - preamp_pure_db, 2)
    gate_codesign_cascade["software_pre_hw_margin_db"] = margin_co_sw_db
    gate_codesign_cascade["software_stage_8x_dbtp"] = gate_codesign_sw["worst_adversarial_8x_dbtp"]
    gate_codesign_cascade["post_hw_dac_margin_db"] = margin_co_tot_db
    co_ok = (
        gate_codesign_cascade.get("all_7_gates_passed", gate_codesign_cascade["all_6_gates_passed"])
        and gate_codesign_sw["gates"]["gate3_holdout_8x_dbtp_and_zero_limiter_clip"]
    )

    companion_preamps = {
        f"{pol}_pure_preamp_db": preamp_pure_db,
        f"{pol}_codesign_sw_preamp_db": preamp_co_db,
        f"{pol}_codesign_hw_pregain_db": hw_co_pregain_db,
        f"{alt_pol}_pure_preamp_db": alt_pure_preamp_db,
        f"{alt_pol}_codesign_sw_preamp_db": alt_co_preamp_db,
        f"{alt_pol}_codesign_hw_pregain_db": alt_hw_pre_db,
    }

    if args.edition == "pure_software":
        all_ok = pure_ok
    elif args.edition == "hw_8band_codesign":
        all_ok = co_ok
    else:
        all_ok = pure_ok and co_ok

    print(
        f"        ✓ [方案 A · 纯软件版] 7-Gate={'ALL PASS' if pure_ok else 'WARN'} | "
        f"Latency={gate_pure['total_latency_ms']:.2f}ms | Preamp={preamp_pure_db:+.2f}dB ({alt_pol}={alt_pure_preamp_db:+.2f}dB) | "
        f"Holdout 8xTP={gate_pure['worst_adversarial_8x_dbtp']:+.2f}dBTP | Clips={gate_pure['holdout_limiter_clipped_samples']} | "
        f"IMD={gate_pure['worst_twotone_imd_dbc']:.1f}dBc",
        flush=True,
    )
    usb_diff = round(preamp_co_db - preamp_pure_db, 2)
    usb_note = f"省 {usb_diff:+.2f}dB USB余量, " if usb_diff >= 0.0 else f"硬件分担负向衰减 ({usb_diff:+.2f}dB), "
    print(
        f"        ✓ [方案 B · {args.hw_bands}段EQ协同版] 7-Gate={'ALL PASS' if co_ok else 'WARN'} | "
        f"PC SW Preamp={preamp_co_db:+.2f}dB ({usb_note}SW 8xTP={gate_codesign_sw['worst_adversarial_8x_dbtp']:+.2f}dBTP) "
        f"+ HW Pre={hw_co_pregain_db:+.2f}dB | DAC 8xTP={gate_codesign_cascade['worst_adversarial_8x_dbtp']:+.2f}dBTP | "
        f"级联重建误差={gate_codesign_cascade['written_codesign_vs_pure_max_err_db']:.3f}dB",
        flush=True,
    )

    print(f"  [5/5] 导出配置包 (edition={args.edition}) 与 4K 全景复核图...", flush=True)
    exported = export_all_targets(
        out_dir,
        iem_name=iem_name,
        style=args.style,
        fs=fs,
        firs=firs_pure,
        preamp_db=preamp_pure_db,
        hw_peq=eq_res["hardware_peq"],
        firs_hw_codesign=firs_codesign,
        preamp_hw_codesign_db=preamp_co_db,
        hw_codesign_pregain_db=hw_co_pregain_db,
        edition=args.edition,
        capture_device=cap_dev,
        playback_device=pb_dev,
        audio_backend=backend_arg,
        headroom_policy=pol,
        limiter_clip_db=DEFAULT_LIMITER_CLIP_DB,
        companion_preamps=companion_preamps,
        latency_ms=gate_pure["total_latency_ms"],
    )
    png_path = render_4k_showcase(
        out_dir / f"{slugify(iem_name)}_{args.style}_4k_showcase.png",
        iem_name=iem_name,
        style=args.style,
        bundle=bundle,
        eq_res=eq_res,
        sp_res=sp_res,
        gate_res=gate_pure if args.edition != "hw_8band_codesign" else gate_codesign_cascade,
        F=F,
        gate_res_codesign=gate_codesign_cascade if args.edition == "both" else None,
    )

    primary_gates = gate_pure if args.edition != "hw_8band_codesign" else gate_codesign_cascade
    audit_obj: dict[str, Any] = {
        "tool": "iem=>hifi (iem-to-hifi v2.2.0 Sub-ms Causal · Scheme-C Zero-Crest-Tax 2x2 Headstage · Dual-Policy Tight-Headroom Verifier)",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.time() - t0, 2),
        "iem_name": iem_name,
        "style": args.style,
        "spatial_mode": args.spatial,
        "edition_mode": args.edition,
        "headroom_policy": pol,
        "latency_mode": args.latency_mode,
        "sample_rate_hz": fs,
        "companion_headroom_preamps_db": companion_preamps,
        "dominant_rig": bundle["dominant_rig"],
        "rigs_present": bundle["rigs_present"],
        "curves_used": [
            {"source": c["source_name"], "rig": c["rig"], "label": c["label"], "weight": c["weight"], "url_or_path": c["url_or_path"]}
            for c in bundle["curves"]
        ],
        "hangout_index_matches": bundle["hangout_index_matches"],
        "iem_health": hlth,
        "iem_diagnosis": diag,
        "design_virtual_ears_used": eq_res["design_virtual_ears_used"],
        "holdout_virtual_ears_used": eq_res["holdout_virtual_ears_used"],
        "post_eq_target_convergence_rmse_db": eq_res["post_eq_target_convergence_rmse_db"],
        "eq_iteration_trace": eq_res["iteration_trace"],
        "eq_transients": tm,
        "eq_transients_hw_codesign_sw": eq_res["transients_hw_codesign_sw"],
        "holdout_ears_raw_iem": eq_res["holdout_ears_raw_iem"],
        "holdout_ears_final": he,
        "spatial_2x2": sp_res,
        "verification_6gates": primary_gates,
        "verification_7gates_pure_software": gate_pure,
        "verification_7gates_hw_codesign_sw_stage": gate_codesign_sw,
        "verification_7gates_hw_codesign_cascade": gate_codesign_cascade,
        "hardware_peq": {k: v for k, v in eq_res["hardware_peq"].items() if not k.startswith("_")},
        "exported_files": {**exported, "showcase_4k_png": str(png_path)},
    }
    audit_p = out_dir / "iem_to_hifi_full_audit.json"
    audit_p.write_text(json.dumps(audit_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n✅ iem=>hifi v2.2.0 全链路调校与去水分双版本七道硬门禁完成！(耗时 {time.time() - t0:.1f}s)", flush=True)
    print(f"   • 双版本选择指南 : {exported['choose_edition_guide_md']}", flush=True)
    print(f"   • 完整审计报告   : {audit_p}", flush=True)
    print(f"   • 4K 复核全景图  : {png_path}", flush=True)
    if "pure_software" in exported["editions"]:
        ps = exported["editions"]["pure_software"]
        print(f"   • [纯软件版] CamillaDSP   : {ps['camilladsp_yaml']}", flush=True)
        print(f"   • [纯软件版] EqualizerAPO : {ps['equalizer_apo_config']}", flush=True)
    if "hw_8band_codesign" in exported["editions"]:
        hc = exported["editions"]["hw_8band_codesign"]
        print(f"   • [8段EQ协同版] 硬件8段表 : {hc['hardware_peq_txt']}", flush=True)
        print(f"   • [8段EQ协同版] CamillaDSP: {hc['camilladsp_yaml']}", flush=True)
        print(f"   • [8段EQ协同版] E-APO     : {hc['equalizer_apo_config']}", flush=True)
    if not all_ok:
        print("⚠️ 注意：有门禁项未全部通过，请检查审计 JSON 详情！", file=sys.stderr)
        raise SystemExit(1)


def main() -> None:
    p = argparse.ArgumentParser(description="iem=>hifi v2.2.0: 任意健康 IEM <1ms 亚毫秒零压缩空间 × 正交参考靶双模式调校引擎")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("probe", help="自动体检当前 Mac/Windows/Linux 耳机接口、支持采样率与 DSP 依赖状态")

    pd = sub.add_parser("deploy", help="一键零障碍加载上线 / 零中断秒切干声对比 / 安全停机恢复默认输出")
    pd.add_argument("action", choices=["start", "switch", "stop"], help="start 启动上线 | switch 零中断秒切 | stop 安全停机恢复原设备")
    pd.add_argument("--target", default=None, help="CamillaDSP YAML 路径 (macOS) 或 EqualizerAPO 输出目录/配置路径 (Windows)")
    pd.add_argument("--capture-device", default=None)
    pd.add_argument("--playback-device", default=None)
    pd.add_argument("--samplerate", type=int, choices=[48000, 96000], default=96000)

    ps = sub.add_parser("search", help="并发检索耳塞在 B&K 5128 / IEC 711 / Hangout 库的覆盖情况")
    ps.add_argument("query", help="耳塞型号，如 'EPZ P50'、'Moondrop Blessing 3'、'Sennheiser IE 600'")
    ps.add_argument("--all-squig", action="store_true", help="扩展扫描 Squiglink 全网 125+ 评测站")
    ps.add_argument("--top-k", type=int, default=20)

    pf = sub.add_parser("fetch", help="拉取并融合多源实测频响（或解析本地 HuiHiFi/Hangout/REW 文件）")
    pf.add_argument("--iem", default=None, help="耳塞型号（可与 --local-fr 同时使用以多源融合）")
    pf.add_argument("--local-fr", action="append", default=None, help="本地频响文件路径（支持多次传入：HuiHiFi .json / Hangout .txt / .csv）")
    pf.add_argument("--rig", choices=["5128", "711", "4128c", "gras"], default=None, help="手动指定本地文件测台类型")
    pf.add_argument("--all-squig", action="store_true")
    pf.add_argument("--max-curves", type=int, default=8)
    pf.add_argument("--out", required=True, help="输出曲线包 JSON 路径")

    pr = sub.add_parser("run", help="端到端全自动：检索/导入曲线 → 健康度预检 → 正交靶向调校 → <1ms 零压缩空间与双版本七门禁导出")
    pr.add_argument("--iem", default=None, help="耳塞型号名")
    pr.add_argument("--local-fr", action="append", default=None, help="本地频响文件（HuiHiFi .json/.txt 或 Hangout .txt/.csv，支持多次传入）")
    pr.add_argument("--bundle-json", default=None, help="直接复用 fetch 子命令生成的曲线包 JSON")
    pr.add_argument("--rig", choices=["5128", "711", "4128c", "gras"], default=None, help="手动指定本地文件测台类型 (4128c=HuiHiFi, 5128/711=Hangout/Squiglink)")
    pr.add_argument(
        "--style",
        choices=["velvet_amber_estat", "huihifi_df_neutral", "jm1_neutral", "apex_tactile", "apex_neutral", "apex_warm"],
        default="velvet_amber_estat",
        help="目标音色风格（默认 velvet_amber_estat 旗舰琥珀静电靶；可选纯客观 huihifi_df_neutral / jm1_neutral 正交并列）",
    )
    pr.add_argument(
        "--spatial",
        choices=["velvet_amber_headstage", "apex_full", "apex_studio", "bypass_eq_only"],
        default="velvet_amber_headstage",
        help="2×2 空间声场档位（默认 velvet_amber_headstage：方案 C 零 Crest 税功率守恒 + Kuhn 频变头影 + 2.25-9ms 偶极光晕）",
    )
    pr.add_argument(
        "--edition",
        "--deploy-mode",
        dest="edition",
        choices=["both", "pure_software", "hw_8band_codesign"],
        default="both",
        help="输出版本模式：both 同时输出纯软件版与带8段硬件EQ协同版供用户自选 (默认)",
    )
    pr.add_argument(
        "--headroom-policy",
        choices=["music", "strict"],
        default="music",
        help="真峰值余量策略：music (默认，防御 20-20kHz 0dBFS 正弦扫频与 +1.0 dBTP 暴力母带，再释放 ~3 dB 真实响度) | strict (防御未限带 0dBFS 数学方波/PRBS)",
    )
    pr.add_argument(
        "--latency-mode",
        choices=["ultra_low", "legacy_21ms"],
        default="ultra_low",
        help="因果锚点延迟模式：ultra_low (默认 0.67 ms < 1 ms 音画零延迟) | legacy_21ms (旧版 21.3 ms 锚点)",
    )
    pr.add_argument(
        "--audio-backend",
        choices=["auto", "CoreAudio", "Wasapi", "Alsa"],
        default="auto",
        help="导出 CamillaDSP YAML 的音频后端类型（默认 auto 按宿主 OS 自动匹配 CoreAudio/Wasapi/Alsa）",
    )
    pr.add_argument("--samplerate", choices=["auto", "48000", "96000"], default="auto", help="目标采样率（默认 auto）")
    pr.add_argument("--virtual-ears", type=int, default=5000, help="耳蜗非对称掩蔽模拟人耳数量（默认 5000）")
    pr.add_argument("--hw-bands", type=int, choices=[8, 10], default=8, help="硬件超低 Q PEQ 段数（默认 8 段）")
    pr.add_argument("--all-squig", action="store_true", help="扩展扫描 Squiglink 全网 125+ 评测站")
    pr.add_argument("--max-curves", type=int, default=8)
    pr.add_argument("--capture-device", default=None, help="CamillaDSP 录音虚拟声卡名（留空则自动探测）")
    pr.add_argument("--playback-device", default=None, help="CamillaDSP 播放输出设备名（留空则自动探测当前耳机）")
    pr.add_argument("--out", default=None, help="输出目录（默认 ./outputs/<iem_slug>）")

    args = p.parse_args()
    if args.cmd == "probe":
        cmd_probe(args)
    elif args.cmd == "deploy":
        cmd_deploy(args)
    elif args.cmd == "search":
        cmd_search(args)
    elif args.cmd == "fetch":
        cmd_fetch(args)
    elif args.cmd == "run":
        cmd_run(args)


if __name__ == "__main__":
    main()
