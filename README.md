# `iem=>hifi` (`iem-to-hifi`)

> **Plug Any Regular IEM into Your MacBook or Windows PC → Let Any AI Iteratively Tune It to Over-Ear 3D Scale, Electrostatic Transients & Laser-Centered Imaging, and Deploy Live with Zero Friction.**
>
> **把任意常规入耳式耳塞（IEM）直接插进 MacBook 或 Windows 电脑接口，让任意 AI 根据你本机的真实音频设置与该耳塞的实测频响，自适应迭代出「开放大耳三维体积 × 极速耐听低频 × 静电级高频瞬态 × 全 43 段 1/6-Oct 零偏男声激光居中」的物理极限听感，并一键零障碍挂载开声。**

> **What's New in `v1.2.0` (ZeroDelay-Orthogonal — 28-Round Transient & Imaging Breakthrough)**:
> - **Eliminated the Series All-Pass Transient Penalty (Retired `v1.1.0`)**: End-to-end 28-round impulse/envelope audits proved that placing **any** series all-pass filter on the direct `1.0` path—even 1st-order—drags `200–1000 Hz` onset by `+3.3 to +4.9 ms`, splits simultaneous `240 Hz + 4.5 kHz` vocal/instrument arrivals by `2.1 ms`, drops `0.2 ms` direct transient concentration `E(0.2ms)` from `99.1%` down to `95.6%`, and bloats `L1` headroom cost by `-2.7 dB`!
> - **Pure `1.0` Zero-All-Pass Direct Path × Smooth LogSumExp Orthogonal Sparse Velvet**: `v1.2.0` locks the direct path to **100% pure zero-delay `1.0`** (`E(0.2ms) = 99.1–99.4%`, `200–1k` body arrival `+1.0 ms` in lockstep, `240 Hz + 4.5 kHz` L/R split `≤ 0.02 ms`, **`+2.7 dB` recovered usable loudness**), while using analytically differentiated smooth **LogSumExp 13/17-lag IACC** + **side-branch amplitude caps** (`|E| ≤ 0.55`, no deep comb notches) + a **unified zero-dip HF kernel** + **EQ-coupled dual-grid centering** to achieve over-ear 3D scale, zero-sibilance `CleanEstat` treble, and laser-centered male vocals (`140–500 Hz` `1/6-Oct ≤ 0.16–0.27 dB`, `250–16 kHz` `1/3-Oct ≤ 0.11 dB`).
> - **New Gate 7 (Wideband Phase-Coherent Transient Guard)**: `audit_gates.py` now enforces **7 deterministic hard gates** on every written 2×2 FIR—explicitly blocking any series all-pass transient smearing (`E(0.2ms)`, `200–1k` onset lag, and dual-band `240 Hz + 4.5 kHz` arrival split).

![EPZ P50 v2.0 3-Generation 4K Showcase](./examples/epz_p50_pareto_4k_showcase.png)

---

## Core Design: Methodology First, Zero Fixed Presets / 是方法论，而非死套单一耳机参数

`iem=>hifi` is built as an **Agent-native acoustic engineering methodology** (`SKILL.md` + self-contained Python DSP engines), so any AI agent (**Antigravity, Claude Code, Codex, Cursor, OpenClaw**) can reproduce the exact iterative workflow on **any IEM** and **any Mac/Windows headphone jack**:

1. **Zero-Friction Host Audio Probe & One-Click Live Deploy (`scripts/live_deploy.py`)**
   - Automatically detects your OS (**macOS / Windows / Linux**), currently plugged-in headphone/DAC device name (e.g., `External Headphones`, `外置耳机`, or USB DAC), real sample rate (`96 kHz` / `48 kHz`), and missing DSP runtime dependencies (`CamillaDSP` / `BlackHole 16ch` / `SwitchAudioSource` on macOS; `EqualizerAPO` on Windows) with one-click install commands.
   - Loads your tuned 64-bit 2×2 convolution live **without touching system volume**, and automatically generates a **gain-matched Dry Bypass profile** so you can A/B switch in 0.2 seconds between your raw IEM and `iem=>hifi`!
