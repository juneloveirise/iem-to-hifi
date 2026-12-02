# Core Acoustic Philosophy: Why `iem=>hifi` Rejects Blind DF Inversion

## 1. The High-Q DF Inversion Trap
Conventional AutoEQ pipelines invert an IEM's raw frequency response point-by-point onto a rigid target curve (Harman or strict Diffuse Field). In real ear canals, this creates three severe side effects:
1. **High-Q Ringing & Smeared Transients**: Steep narrow-band peaks/notches (`Q > 3–6`) introduce strong minimum-phase group delay ripples and energy decay tails, killing the effortless electrostatic-like treble snap (`CSD T30`) and tight bass stop.
2. **Coupler Artifact Over-Correction**: On IEC 60318-4 (`711`) couplers, the half-wavelength tube resonance around `7.5–9.0 kHz` is a fixture artifact, not a real eardrum peak for every listener. Blind inversion carves a giant notch there and destroys air/micro-detail.
3. **Headroom Destruction**: Aggressive narrow-band boosts force heavy preamp cuts (`-6` to `-12 dB`), crushing usable dynamic range on portable dongles and 3.5 mm jacks.

## 2. The `iem=>hifi` Native-Sovereign Paradigm
Instead of fighting the IEM driver's physics, `iem=>hifi` works **with** the native transducer response:
- **Ultra-Low-Q Macro Compliance (`Q ≤ 1.8`, `0.44 Oct` projection, soft-clipped `≤ ±4.8 dB`)**: Fixes true macroscopic tonal flaws (sub-bass deficiency, `120–170 Hz` bloat/mud, `1.5–2.2 kHz` shouty forward vocals, `6.4–7.5 kHz` true sibilance) while preserving native micro-transient speed.
- **5,000 Virtual-Ear Asymmetric Cochlear Unmasking**: Optimizes across 5,000 randomized ear-canal insertion depths, tip impedances, and pinna perturbations using a Moore & Glasberg asymmetric auditory filterbank to maximize `8–16.2 kHz` Signal-to-Masker Ratio (`HiSMR` mean & worst-10% `P10`) while suppressing `6.35–7.55 kHz` true sibilance (`P95`) and excitation curvature roughness.
- **Zero Slow All-Pass Filters**: Pure minimum-phase electrical path keeps `60 Hz` group delay `< 0.65 ms`, `221 Hz` `< 0.15 ms`, and `4–16 kHz CSD T30` near the physical impulse limit (`~271–285 μs`).

## 3. Universal 2×2 Headstage Volume × 6th-Order 1020 Hz Vocal Lock
In-ear monitors bypass the pinna and natural interaural acoustic crossfeed, collapsing the soundstage inside the head. Naive stereo wideners or short anti-phase delays (`1–3 ms`) cause two disasters: hollow/drifting center vocals and `±3 dB` left-right ERB tonal wobbles.

`iem=>hifi` solves this with a 5-part IEM-agnostic 2×2 matrix:
1. **Pure-Math Physical Head-Shadow Crossfeed (`170–1950 Hz`, `0.44 ms` ITD)**: Restores out-of-head frontal solidity while keeping `25–80 Hz` sub-bass `IACC = 1.000` (zero bass cancellation).
2. **6th-Order Steep Low-Pass Isolation @ `1020 Hz`**: Allows rich lower-mid chest volume (`ChestASW ~13–15%`, `MidASW ~12–13%`) without leaking decorrelation into the `1–3.6 kHz` vocal core, locking center vocal coherence to `VCoreIACC > 0.95`.
3. **Dual-Independent Orthogonal ERB Velvet Kernels (`3.0–10.6 ms`, fast decay)**: Eliminates metallic comb-filtering (`0.000 dB` binaural comb error) while keeping low-mid decay lightning fast (`E2E_LM_T20 ~6.2 ms`) and `5.5–16 kHz` direct electrostatic onset `> 98.5%` intact.
4. **5-Band Real-Domain Least-Squares Laser Centering (`100–1000 Hz`) + Independent Sub-Low Band**: Eliminates residual left/right tonal tilt across all 13 critical 1/3-octave bands (`100 Hz–16 kHz`) AND preserves hard-pan (`L-only` vs `R-only`) symmetry within `±0.2 dB`.
5. **Binaural RMS Minimum-Phase De-Combing (`H_dc`)**: Guarantees flat mono-sum tonal neutrality (`0.000 dB` comb error) and negligible pre-ringing (`< -180 dB`).

## 4. Documented Pareto Physical Cliffs (When to Stop)
Every optimization hits real physical boundaries:
- **Spatial Volume Cliff**: Pushing diffuse field energy more than `+1.5 to +1.8 dB` beyond the `apex_full` knee simultaneously collapses `VCoreIACC` (`0.96 -> 0.82`), blows up 13-azimuth imaging scatter (`AzStd > 1.35 dB`), slows low-mid tail `T20` (`6.2 ms -> 10.5 ms`), and erodes HF onset purity.
- **Minimum-Phase HF Causal Boundary**: Further flattening `4–16 kHz` overtone group-delay jitter (`GDstd`) below the minimum-phase lower bound trades away `CSD T30` speed and `HiSMR` clarity.
