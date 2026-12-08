# `iem=>hifi` (`iem-to-hifi v2.0.0`)

> **Tune Any Healthy Commercial IEM (Using HuiHiFi, Hangout.Audio, or Squiglink Data) to the Finalized *Velvet-Amber Electrostatic Over-Ear Reference* Sound — With Both Pure-Software & 8-Band Hardware EQ Co-Design Editions Ready to Choose.**
>
> **用 HuiHiFi（毁HiFi `4128C / GRAS`）、Hangout.Audio（Crinacle `5128 / 711`）或 Squiglink 频响数据，把市面上任何底子健康的入耳式耳塞（IEM）一键调出盲听定稿的『零压缩反糊 · 静电头戴琥珀弥散版 (`R392`)』高级头戴参考听感，并同步输出【纯软件直通版】与【带 8 段硬件 EQ 协同版】供用户自由选择。**

> **What's New in `v2.0.0` (Velvet-Amber Electrostatic Over-Ear Reference · Universal HuiHiFi/Hangout Calibration · Dual-Edition Export)**:
> - **Finalized `R392` *Velvet-Amber Electrostatic Over-Ear Reference* (`velvet_amber_estat`)**: Culminating 400+ iterative optimization rounds and blind listening ablations—combines **Hui-DF `55%` clean tactile bass** (`-0.38 dB @ 220 Hz` upper-bass de-mud), **`+0.52 dB @ 485 Hz` tube-electrostatic golden amber warmth**, **zero-compression equal-energy de-etching** (smoothing `3.95 kHz` hard glare into effortless `8.5–13.5 kHz` broad planar electrostatic air so full-song Crest Factor & clarity stay un-compressed!), **`0.0000 dB` per-note `1/24-Oct` MirrorLock vocal lock**, and a **`[2.25, 9.0] ms` (`tau = 2.15 ms`) Gerchberg-Saxton antipodal dipole electrostatic mesh air halo** (`0.000 dB` binaural power ripple, zero late reverb blur).
> - **First-Class HuiHiFi (`B&K 4128C / GRAS`) & Hangout.Audio (`B&K 5128 / IEC 711`) Calibration + IEM Health Pre-Check**: Bundles native HuiHiFi `4128C` Diffuse-Field (`df_4128c_huihifi.csv`) and multi-IEM empirically calibrated **occluded-canal impedance transfers** (`delta_4128c_to_5128.csv` & `delta_711_to_5128.csv`), aligning HuiHiFi `.json`/`.txt`, Hangout `.txt`/`.csv` (single or `L+R`), and 125+ Squiglink rigs within `< 0.5 dB`! Includes a 5-dimensional **Acoustic Health Pre-Check** (`assess_iem_health`) that automatically protects narrow crossover/phase-cancellation notches from destructive high-Q boost.
> - **Simultaneous Dual-Edition Output (`--edition both`, Default)**: Every run generates and 7-gate-verifies **both**:
>   1. **纯软件直通版 (`pure_software/`)**: 100% tonal + `2×2` spatial baked into 4 64-bit convolution FIRs (**zero hardware EQ required** — plug straight into any Mac/Windows `3.5 mm` jack, Apple Dongle, or DAC with EQ OFF).
>   2. **带 8 段硬件 EQ 协同版 (`hw_8band_codesign/`)**: Ultra-low-Q (`Q <= 1.80`), negative-gain-first **8-band RBJ hardware PEQ** (`Pre-gain = 0.0 dB` for MOONDROP MOONRIVER 3 水解3 / FreeDSP / Qudelix-5K / FiiO / Roon) **+** **algebraically decoupled `2×2` software spatial FIRs** (`H_sw * H_hw ≡ 100.000% H_total`), freeing digital headroom on PC while keeping your tuned 8-band Velvet-Amber tonal signature inside the dongle when unplugged to a phone!

![EPZ P50 v2.0.0 Velvet-Amber Dual-Edition 4K Showcase](./examples/epz_p50_pareto_4k_showcase.png)

---

## Core Architecture / 五大核心技术模块

1. **Universal FR Retrieval & HuiHiFi / Hangout Multi-Format Importer (`scripts/fr_fetcher.py`)**
   - **HuiHiFi (`huihifi.com`)**: Native parser for HuiHiFi evaluation `.json` (`RAW_FR`, automatic L/R channel pairing & leak-curve filtering) and two-column `.txt`/`.csv` tables (`--rig 4128c`).
   - **Hangout.Audio (`graph.hangout.audio/iem/5128/` & `/711/`)**: Queries Crinacle's 1,700+ IEM index for direct URLs and imports exported `.txt`/`.csv` (single file or `--local-fr L.txt --local-fr R.txt` pair with automatic L/R mismatch diagnosis).
   - **125+ Open Squiglink `5128` & `711` Direct Auto-Fetch**: `Earphones Archive 5128`, `Fox Told Me So 5128`, `Listener 5128`, `Super* Review`, `Paul Wasabii`, `Aftersound`, `TimTuned`, `Precogvision`, `HBB`, `Jaytiss`, `Pragmatic Audio`, etc. Zero WAF/CAPTCHA bypasses.
