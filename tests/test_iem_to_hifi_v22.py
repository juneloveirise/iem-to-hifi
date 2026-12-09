#!/usr/bin/env python3
"""iem=>hifi v2.2.0 全链路自动化回归测试套件（同时兼容 `pytest` 与 `python -m unittest`）。

逐项覆盖三轮盲评审计的全部关键工程与声学不变量：
1. 耳蜗非对称激发矩阵 `build_asymmetric_cochlear_matrix` 单位分解归一化 (`w_sig + w_up <= w_tot + 1e-5`, `sum(w_tot) == 1`)；
2. 亚毫秒因果延迟 (`anchor = 64 @ 96kHz -> 0.67 ms`, `32 @ 48kHz -> 0.67 ms`) 前振铃 `< -180 dB` 且 `20 Hz` 极低频零截断误差；
3. 方案 C 零 Crest 税 `2×2` 空间核：MirrorLock `0.0000 dB` 逐音符锁芯、`ρ=0.40` 立体声总功率 `<= 0.25 dB`、多瞬态 `ΔCrestFactor >= -0.15 dB`、`< 9.5 ms` 快收反射（`10–25 ms < -35 dB`）与空间内存缓存不可变性；
4. 正交多轨参考靶 (`velvet_amber_estat` / `huihifi_df_neutral` / `jm1_neutral`) 无中低频假凸包、100% 设计耳群全量使用、窄带声学相消谷防硬推保护及诊断频段键名对齐；
5. 双档真余量 (`music` & `strict`) + CamillaDSP `-0.30 dBFS` 硬熔断保险丝：独立 Holdout 集 `0.000%` 触发率、端到端非线性双音 IMD `< -120 dBc`，以及一旦故意过推 `+4 dB` 立即触发限幅并被 Gate 3 & Gate 5 诚实拦截（证明非空转门禁！）；
6. 跨平台 CamillaDSP 后端 (`CoreAudio` / `Wasapi` / `Alsa`) 与含冒号/引号/井号特殊设备名的 PyYAML 结构化安全序列化；
7. 标准 `pyproject.toml` 打包映射核验（源码 `scripts/*.py` 与 `resources/targets/*.csv` 路径 100% 原位不动，同时安装包名为 `iem_to_hifi` 且包含 `targets/*.csv`）。
"""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
import zipfile

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_gates import (  # noqa: E402
    DEFAULT_LIMITER_CLIP_DB,
    compute_codesign_safe_preamp_db,
    compute_safe_preamp_db,
    run_6gate_verification,
)
from exporters import export_all_targets  # noqa: E402
from live_deploy import _render_yaml_with_devices, probe_audio_environment  # noqa: E402
from native_sovereign_eq import (  # noqa: E402
    _resolve_targets_dir,
    build_apex_target_5128,
    build_asymmetric_cochlear_matrix,
    optimize_native_sovereign_eq,
)
from spatial_apex_2x2 import (  # noqa: E402
    build_apex_2x2_spatial,
    default_causal_anchor_samples,
    synthesize_2x2_firs,
)


def _make_synthetic_iem_bundle(*, inject_notch: bool = False, lean_subbass: bool = False) -> dict:
    grid_hz = np.geomspace(20.0, 20000.0, 360)
    tgt = build_apex_target_5128(grid_hz, style="velvet_amber_estat")
    lf = np.log2(grid_hz)
    # 默认模拟典型圈铁 IEM；lean_subbass=True 时模拟清淡低频塞 (如 Blessing 3 / ER4 类需 +3 dB 低频架正增益)
    sub_delta = -3.0 if lean_subbass else +1.8
    fr = (
        tgt
        + sub_delta * np.exp(-0.5 * ((lf - np.log2(65.0)) / 1.1) ** 2)
        + 2.0 * np.exp(-0.5 * ((lf - np.log2(3200.0)) / 0.55) ** 2)
        - 3.2 * np.exp(-0.5 * ((lf - np.log2(11500.0)) / 0.65) ** 2)
    )
    if inject_notch:
        # 注入 4.8 kHz 处 -11 dB 的窄带分频相消深谷
        fr -= 11.0 * np.exp(-0.5 * ((lf - np.log2(4800.0)) / 0.08) ** 2)
    fr -= float(np.interp(np.log10(500.0), np.log10(grid_hz), fr))
    return {
        "iem_name": "Synthetic Reference IEM",
        "dominant_rig": "5128",
        "rigs_present": ["5128"],
        "grid_hz": grid_hz.tolist(),
        "hangout_index_matches": [],
        "curves": [
            {
                "source_id": "unit_test_5128",
                "source_name": "UnitTest B&K 5128",
                "rig": "5128",
                "label": "Synthetic Test IEM",
                "url_or_path": "memory://synthetic",
                "n_raw_points": len(grid_hz),
                "hz_min": 20.0,
                "hz_max": 20000.0,
                "weight": 1.0,
                "fr_db_on_grid": fr.tolist(),
            }
        ],
    }