2. **4-Tier Compliant FR Retrieval + Smart Website/Upload Fallback (`scripts/fr_fetcher.py`)**
   - **Open B&K 5128 Direct Pool**: `Earphones Archive 5128`, `Fox Told Me So 5128`, `Listener 5128`.
   - **Open IEC 711 Squiglink Federation**: 115+ public Squiglink databases (`Super* Review`, `Paul Wasabii`, `Aftersound`, `TimTuned`, `Precogvision`, `HBB`, `Jaytiss`, `Pragmatic Audio`, etc., expandable via `--all-squig`).
   - **Hangout.Audio 5128 & 711 Index**: Queries Crinacle's 1,700+ IEM index (`graph.hangout.audio`) and returns exact comparison URLs.
   - **Automatic Fallback for Rare / New IEMs & HuiHiFi**: If an IEM cannot be directly fetched—or if you want **HuiHiFi (`huihifi.com`)** or **Hangout.Audio** curves—`iem=>hifi` prints clickable URLs to search & download `.txt`/`.csv`/`.json` (or upload your own measurement file) and resumes seamlessly via `--local-fr`. Zero WAF/anti-bot bypasses.
3. **Per-IEM 6-Band Acoustic Diagnosis & Native-Sovereign Low-Q Iteration (`scripts/native_sovereign_eq.py`)**
   - Diagnoses each IEM's own measured flaws (`sub_30_75hz`, `mud_120_185hz`, `chest_220_380hz`, `vocal_1k3_2k4`, `pinna_2k5_4k8`, `sibilance_6k2_7k8`, `air_10k_15k5`) instead of forcing one earphone's EQ onto another.
   - Rejects destructive high-Q Diffuse-Field inversion; applies adaptive ultra-low-Q (`Q ≤ 1.8`) macro compliance + automatic `7.2–9.4 kHz` IEC 711 coupler resonance guard + **5,000 virtual-ear Moore & Glasberg asymmetric cochlear unmasking** (`HiSMR` vs true `6.35–7.55 kHz` sibilance) with pure minimum-phase lightning-fast bass (`GD60 ~0.3–0.5 ms`, `GD221 < 0.1 ms`) and electrostatic-class treble (`CSD T30 ~271–282 μs`).
4. **EQ-Coupled Pure-Math ZeroDelay-Orthogonal 6th-Order `1020 Hz` 2×2 Spatial Engine (`scripts/spatial_apex_2x2.py`)**
   - 100% pure mathematics (zero external IR files, zero series all-pass filters on the direct `1.0` path), runs cleanly at `96 kHz` or `48 kHz`.
   - Uses **smooth LogSumExp multi-lag IACC optimization** over sparse 3-subband orthogonal velvet with **amplitude-capped side branches** (preventing hidden `-10 dB` `1/24-Oct` notches and preserving `+2.7 dB` headroom), a **unified zero-dip high-frequency air kernel** (`1.12–14.5 kHz`), restrained head-shadow crossfeed, automatic **Pareto climb verification** (`L1 conservative → L2 apex knee → L3 overpush cliff proof`), and **EQ-coupled dual-grid (`1/6-Oct` + `1/3-Oct`) centering**.
   - Preserves **100% wideband phase-coherent electrostatic transients** (`E(0.2ms) = 99.1–99.4%` at 96 kHz, `200–1k` onset `+1.0 ms` in lockstep, `240 Hz + 4.5 kHz` L/R split `≤ 0.02 ms`), locks **all 13 critical `1/3-Oct` written-FIR bands (`100 Hz–16 kHz`) to `≤ ±0.11 dB`** and **male-vocal `140–500 Hz` `1/6-Oct` to `≤ 0.16–0.27 dB`**, with `VCoreIACC ~0.980–0.983`, `SubIACC = 1.000`, `HFret ~98.9%`, and `Comb = 0.000 dB`!
