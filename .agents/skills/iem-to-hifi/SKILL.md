---
name: iem-to-hifi
description: >-
  iem=>hifi: End-to-end acoustic engineering methodology and zero-friction live
  deployment skill for ANY In-Ear Monitor (IEM) plugged directly into a MacBook,
  Windows PC, or USB DAC. Automatically probes the host OS audio interface and
  sample rate, fetches multi-rig FR measurements (Squiglink 5128/711, Hangout
  indices, or structured manual fallback URLs / local .txt/.csv/HuiHiFi .json
  upload), diagnoses the specific IEM's tonal flaws, iteratively optimizes
  Native-Sovereign low-Q transients + 5,000-ear cochlear unmasking + EQ-coupled
  6th-order 1020 Hz vocal-locked 2x2 over-ear headstage to the Pareto physical
  frontier, verifies 6 deterministic safety gates, deploys live with instant
  dry/wet A/B switching, and iterates from listening feedback.
---

# `iem=>hifi` — Universal IEM → Hi-Fi Methodology & Zero-Friction Live Skill

**This skill is a rigorous acoustic engineering methodology, NOT a fixed preset copied from one earphone.**
Target scenario: a user plugs **any regular IEM** directly into a **MacBook (3.5 mm / USB DAC)** or **Windows PC** and asks you to push it to its physical Pareto limit — **large over-ear 3D soundstage & tactile body, lightning-fast bass stop, electrostatic treble transients, and laser-centered vocals** — with zero deployment friction.

## Non-Negotiable Principles

1. **Adapt to Every Specific IEM & Host Rig (Never Hardcode Presets):**
   - Always diagnose the specific IEM's own measured 6-band tonal profile (`sub_30_75hz`, `mud_120_185hz`, `chest_220_380hz`, `vocal_1k3_2k4`, `pinna_2k5_4k8`, `sibilance_6k2_7k8`, `air_10k_15k5`) and adapt sample rate (`96 kHz` vs `48 kHz`) and playback device name from the user's real machine via `probe`.
   - Never fabricate a frequency response curve.
2. **Mandatory Website & Local-Upload Fallback When Auto-Fetch Misses:**
   - If open Squiglink 5128/711 pools do not contain direct downloadable measurements (exit code `2` / `MANUAL_FR_FALLBACK_REQUIRED`), **stop and give the user the exact clickable URLs** (Hangout.Audio 5128/711, HuiHiFi `https://huihifi.com/`, Earphones Archive 5128, Squiglink) so they can download a `.txt`/`.csv`/`.json` FR file or upload their own curve, then resume immediately with `--local-fr <path>`.
   - Strictly respect `403`/`468`/CAPTCHA protections; never bypass WAFs or anti-bot walls.
3. **Clear Every Deployment Obstacle Automatically:**
   - Probe the host audio stack first (`probe`). Detect missing components (`camilladsp`, `BlackHole 16ch`, `SwitchAudioSource` on macOS; `EqualizerAPO` on Windows), provide exact one-click install commands (and install with user consent), match host sample rate (`--samplerate auto`), and load live with `deploy start` plus a gain-matched **Dry Bypass** profile for instant A/B comparison.
   - **Never silently change system volume.** Always tell the user the safe preamp attenuation so they can level-match when comparing.
4. **Native-Sovereign Low-Q + 6-Gate Deterministic Signoff:**
   - Reject high-Q brute-force Diffuse-Field inversion. Every generated profile MUST pass all 6 deterministic gates (`verification_6gates.all_6_gates_passed == true`: `≥ +1.50 dB` worst-case headroom, 6 adversarial `0 dBFS` `8×` true-peak tests `< -1.5 dBTP`, EQ-coupled 13-band 1/3-octave written-FIR laser centering, `0.0 μs` ITD, `< -150 dB` pre-ringing, `< -180 dBc` two-tone IMD) and visual inspection of the 4K showcase PNG before live deployment.

---

## End-to-End Execution Playbook (Follow Step-by-Step)

