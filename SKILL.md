---
name: iem-to-hifi
description: >-
  iem=>hifi v2.1.0: End-to-end acoustic engineering methodology and zero-friction
  live deployment skill for ANY healthy In-Ear Monitor (IEM) plugged into a
  MacBook, Windows PC, or USB DAC. Supports HuiHiFi (B&K 4128C / GRAS .json/.txt),
  Hangout.Audio (B&K 5128 / IEC 711 .txt/.csv & index), and 125+ Squiglink rigs;
  runs 5-dimensional IEM acoustic health pre-checks, tunes any healthy IEM to the
  Fundamentalist HuiHiFi DF x Velvet-Amber Electrostatic Over-Ear Reference
  (monotonic Hui-DF 55% bass with zero lower-mid hump, golden amber warmth,
  zero-compression de-etched planar air, MirrorLock 0.000 dB per-note center lock
  + 2.25-9.0 ms fast-decay electrostatic mesh dipole air halo), solves tight 8x
  true-peak safe headroom (+6-7.5 dB recovered loudness + true PC USB headroom
  saving in 8-band hardware co-design), verifies all 7 deterministic gates, and
  simultaneously outputs BOTH a Pure-Software Edition and an 8-Band Hardware PEQ
  Co-Design Edition for user choice.
---

# `iem=>hifi v2.1.0` — Fundamentalist HuiHiFi DF × Velvet-Amber Electrostatic Over-Ear Reference & Tight-Headroom Dual-Edition Skill

**This skill tunes ANY reasonably healthy commercial IEM (using HuiHiFi, Hangout.Audio, or Squiglink measurements) to the `v2.1.0` *Fundamentalist HuiHiFi DF × Velvet-Amber Electrostatic Over-Ear Reference* sound — and simultaneously generates BOTH a Pure-Software Standalone Edition (`pure_software/`) and a True Headroom-Saving 8-Band Hardware EQ Co-Design Edition (`hw_8band_codesign/`) so the user can freely choose.**

## Non-Negotiable Principles

1. **Universal Cross-Rig Calibration & IEM Health Pre-Check (Never Copy Raw EQ):**
   - Native occluded-IEM impedance alignment across **HuiHiFi (`B&K 4128C / GRAS` `.json`/`.txt`)**, **Hangout.Audio (`B&K 5128 & IEC 711` `.txt`/`.csv`)**, and **125+ Squiglink databases** onto a unified B&K 5128 eardrum reference frame (`velvet_amber_estat_5128.csv`).
   - Runs `assess_iem_health` before optimizing: checks bandwidth, sub-bass seal integrity, narrow crossover/phase-cancellation notches (automatically clamping positive boost over un-fillable acoustic notches!), treble driver viability, and L/R channel matching. Never fabricate a frequency response curve.
2. **Mandatory Website & Local-Upload Fallback When Auto-Fetch Misses:**
   - If open Squiglink 5128/711 pools do not contain direct downloadable measurements (exit code `2` / `MANUAL_FR_FALLBACK_REQUIRED`), **stop and give the user the exact clickable URLs** (HuiHiFi `https://huihifi.com/`, Hangout.Audio 5128 `https://graph.hangout.audio/iem/5128/`, Hangout.Audio 711 `https://graph.hangout.audio/iem/711/`, Earphones Archive, Squiglink) so they can download/export `.json` / `.txt` / `.csv`, then resume immediately with `--local-fr <path>`.
   - Strictly respect `403`/`468`/CAPTCHA protections; never bypass WAFs or anti-bot walls.
3. **Always Provide Both Editions (`--edition both`, Default) & Clear Every Deployment Obstacle:**
   - Probe the host audio stack first (`probe`). Detect missing components (`camilladsp`, `BlackHole 16ch`, `SwitchAudioSource` on macOS; `EqualizerAPO` on Windows), provide one-click install commands, and match host sample rate (`--samplerate auto`).
   - Always generate **both** editions (`--edition both`) and clearly explain the choice to the user (reminding them **never to enable hardware EQ while running `pure_software/`**):
     - **Edition A — 纯软件直通版 (`pure_software/`)**: 100% Fundamentalist HuiHiFi DF tonal + `2×2` spatial baked into 4 64-bit FIRs with tight `8×` true-peak preamp (`+6 to +7.5 dB` recovered loudness vs naive `L1` bounds) + transparent `-1.0 dBFS` safety limiter; requires **zero hardware EQ** (Hardware EQ OFF).
     - **Edition B — 带 8 段硬件 EQ 协同省余量版 (`hw_8band_codesign/`)**: Zero-drift 8-band ultra-low-Q (`Q <= 1.80`, negative gains first) RBJ hardware PEQ for MOONRIVER 3 水解3 / FreeDSP / Qudelix-5K / FiiO + algebraically decoupled flat-residual `2×2` software spatial FIRs (`H_sw * H_hw ≡ 100.000% H_total`, genuinely freeing `+1.0 to +3.5 dB` of PC USB digital headroom while keeping portable EQ when unplugged to a phone!).
   - **Never silently change system volume.** Always report the safe preamp attenuation and provide the gain-matched **Dry Bypass** YAML for instant A/B comparison.
