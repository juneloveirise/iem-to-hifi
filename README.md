# `iem=>hifi` (`iem-to-hifi`)

> **Plug Any Regular IEM into Your MacBook or Windows PC → Let Any AI Iteratively Tune It to Over-Ear 3D Scale, Electrostatic Transients & Laser-Centered Imaging, and Deploy Live with Zero Friction.**
>
> **把任意常规入耳式耳塞（IEM）直接插进 MacBook 或 Windows 电脑接口，让任意 AI 根据你本机的真实音频设置与该耳塞的实测频响，自适应迭代出「开放大耳三维体积 × 极速耐听低频 × 静电级高频瞬态 × 全 43 段 1/6-Oct 零偏男声激光居中」的物理极限听感，并一键零障碍挂载开声。**

> **What's New in `v1.3.0` (MirrorLock Side-Orthogonal — Algebraic `0.000 dB` Zero-Shift Center Lock)**:
> - **Crushed the Sliding-ERB & Per-Note `1/24-Oct` Vocal-Shift Trap (`v1.2.0` Post-Mortem)**: Forensic continuous sliding-window audits revealed that putting asymmetric low-mid velvet on the center Mono channel (`M`) allowed L-BFGS to hide `±4.8 dB` (`1/6-Oct`) / `11.0 dB` (`1/24-Oct` per-note!) comb ripples in `550–880 Hz` plus `+1.31 dB` early Haas asymmetry between fixed grid edges—shifting real mono vocal stems by `+0.50 dB`!
> - **Algebraic `0.0000 dB` Center Lock (`M_LL + M_RL ≡ M_LR + M_RR ≡ M_unit`) × Sparse Orthogonal Side-Field 3D Expansion (`S_L ⊥ S_R`)**: `v1.3.0` enforces exact algebraic L/R identity on center vocals (**`0.0000 dB` at every single `1 Hz` frequency, `0.0000 dB` per-note `1/24-Oct`, `0.0000 dB` `0–20 ms` Haas, `0.000°` IPD, `0.000 μs` ITD, `E(0.2ms) = 99.96%`**) while deploying LSE-Max continuous-window & 6-window Haas-symmetric orthogonal 3D expansion strictly in the stereo Side field (`S`) with `|S|/|M|` band alignment! Result: **6-master L/R swap bias drops 75× to `≤ 0.015 dB`**, **13-azimuth imaging sharpens to `AzStd ≈ 0.68 dB`**, **usable `Preamp` jumps another `+1.6 dB` (`+4.3 LU` over `v1.1.0`)**, and **real stereo width & over-ear chest scale exceed `v1.2.0`!**
> - **Upgraded Gate-4 & Gate-7**: `audit_gates.py` now deterministically enforces continuous `1/24-Oct`-stepped sliding `1/6-Oct`, per-note `1/24-Oct`, and `0–20 ms` vocal Haas symmetry (`≤ 0.05 dB`) alongside wideband coherent transients.

![EPZ P50 v2.1 MirrorLock 4K Showcase](./examples/epz_p50_pareto_4k_showcase.png)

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
4. **Pure-Math MirrorLock Side-Orthogonal 2×2 Spatial Engine (`scripts/spatial_apex_2x2.py`)**
   - 100% pure mathematics (zero external IR files, zero series all-pass filters on direct `1.0`), runs in `~1.5 s` at `96 kHz` or `48 kHz`.
   - Enforces **exact algebraic L/R identity on the center Mono channel (`M_LL + M_RL ≡ M_LR + M_RR ≡ M_unit`)** so center vocals experience **`0.0000 dB` continuous sliding `1/6-Oct` & per-note `1/24-Oct` shift**, **`0.0000 dB` `0–20 ms` Haas bias**, **`0.000°` IPD / `0.000 μs` ITD**, **`VCoreIACC = 1.0000`**, and **`E(0.2ms) = 99.9%+` electrostatic direct transients**.
   - Expands the stereo Side field (`S_L ⊥ S_R`) via 3-band compact sparse orthogonal kernels (`155–620 Hz` chest / `560–1850 Hz` mid / `3600–14500 Hz` air) optimized with **LSE-Max continuous sliding-window symmetry + 6-window Haas balance + smooth L1 sparsity + `|S|/|M|` alignment**, achieving **`AzStd ≈ 0.68 dB` razor-sharp 13-azimuth imaging**, **`≤ 0.015 dB` 6-master L/R swap bias**, **`+1.6 to +4.3 dB` extra headroom**, and lush open-back 3D stereo scale!
5. **Deterministic 7-Gate Verifier (With Per-Note `1/24-Oct` & Haas Guards) + Multi-Platform Export (`scripts/audit_gates.py`, `scripts/exporters.py`, `SKILL.md`)**
   - Every profile must pass **all 7 hard gates** (`≥ +1.50 dB` headroom, 6 adversarial `0 dBFS` `8×` true-peak tests `< -1.5 dBTP`, written-FIR continuous sliding `1/6-Oct` + per-note `1/24-Oct` + `0–20 ms` vocal Haas `≤ 0.05 dB`, `0.0 μs` ITD, `< -180 dB` pre-ringing, `< -180 dBc` IMD, plus **Gate-7 wideband coherent transient check**).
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