5. **Deterministic 7-Gate Verifier + Multi-Platform Export + Auditory Feedback Playbook (`scripts/audit_gates.py`, `scripts/exporters.py`, `SKILL.md`)**
   - Every profile must pass **all 7 hard gates** (`≥ +1.50 dB` headroom, 6 adversarial `0 dBFS` `8×` true-peak tests `< -1.5 dBTP`, written-FIR 13-band `1/3-Oct` + male-vocal `140–500 Hz` `1/6-Oct` laser centering, `0.0 μs` ITD, `< -180 dB` pre-ringing, `< -180 dBc` IMD, plus **Gate-7 wideband coherent transient check**).
   - Exports **macOS/Linux `CamillaDSP` YAML + Dry Bypass YAML**, **Windows `EqualizerAPO` 2×2 config + 32-bit float WAVs**, **Portable `8/10-band` Ultra-Low-Q Hardware PEQ** (MOONDROP MOONRIVER 3 / FreeDSP / Qudelix-5K / FiiO / Poweramp / Roon), and a **4K dark-theme verification showcase PNG**.

---

## Verified Cross-IEM Example (`Moondrop Blessing 3`, 96 kHz, 8-Rig Auto-Fetch)

![Moondrop Blessing 3 4K Verification Showcase](./examples/moondrop_blessing3_4k_showcase.png)

---

## Quick Start for Any AI Agent / 任意 AI 一键安装

```bash
# Antigravity global skills
git clone https://github.com/juneloveirise/iem-to-hifi.git ~/.gemini/config/skills/iem-to-hifi
pip install -r ~/.gemini/config/skills/iem-to-hifi/requirements.txt

# Claude Code / OpenClaw / Cursor workspace (.agents/skills/)
git clone https://github.com/juneloveirise/iem-to-hifi.git ~/.claude/skills/iem-to-hifi
pip install -r ~/.claude/skills/iem-to-hifi/requirements.txt
```

Plug your IEM directly into your MacBook or Windows PC and prompt your AI:
> **"I just plugged in my `<IEM Model>`. Use `iem=>hifi` to probe my audio interface, fetch its frequency response, iteratively optimize it to the Pareto limit, and load it live with a dry bypass switch."**

### Direct CLI Workflow / 终端四步直达
```bash
# 1. Probe your Mac / Windows headphone jack, sample rate & missing tools
python3 scripts/iem_to_hifi.py probe

# 2. Auto-fetch FR, diagnose IEM, optimize, verify all 7 gates & export everything (auto-matches your sample rate!)
python3 scripts/iem_to_hifi.py run --iem "Moondrop Blessing 3" --samplerate auto --out ./outputs/blessing3

#    (If rare/new IEM or HuiHiFi/Hangout manual download: pass --local-fr)
python3 scripts/iem_to_hifi.py run --iem "My IEM" --local-fr ./my_fr.txt --rig 5128 --out ./outputs/my_iem

# 3. Deploy live to your plugged-in headphone jack (zero system-volume change!)
python3 scripts/iem_to_hifi.py deploy start --target ./outputs/blessing3/camilladsp/profile_moondrop_blessing_3_apex_tactile_96k.yml

# 4. Instant A/B switch to Dry Bypass or safely stop & restore default output
python3 scripts/iem_to_hifi.py deploy switch --target ./outputs/blessing3/camilladsp/profile_moondrop_blessing_3_dry_bypass_96k.yml
python3 scripts/iem_to_hifi.py deploy stop
```

---

## Credits & License
- Standard target tables in `resources/targets/` are bundled from Jaakko Pasanen's [AutoEq](https://github.com/jaakkopasanen/AutoEq) under the MIT License (`resources/targets/LICENSE_AUTOEQ.txt`).
- Released under the **MIT License**.
