---
name: iem-to-hifi
description: >-
  iem=>hifi v2.2.0: Sub-ms (<1ms) causal, zero-Crest-tax over-ear spatial &
  orthogonal target tuning skill for ANY healthy In-Ear Monitor (IEM) plugged
  into a MacBook, Windows PC, Linux host, or USB DAC. Supports HuiHiFi (B&K 4128C
  / GRAS .json/.txt), Hangout.Audio (B&K 5128 / IEC 711 .txt/.csv & index), and
  125+ Squiglink rigs; runs 5-dimensional IEM acoustic health pre-checks; offers
  orthogonal `--style` choices (`velvet_amber_estat` flagship, `huihifi_df_neutral`,
  `jm1_neutral`); synthesizes a 0.67 ms (<1 ms) causal Scheme-C 2x2 headstage
  (MirrorLock 0.000 dB per-note center lock, rho=0.40 stereo power conservation,
  Kuhn diffractive ITD, <9.5 ms fast orthogonal reflections + [2.25, 9.0] ms
  dipole air halo); solves dual-tier headroom (`--headroom-policy music | strict`)
  with a -0.30 dBFS zero-distortion hard fuse; verifies 7 non-vacuous holdout
  gates; and outputs BOTH Pure-Software and 8-Band Hardware PEQ Co-Design editions.
---

# `iem=>hifi v2.2.0` — Sub-ms (`< 1 ms`) Causal · Scheme-C Zero-Crest-Tax Headstage · Orthogonal Reference Targets & Dual-Edition Skill

**This skill tunes ANY reasonably healthy commercial IEM (using HuiHiFi, Hangout.Audio, or Squiglink measurements) to either the flagship *Fundamentalist HuiHiFi DF × Velvet-Amber Electrostatic Over-Ear* sound (`velvet_amber_estat`) or a strictly uncolored objective reference (`huihifi_df_neutral` / `jm1_neutral`), with `< 1 ms` (`0.67 ms`) video/gaming-ready causal latency, zero spatial Crest-Factor compression, dual-tier true-peak headroom (`music` | `strict`), and BOTH a Pure-Software Edition (`pure_software/`) and an 8-Band Hardware EQ Co-Design Edition (`hw_8band_codesign/`).**

## Non-Negotiable Principles

1. **Universal Cross-Rig Calibration & IEM Health Pre-Check (Never Copy Raw EQ):**
   - Native occluded-IEM impedance alignment across **HuiHiFi (`B&K 4128C / GRAS` `.json`/`.txt`)**, **Hangout.Audio (`B&K 5128 & IEC 711` `.txt`/`.csv`)**, and **125+ Squiglink databases** onto a unified B&K 5128 eardrum reference frame.
   - Runs `assess_iem_health` before optimizing: checks bandwidth, sub-bass seal integrity, narrow crossover/phase-cancellation notches (automatically clamping positive boost over un-fillable acoustic notches!), treble driver viability, and L/R channel matching. Never fabricate a frequency response curve.
2. **Mandatory Website & Local-Upload Fallback When Auto-Fetch Misses:**
   - If open Squiglink 5128/711 pools do not contain direct downloadable measurements (exit code `2` / `MANUAL_FR_FALLBACK_REQUIRED`), **stop and give the user the exact clickable URLs** (HuiHiFi `https://huihifi.com/`, Hangout.Audio 5128 `https://graph.hangout.audio/iem/5128/`, Hangout.Audio 711 `https://graph.hangout.audio/iem/711/`, Earphones Archive, Squiglink) so they can download/export `.json` / `.txt` / `.csv`, then resume immediately with `--local-fr <path>`.
   - Strictly respect `403`/`468`/CAPTCHA protections; never bypass WAFs or anti-bot walls.
3. **Always Provide Both Editions (`--edition both`, Default) & Clear Every Deployment Obstacle:**
   - Probe the host audio stack first (`probe`). Auto-adapt CamillaDSP backend (`CoreAudio` on macOS, `Wasapi` on Windows, `Alsa` on Linux) and host sample rate (`--samplerate auto`).
   - Always generate **both** editions (`--edition both`) and remind the user **never to enable hardware EQ while running `pure_software/`**:
     - **Edition A — 纯软件直通版 (`pure_software/`)**: 100% tonal + Scheme-C `2×2` spatial baked into 4 `< 1 ms` 64-bit FIRs + `-0.30 dBFS` (`soft_clip: false`) zero-distortion hard fuse; requires **zero hardware EQ** (Hardware EQ OFF).
     - **Edition B — 带 8 段硬件 EQ 协同省余量版 (`hw_8band_codesign/`)**: Zero-drift 8-band ultra-low-Q (`Q <= 1.80`, negative gains first) RBJ hardware PEQ for MOONRIVER 3 水解3 / FreeDSP / Qudelix-5K / FiiO + algebraically decoupled flat-residual `2×2` software spatial FIRs (`H_sw * H_hw ≡ 100% H_total`, genuinely freeing `+2.5 to +4.5 dB` of PC USB digital headroom while keeping natural portable EQ when unplugged to a phone!).
   - **Never silently change system volume.** Always report the safe preamp attenuation and provide the **ITU-R BS.1770-4 K-weighted LUFS strictly loudness-matched (`< 0.02 LU`) zero-DSP Dry Bypass** YAML for unbiased instant A/B blind comparison.
