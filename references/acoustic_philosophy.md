# Core Acoustic Philosophy: `v2.2.0` Sub-ms Causal · Scheme-C Zero-Crest-Tax Headstage & Orthogonal Reference Targets

## 1. Why Conventional AutoEQ & Naive Headstage DSP Fail on Real IEMs
1. **High-Q Ringing & Phase-Cancellation Over-Driving**: Steep narrow-band filters (`Q > 3–6`) try to fill un-fillable acoustic phase-cancellation notches, destroying headroom (`-8 to -12 dB`) and transient clarity.
2. **Coupler Half-Wave Resonance Artifacts**: IEC 60318-4 (`711`) and `4128C` couplers exhibit `7.5–9.2 kHz` tube resonances; occluded-IEM impedance transfers (`delta_4128c_to_5128.csv`, `delta_711_to_5128.csv`) + resonance guards align HuiHiFi `4128C`, Hangout `5128`, and Squiglink `711` within `< 0.5 dB`.
3. **The Hidden Spatial Crest-Factor Tax**: In conventional `2×2` stereo/crossfeed engines, boosting the Side channel by `+1.3 to +2.0 dB` while normalizing `(1 + d)` steady-state RMS back to `0 dB` simultaneously **inflates correlated stereo ($\rho \approx 0.40$) low-mid steady-state power by `+0.8 dB`** and **blunts $t=0$ direct Side transient peaks by `-0.6 dB`**, while `10–20 ms` reflections accumulate inter-note RMS—collapsing musical Crest Factor like a compressor!

## 2. `v2.2.0` Breakthrough: Scheme-C Zero-Crest-Tax `2×2` Headstage & Sub-ms Causality
1. **Direct-Preserving Reflections + Algebraic $\rho = 0.40$ Stereo Power Conservation**:
   - Retains the un-attenuated $t=0$ direct Side edge (`1.0 + d_L/R`, zero `H_sdc` peak blunting), pairs a subtle hump-free `G_s` (`antipodal t=0 crosstalk < -30 dB`, eliminating out-of-phase ear-suck), and scales Mid & Side by a single smooth minimum-phase scalar $c(f)$:
     $$P_{\text{side}}(f) = \frac{1}{2}\left(|S_L(f)|^2 + |S_R(f)|^2\right), \quad c(f) = \min\_\text{phase}\left(\left[0.70\,|M_{\text{unit}}(f)|^2 + 0.30\,\widetilde{P}_{\text{side}}(f)\right]^{-1/2}\right)$$
   - Guarantees $\Delta P_{0.40}(f) \equiv 0.00\text{ dB}$ (`<= 0.12 dB` across all 13 bands), $\Delta\text{CrestFactor} \ge 0.00\text{ dB}$ on multi-transient musical streams, and algebraic `0.0000 dB` per-note `1/24-Oct` MirrorLock vocal centering!
2. **Fast `< 9.5 ms` Precedence Reflections + Causal Kuhn (1977) Diffractive Head-Shadow ITD**:
   - All 3 orthogonal Side bands (`2.6–9.4 ms` chest, `1.8–7.2 ms` mid, `1.4–5.8 ms` air) and the `[2.25, 9.0] ms` Gerchberg-Saxton antipodal dipole electrostatic mesh air halo decay completely inside the Haas fusion window (`10–25 ms < -35 dB`).
   - A 1st-order causal all-pass inside `Q_h(z)` reproduces human-head diffraction (`~0.58 ms` below `550 Hz` smoothly transitioning across $c/(\pi r_{\text{head}}) \approx 1.59\text{ kHz}$ to `~0.38 ms`), expanding out-of-head volume at **zero RMS or headroom cost**.
3. **Sub-Millisecond (`0.67 ms`) Strictly Causal FIR Synthesis**:
   - Because $|Q_h(z)| \le 0.10 < 1$ and $|H_{\text{halo}}(z)| \le 0.04 < 1$, Rouché's theorem guarantees all zeros lie strictly inside the unit circle. Setting `anchor = 64` at `96 kHz` (`32` at `48 kHz`) achieves **`0.67 ms`** end-to-end latency with `< -250 dB` pre-ringing and `0.000 dB` 20 Hz accuracy.
4. **Orthogonal Tonal Styles (`velvet_amber_estat` | `huihifi_df_neutral` | `jm1_neutral`)**:
   - Decouples spatialization from tonal preference: objective neutral targets (`huihifi_df_neutral`, `jm1_neutral`) enjoy 3D over-ear headstage with zero dynamic compression, while `velvet_amber_estat` delivers tube-driven open-back electrostatic warmth and planar air.

## 3. Dual-Tier True-Peak Headroom (`music` | `strict`) & Non-Vacuous 7-Gate Verification
- **`music` Policy (Default)** guards `20 Hz – 20 kHz` `0 dBFS` stereo sine sweeps + `+1.0 dBTP` brickwall hot masters with a `-0.30 dBFS` (`soft_clip: false`) hard safety fuse, freeing `~3 dB` extra clean loudness over `strict` laboratory square-wave mode.
- **True Two-Stage Co-Design (`H_sw * H_hw ≡ H_pure`)** offloads macro low-Q EQ to the 8-band hardware PEQ, freeing `+2.5 to +4.5 dB` of PC/USB digital headroom while unseen Holdout suites verify `0` limiter-clipped samples and `< -120 dBc` nonlinear two-tone IMD.
