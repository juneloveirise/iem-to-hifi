# Multi-Platform Deployment Guide (`iem=>hifi`)

Every `iem=>hifi run` generates ready-to-use files for desktop convolution AND portable hardware PEQ:

## 1. macOS (Full 64-bit 2×2 Headstage via CamillaDSP + BlackHole)
1. Install virtual loopback & Rust DSP engine:
   ```bash
   brew install blackhole-16ch camilladsp switchaudio-osx
   ```
2. Open **Audio MIDI Setup** and set both `BlackHole 16ch` and your DAC / `External Headphones` to **96,000 Hz** (or 48,000 Hz if you ran `--samplerate 48000`).
3. Verify the generated YAML (zero errors):
   ```bash
   camilladsp --check outputs/<iem>/camilladsp/profile_<iem>_apex_tactile_96k.yml
   ```
4. Set macOS default output to `BlackHole 16ch`, then launch:
   ```bash
   camilladsp outputs/<iem>/camilladsp/profile_<iem>_apex_tactile_96k.yml
   ```
   > **Tip**: Update `devices.playback.device` inside the YAML if your USB DAC name differs from `External Headphones` (or pass `--playback-device "Your DAC Name"` when running `iem_to_hifi.py`).

## 2. Windows (Full 2×2 Headstage via EqualizerAPO)
1. Install **EqualizerAPO** and attach it to your headphone / USB DAC output device via Configurator.
2. Copy the entire `outputs/<iem>/equalizer_apo/` folder into `C:\Program Files\EqualizerAPO\config\iem_to_hifi\`.
3. Add one line to your main `config.txt`:
   ```text
   Include: iem_to_hifi/iem_to_hifi_<iem>_2x2.txt
   ```
4. Set Windows Sound Control Panel output sample rate to match (`96000 Hz` or `48000 Hz`). The safe preamp is already baked into the 32-bit float WAV impulses for guaranteed zero clipping.

## 3. Linux / Raspberry Pi (CamillaDSP ALSA / PipeWire)
Edit `devices.capture` and `devices.playback` in the generated CamillaDSP YAML to use `Alsa` or `Pulse`/`PipeWire` devices while keeping all `filters`, `mixers`, and `pipeline` untouched.

## 4. Portable DAC / Dongle Hardware PEQ (Zero PC Required)
Open `outputs/<iem>/hardware_peq/<iem>_8band_peq.txt` (or `.json`):
- **MOONDROP MOONRIVER 3 / FreeDSP / Dawn Pro / May**: Enter the 8 `PK` bands **in exact slot order 1 → 8** (negative gains first prevent intermediate clipping) with `Pre-gain = 0.0 dB`.
- **Qudelix-5K / FiiO BTR15 / Hiby / Poweramp / Roon**: Run with `--hw-bands 10` for 10-band ultra-low-Q fit (`RMSE < 0.05 dB`) and apply the recommended `Preamp` listed at the top of the `.txt` file.
