# `iem=>hifi` (`iem-to-hifi v2.2.0`)

> **Sub-ms (`0.67 ms < 1 ms`) Causal · Scheme-C Zero-Crest-Tax `2×2` Headstage · Orthogonal Fundamentalist HuiHiFi DF / JM-1 & Velvet-Amber Electrostatic Tuning for Any Healthy Commercial IEM — With Dual-Tier True-Peak Headroom (`music` | `strict`), Non-Vacuous 7-Gate Holdout Verification, and Dual Editions (`pure_software` & `hw_8band_codesign`).**
>
> **用 HuiHiFi（毁HiFi `4128C / GRAS`）、Hangout.Audio（Crinacle `5128 / 711`）或 Squiglink 频响数据，以 `0.67 ms (< 1 ms)` 音画零延迟因果卷积与「方案 C · 零 Crest 税立体声功率守恒 `2×2` 空间核」，把任意底子健康的入耳式耳塞（IEM）一键调至旗舰『原教旨 HuiHiFi DF × 静电头戴琥珀弥散版 (`velvet_amber_estat`)』或纯客观『原教旨扩散场 (`huihifi_df_neutral`) / `JM-1` (`jm1_neutral`)』，同步输出【纯软件直通版】与大幅节省电脑 USB 数字余量的【带 8 段硬件 EQ 协同版】。**

> **What's New in `v2.2.0` (Sub-ms `< 1 ms` Causal Latency · Scheme-C Zero-Crest-Tax Headstage · Dual-Tier `music | strict` Headroom · De-Goodharted 7 Hard Gates & Clean `iem_to_hifi` Wheel Packaging)**:
> - **Scheme-C Zero-Crest-Tax & Exact Mirror-Symmetric `2×2` Over-Ear Headstage (`scripts/spatial_apex_2x2.py`)**: Solves the core IEM spatialization Pareto tradeoff between out-of-head width, stage geometry regularity, wet-vocal focus, and dynamic punch! Enforces **bit-identical left-right geometric mirror symmetry (`M_LL ≡ M_RR`, `M_RL ≡ M_LR` $\implies$ `0.0000 dB` Center lock, `0.0000 dB` Side mirror symmetry, and `0.0000 dB` Hard-Pan symmetry)**, applies **exact minimum-phase magnitude flattening (`-db_amp(1 + H)`) across both early reflections and the `[2.25, 9.0] ms` dipole halo (eliminating `4.84 dB` binaural Side comb ripple down to `< 0.15 dB`)**, bounds `200–4200 Hz` Side/Mid close to physical open-back acoustics (`~0.1–0.35 dB`, protecting wet/reverberant vocals from $t=0$ antipodal stereo-widener defocusing with `>= 95%` wet-vocal IACC retention), upgrades head shadow to causal **Kuhn (1977) frequency-dependent diffractive ITD** (`~0.58 ms` `<550 Hz` → `~0.38 ms` `>1.6 kHz`), and locks correlated stereo ($\rho = 0.40$) total power via a single smooth minimum-phase scalar (`|ΔP_0.4| <= 0.12 dB`, multi-transient musical `ΔCrestFactor >= 0.00 dB`).
> - **Orthogonal Reference Targets & De-Glare HF Canal-Resonance Trust Taper (`--style velvet_amber_estat | huihifi_df_neutral | jm1_neutral`)**: Enforces a progressive `>10.5 kHz` canal standing-wave trust cap (banning wide-skirt ultra-HF boosts like `17.2 kHz Q=0.65` that leak into the `6–8.5 kHz` sibilance band or excite `+10 dB` BA/micro-planar metallic glare!), bridges `8.5–11.5 kHz` valleys with focused `Q >= 1.1` filters, and shifts high-frequency air & pinna localization ILD cues to the `2×2` differential **Side** channel so center vocals remain silky and zero-sibilance. Because the Scheme-C `2×2` engine imposes **zero Crest Factor compression**, unplugging an 8-band hardware-EQ dongle to a smartphone stays completely natural!
> - **Sub-Millisecond Causal Latency (`21.33 ms → 0.67 ms`, Pre-Ringing `< -250 dB`)**: By Rouché's theorem, every stage (`Heq`, `1 ± Q_h`, `1 ± H_halo`, `c_mp`) has all zeros strictly inside the unit circle. Lowering `anchor` from `2048` to `64` samples at `96 kHz` (`32` at `48 kHz`) achieves **`0.67 ms`** total FIR latency with `0.000 dB` 20 Hz accuracy—eliminating lip-sync lag for video, streaming, and gaming.
> - **Anti-Hiss 32-Bit USB Physical Stream Lock & Two-Sided Hot-SNR Headroom (`scripts/live_deploy.py`, `scripts/audit_gates.py`)**: Automatically detects and promotes macOS CoreAudio USB DAC streams out of noisy un-dithered `16-bit Integer` (`4B/frame`, `-96 dBFS` granular truncation floor) into true **`32-bit / 24-bit` physical USB transfer** (`-192 dBFS` floor!), checks UAC digital volume sliders (`100%`), caps hardware PEQ `>9 kHz` boost `<= +4.5 dB`, uses IEC realistic master HF spectral weighting in `--headroom-policy music` (`+2.2 dB` hotter DAC drive), and enforces a **two-sided Gate-2 SNR window** banning hidden internal FIR trims or excessive cold-DAC over-attenuation.
> - **De-Goodharted 7 Hard Gates, `AsyncSinc` Cross-Clock Stability, Packaging & Regression Suite (`tests/test_iem_to_hifi_v22.py`)**: Replaces vacuous LTI IMD & probe-masked CSD checks with unseen Holdout `0.000%` limiter-clip verification, full-scale `0 dBFS` two-tone nonlinear IMD `< -120 dBc` through the active limiter, unmasked net-excess CSD, written-FIR Side comb-ripple (`<= 0.55 dB`) & wet-vocal IACC retention (`>= 0.88`) checks, `AsyncSinc Accurate` cross-oscillator resampling (preventing loopback-to-UAC2 `RateAdjust = 1.005` saturation drift), OS-aware `CoreAudio`/`Wasapi`/`Alsa` safe PyYAML serialization, and clean `iem_to_hifi` wheel packaging (preserving 100% of existing `scripts/*` and `resources/targets/*` repository paths).