### Step 1 — Check Python Deps & Probe the User's Real Audio Interface
```bash
python3 -c "import numpy, scipy, yaml, matplotlib; print('DEPS_OK')"
python3 scripts/iem_to_hifi.py probe
```
- If Python deps are missing: install from [requirements.txt](../../../requirements.txt) (`pip install -r requirements.txt`).
- Inspect `probe` JSON output:
  - Note `os` (`macOS` / `Windows` / `Linux`), `recommended_playback_device` (e.g., `外置耳机`, `External Headphones`, or USB DAC), `recommended_samplerate_hz` (`96000` or `48000`), and `missing_dependencies`.
  - If `missing_dependencies` is non-empty, present `one_click_install_commands` and offer to install them so the user hits zero manual roadblocks.
  - On macOS, remind/help ensure BlackHole and the headphone output share the exact same sample rate in Audio MIDI Setup (or run at `48000 Hz` if the user's interface only supports `48 kHz`).

### Step 2 — Search & Fetch Target IEM Frequency Response (With Fallback)
```bash
python3 scripts/iem_to_hifi.py search "<User's IEM Name>"
```
- If open `5128` or `711` downloadable hits exist → go straight to Step 3.
- If zero downloadable hits in the fast core pool → retry with `--all-squig`.
- If still unavailable (or user prefers HuiHiFi / Hangout 5128):
  - Present the fallback URLs cleanly:
    - Hangout.Audio 5128: `https://graph.hangout.audio/iem/5128/` (or exact `?share=...` match)
    - Hangout.Audio 711: `https://graph.hangout.audio/iem/711/`
    - HuiHiFi (`4128C / GRAS 5010`): `https://huihifi.com/`
    - Earphones Archive 5128: `https://earphonesarchive.squig.link/`
    - Squiglink Global Directory: `https://squig.link/`
  - Invite the user to download/export a `.txt` / `.csv` / HuiHiFi `.json` file (or upload an existing measurement file) and supply it via `--local-fr`.

### Step 3 — Adaptive IEM Diagnosis, Pareto Iteration & 6-Gate Verification
Run the full adaptive pipeline (auto-matching host sample rate and playback device):
```bash
# Auto-fetched curve(s):
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --style apex_tactile \
  --spatial apex_full \
  --samplerate auto \
  --hw-bands 8 \
  --out ./outputs/<iem_slug>

# Or with local FR file(s) (REW/Squiglink/Hangout .txt, AutoEq .csv, HuiHiFi .json):
python3 scripts/iem_to_hifi.py run \
  --iem "<User's IEM Name>" \
  --local-fr "/path/to/fr.txt" \
  --rig 5128 \
  --samplerate auto \
  --out ./outputs/<iem_slug>
```
Verify before deploying:
1. Open `outputs/<iem_slug>/iem_to_hifi_full_audit.json` and confirm:
   - `verification_6gates.all_6_gates_passed == true`
   - Inspect `iem_diagnosis` (confirm the EQ addressed the IEM's real measured flaws, not blindly copied another IEM)
   - Inspect `spatial_2x2.pareto_climb_trace` (confirm the spatial engine stopped at the all-green Pareto knee before the `+1.8 dB` overpush cliff)
   - Confirm written-FIR `written_fir_max_250_16k_ild_db <= 0.15` (and all 13 bands balanced)
2. Visually inspect `outputs/<iem_slug>/<iem_slug>_<style>_4k_showcase.png`.

### Step 4 — One-Click Live Deployment & Instant Dry/Wet A/B Comparison
Once verified (and host dependencies from Step 1 are ready), load it live directly to the user's plugged-in headphone jack:

- **macOS (CamillaDSP 64-bit live engine, zero system-volume change):**
  ```bash
  # Launch Apex profile live
  python3 scripts/iem_to_hifi.py deploy start \
    --target ./outputs/<iem_slug>/camilladsp/profile_<iem_slug>_apex_tactile_<rate>k.yml \
    --samplerate <rate>

  # Instant zero-glitch A/B switch to gain-matched Dry Bypass (hear the raw IEM vs iem=>hifi!)
  python3 scripts/iem_to_hifi.py deploy switch \
    --target ./outputs/<iem_slug>/camilladsp/profile_<iem_slug>_dry_bypass_<rate>k.yml

  # Switch back to Apex
  python3 scripts/iem_to_hifi.py deploy switch \
    --target ./outputs/<iem_slug>/camilladsp/profile_<iem_slug>_apex_tactile_<rate>k.yml

  # Safely stop and restore original default audio device anytime
  python3 scripts/iem_to_hifi.py deploy stop
  ```
- **Windows (EqualizerAPO automatic backup & Include install):**
  ```bash
  python3 scripts/iem_to_hifi.py deploy start \
    --target ./outputs/<iem_slug>/equalizer_apo/iem_to_hifi_<iem_slug>_2x2.txt
  # Safely uninstall & restore original config.txt anytime:
  python3 scripts/iem_to_hifi.py deploy stop
  ```
- **Portable Hardware DAC / Dongle (Optional Bonus):** Also show the generated `8/10-band` ultra-low-Q hardware PEQ table (`Pre-gain = 0.0 dB`, negative gains ordered first).

---

## Step 5 — Auditory Feedback Iterative Refinement Loop (Master Tuning Playbook)

**A true AI acoustic engineer does not stop after the first run.** After the user auditions live, diagnose any subjective feedback using this exact physical cause-and-effect map and re-iterate (re-running all 6 gates on every round):

| User Listening Feedback | Physical Root Cause | Exact Adjustment Method |
| :--- | :--- | :--- |
| **"Bass hits hard, but feels slightly slow / loose"** | Low-frequency group delay (`GD60`) too high or low-mid spatial tail (`E2E_LM_T20`) > 7.5 ms | Keep 100% pure minimum-phase EQ (zero all-pass); reduce `120–170 Hz` mud by `-0.5 to -1.0 dB`; tighten velvet decay `tau` on bands 0–2 (`<= 2.2 ms`) so `GD60 < 0.5 ms` & `E2E_LM_T20 < 6.5 ms`. |
| **"Soundstage / over-ear body still feels too small"** | Insufficient `180–2000 Hz` binaural decorrelation (`ChestASW` / `MidASW`) | Use `--spatial apex_full`; verify `ChestASW >= 13%`, `MidASW >= 12%`, `IPD >= 25°`; **never** push past the Pareto cliff where `VCoreIACC < 0.94` or `AzStd > 0.92 dB`. |
| **"Vocals feel unfocused / drifting or too close to my face"** | Diffuse energy leaking into `1–3.6 kHz` vocal core, OR `1.4–2.4 kHz` forwardness | Enforce the 6th-order `1020 Hz` steep low-pass wall (`VCoreIACC >= 0.955`) and dip `1.5–1.8 kHz` gently (`-0.4 to -0.8 dB`, low Q) to step vocals naturally into the stage with instruments. |
| **"Center image tilts slightly Left/Right (~0.2–0.5 dB) or specific male vocals shift right/left"** | **1/3-Oct Goodhart trap**: short-delay low-mid velvet (`185–1020 Hz`) cancels out in 1/3-Oct averages while creating `±4–5 dB` narrowband `1/6-Oct` ERB comb swings that pull individual vocal fundamentals sideways | Eliminate heavy low-mid velvet; use `v1.1` **3-stage symmetric nested zero-bias all-pass decorrelation** (`|AP_L| ≡ |AP_R| ≡ 1.000`, `140–500 Hz` 1/6-Oct max `≤ 0.03 dB`, mean phase `±3°`) + enforce the **43-band 1/6-Oct hard gate (`male ≤ 0.15 dB`, `all 43 ≤ 0.60 dB`)**. |
| **"Specific bass notes feel boomy / fatiguing over long sessions (even without obvious midrange masking)"** | Sub-bass (`25–75 Hz`) stacked > `+5 dB` above 5128 DF `-1 dB/oct` AND/OR `+1.5–2.5 dB` single-ear spatial resonance peaks in `160–350 Hz` | Trim `45 Hz` low shelf gently (`-1.5 to -2.0 dB`, keep `GD60 < 0.8 ms`), flatten `250–320 Hz` upper-bass hump, and use `v1.1` nested all-pass spatialization (`single-ear peak ≤ +0.35 dB` vs `+2.7 dB` with velvet). |
| **"Treble lacks electrostatic snap OR sounds slightly sharp/sibilant"** | High-Q ringing (`CSD > 290 μs`), `6.4–7.5 kHz` true sibilance peak, or `711` `8 kHz` coupler over-correction | Enforce `Q <= 1.8`, verify `HFret >= 98.5%` (keep crossfeed rolled off above `4.8 kHz`), trim `6.5–7.2 kHz` gently if sibilant, or switch `--style apex_warm` / `apex_neutral`. |

## Reference Documentation
- Acoustic philosophy & documented Pareto cliffs: [acoustic_philosophy.md](../../../references/acoustic_philosophy.md)
- Measurement rig hierarchy & compliance policy: [rig_compensation_guide.md](../../../references/rig_compensation_guide.md)
- Multi-platform deployment details: [deployment_guide.md](../../../references/deployment_guide.md)