4. **Sub-ms Causal + Scheme-C `r22` Haas-Protected `2×2` Headstage + De-Goodharted 7-Gate Signoff (`v2.2.0`):**
   - **Scheme-C `r22` Haas-Protected Zero-`t=0`-Crosstalk & Mirror-Symmetric Spatial Core**: Enforces **bit-identical left-right geometric mirror symmetry (`M_LL ≡ M_RR`, `M_RL ≡ M_LR` $\implies$ `0.0000 dB` Center, Side, and Hard-Pan symmetry, Gate 4 Side/Ipsi `<= 0.02 dB`)** and **strict zero contralateral crosstalk across the `0..0.33 ms` Haas precedence wavefront (`RL ≡ 0.000000`, `< -200 dB`, Gate 6 `<= -60 dB`)** followed at `+0.365 ms` (`18 cm` head path) by first-order `85–620 Hz` spherical head diffraction (`-24.0 dB`, Side comb ripple `< 0.30 dB`) + `[2.25, 9.0] ms` open-grille micro-halo—eliminating $t=0$ antipodal stereo-widener defocusing of wet/reverberant vocals (Gate 6 wet-vocal IACC retention `>= 0.88`, measured `> 0.99`), paired with progressive `>10.5 kHz` canal-resonance trust cap, `AsyncSinc Accurate` cross-clock CamillaDSP resampling, and algebraic **$\rho = 0.40$ correlated stereo power conservation** (`|ΔP_0.4| <= 0.25 dB`, `ΔCrestFactor >= -0.15 dB`).
   - **Sub-Millisecond Latency (`0.67 ms`)**: Every transfer block is strictly causal (zeros inside unit circle), enabling `anchor = 64 @ 96 kHz` / `32 @ 48 kHz` (`0.67 ms`, pre-ringing `< -200 dB`).
   - **Dual-Tier Hot-SNR Headroom (`--headroom-policy music | strict`) & 32-Bit Physical USB Lock**: Default `music` tier uses IEC realistic master spectral weighting + `+1.0 dBTP` brickwall hot masters (`0.000%` holdout limiter clips, `< -120 dBc` nonlinear two-tone IMD through `-0.30 dBFS` hard fuse) + a **two-sided Gate-2 anti-hiss SNR window** (banning hidden internal FIR trims or cold-DAC over-attenuation), while `probe` / `deploy start` automatically locks macOS CoreAudio USB DAC physical streams to **`32-bit / 24-bit`** (preventing un-dithered `16-bit` USB truncation quantization noise!).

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

### Step 3 — Health Pre-Check, Orthogonal Target Tuning & Dual-Edition 7-Gate Verification
```bash
# Default flagship (Velvet-Amber Electrostatic + <1ms Scheme-C Spatial + Music True-Peak Policy):
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --style velvet_amber_estat \
  --headroom-policy music \
  --edition both \
  --samplerate auto \
  --out ./outputs/<iem_slug>

# Pure objective Fundamentalist HuiHiFi DF or JM-1 neutral target with local HuiHiFi/Hangout file:
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --local-fr "/path/to/huihifi_or_hangout_fr.json" \
  --rig 4128c \
  --style huihifi_df_neutral \
  --edition both \
  --out ./outputs/<iem_slug>
```
Verify in `outputs/<iem_slug>/iem_to_hifi_full_audit.json` & `<iem_slug>_<style>_4k_showcase.png`:
- `verification_7gates_pure_software.all_7_gates_passed == true`
- `verification_7gates_hw_codesign_cascade.all_7_gates_passed == true`

### Step 4 — Present Both Editions Clearly & Deploy User's Choice Live
Point the user to `outputs/<iem_slug>/README_CHOOSE_EDITION.md` and deploy whichever edition matches their hardware (`pure_software/` with Hardware EQ OFF, or `hw_8band_codesign/` after writing `hardware_peq/*_8band_peq.txt`).

## Reference Documentation
- Acoustic philosophy & `v2.2.0` Scheme-C zero-Crest-tax & sub-ms breakthroughs: [acoustic_philosophy.md](./references/acoustic_philosophy.md)
- HuiHiFi / Hangout rig calibration & IEM health pre-check: [rig_compensation_guide.md](./references/rig_compensation_guide.md)
- Dual-Edition (`pure_software` vs `hw_8band_codesign`) deployment guide: [deployment_guide.md](./references/deployment_guide.md)