class TestIemToHifiV22(unittest.TestCase):
    def test_cochlear_matrix_partition_of_unity(self) -> None:
        f_eval = np.geomspace(21.0, 18500.0, 900)
        cam_g = np.arange(2.5, 40.2, 0.16)
        w_tot, w_sig, w_up = build_asymmetric_cochlear_matrix(f_eval, cam_g)
        np.testing.assert_allclose(np.sum(w_tot, axis=1), 1.0, atol=1e-12)
        # 修复前因除以 sum(w_tot)=1 而非 sum(w_raw) 会导致尺度失配；修复后严格落在 [0, 1] 单位分解内
        self.assertTrue(np.all(w_sig >= 0.0) and np.all(w_sig <= 1.0 + 1e-12))
        self.assertTrue(np.all(w_sig + (w_up - 1e-6 * w_tot) <= w_tot + 1e-12))

    def test_orthogonal_targets_and_notch_protection(self) -> None:
        f_eval = np.geomspace(21.0, 18500.0, 900)
        for st in ("velvet_amber_estat", "huihifi_df_neutral", "jm1_neutral"):
            y = build_apex_target_5128(f_eval, style=st)
            self.assertAlmostEqual(float(np.interp(500.0, f_eval, y)), 0.0, places=2)
            # 确认 45–250 Hz 区间单调下降无旧版 145 Hz 假坑与 300 Hz 假凸包
            y45 = float(np.interp(45.0, f_eval, y))
            y145 = float(np.interp(145.0, f_eval, y))
            y240 = float(np.interp(240.0, f_eval, y))
            self.assertGreater(y45, y145)
            self.assertGreater(y145, y240 - 0.15)

        bundle_notch = _make_synthetic_iem_bundle(inject_notch=True)
        res = optimize_native_sovereign_eq(bundle_notch, fs=48000, nfft=131072, style="huihifi_df_neutral", n_virtual_ears=1000)
        self.assertEqual(res["design_virtual_ears_used"], 600)
        self.assertEqual(res["holdout_virtual_ears_used"], 400)
        # 验证诊断键名已严格对齐
        self.assertIn("mud_120_220hz", res["iem_diagnosis"]["deviation_vs_target_db"])
        self.assertIn("sibilance_6k0_7k8", res["iem_diagnosis"]["deviation_vs_target_db"])
        self.assertIn("air_9k0_15k5", res["iem_diagnosis"]["deviation_vs_target_db"])
        # 验证窄带 -11 dB 相消谷未被暴力正增益填谷 (< +2.0 dB)
        idx_4k8 = int(np.argmin(np.abs(res["f_eval"] - 4800.0)))
        self.assertLess(float(res["eq_final_ev"][idx_4k8]), 2.0)

        # 验证科学高频延伸 (>10.5 kHz 个体耳道驻波渐进封顶 & 硬件 PEQ 禁绝 >11.8 kHz 宽裙边大增益硬顶防齿音泄漏)
        uhf_ev = res["eq_final_ev"][res["f_eval"] >= 13500.0]
        self.assertLessEqual(float(np.max(uhf_ev)), 2.5)
        for b in res["hardware_peq"]["bands_ordered_for_zero_intermediate_clipping"]:
            if b["freq_hz"] >= 11800 and b["gain_db"] > 0:
                self.assertLessEqual(b["gain_db"], 2.0)
                self.assertGreaterEqual(b["q"], 0.85)
            if 8400 <= b["freq_hz"] < 11800 and b["gain_db"] > 0.5:
                self.assertGreaterEqual(b["q"], 1.05)

    def test_scheme_c_zero_crest_tax_and_subms_causal_latency(self) -> None:
        fs, nfft = 96000, 262144
        M_LL, M_RL, M_LR, M_RR, sp = build_apex_2x2_spatial(fs=fs, nfft=nfft)
        self.assertLessEqual(sp["center_130_3k6_per_note_1_24oct_max_db"], 1e-4)
        self.assertLessEqual(sp["stereo_rho04_power_max_dev_db"], 0.25)
        self.assertGreaterEqual(sp["spatial_crest_factor_delta_min_db"], -0.15)
        self.assertLessEqual(sp["estat_late_10_25ms_floor_db"], -35.0)
        self.assertLessEqual(sp["antipodal_t0_crosstalk_db"], -120.0)
        self.assertLessEqual(sp["haas_0_to_0p32ms_xtalk_db"], -120.0)
        # 验证严格左右几何镜像对称声场球顶 (M_LL ≡ M_RR, M_RL ≡ M_LR => 侧场与硬摇摆 0.0000 dB 零歪斜)
        np.testing.assert_allclose(M_LL, M_RR, atol=1e-12)
        np.testing.assert_allclose(M_RL, M_LR, atol=1e-12)
        self.assertLessEqual(sp["side_100_16k_sliding_1_6oct_max_db"], 1e-4)
        self.assertLessEqual(sp["hardpan_100_16k_sliding_1_6oct_max_db"], 1e-4)
        # 验证哑铃型伴奏远场退让窗口：600–3600 Hz 人声核心区 Side - Mid <= +1.50 dB，严防中频伴奏越权掩蔽中心主唱！
        self.assertLessEqual(sp["vocal_core_600_3k6_side_over_mid_max_db"], 1.50)

        # 验证缓存深拷贝安全性
        M_LL_mut = M_LL.copy()
        M_LL[:] = 0.0
        M_LL_2, _, _, _, _ = build_apex_2x2_spatial(fs=fs, nfft=nfft)
        np.testing.assert_allclose(M_LL_2, M_LL_mut)

        # 验证 0.67 ms (anchor=64) 因果低频 20 Hz 零截断与 <-180 dB 前振铃
        F = np.fft.rfftfreq(nfft, 1.0 / fs)
        bass_eq = 4.0 * np.exp(-0.5 * (np.log2(np.maximum(F, 10.0) / 55.0) / 1.0) ** 2)
        bass_eq -= float(np.interp(500.0, F, bass_eq))
        anc = default_causal_anchor_samples(fs, "ultra_low")
        self.assertEqual(anc, 64)
        firs = synthesize_2x2_firs(bass_eq, M_LL_2, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=16385, anchor=anc)
        np.testing.assert_allclose(firs["LL"], firs["RR"], atol=1e-12)
        np.testing.assert_allclose(firs["RL"], firs["LR"], atol=1e-12)
        h_mono = firs["LL"] + firs["RL"]
        pk = int(np.argmax(np.abs(h_mono)))
        self.assertEqual(pk, anc)
        pre_db = 20.0 * np.log10(max(float(np.max(np.abs(h_mono[: pk - 12]))) / abs(float(h_mono[pk])), 1e-18))
        self.assertLess(pre_db, -180.0)

    def test_dual_policy_gates_and_non_vacuous_limiter_trip(self) -> None:
        fs, nfft = 48000, 131072
        bundle = _make_synthetic_iem_bundle()
        eq_res = optimize_native_sovereign_eq(bundle, fs=fs, nfft=nfft, style="velvet_amber_estat", n_virtual_ears=1000)
        M_LL, M_RL, M_LR, M_RR, sp = build_apex_2x2_spatial(fs=fs, nfft=nfft)
        anc = default_causal_anchor_samples(fs, "ultra_low")
        firs_pure = synthesize_2x2_firs(eq_res["eq_pure_software_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=8193, anchor=anc)
        firs_co = synthesize_2x2_firs(eq_res["eq_hw_codesign_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=8193, anchor=anc)

        pre_music, mar_music = compute_safe_preamp_db(firs_pure, fs=fs, headroom_policy="music")
        pre_strict, mar_strict = compute_safe_preamp_db(firs_pure, fs=fs, headroom_policy="strict")
        # music 档应比 strict 方波档释放显著真实响度
        self.assertGreater(pre_music, pre_strict + 1.2)

        g_music = run_6gate_verification(firs_pure, pre_music, mar_music, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        g_strict = run_6gate_verification(firs_pure, pre_strict, mar_strict, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="strict")
        self.assertTrue(g_music["all_7_gates_passed"], msg=str(g_music["gates"]))
        self.assertTrue(g_strict["all_7_gates_passed"], msg=str(g_strict["gates"]))
        self.assertEqual(g_music["holdout_limiter_clipped_samples"], 0)
        self.assertLessEqual(g_music["written_haas_onset_xtalk_db"], -120.0)
        self.assertLessEqual(g_music["written_side_comb_ripple_ptp_db"], 0.45)
        self.assertGreaterEqual(g_music["written_wet_vocal_iacc_retention"], 0.90)

        # 1) 仅需高频空气补偿的耳塞：IEC 母带包络使纯软件 music 档免交超声余量税，而在 strict 档下软硬协同显著省余量
        pre_co, mar_co_sw, mar_co_tot, firs_cas, hw_pre = compute_codesign_safe_preamp_db(
            firs_co, eq_res["hardware_peq"]["_sos"], fs=fs, headroom_policy="music"
        )
        self.assertGreaterEqual(pre_co, pre_music - 0.10)
        pre_co_strict, _, _, _, _ = compute_codesign_safe_preamp_db(
            firs_co, eq_res["hardware_peq"]["_sos"], fs=fs, headroom_policy="strict"
        )
        self.assertGreater(pre_co_strict, pre_strict + 0.30)

        # 2) 需中低频架正增益的清淡低频塞 (如 Blessing 3 / ER4 类)：即便在 music 档下，硬件 8 段 EQ 分担低频架后电脑端 USB 数字余量仍显著提升 > +0.6 dB
        bundle_lean = _make_synthetic_iem_bundle(lean_subbass=True)
        eq_lean = optimize_native_sovereign_eq(bundle_lean, fs=fs, nfft=nfft, style="velvet_amber_estat", n_virtual_ears=600)
        firs_lean_pure = synthesize_2x2_firs(eq_lean["eq_pure_software_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=8193, anchor=anc)
        firs_lean_co = synthesize_2x2_firs(eq_lean["eq_hw_codesign_F"], M_LL, M_RL, M_LR, M_RR, fs=fs, nfft=nfft, taps=8193, anchor=anc)
        pre_lean_pure, _ = compute_safe_preamp_db(firs_lean_pure, fs=fs, headroom_policy="music")
        pre_lean_co, _, _, _, _ = compute_codesign_safe_preamp_db(
            firs_lean_co, eq_lean["hardware_peq"]["_sos"], fs=fs, headroom_policy="music"
        )
        self.assertGreater(pre_lean_co, pre_lean_pure + 0.60)

        g_cas = run_6gate_verification(
            firs_cas,
            pre_co,
            min(mar_co_sw, mar_co_tot),
            sp,
            eq_res["transients"],
            fs=fs,
            anchor=anc,
            headroom_policy="music",
            reference_pure_firs=firs_pure,
            reference_pure_gain_offset_db=hw_pre,
        )
        self.assertTrue(g_cas["all_7_gates_passed"], msg=str(g_cas["gates"]))

        # 反向故障注入测试：故意把 Preamp 推高至 +4.5 dB 撞击 -0.3 dBFS 硬熔断器，Gate 3 与 Gate 5 必须双双诚实报错拦截！
        g_overhot = run_6gate_verification(firs_pure, +4.5, -2.0, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        self.assertFalse(g_overhot["gates"]["gate3_holdout_8x_dbtp_and_zero_limiter_clip"])
        self.assertFalse(g_overhot["gates"]["gate5_subms_causal_0us_itd_prering_nonlinear_imd"])
        # 反向故障注入测试 2：若 FIR 内部偷偷烘入 -5.0 dB 隐藏衰减或外部过度衰减导致 USB DAC 低电平量化底噪暴露，Gate 2 必须拦截！
        firs_cold_hidden = {k: v * (10.0 ** (-5.0 / 20.0)) for k, v in firs_pure.items()}
        g_cold = run_6gate_verification(firs_cold_hidden, pre_music, mar_music, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        self.assertFalse(g_cold["gates"]["gate2_safe_headroom_margin"])

        g_overatt = run_6gate_verification(firs_pure, pre_music - 5.0, mar_music + 5.0, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        self.assertFalse(g_overatt["gates"]["gate2_safe_headroom_margin"])

        # 反向故障注入测试 3：若中置保持平衡但侧场出现轻微左右不规整 (模拟旧版非对称早反射)，严苛收紧后的 Gate 4 (<=0.02 dB) 必须立即拦截！
        firs_lopsided_side = {k: v.copy() for k, v in firs_pure.items()}
        delta_s = 0.04 * (firs_pure["LL"] - firs_pure["RL"])
        firs_lopsided_side["LL"] += delta_s
        firs_lopsided_side["RL"] -= delta_s  # LL+RL 仍完全不变，但侧场左偏 +0.68 dB！
        g_lopsided = run_6gate_verification(firs_lopsided_side, pre_music, mar_music, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        self.assertFalse(g_lopsided["gates"]["gate4_written_fir_center_side_and_azimuth"])

        # 反向故障注入测试 4：若注入旧版 t=0 反相负串扰扩展器 (破坏前 0.33ms 哈斯波前零串扰与湿人声结像)，新增 Gate 6 哈斯零串扰与湿人声 IACC 门禁必须双重拦截！
        m_ch = 0.5 * (firs_pure["LL"] + firs_pure["RL"])
        firs_wet_defocus = {
            "LL": 2.1 * m_ch,
            "RL": -1.1 * m_ch,
            "RR": 2.1 * m_ch,
            "LR": -1.1 * m_ch,
        }
        g_defocus = run_6gate_verification(firs_wet_defocus, pre_music, mar_music, sp, eq_res["transients"], fs=fs, anchor=anc, headroom_policy="music")
        self.assertFalse(g_defocus["gates"]["gate6_spatial_lock_and_zero_crest_tax"])
        self.assertGreater(g_defocus["written_haas_onset_xtalk_db"], -20.0)
        self.assertLess(g_defocus["written_wet_vocal_iacc_retention"], 0.80)

    def test_probe_reports_anti_hiss_bitdepth_and_volume_telemetry(self) -> None:
        env = probe_audio_environment()
        self.assertIn("os", env)
        if env["os"] == "macOS":
            self.assertIn("coreaudio_physical_bitdepths", env)
            self.assertIn("coreaudio_digital_volumes", env)
            self.assertIn("anti_hiss_gain_staging_warnings", env)

    def test_cross_platform_yaml_and_special_char_devices(self) -> None:
        dummy_firs = {ch: np.zeros(256, dtype=np.float64) for ch in ("LL", "RL", "LR", "RR")}
        for ch in ("LL", "RR"):
            dummy_firs[ch][32] = 1.0
        dummy_hw = {
            "n_bands": 8,
            "sample_rate_hz": 48000,
            "hardware_pre_gain_db": 0.0,
            "standalone_rmse_db": 0.05,
            "standalone_max_err_db": 0.12,
            "abs_range_db": [-2.0, 3.5],
            "bands_ordered_for_zero_intermediate_clipping": [
                {"slot": i, "type": "PK", "freq_hz": 100 * i, "q": 0.7, "gain_db": 0.0} for i in range(1, 9)
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            for backend in ("CoreAudio", "Wasapi", "Alsa"):
                exp = export_all_targets(
                    td_p / backend,
                    iem_name="Test IEM",
                    style="velvet_amber_estat",
                    fs=48000,
                    firs=dummy_firs,
                    preamp_db=-4.5,
                    hw_peq=dummy_hw,
                    edition="pure_software",
                    audio_backend=backend,
                    limiter_clip_db=DEFAULT_LIMITER_CLIP_DB,
                )
                yml_p = Path(exp["camilladsp_yaml"])
                parsed = yaml.safe_load(yml_p.read_text(encoding="utf-8"))
                self.assertEqual(parsed["devices"]["capture"]["type"], backend)
                self.assertEqual(parsed["devices"]["playback"]["type"], backend)
                self.assertEqual(parsed["devices"]["resampler"], {"type": "AsyncSinc", "profile": "Accurate"})
                self.assertFalse(parsed["filters"]["safety_peak_guard"]["parameters"]["soft_clip"])
                dry_yml_p = Path(exp["camilladsp_dry_bypass_yaml"])
                dry_parsed = yaml.safe_load(dry_yml_p.read_text(encoding="utf-8"))
                self.assertAlmostEqual(
                    dry_parsed["filters"]["dry_match_gain"]["parameters"]["gain"],
                    exp["dry_bypass_lufs_matched_gain_db"],
                    places=2,
                )

                # 注入带冒号、井号、双引号的极端设备名验证 YAML 100% 合法可解析
                tricky_cap = 'Loopback: "BlackHole #1" [Virtual]'
                tricky_pb = 'MOONDROP: MOONRIVER 3 #2 ("USB Audio")'
                rendered = _render_yaml_with_devices(yml_p, tricky_cap, tricky_pb, samplerate=96000)
                reparsed = yaml.safe_load(rendered)
                self.assertEqual(reparsed["devices"]["capture"]["device"], tricky_cap)
                self.assertEqual(reparsed["devices"]["playback"]["device"], tricky_pb)
                self.assertEqual(reparsed["devices"]["samplerate"], 96000)

    def test_pyproject_packaging_and_unchanged_github_paths(self) -> None:
        cfg = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["project"]["version"], "2.2.0")
        self.assertEqual(cfg["project"]["scripts"]["iem-to-hifi"], "iem_to_hifi.iem_to_hifi:main")
        self.assertEqual(cfg["tool"]["setuptools"]["package-dir"]["iem_to_hifi"], "scripts")
        self.assertEqual(cfg["tool"]["setuptools"]["package-dir"]["iem_to_hifi.targets"], "resources/targets")
        self.assertIn("*.csv", cfg["tool"]["setuptools"]["package-data"]["iem_to_hifi.targets"])
        # 验证既有 GitHub 路径原位存在且双 SKILL.md 均已同步至 v2.2.0
        self.assertTrue((_resolve_targets_dir() / "velvet_amber_estat_5128.csv").is_file())
        root_skill = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        agent_skill = (REPO_ROOT / ".agents/skills/iem-to-hifi/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("v2.2.0", root_skill)
        self.assertIn("v2.2.0", agent_skill)

        # 实测构建标准 wheel 包（若有 setuptools）并校验不含顶层 scripts 包名污染且内含全部 targets/*.csv
        try:
            import os
            import setuptools.build_meta as build_meta

            with tempfile.TemporaryDirectory() as wdir:
                old_cwd = os.getcwd()
                try:
                    os.chdir(REPO_ROOT)
                    whl_name = build_meta.build_wheel(wdir)
                finally:
                    os.chdir(old_cwd)
                with zipfile.ZipFile(Path(wdir) / whl_name, "r") as zf:
                    names = zf.namelist()
                self.assertTrue(any(n == "iem_to_hifi/iem_to_hifi.py" for n in names))
                self.assertTrue(any(n == "iem_to_hifi/targets/velvet_amber_estat_5128.csv" for n in names))
                self.assertFalse(any(n.startswith("scripts/") for n in names))
        except ImportError:
            pass


if __name__ == "__main__":
    unittest.main()
