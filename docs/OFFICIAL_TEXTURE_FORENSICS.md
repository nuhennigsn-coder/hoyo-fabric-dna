# Official High-Resolution Anime Texture Forensics (10-Model Corpus)

Aggregate statistical audit performed on **10 official model archives** from Google Drive (`Acheron`, `Aglaea`, `Argenti`, `Aventurine`, `BlackSwan`, `Boothill`, `Bronya`, `Castorice`, `DanHengIL`, and `GawrGura`) covering **28 high-res cloth maps (`>=2K`)** and **12 high-res hair maps (`>=2K`)**.

> Only numerical statistics are recorded here for shader calibration; zero proprietary models or textures are distributed in this repository.

## 1. Aggregate Calibration Benchmarks

| Category | Sample Size | Saturation (median `[p10, p90]`) | Luminance `p5 / p50 / p95` (median) | Adjacent `step` (median `[p10, p90]`) | Typical Resolution |
|---|---:|---:|---:|---:|---|
| **Primary / Secondary Cloth** | `n = 28` | **`0.234`** `[0.126, 0.353]` | **`36.6 / 106.2 / 235.0`** | **`2.24`** `[1.30, 2.96]` | `4096×2048` (2:1) HSR · `4096×4096` Hololive · `2048×2048` HSR 1.x |
| **Hair** | `n = 12` | **`0.145`** | **`90.2 / 158.8 / 230.4`** | **`0.82`** | `2048×2048` HSR · `4096×4096` Hololive |

## 2. Per-Model Top High-Resolution Cloth/Hair Maps

| Model | Key Cloth Atlas | Res | `sat` | `L[p5–p95]` | `step` |
|---|---|---:|---:|---:|---:|
| `Acheron` | `衣.png` | `4096×2048` | `0.21` | `31–238` | `2.9` |
| `Aglaea` | `衣.png` | `4096×2048` | `0.19` | `30–232` | `3.6` |
| `Argenti` | `衣.png` | `4096×2048` | `0.25` | `48–216` | `3.0` |
| `Aventurine` | `衣.png` | `4096×2048` | `0.18` | `48–235` | `2.7` |
| `BlackSwan` | `衣.png` | `4096×2048` | `0.24` | `34–240` | `1.9` |
| `Bronya` | `衣服.png` | `2048×2048` | `0.35` | `60–235` | `2.2` |
| `Castorice` | `衣.png` | `4096×2048` | `0.17` | `45–231` | `2.2` |
| `DanHengIL` | `衣.png` | `4096×2048` | `0.22` | `45–235` | `2.8` |
| `GawrGura` | `body.png` | `4096×4096` | `0.36` | `43–244` | `1.0` |

## 3. Direct Engineering Upgrades Applied to `hoyo-fabric-dna` v3.1
1. **Opaque Luminance Headroom Clamp (`L[28..236]`):** Applied automatically in `recolor_with_tritone_ramp(..., hsr_headroom=True)` so Angel-Ring highlights, MatCaps (`mc1/2/3`), and shadow ramps never clip or crush.
2. **Restrained Saturation Option (`max_saturation`):** Optional limiter keeping cloth diffuse painterly (`0.18–0.26`), matching the measured median `0.234`.
3. **Dedicated `metallic_trim_bars` Mode:** Added to `prompt_dna_architect.py` (mode #11), inspired by the dedicated parallel gold/bronze bevel strips packed on official HSR `4096×2048` atlases (`Aglaea`, `Acheron`).
4. **Hair-to-Cloth Transfer Validation:** Official hair maps (`p50=158.8`, `step=0.82`, `sat=0.145`) prove why separating neutral directional structure from shader-driven color & sheen yields maximum reuse and cleanliness.