4. **Fundamentalist Monotonic HuiHiFi DF + Zero-Compression Anti-Blur Physics + MirrorLock Dipole Halo (`v2.1.0`):**
   - Permanently ban series all-pass filters on direct `1.0`, ban asymmetric low-mid reflections on center Mono `M`, ban `220–380 Hz` room-reflection lower-mid humps, and ban cutting `8–15 kHz` air energy on top of a velvet stage (which collapses musical Crest Factor and causes a compressed/veiled feel!).
   - Use **`velvet_amber_estat` + `velvet_amber_headstage`**: strictly monotonic Hui-DF 55% (`98 Hz, Q=0.7071`) tactile bass smoothly joining pure Fundamentalist HuiHiFi / 5128 DF midrange (zero `145 Hz` dip, zero `300 Hz` hump, zero crossover ripple), subtle `485 Hz` golden amber warmth, equal-energy transfer from `3.2–4.0 kHz` glare into `8.5–15 kHz` effortless planar electrostatic air, **`M_LL + M_RL ≡ M_LR + M_RR ≡ M_unit` (`0.0000 dB` per-note `1/24-Oct` center lock)**, and **`[2.25, 9.0] ms` (`tau = 2.15 ms`) Gerchberg-Saxton antipodal dipole electrostatic mesh air halo** (`0.000 dB` binaural power ripple, zero late blur).
   - **Both** editions MUST pass all 7 deterministic gates (`verification_7gates_pure_software.all_7_gates_passed == true` and `verification_7gates_hw_codesign_cascade.all_7_gates_passed == true`) before deployment.

---

## End-to-End Execution Playbook

### Step 1 — Check Python Deps & Probe the User's Real Audio Interface
```bash
python3 -c "import numpy, scipy, yaml, matplotlib; print('DEPS_OK')"
python3 scripts/iem_to_hifi.py probe
```

### Step 2 — Search & Fetch Target IEM Frequency Response (HuiHiFi / Hangout / Squiglink)
```bash
python3 scripts/iem_to_hifi.py search "<User's IEM Name>"
```
- If open `5128` or `711` downloadable hits exist (or retry `--all-squig`) → proceed to Step 3 (you can also fuse user-provided HuiHiFi/Hangout files alongside online curves!).
- If manual FR is needed or user prefers **HuiHiFi** / **Hangout.Audio**:
  - Present clickable URLs (`https://huihifi.com/`, `https://graph.hangout.audio/iem/5128/`, `https://graph.hangout.audio/iem/711/`) and accept `.json` / `.txt` / `.csv` (single file or `L.txt` + `R.txt` pair) via `--local-fr`.

### Step 3 — Health Pre-Check, Velvet-Amber Tuning & Dual-Edition 7-Gate Verification
```bash
# Auto-fetched curve(s) — generates BOTH pure_software/ and hw_8band_codesign/:
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --style velvet_amber_estat \
  --spatial velvet_amber_headstage \
  --edition both \
  --samplerate auto \
  --hw-bands 8 \
  --out ./outputs/<iem_slug>

# With local HuiHiFi (.json/.txt) or Hangout.Audio (.txt/.csv):
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --local-fr "/path/to/huihifi_or_hangout_fr.json" \
  --rig 4128c \
  --edition both \
  --samplerate auto \
  --out ./outputs/<iem_slug>
```
Verify in `outputs/<iem_slug>/iem_to_hifi_full_audit.json` & `<iem_slug>_velvet_amber_estat_4k_showcase.png`:
- `iem_health.health_grade` (`HEALTHY_OPTIMAL` / `HEALTHY_ADAPTABLE` or protected warnings)
- `verification_7gates_pure_software.all_7_gates_passed == true`
- `verification_7gates_hw_codesign_cascade.all_7_gates_passed == true`

