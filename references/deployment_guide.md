# Dual-Edition Multi-Platform Deployment Guide (`iem=>hifi v2.2.0`)

By default (`--edition both`), every `iem=>hifi run` simultaneously generates **two complete, 7-gate-verified `< 1 ms` (`0.67 ms`) deployment editions** under `outputs/<iem>/` (plus `README_CHOOSE_EDITION.md`) that deliver the **exact same eardrum sound** (`--style velvet_amber_estat`, `huihifi_df_neutral`, or `jm1_neutral`).

> **Important Rule**: Never turn ON the hardware 8-band EQ while running **Edition A (`pure_software/`)** — otherwise the tonal EQ would be applied twice! Use Hardware EQ **OFF** with `pure_software/`, or Hardware EQ **ON** with `hw_8band_codesign/`.

---

## Edition A — Pure Software Standalone (`outputs/<iem>/pure_software/`)
**Best for**: Plugging your IEM directly into a MacBook / Windows / Linux `3.5 mm` jack, Apple USB-C Dongle, or any USB DAC/Amp with **Hardware EQ OFF**.
- 100% of the chosen target calibration + `< 1 ms` Scheme-C Zero-Crest-Tax `2×2` Headstage is baked into the 4 64-bit convolution FIRs, guarded by a `-0.30 dBFS` (`soft_clip: false`, zero-THD) safety fuse.
- CamillaDSP YAML automatically adapts its device backend (`CoreAudio` on macOS, `Wasapi` on Windows, `Alsa` on Linux) and safely handles special characters in USB DAC names.

### macOS (`CamillaDSP` + `BlackHole 16ch`)
```bash
brew install blackhole-16ch camilladsp switchaudio-osx
python3 scripts/iem_to_hifi.py deploy start \
  --target outputs/<iem>/pure_software/camilladsp/profile_<iem>_pure_software_96k.yml
python3 scripts/iem_to_hifi.py deploy switch \
  --target outputs/<iem>/pure_software/camilladsp/profile_<iem>_pure_software_dry_bypass_96k.yml
```

### Windows (`EqualizerAPO`)
Run `python3 scripts/iem_to_hifi.py deploy start --target outputs/<iem>/pure_software/equalizer_apo` (or copy `equalizer_apo/` into `C:\Program Files\EqualizerAPO\config\iem_to_hifi\` and include `iem_to_hifi_<iem>_pure_software_2x2.txt`).

---

## Edition B — 8-Band Hardware EQ Co-Design (`outputs/<iem>/hw_8band_codesign/`)
**Best for**: USB DAC/Dongles with built-in parametric EQ (**MOONDROP MOONRIVER 3 水解3**, FreeDSP, Dawn Pro/May, **Qudelix-5K**, **FiiO** BTR/KA series, Roon).
- **Why choose Edition B?**
  1. Hardware DSP carries the macro ultra-low-Q (`Q <= 1.80`, negative gains ordered first) tonal EQ, while PC software convolution carries the **exact algebraically decoupled flat residual + `< 1 ms` Scheme-C `2×2` Headstage** (`H_sw * H_hw ≡ 100% H_total`, reconstruction error `< 0.10 dB`)!
  2. Frees an additional **`+2.5 to +4.5 dB` of PC/USB digital headroom** compared to `pure_software/`!
  3. Because Scheme-C `2×2` spatial imposes zero Crest-Factor tax, the 1D target carries zero compensatory treble boost—so unplugging your dongle to a **smartphone / tablet / Switch** sounds completely natural on the go!