2. **5-Dimensional IEM Health Pre-Check & Velvet-Amber Low-Q Optimizer (`scripts/native_sovereign_eq.py`)**
   - Evaluates bandwidth, sub-bass seal integrity, narrow crossover/phase-cancellation notches (clamping positive boost over acoustic notches), treble driver viability, and L/R balance (`HEALTHY_OPTIMAL` / `HEALTHY_ADAPTABLE` / `CAUTION_PROTECTED_ADAPTATION`).
   - Smoothly converges any healthy IEM onto the finalized **`velvet_amber_estat`** target via ultra-low-Q compliance + **5,000 virtual-ear Moore & Glasberg asymmetric cochlear unmasking** + exact `H_pure_sw = H_codesign_sw * H_hw_8band` minimum-phase decoupling (`CSD T30 ~271–285 μs`).
3. **MirrorLock Velvet-Amber + `[2.25, 9.0] ms` Electrostatic Mesh Dipole 2×2 Engine (`scripts/spatial_apex_2x2.py`)**
   - **Algebraic `0.0000 dB` Center Lock (`M_LL + M_RL ≡ M_LR + M_RR ≡ M_unit`)**: `0.0000 dB` sliding `1/6-Oct`, `0.0000 dB` per-note `1/24-Oct`, `0.0000 dB` `0–20 ms` Haas, `0.0 μs` ITD, `E(0.2ms) >= 99.9%` (zero series all-pass).
   - **Orthogonal Side Velvet + Fast Near-Ear Dipole Air Halo**: 3-band sparse orthogonal Side stage + Gerchberg-Saxton spectral-flattened antipodal dipole air halo (`2.2–15.5 kHz`, `[2.25, 9.0] ms`, `tau = 2.15 ms`, `0.000 dB` binaural power ripple, zero late blur).
4. **Dual-Edition 7-Gate Deterministic Verifier (`scripts/audit_gates.py`, `scripts/exporters.py`)**
   - Independently verifies **all 7 hard gates** on **both** `pure_software` and `hw_8band_codesign` (including dual-stage pre-HW USB + post-HW DAC `8×` oversampled adversarial `0 dBFS` true-peak `< -1.5 dBTP`, `< -150 dB` pre-ringing, `< -180 dBc` two-tone IMD, per-note `1/24-Oct` center lock, and Gate-7 wideband coherent transients).
5. **Zero-Friction Host Audio Probe & Live A/B Switcher (`scripts/live_deploy.py`)**
   - Probes macOS / Windows / Linux audio interfaces & sample rates (`96 kHz` / `48 kHz`), deploys live via `CamillaDSP` or `EqualizerAPO` **without touching system volume**, and generates gain-matched **Dry Bypass** profiles for `0.2 s` A/B comparison.

---

## Cross-IEM Verification Example (`Moondrop Blessing 3`, 96 kHz, Dual-Edition 7/7 Gates Pass)

![Moondrop Blessing 3 v2.0.0 Dual-Edition 4K Showcase](./examples/moondrop_blessing3_4k_showcase.png)

---

## Quick Start / 快速上手

### Install as an AI Agent Skill (Antigravity / Claude Code / Codex / Cursor / OpenClaw)
```bash
# Antigravity global skills
git clone https://github.com/juneloveirise/iem-to-hifi.git ~/.gemini/config/skills/iem-to-hifi
pip install -r ~/.gemini/config/skills/iem-to-hifi/requirements.txt

# Claude Code / Cursor / OpenClaw
git clone https://github.com/juneloveirise/iem-to-hifi.git ~/.claude/skills/iem-to-hifi
pip install -r ~/.claude/skills/iem-to-hifi/requirements.txt
```

### Direct CLI Usage (HuiHiFi / Hangout / Auto-Fetch → Both Editions)
```bash
# Option 1: Auto-fetch from open 5128 & 711 databases (outputs BOTH pure_software/ and hw_8band_codesign/)
python3 scripts/iem_to_hifi.py run --iem "Moondrop Blessing 3" --edition both --samplerate auto --out ./outputs/blessing3

# Option 2: Tune ANY healthy IEM using a HuiHiFi JSON/TXT file (B&K 4128C)
python3 scripts/iem_to_hifi.py run --iem "Your IEM" --local-fr ./huihifi_iem.json --rig 4128c --edition both --out ./outputs/your_iem

# Option 3: Tune ANY healthy IEM using a Hangout.Audio 5128 or 711 TXT/CSV file
python3 scripts/iem_to_hifi.py run --iem "Your IEM" --local-fr ./hangout_5128.txt --rig 5128 --edition both --out ./outputs/your_iem

# Deploy Choice A — Pure Software Edition (Hardware EQ OFF, zero hardware setup):
python3 scripts/iem_to_hifi.py deploy start \
  --target ./outputs/your_iem/pure_software/camilladsp/profile_your_iem_pure_software_96k.yml

# Deploy Choice B — 8-Band Hardware EQ Co-Design Edition (after writing hw_8band_codesign/hardware_peq/*_8band_peq.txt @ Pre-gain 0.0 dB):
python3 scripts/iem_to_hifi.py deploy start \
  --target ./outputs/your_iem/hw_8band_codesign/camilladsp/profile_your_iem_hw8band_codesign_96k.yml
```

---

## Credits & License
- Open reference target tables in `resources/targets/` include MIT-licensed Diffuse-Field curves from Jaakko Pasanen's [AutoEq](https://github.com/jaakkopasanen/AutoEq) (`resources/targets/LICENSE_AUTOEQ.txt`), HuiHiFi B&K 4128C Diffuse-Field reference (`df_4128c_huihifi.csv`), and empirically calibrated occluded-IEM impedance transfers.
- Released under the **MIT License**.
