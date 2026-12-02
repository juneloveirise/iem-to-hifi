# Measurement Rig Guide & Fallback Curve Acquisition

## 1. Rig Hierarchy & Automatic Compensation
`iem=>hifi` automatically tags each curve's measurement rig and maps it onto a unified **B&K 5128 (`ITU-T P.57 Type 4.3`)** perceptual reference frame using MIT-licensed open-source reference tables bundled in `resources/targets/` (credited to Jaakko Pasanen's AutoEq project):

| Priority | Measurement Rig | Typical Sources | Handling in `iem=>hifi` |
| :---: | :--- | :--- | :--- |
| **1 (Best)** | **B&K 5128** | Earphones Archive (`earphonesarchive.squig.link`), Fox Told Me So (`foxtoldmeso.squig.link`), Listener 5128 (`listener.squig.link/5128`), Hangout.Audio 5128 (manual export) | Direct native alignment against `5128 DF -1 dB/oct` + style shaping; highest fusion weight (`1.25`). |
| **2** | **B&K 4128C / GRAS 5010** | HuiHiFi (`huihifi.com`, local JSON/TXT import) | Conservative high-frequency transition to 5128 perceptual frame; high weight (`1.35` when user-supplied). |
| **3** | **IEC 60318-4 (711 Coupler)** | 115+ open Squiglink databases (`squig.link`, `pw.squig.link`, `aftersound.squig.link`, `timmyv.squig.link`, `precog.squig.link`, etc.), Hangout.Audio 711 | Transformed via `delta_711_to_5128.csv` + **automatic `7.2–9.4 kHz` coupler half-wavelength resonance guard** so fixture peaks are never misread as sibilance. |

## 2. Compliance & Fallback Policy for Protected Websites
`iem=>hifi` strictly follows open, ethical data practices and **never bypasses WAFs, CAPTCHAs, or `403`/`468` direct-fetch restrictions**:
- **Open Direct Fetch (Automatic)**: Squiglink's open 5128 & 711 databases (`phone_book.json` + `L.txt`/`R.txt`).
- **Index-Only / Browser-Assisted Fallback**:
  - **Hangout.Audio (`graph.hangout.audio`)**: Public `phone_book.json` index is queried automatically to locate exact matches and share URLs; users can download/export `.txt` from the webpage if needed.
  - **HuiHiFi (`huihifi.com`)**: Currently enforces `HTTP 468` anti-bot protection on direct script requests. Users can search their IEM in a browser, save the curve (JSON/TXT), and pass it via `--local-fr`.

## 3. Supported Local FR File Formats (`--local-fr`)
You can pass one or multiple local measurement files simultaneously (`--local-fr a.txt --local-fr b.json`) for multi-sample fusion:
1. **REW / Squiglink / Hangout `.txt`**: Two or three whitespace/comma-separated columns (`Hz SPL [Phase]`), comment lines starting with `*`, `#`, or `//` automatically skipped.
2. **AutoEq `.csv`**: Standard `frequency,raw` CSV files.
3. **HuiHiFi `.json`**: Official HuiHiFi evaluation JSON containing `data.datas[*].type == "RAW_FR"`.
