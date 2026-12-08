# Measurement Rig Guide, HuiHiFi & Hangout Support & Health Pre-Check (`v2.0.0`)

## 1. Unified Occluded-IEM Impedance Alignment Across HuiHiFi & Hangout.Audio
`iem=>hifi v2.0.0` natively supports all major IEM measurement ecosystems and maps every curve onto a unified **B&K 5128 (`ITU-T P.57 Type 4.3`)** eardrum reference frame using empirically calibrated **occluded-canal acoustic impedance transfer tables** bundled in `resources/targets/`:

| Priority | Measurement Ecosystem & Rig | Typical Sources & Formats | `v2.0.0` Calibration & Coupler Protection |
| :---: | :--- | :--- | :--- |
| **1 (Native)** | **B&K 5128 (`Type 4.3`)** | **Hangout.Audio 5128** (`.txt` / `.csv` single or `L.txt + R.txt`), Earphones Archive, Fox Told Me So, Listener 5128 | Direct native alignment against `velvet_amber_estat_5128.csv`; highest fusion weight (`1.45` local / `1.25` online). |
| **1 (Native)** | **HuiHiFi B&K 4128C / GRAS** | **HuiHiFi (`huihifi.com`)** evaluation `.json` (`RAW_FR`, auto L/R pairing, leak-curve exclusion) or `.txt` / `.csv` | Native `df_4128c_huihifi.csv` & occluded-IEM `delta_4128c_to_5128.csv` alignment (`< 0.4 dB` cross-rig precision) + `8.7 kHz` half-wave resonance protection (`1.45` local weight). |
| **2** | **IEC 60318-4 (`711 Coupler`)** | **Hangout.Audio 711** (1,700+ IEMs `.txt`), 125+ open Squiglink databases (`squig.link`, `pw.squig.link`, `aftersound.squig.link`, `timmyv.squig.link`, `precog.squig.link`, etc.) | Multi-IEM calibrated occluded-canal `delta_711_to_5128.csv` + **automatic `7.4–9.2 kHz` coupler half-wave resonance guard** so 711 metal-tube peaks are never misread as sibilance. |

## 2. Commercial IEM Acoustic Health Pre-Check (`assess_iem_health`)
Before optimizing, `iem=>hifi v2.0.0` runs a 5-dimensional physical health diagnosis on the measured IEM:
1. **Measurement Bandwidth Coverage** (`<= 35 Hz` to `>= 13.5 kHz`);
2. **Sub-Bass Seal Integrity** (`28–55 Hz` vs `105 Hz` drop — catches unsealed fits or open earbuds so bass isn't over-driven into distortion);
3. **Crossover / Phase-Cancellation Notch Guard** (`100 Hz – 9.5 kHz` narrow chasms vs `0.48-Oct` trend — **automatically clamps positive boost over acoustic phase-cancellation notches** so headroom and distortion are never sacrificed trying to fill an un-fillable acoustic notch);
4. **High-Frequency Driver Viability** (`9.5–15 kHz` output);
5. **Binaural Channel Matching** (`L` vs `R` RMSE when dual files or HuiHiFi L+R JSON channels are supplied).

Any reasonably healthy commercial IEM (`HEALTHY_OPTIMAL` or `HEALTHY_ADAPTABLE`) converges smoothly via ultra-low-Q compliance onto the finalized **`velvet_amber_estat`** reference signature (`~0.3–0.8 dB` macro RMSE, zero high-Q ringing, zero dynamic compression).

## 3. Compliance & Fallback Policy for Protected Websites
`iem=>hifi` strictly follows open, ethical data practices and **never bypasses WAFs, CAPTCHAs, or `403`/`468` direct-fetch restrictions**:
- **Open Direct Fetch (Automatic)**: Squiglink's open 5128 & 711 databases (`phone_book.json` + `L.txt`/`R.txt`).
- **Hangout.Audio (`graph.hangout.audio/iem/5128/` & `/711/`)**: Public `phone_book.json` index is queried automatically to locate exact matches and share URLs; export `.txt` from the graph toolbar and pass `--local-fr your_5128.txt --rig 5128`.
- **HuiHiFi (`huihifi.com`)**: Search your IEM in a browser, save the evaluation JSON (`RAW_FR`) or two-column `(Hz, dB)` text/CSV file, and pass `--local-fr your_hui.json --rig 4128c`.