![EPZ P50 v2.2.0 Sub-ms Scheme-C Zero-Crest-Tax Dual-Edition 4K Showcase](./examples/epz_p50_pareto_4k_showcase.png)

---

## Core Architecture / 五大核心技术模块

1. **Universal FR Retrieval & HuiHiFi / Hangout Multi-Format Importer (`scripts/fr_fetcher.py`)**
   - **HuiHiFi (`huihifi.com`)**: Native parser for HuiHiFi evaluation `.json` (`RAW_FR`, automatic L/R channel pairing & leak-curve filtering) and two-column `.txt`/`.csv` tables (`--rig 4128c`).
   - **Hangout.Audio (`graph.hangout.audio/iem/5128/` & `/711/`)**: Queries Crinacle's 1,700+ IEM index for direct URLs and imports exported `.txt`/`.csv` (`--local-fr L.txt --local-fr R.txt` pair supported).
   - **125+ Open Squiglink `5128` & `711` Direct Auto-Fetch**: Zero WAF/CAPTCHA bypasses.
2. **5-Dimensional IEM Health Pre-Check & Orthogonal Target Optimizer (`scripts/native_sovereign_eq.py`)**
   - Evaluates bandwidth, sub-bass seal integrity, narrow crossover/phase-cancellation notches (clamping positive boost over acoustic notches), treble driver viability, and L/R balance.
   - Supports `--style velvet_amber_estat` (default flagship), `--style huihifi_df_neutral`, and `--style jm1_neutral`, using 100% of the design virtual-ear ensemble (`3,000` design + `2,000` holdout ears) with exact partition-of-unity Moore & Glasberg cochlear unmasking and zero-drift `8-band` RBJ hardware decoupling.
3. **Scheme-C Zero-Crest-Tax MirrorLock + Kuhn Diffractive `2×2` Engine (`scripts/spatial_apex_2x2.py`)**
   - **Algebraic `0.0000 dB` Center Lock (`M_LL + M_RL ≡ M_LR + M_RR ≡ M_eff`)**: `0.0000 dB` sliding `1/6-Oct`, `0.0000 dB` per-note `1/24-Oct`, `0.0000 dB` `0–20 ms` Haas, `0.0 μs` ITD, `0.67 ms` causal latency (`E(0.2ms) >= 99.9%`).
   - **$\rho = 0.40$ Stereo Power Conservation + Fast `< 9.5 ms` Dipole Air Halo**: Direct-preserving Side reflections + causal Kuhn head-diffraction ITD + `[2.25, 9.0] ms` antipodal dipole air halo (`|ΔP_0.4| <= 0.12 dB`, `ΔCrestFactor >= 0.00 dB`).
