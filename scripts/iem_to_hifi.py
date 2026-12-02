#!/usr/bin/env python3
"""iem=>hifi 统一命令行入口：任意 IEM 频响检索 → 原生顺应低 Q 瞬态优化 → ZeroDelay-Orthogonal 2×2 大耳激光锁芯声场 → 七道硬门禁 → 全平台导出。

使用示例：
  # 1. 搜索耳塞在全网 5128 / 711 / Hangout 测台的覆盖情况
  python3 scripts/iem_to_hifi.py search "Moondrop Blessing 3"

  # 2. 全自动一键跑完：拉取曲线 → 优化 → ZeroDelay-Orthogonal 2×2 声场 → 七门禁 → 导出全平台文件与 4K 复核图
  python3 scripts/iem_to_hifi.py run --iem "Moondrop Blessing 3" --out ./outputs/blessing3

  # 3. 冷门/新款耳塞或优先使用 HuiHiFi / Hangout 手动下载文件兜底导入
  python3 scripts/iem_to_hifi.py run --iem "My Custom IEM" --local-fr ./my_fr.txt --rig 5128 --out ./outputs/custom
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

# 允许直接作为脚本或包导入运行
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_gates import compute_safe_preamp_db, run_6gate_verification
from exporters import export_all_targets, slugify
from fr_fetcher import build_fallback_download_guide, fetch_iem_bundle, search_iem
from live_deploy import deploy_start, deploy_stop, deploy_switch, probe_audio_environment
from native_sovereign_eq import optimize_native_sovereign_eq
from plot_showcase import render_4k_showcase
from spatial_apex_2x2 import build_apex_2x2_spatial, synthesize_2x2_firs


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

    print("========================================================================================", flush=True)
    print(f"  iem=>hifi Universal Native-Sovereign × 2×2 Headstage Pipeline | Target: {args.iem or 'Local FR'}", flush=True)
    print("========================================================================================", flush=True)

    # 1. 四级合规频响获取（若自动检索无果，输出清晰兜底网址与 --local-fr 指引并退出码 2）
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
            print("\n⚠️ 未能自动抓到该耳塞直连曲线，已生成人工下载 / 本地上传兜底指引：\n", flush=True)
            print(str(exc), flush=True)
            raise SystemExit(2)

    iem_name = args.iem or bundle["iem_name"]
    (out_dir / "measured_fr_bundle.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  [1/5] 已加载 {len(bundle['curves'])} 条实测曲线 | 主导测台: {bundle['dominant_rig']} | 覆盖测台: {bundle['rigs_present']}", flush=True)
    for c in bundle["curves"]:
        print(f"        • {c['source_name']} ({c['rig']}) · {c['label']} · {c['n_raw_points']} pts · w={c['weight']:.2f}", flush=True)

    # 2. 自动贴合本机音频设置（samplerate / capture / playback），并执行六维本征诊断 + 原生顺应迭代优化
    env_probe = probe_audio_environment()
    if str(args.samplerate) == "auto":
        fs = int(env_probe.get("recommended_samplerate_hz", 96000))
    else:
        fs = int(args.samplerate)
    cap_dev = args.capture_device or env_probe.get("blackhole_device") or "BlackHole 16ch"
    pb_dev = args.playback_device or env_probe.get("recommended_playback_device") or "External Headphones"

    nfft = 262_144 if fs >= 88_200 else 131_072
    taps = 16_385 if fs >= 88_200 else 8_193
    anchor = 2048 if fs >= 88_200 else 1024
    F = np.fft.rfftfreq(nfft, 1.0 / fs)

    print(f"  [2/5] 六维声学诊断 + 原生顺应低 Q 迭代 + {args.virtual_ears} 模拟耳道耳蜗掩蔽精调 (style={args.style}, fs={fs} Hz, dev={pb_dev})...", flush=True)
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
    print(f"        ✓ 本征诊断标签: {', '.join(diag['adaptive_diagnosis_tags'])}", flush=True)
    print(
        f"        ✓ 静电瞬态 CSD={tm['csd_t30_hf_us']}us | GDstd={tm['overtone_gd_std_4k_16k_us']}us | "
        f"GD60={tm['gd_60hz_ms']}ms | GD221={tm['gd_221hz_ms']}ms | HiSMR={he['smr_treble_8k_16k2_mean_db']:.3f}dB "
        f"(P10:{he['smr_treble_8k_16k2_p10_db']:.3f}) | 齿音={he['true_sibilance_p95_db']:+.2f}dB | "
        f"HW{args.hw_bands} RMSE={eq_res['hardware_peq']['standalone_rmse_db']:.3f}dB",
        flush=True,
    )

    # 3. 纯数学 MirrorLock Side-Orthogonal 2×2 大耳三维声场（中置逐音符 0.000 dB 零偏 × 侧场独立正交三维扩展）
    print(f"  [3/5] MirrorLock Side-Orthogonal 0.000 dB 零偏 2×2 声场合成 (spatial={args.spatial})...", flush=True)
    M_LL, M_RL, M_LR, M_RR, sp_res = build_apex_2x2_spatial(
        fs=fs,
        nfft=nfft,
        spatial_mode=args.spatial,
        eq_final_F=eq_res["eq_final_F"],
    )
    print(
        f"        ✓ SideChest={sp_res['chest_180_650hz_ASW_pct']:.1f}% | SideMid={sp_res['mid_500_2000hz_ASW_pct']:.1f}% | "
        f"SideAir={sp_res['air_5k_13k5_ASW_pct']:.1f}% | Width={sp_res.get('side_stereo_width_boost_db', 0):+.2f}dB | "
        f"VCore={sp_res['vocal_core_1k_3k6_IACC']:.4f} | AzStd={sp_res['azimuth_13pan_ild_std_db']:.3f}dB | "
        f"中置滑窗/逐音符/哈斯={sp_res.get('center_100_16k_sliding_1_6oct_max_db', 0):.4f}/{sp_res.get('center_130_3k6_per_note_1_24oct_max_db', 0):.4f}/{sp_res.get('center_vocal_haas_0_20ms_max_db', 0):.4f}dB",
        flush=True,
    )

    # 4. 合成 2×2 64-bit 时域 FIR + 七道确定性硬门禁验收（含 Gate-7 宽带齐步瞬态防全通退化硬锁）
    print("  [4/5] 合成 2×2 卷积核并执行七道确定性硬门禁终审 (含 6 类 0 dBFS 对抗方波 8× 真峰值 + IMD + Gate-7 齐步瞬态)...", flush=True)
    firs = synthesize_2x2_firs(eq_res["eq_final_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=taps, anchor=anchor)
    preamp_db, margin_db = compute_safe_preamp_db(firs, min_margin_db=1.50)
    gate_res = run_6gate_verification(firs, preamp_db, margin_db, sp_res, tm, fs=fs, anchor=anchor)
    all_ok = gate_res.get("all_7_gates_passed", gate_res["all_6_gates_passed"])
    print(
        f"        ✓ 7-Gate={'ALL PASS' if all_ok else 'WARN'} | "
        f"Preamp={preamp_db:+.2f}dB (Margin +{margin_db:.2f}dB) | 8xTP={gate_res['worst_adversarial_8x_dbtp']:+.2f}dBTP | "
        f"前振铃={gate_res['e2e_prepeak_0p5ms_db']:.1f}dB | IMD={gate_res['worst_twotone_imd_dbc']:.1f}dBc | "
        f"写盘 250–16k maxILD={gate_res['written_fir_max_250_16k_ild_db']:.3f}dB | "
        f"E02={gate_res.get('written_fir_e02_direct_pct', 0):.2f}% | "
        f"200–1k起音={gate_res.get('written_fir_body_200_1k_lag_L_ms', 0):.2f}/{gate_res.get('written_fir_body_200_1k_lag_R_ms', 0):.2f}ms | "
        f"双频分裂={gate_res.get('written_fir_vocal_240_4500_lr_split_ms', 0):.3f}ms",
        flush=True,
    )

    # 5. 全平台导出 + 4K 帕累托全景复核图 + 完整审计 JSON
    print("  [5/5] 导出全平台配置（CamillaDSP / EqualizerAPO / 通用超低 Q 硬件 PEQ）与 4K 复核图...", flush=True)
    exported = export_all_targets(
        out_dir,
        iem_name=iem_name,
        style=args.style,
        fs=fs,
        firs=firs,
        preamp_db=preamp_db,
        hw_peq=eq_res["hardware_peq"],
        capture_device=cap_dev,
        playback_device=pb_dev,
    )
    png_path = render_4k_showcase(
        out_dir / f"{slugify(iem_name)}_{args.style}_4k_showcase.png",
        iem_name=iem_name,
        style=args.style,
        bundle=bundle,
        eq_res=eq_res,
        sp_res=sp_res,
        gate_res=gate_res,
        F=F,
    )

    audit_obj: dict[str, Any] = {
        "tool": "iem=>hifi (iem-to-hifi v1.3.0 MirrorLock Side-Orthogonal)",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.time() - t0, 2),
        "iem_name": iem_name,
        "style": args.style,
        "spatial_mode": args.spatial,
        "sample_rate_hz": fs,
        "dominant_rig": bundle["dominant_rig"],
        "rigs_present": bundle["rigs_present"],
        "curves_used": [
            {"source": c["source_name"], "rig": c["rig"], "label": c["label"], "weight": c["weight"], "url_or_path": c["url_or_path"]}
            for c in bundle["curves"]
        ],
        "hangout_index_matches": bundle["hangout_index_matches"],
        "iem_diagnosis": eq_res["iem_diagnosis"],
        "eq_iteration_trace": eq_res["iteration_trace"],
        "eq_transients": tm,
        "holdout_ears_raw_iem": eq_res["holdout_ears_raw_iem"],
        "holdout_ears_final": he,
        "spatial_2x2": sp_res,
        "verification_6gates": gate_res,
        "hardware_peq": {k: v for k, v in eq_res["hardware_peq"].items() if not k.startswith("_")},
        "exported_files": {**exported, "showcase_4k_png": str(png_path)},
    }
    audit_p = out_dir / "iem_to_hifi_full_audit.json"
    audit_p.write_text(json.dumps(audit_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n✅ iem=>hifi v1.3.0 MirrorLock 全链路调教与七道硬门禁完成！(耗时 {time.time() - t0:.1f}s)", flush=True)
    print(f"   • 完整审计报告 : {audit_p}", flush=True)
    print(f"   • 4K 复核全景图: {png_path}", flush=True)
    print(f"   • CamillaDSP   : {exported['camilladsp_yaml']}", flush=True)
    print(f"   • EqualizerAPO : {exported['equalizer_apo_config']}", flush=True)
    print(f"   • 硬件 PEQ TXT : {exported['hardware_peq_txt']}", flush=True)
    if not all_ok:
        print("⚠️ 注意：有门禁项未全部通过，请检查审计 JSON 中 verification_6gates.gates 详情！", file=sys.stderr)
        raise SystemExit(1)


def main() -> None:
    p = argparse.ArgumentParser(description="iem=>hifi: 任意 IEM 原生顺应 × 2×2 大耳三维声场极限调教引擎")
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
    pf.add_argument("--local-fr", action="append", default=None, help="本地频响文件路径（支持多次传入：.txt / .csv / HuiHiFi .json）")
    pf.add_argument("--rig", choices=["5128", "711", "4128c", "gras"], default=None, help="手动指定本地文件测台类型")
    pf.add_argument("--all-squig", action="store_true")
    pf.add_argument("--max-curves", type=int, default=8)
    pf.add_argument("--out", required=True, help="输出曲线包 JSON 路径")

    pr = sub.add_parser("run", help="端到端全自动：本机音频体检 → 检索/导入曲线 → 六维诊断自适应迭代 → 2×2 声场爬坡 → 六门禁 → 全平台导出")
    pr.add_argument("--iem", default=None, help="耳塞型号名")
    pr.add_argument("--local-fr", action="append", default=None, help="本地频响文件（.txt / .csv / HuiHiFi .json，支持多次传入）")
    pr.add_argument("--bundle-json", default=None, help="直接复用 fetch 子命令生成的曲线包 JSON")
    pr.add_argument("--rig", choices=["5128", "711", "4128c", "gras"], default=None, help="手动指定本地文件测台类型")
    pr.add_argument("--style", choices=["apex_tactile", "apex_neutral", "apex_warm"], default="apex_tactile", help="目标风格（默认 apex_tactile：扑面极速低频×真实口型×静电高频）")
    pr.add_argument("--spatial", choices=["apex_full", "apex_studio", "bypass_eq_only"], default="apex_full", help="2×2 空间声场档位（默认 apex_full 满血大耳三维体积）")
    pr.add_argument("--samplerate", choices=["auto", "48000", "96000"], default="auto", help="目标采样率（默认 auto：自动适配本机已插耳机接口采样率）")
    pr.add_argument("--virtual-ears", type=int, default=5000, help="耳蜗非对称掩蔽模拟人耳数量（默认 5000）")
    pr.add_argument("--hw-bands", type=int, choices=[8, 10], default=8, help="硬件超低 Q PEQ 段数（8 适配水解3/FreeDSP，10 适配 Qudelix/Poweramp）")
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
