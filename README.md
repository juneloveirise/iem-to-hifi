# `iem=>hifi` (`iem-to-hifi v2.1.0`)

> **Tune Any Healthy Commercial IEM (Using HuiHiFi, Hangout.Audio, or Squiglink Data) to the *Fundamentalist HuiHiFi DF × Velvet-Amber Electrostatic Over-Ear Reference* Sound — With Tight True-Peak Headroom & True Headroom-Saving Dual Editions (`pure_software` & `hw_8band_codesign`).**
>
> **用 HuiHiFi（毁HiFi `4128C / GRAS`）、Hangout.Audio（Crinacle `5128 / 711`）或 Squiglink 频响数据，把市面上任何底子健康的入耳式耳塞（IEM）一键调出『原教旨单调无凸包 HuiHiFi DF × 零压缩反糊 · 静电头戴琥珀弥散版』高级头戴参考听感，释放 `+6 ~ +7.5 dB` 真实可用响度余量，并同步输出【纯软件直通版】与真正节省电脑 USB 数字余量的【带 8 段硬件 EQ 协同版】。**

> **What's New in `v2.1.0` (Pure Analytic Fundamentalist HuiHiFi DF Target · `+6~7.5 dB` Tight True-Peak Headroom Recovery · True Two-Stage Hardware-Software Headroom Saving)**:
> - **Pure Analytic Fundamentalist HuiHiFi DF Reference Target (`velvet_amber_estat_5128.csv`)**: Eliminates the legacy `220–380 Hz` room-reflection hump, `145 Hz` dip, and donor-IEM `1.2–1.5 kHz` crossover ripples! Analytically pairs a **strictly monotonic Hui-DF `55%` (`98 Hz, Q=0.7071`) tactile bass shelf** with an uncolored, silky-smooth Fundamentalist Diffuse-Field midrange, subtle **`485 Hz` golden amber warmth**, **zero-compression equal-energy de-etching** into **`8.5–15 kHz` broad planar electrostatic air**, **`0.0000 dB` per-note `1/24-Oct` MirrorLock vocal lock**, and a **`[2.25, 9.0] ms` (`tau = 2.15 ms`) Gerchberg-Saxton antipodal dipole electrostatic mesh air halo**.
> - **Tight `8×` True-Peak Headroom Solver (`+6 to +7.5 dB` Recovered Loudness, 100% `< -1.50 dBTP` Gate-3 Verified)**: Replaces the over-pessimistic naive time-domain `||h||_1` bound (which wasted `>6 dB` guarding against non-existent 16,385-tap time-reversed matched sequences, e.g. `-15.80 dB` Preamp on EPZ P50!) with the exact worst-case stereo coherent frequency bound + a 24-signal `0 dBFS` adversarial square/PRBS/intersample-trap `8×` oversampled true-peak envelope + transparent `-1.0 dBFS` safety limiter—recovering **`+6.70 dB` (`-9.10 dB` vs `-15.80 dB` on EPZ P50)** of real clean loudness with `8xTP = -1.59 dBTP < -1.50 dBTP`!
> - **True Two-Stage Hardware-Software Headroom Saving (`hw_8band_codesign` vs `pure_software`)**: With zero-DC-drift `500 Hz` hardware anchoring and ultrasonic Nyquist residual tapering, offloading macro tonal EQ into the 8-band hardware PEQ leaves a razor-flat `0.00 dB` residual + `2×2` spatial core on PC—reducing PC software preamp to **`-7.10 ~ -7.20 dB`** (saving an additional **`+1.00 to +1.90 dB` of PC/USB digital headroom** over `pure_software`, and **`+8.50 dB`** over `v2.0.0`!), while independent 7-gate audits verify `< -1.50 dBTP` zero clipping at both USB and post-hardware DAC outputs!
> - **First-Class HuiHiFi (`B&K 4128C / GRAS`) & Hangout.Audio (`B&K 5128 / IEC 711`) Calibration + IEM Health Pre-Check**: Empirically calibrated occluded-canal impedance transfers (`delta_4128c_to_5128.csv` & `delta_711_to_5128.csv`) align HuiHiFi `.json`/`.txt`, Hangout `.txt`/`.csv`, and 125+ Squiglink rigs within `< 0.5 dB`, with 5-dimensional health pre-checks protecting acoustic notches.

![EPZ P50 v2.1.0 Fundamentalist HuiHiFi DF Velvet-Amber Dual-Edition 4K Showcase](./examples/epz_p50_pareto_4k_showcase.png)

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

![Moondrop Blessing 3 v2.1.0 Fundamentalist HuiHiFi DF Dual-Edition 4K Showcase](./examples/moondrop_blessing3_4k_showcase.png)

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

# Deploy Choice B — 8-Band Hardware EQ Co-Design Edition (after writing hw_8band_codesign/hardware_peq/*_8band_peq.txt):
python3 scripts/iem_to_hifi.py deploy start \
  --target ./outputs/your_iem/hw_8band_codesign/camilladsp/profile_your_iem_hw8band_codesign_96k.yml
```

---

## Credits & License
- Open reference target tables in `resources/targets/` include MIT-licensed Diffuse-Field curves from Jaakko Pasanen's [AutoEq](https://github.com/jaakkopasanen/AutoEq) (`resources/targets/LICENSE_AUTOEQ.txt`), HuiHiFi B&K 4128C Diffuse-Field reference (`df_4128c_huihifi.csv`), and empirically calibrated occluded-IEM impedance transfers.
- Released under the **MIT License**.
