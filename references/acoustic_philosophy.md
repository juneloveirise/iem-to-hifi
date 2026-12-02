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

## 3. Universal 2×2 Headstage Volume × ZeroWobble `1/6-Oct` Symmetry (v1.1 Upgrade)
In-ear monitors bypass the pinna and natural interaural acoustic crossfeed, collapsing the soundstage inside the head. However, naive stereo wideners — and even multi-tap low-mid velvet reflections (`185–1020 Hz`, `3–10 ms`) — hide a subtle **1/3-Octave Goodhart Trap**:
- While wide `1/3-Oct` averages can read `0.000 dB`, narrow `1/6-Oct` ERB bands (`45–115 Hz` wide in the male vocal register `160–500 Hz`) suffer `±4 to ±5 dB` left-right comb swings and `+2.5 dB` single-ear resonance peaks! Individual male vocal fundamentals shift sideways, and specific bass notes hit single-ear resonances and become fatiguing.

`iem=>hifi` v1.1 eliminates this permanently with a pure-math 4-part 2×2 matrix:
1. **3-Stage Symmetric Nested Zero-Bias All-Pass Decorrelator (`|AP_L| ≡ |AP_R| ≡ 1.000000`)**: Interleaved low-Q all-pass poles (`L: 316 / 450 / 791 Hz`, `R: 298 / 536 / 698 Hz`) create lush over-ear chest & mid width (`ChestASW ~14.3%`, `IPD ~24.8°`) with **zero narrowband amplitude ripple** (`140–500 Hz` 1/6-Oct max `0.028 dB`, mean male phase `-2.8°`, `100–1000 Hz` single-ear peak `≤ +0.32 dB`, `SubIACC = 1.00000`, `VCoreIACC = 0.983`).
2. **Restrained Physical Head-Shadow Crossfeed (`175–1900 Hz`, `-20.4 dB`, `0.42 ms` ITD)**: Restores frontal solidity while holding 13-azimuth imaging scatter down to `AzStd = 0.87 dB` and hard-pan L/R symmetry within `+0.002 dB`.
3. **Ultra-Clean High-Frequency Velvet (`1.12–14.5 kHz`)**: Above `1.1 kHz` where ERB bands are wide, light orthogonal velvet delivers open treble air (`AirASW ~3.1%`) while keeping `5.5–16 kHz` direct electrostatic onset `98.8–99.0%` intact and all 43 `1/6-Oct` bands `≤ 0.46 dB`.
4. **Binaural RMS Minimum-Phase De-Combing (`H_dc`)**: Guarantees flat mono-sum neutrality (`0.000 dB` comb error) and `< -215 dB` pre-ringing.

## 4. Documented Pareto Physical Cliffs (When to Stop)
Every optimization hits real physical boundaries:
- **Spatial Volume Cliff**: Pushing diffuse field energy more than `+1.5 to +1.8 dB` beyond the `apex_full` knee simultaneously collapses `VCoreIACC` (`0.96 -> 0.82`), blows up 13-azimuth imaging scatter (`AzStd > 1.35 dB`), slows low-mid tail `T20` (`6.2 ms -> 10.5 ms`), and erodes HF onset purity.
- **Minimum-Phase HF Causal Boundary**: Further flattening `4–16 kHz` overtone group-delay jitter (`GDstd`) below the minimum-phase lower bound trades away `CSD T30` speed and `HiSMR` clarity.