### Step 4 — Present Both Editions Clearly & Deploy User's Choice Live
Point the user to `outputs/<iem_slug>/README_CHOOSE_EDITION.md` and deploy whichever edition matches their hardware:

- **Option A — 纯软件直通版 (`pure_software/`, Hardware EQ OFF):**
  ```bash
  # macOS CamillaDSP live start & instant Dry Bypass A/B:
  python3 scripts/iem_to_hifi.py deploy start \
    --target ./outputs/<iem_slug>/pure_software/camilladsp/profile_<iem_slug>_pure_software_<rate>k.yml \
    --samplerate <rate>
  python3 scripts/iem_to_hifi.py deploy switch \
    --target ./outputs/<iem_slug>/pure_software/camilladsp/profile_<iem_slug>_pure_software_dry_bypass_<rate>k.yml
  ```
- **Option B — 带 8 段硬件 EQ 协同省余量版 (`hw_8band_codesign/`, Hardware 8-Band PEQ ON):**
  1. Show `outputs/<iem_slug>/hw_8band_codesign/hardware_peq/<iem_slug>_8band_peq.txt` (`Slot 1 → 8`, negative gains first; use printed `Preamp` for `0 dBFS` full-scale DAC protection, or `0.0 dB` on 32-bit float DSP dongles like MOONRIVER 3 水解3 with post-DSP hardware volume attenuation).
  2. Once written to the user's DAC/dongle (MOONRIVER 3 水解3 / FreeDSP / Qudelix-5K / FiiO), load the decoupled software `2×2` core:
     ```bash
     python3 scripts/iem_to_hifi.py deploy start \
       --target ./outputs/<iem_slug>/hw_8band_codesign/camilladsp/profile_<iem_slug>_hw8band_codesign_<rate>k.yml \
       --samplerate <rate>
     ```

---

## Step 5 — Auditory Feedback Iterative Refinement Playbook

| User Listening Feedback | Physical Root Cause | Exact Adjustment Method |
| :--- | :--- | :--- |
| **"Feels slightly veiled / compressed ('上了压缩器的感觉')"** | Cutting `8–15 kHz` air relative to midrange velvet bed collapses musical Crest Factor & HF-over-Mid penetration | Never cut `8.5–13.5 kHz` air below the `velvet_amber_estat` target; transfer any `3.95 kHz` glare smoothly into `9.2–12.6 kHz` broad planar air while keeping late `10–25 ms` halo `< -35 dB`. |
| **"Transients feel slightly contrived / etched ('瞬态有点刻意，缺少静电大耳琥珀弥散感')"** | Narrow peak-dip-peak contrast around `3.9–4.4 kHz` & `6.5 kHz`, cold `400–600 Hz` lower-mid, or abruptly gated `>2 kHz` Side field | Use `--style velvet_amber_estat --spatial velvet_amber_headstage` (`+0.5 dB @ 485 Hz` golden amber warmth, smooth `3.95 kHz` de-etch, and `[2.25, 9.0] ms` fast-decay antipodal dipole electrostatic air halo). |
| **"Bass hits hard, but feels slightly too full or loose"** | Sub/upper-bass above listener's preferred DF shelf ratio or `200–240 Hz` warmth excess | Trim `55–95 Hz` Hui-DF shelf ratio slightly (`-1.0 to -1.5 dB`) and deepen `220 Hz` clean cut (`-0.5 dB`) while keeping 100% minimum-phase EQ (`GD60 < 0.6 ms`). |
| **"Center vocals tilt slightly Left/Right"** | Physical IEM L/R unit mismatch or ear-tip seal asymmetry (MirrorLock DSP itself is `0.0000 dB` per-note identical) | Switch to Dry Bypass (`deploy switch`) to verify physical tip seal, or pass `--local-fr L.txt --local-fr R.txt` to inspect `measured_lr_mismatch_rmse_db`. |

## Reference Documentation
- Acoustic philosophy & `v2.1.0` Fundamentalist HuiHiFi DF & Tight-Headroom breakthroughs: [acoustic_philosophy.md](./references/acoustic_philosophy.md)
- HuiHiFi / Hangout rig calibration & IEM health pre-check: [rig_compensation_guide.md](./references/rig_compensation_guide.md)
- Dual-Edition (`pure_software` vs `hw_8band_codesign`) deployment guide: [deployment_guide.md](./references/deployment_guide.md)
