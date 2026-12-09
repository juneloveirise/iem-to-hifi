# Dual-Edition Multi-Platform Deployment Guide (`iem=>hifi v2.1.0`)

By default (`--edition both`), every `iem=>hifi run` simultaneously generates **two complete, 7-gate-verified deployment editions** under `outputs/<iem>/` (plus `README_CHOOSE_EDITION.md`) that deliver the **exact same finalized `velvet_amber_estat` eardrum sound** — let the user freely pick whichever fits their setup!

> **Important Rule**: Never turn ON the hardware 8-band EQ while running **Edition A (`pure_software/`)** — otherwise the tonal EQ would be applied twice! Use Hardware EQ **OFF** with `pure_software/`, or Hardware EQ **ON** with `hw_8band_codesign/`.

---

## Edition A — Pure Software Standalone (`outputs/<iem>/pure_software/`)
**Best for**: Plugging your IEM directly into a MacBook / Windows PC `3.5 mm` jack, Apple USB-C Dongle, or any USB DAC/Amp with **Hardware EQ OFF**.
- 100% of the Velvet-Amber Electrostatic tonal calibration + `2×2` MirrorLock Dipole Headstage is baked into the 4 64-bit convolution FIRs.

### macOS (`CamillaDSP` + `BlackHole 16ch`)
```bash
# 1. One-time install
brew install blackhole-16ch camilladsp switchaudio-osx

# 2. Launch Pure-Software Edition live (never touches system volume)
python3 scripts/iem_to_hifi.py deploy start \
  --target outputs/<iem>/pure_software/camilladsp/profile_<iem>_pure_software_96k.yml

# 3. Instant 0.2s A/B switch to gain-matched Dry Bypass
python3 scripts/iem_to_hifi.py deploy switch \
  --target outputs/<iem>/pure_software/camilladsp/profile_<iem>_pure_software_dry_bypass_96k.yml
```

### Windows (`EqualizerAPO`)
Copy `outputs/<iem>/pure_software/equalizer_apo/` into `C:\Program Files\EqualizerAPO\config\iem_to_hifi\` and include `iem_to_hifi_<iem>_pure_software_2x2.txt` in `config.txt` (safe preamp is already baked into the 32-bit float WAVs).

---

## Edition B — 8-Band Hardware EQ Co-Design (`outputs/<iem>/hw_8band_codesign/`)
**Best for**: USB DAC/Dongles with built-in parametric EQ (**MOONDROP MOONRIVER 3 水解3**, FreeDSP, Dawn Pro/May, **Qudelix-5K**, **FiiO** BTR/KA series, Roon).
- **Why choose Edition B?**
  1. The hardware DSP carries the macro ultra-low-Q (`Q <= 1.80`) tonal EQ, while the PC software convolution carries the **exact algebraically decoupled residual + `2×2` Electrostatic Dipole Headstage** (`H_sw * H_hw ≡ 100.000% H_total`)!
  2. When you unplug your dongle from your computer and plug it into your **phone / tablet / Switch**, your IEM keeps its tuned 8-band Velvet-Amber tonal balance on the go!
  3. **True Two-Stage Headroom Saving & Zero-Clipping Guarantee**: Negative-gain bands are ordered first (`Slot 1..`) so fixed-point DSPs never clip between biquad stages. Because macro tonal EQ is offloaded to hardware, the PC software stage only needs a light spatial preamp (saving **`+1.5 to +4.0 dB` of PC/USB digital headroom** compared to `pure_software`!), while the printed hardware `Preamp` protects `0 dBFS` full-scale DAC output (`0.0 dB` is also clip-free on 32-bit float DSP dongles like MOONRIVER 3 水解3 when using hardware volume attenuation)!

### Step 1: Write the 8-Band Hardware PEQ Table
Open `outputs/<iem>/hw_8band_codesign/hardware_peq/<iem>_8band_peq.txt` (or `.json`):
- Enter `Filter 1` through `Filter 8` (`PK`) in exact slot order (`1 → 8`), set **Hardware `Pre-gain`** to the printed `Preamp` value (or `0.0 dB` on 32-bit float DSP dongles like MOONRIVER 3 水解3 at normal attenuated listening volume), and switch Hardware EQ **ON**.
  *(Note: For standalone smartphone use without PC software preamp, use the `portable_standalone_pre_gain_db` value noted in the header of `<iem>_8band_peq.txt`).*

### Step 2: Load the Paired Decoupled `2×2` Software Convolution
- **macOS (`CamillaDSP`)**:
  ```bash
  python3 scripts/iem_to_hifi.py deploy start \
    --target outputs/<iem>/hw_8band_codesign/camilladsp/profile_<iem>_hw8band_codesign_96k.yml
  ```
- **Windows (`EqualizerAPO`)**:
  Copy `outputs/<iem>/hw_8band_codesign/equalizer_apo/` into `C:\Program Files\EqualizerAPO\config\iem_to_hifi\` and include `iem_to_hifi_<iem>_hw8band_codesign_2x2.txt`.
