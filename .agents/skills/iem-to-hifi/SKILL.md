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
   - Runs `assess_iem_health` before optimizing: checks bandwidth, sub-bass seal integrity, narrow crossover/phase-cancellation notches (automatically clamping positive boost over un-fillable acoustic notches!), treble driver viability, and L/R channel matching.
2. **Mandatory Website & Local-Upload Fallback When Auto-Fetch Misses:**
   - If open Squiglink 5128/711 pools do not contain direct downloadable measurements (exit code `2`), **stop and give the user the exact clickable URLs** (HuiHiFi `https://huihifi.com/`, Hangout.Audio 5128 `https://graph.hangout.audio/iem/5128/`, Hangout.Audio 711 `https://graph.hangout.audio/iem/711/`) so they can export `.json` / `.txt` / `.csv`, then resume with `--local-fr <path>`.
   - Strictly respect `403`/`468`/CAPTCHA protections; never bypass WAFs or anti-bot walls.
3. **Always Provide Both Editions (`--edition both`, Default) & Never Silently Touch System Volume:**
   - **Edition A — 纯软件直通版 (`pure_software/`)**: 100% tonal + Scheme-C `2×2` spatial baked into 4 `< 1 ms` 64-bit FIRs + `-0.30 dBFS` (`soft_clip: false`) hard safety fuse (Hardware EQ OFF).
   - **Edition B — 带 8 段硬件 EQ 协同省余量版 (`hw_8band_codesign/`)**: Zero-drift 8-band ultra-low-Q (`Q <= 1.80`, negative gains first) RBJ hardware PEQ + algebraically decoupled flat-residual `2×2` software spatial FIRs (`H_sw * H_hw ≡ 100% H_total`, freeing `+2.5 to +4.5 dB` of PC USB digital headroom).
4. **Sub-ms Causal + Scheme-C Zero-Crest-Tax `2×2` Headstage + De-Goodharted 7-Gate Signoff (`v2.2.0`):**
   - Enforces **bit-identical left-right geometric mirror symmetry (`M_LL ≡ M_RR`, `M_RL ≡ M_LR` $\implies$ `0.0000 dB` Center, Side, and Hard-Pan symmetry, Gate 4 Side/Ipsi `<= 0.02 dB`)**, **`r22` Haas-wavefront zero crosstalk (`0..0.33 ms RL ≡ 0`, `< -200 dB`) + `+0.365 ms` `620 Hz` spherical head diffraction (`< 0.30 dB` zero comb ripple, `>= 99%` wet-vocal IACC focus retention)**, **ITU-R BS.1770-4 LUFS strictly loudness-matched zero-DSP Dry Bypass**, progressive **`>10.5 kHz` canal-resonance trust cap & focused-Q valley bridging**, `AsyncSinc Accurate` cross-clock resampling, algebraic **$\rho = 0.40$ correlated stereo power conservation** (`|ΔP_0.4| <= 0.25 dB`, `ΔCrestFactor >= -0.15 dB`), `0.67 ms` latency (`pre-ringing < -200 dB`), automatic **32-bit/24-bit USB physical stream locking**, two-sided Gate-2 anti-hiss Hot-SNR bounds, and `0.000%` unseen Holdout limiter clipping (`< -120 dBc` nonlinear two-tone IMD).

## Quick Execution Commands

```bash
python3 scripts/iem_to_hifi.py probe
python3 scripts/iem_to_hifi.py search "<User's IEM Name>"
python3 scripts/iem_to_hifi.py run --iem "<User's IEM Name>" --style velvet_amber_estat --headroom-policy music --edition both --samplerate auto --out ./outputs/<iem_slug>
```

## Reference Documentation
- Requirements: [requirements.txt](../../../requirements.txt)
- Acoustic philosophy (`v2.2.0`): [acoustic_philosophy.md](../../../references/acoustic_philosophy.md)
- Rig calibration & IEM health pre-check: [rig_compensation_guide.md](../../../references/rig_compensation_guide.md)
- Dual-Edition deployment guide: [deployment_guide.md](../../../references/deployment_guide.md)