4. **De-Goodharted Dual-Edition 7-Gate Verifier (`scripts/audit_gates.py`, `scripts/exporters.py`)**
   - Independently verifies all 7 non-vacuous hard gates on unseen Holdout signals routed through the active `-0.30 dBFS` (`soft_clip: false`) CamillaDSP safety fuse (`0` clipped samples, `< -120 dBc` nonlinear two-tone IMD, written-FIR Side/azimuth symmetry, and `< 0.10 dB` hardware-software cascade reconstruction error).
5. **Cross-Platform Safe Host Probe & Live A/B Switcher (`scripts/live_deploy.py`)**
   - Auto-selects `CoreAudio` / `Wasapi` / `Alsa`, safely serializes special-character device names via structured PyYAML, never touches system volume, and generates gain-matched **Dry Bypass** profiles for `0.2 s` A/B comparison.

---

## Cross-IEM Verification Example (`Moondrop Blessing 3`, 96 kHz, `< 1 ms` Dual-Edition 7/7 Gates Pass)

![Moondrop Blessing 3 v2.2.0 Sub-ms Scheme-C Dual-Edition 4K Showcase](./examples/moondrop_blessing3_4k_showcase.png)

---

## Quick Start / 快速上手

### Install as an AI Agent Skill or Python CLI Package
```bash
# Antigravity / Claude Code global skill
git clone https://github.com/juneloveirise/iem-to-hifi.git ~/.gemini/config/skills/iem-to-hifi
pip install -r ~/.gemini/config/skills/iem-to-hifi/requirements.txt

# Or standard isolated Python package install (`iem-to-hifi` CLI)
pip install .
python3 -m unittest discover -s tests -v
```

### Direct CLI Usage (HuiHiFi / Hangout / Auto-Fetch → Both Editions)
```bash
# Option 1: Auto-fetch -> Flagship Velvet-Amber + <1ms Scheme-C Spatial + Music True-Peak Policy
python3 scripts/iem_to_hifi.py run --iem "Moondrop Blessing 3" --edition both --samplerate auto --out ./outputs/blessing3

# Option 2: Tune ANY healthy IEM with HuiHiFi JSON/TXT (B&K 4128C) — Flagship or Pure Objective DF/JM-1
python3 scripts/iem_to_hifi.py run --iem "Your IEM" --local-fr ./huihifi_iem.json --rig 4128c --style velvet_amber_estat --out ./outputs/your_iem
python3 scripts/iem_to_hifi.py run --iem "Your IEM" --local-fr ./huihifi_iem.json --rig 4128c --style huihifi_df_neutral --out ./outputs/your_iem

# Option 3: Laboratory full-scale square-wave headroom tier (--headroom-policy strict)
python3 scripts/iem_to_hifi.py run --iem "Your IEM" --local-fr ./hangout_5128.txt --rig 5128 --headroom-policy strict --out ./outputs/your_iem_strict

# Live Deployment (Choice A: Pure Software | Choice B: 8-Band Hardware EQ Co-Design)
python3 scripts/iem_to_hifi.py deploy start --target ./outputs/your_iem/pure_software/camilladsp/profile_your_iem_pure_software_96k.yml
python3 scripts/iem_to_hifi.py deploy start --target ./outputs/your_iem/hw_8band_codesign/camilladsp/profile_your_iem_hw8band_codesign_96k.yml
```

---

## Credits & License
- Open reference target tables in `resources/targets/` include MIT-licensed Diffuse-Field & JM-1 curves from Jaakko Pasanen's [AutoEq](https://github.com/jaakkopasanen/AutoEq) (`resources/targets/LICENSE_AUTOEQ.txt`), HuiHiFi B&K 4128C Diffuse-Field reference (`df_4128c_huihifi.csv`), and empirically calibrated occluded-IEM impedance transfers.
- Released under the **MIT License**.
