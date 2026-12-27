# Open-Source Shader Dissection (`HoyoToon` + `lilToon`) & 16-Model Cross-Game Corpus

Forensic findings from dissecting public repositories (`Hoyotoon/HoyoToon`, `lilxyzw/lilToon`) and **16 official model archives** across **Honkai: Star Rail**, **Genshin Impact**, and **Hololive**.

> Only architectural findings, shader channel contracts, and numerical statistics are recorded here; zero proprietary assets or shader code are redistributed.

## 1. Cross-Game High-Resolution Texture Benchmarks (16 Models)

| Corpus | Cloth Maps | `sat` (median) | `L[p5 / p50 / p95]` (median) | `step` (median) | Typical Cloth Atlas |
|---|---:|---:|---:|---:|---|
| **HSR + Hololive** (`10` models) | `n = 28` | **`0.234`** | **`36.6 / 106.2 / 235.0`** | **`2.24`** | `4096×2048` (2:1) |
| **Genshin Impact** (`6` models) | `n = 5` | **`0.258`** | **`27.1 / 160.4 / 237.3`** | **`2.75`** | `2048×2048` (1:1) |

Genshin per-model highlights (`babala`, `gy`, `lisha`, `ningguang`, `ying`, `tsaritsa`):
- `ningguang` `衣服.png`: `2048×2048`, `sat=0.43`, `L[27..237]`, `step=3.7`
- `lisha` `衣服.png`: `2048×2048`, `sat=0.31`, `L[0..241]`, `step=3.4`
- `gy` `服.png`: `2048×2048`, `sat=0.26`, `L[0..242]`, `step=2.8`
- `babala` `服.png`: `2048×2048`, `sat=0.15`, `L[53..232]`, `step=2.5`
- `ying` `衣服.png`: `2048×2048`, `sat=0.12`, `L[74..224]`, `step=2.0`

**Takeaway:** Both HSR (`p95=235.0`) and Genshin (`p95=237.3`) reserve headroom below `240` and keep cloth diffuse saturation around **`0.23–0.26`**, validating our `L[28..236]` clamp in `hoyo-fabric-dna` v3.1.

## 2. `Hoyotoon/HoyoToon` Exact Channel Mapping Across 4 Engines

| Engine | Packed Data Maps | Key Fabric / Specular Feature | Mapping from `hoyo-fabric-dna` v3.1 |
|---|---|---|---|
| **Genshin Impact** | `_LightMapTex` + `_PackedShadowRampTex` + `_MTSpecularRamp` | `_MTShininess = 90.0`, `_ShadowRampWidth = 1.0`, `LightMap.B` AO toggle | `ilm_mask.R` → spec mask, `ilm_mask.G` → AO, `ilm_mask.B` → metal ramp gate |
| **Honkai: Star Rail** | `_LightMap` + `_StockRangeTex` + `_MatCapTex` | Built-in **Stockings model** (`_Stockcolor`, `_StockDarkcolor`, `_StockDarkWidth`, `_StockRoughness`) + `_MatCapStrengthInShadow` | Directly matches our `sheer_stocking_gradient` mode & `shadow_mask=0.42` |
| **Zenless Zone Zero** | `_N` (`RG=Normal`, `B=Shadow`) + `_M` (`R=MatID`, `G=Metallic`, `B=SpecularMask`) | Up to **5 layered MatCaps** (`AlphaBlended / Add / Overlay`) | Repack `normal_gl.RG` + `ilm_mask.G` into `_N`; `fabric_class ID` + `ilm_mask.B` + `ilm_mask.R` into `_M` |
| **Wuthering Waves (WWMI)** | `_Normal_Roughness_Metallic` (`RG=Normal`, `B=Roughness`, `G=Metallic`) + `_TypeMask` | **`_AnistropyNormalInt`** + **`_MaskShadowOffsetStrength = 0.42`** | Flip `normal_gl.G` (`-Y`), use `flow_dir.png` for anisotropic intensity, `0.42` shadow floor |

## 3. `lilxyzw/lilToon` Takeaways for Anime Cloth & Cutouts
- Modular **render-queue / pass split** (`opaque`, `cutout`, `transparent`, `fur`, `fur_cutout`) aligns cleanly with our `OPAQUE` / `CLIP` / `BLEND` alpha modes in `_shader_contract.json`.
- Built-in **Ramp Baker (`ltspass_bakeramp.shader`)** confirms our approach of driving stylized cloth shading via clean neutral value maps + compact Tri-Tone ramps.

## 4. Planned Next Upgrade (`v3.2` Roadmap)
- Add an **Engine Exporter** (`export_for_engine(bundle_dir, target="zzz"|"wwmi"|"genshin"|"hsr"|"liltoon")`) that automatically repacks our 7 canonical `hoyo-fabric-dna` channels into exact `_N`/`_M` (ZZZ), DX-Normal `_NRM` (WWMI), or `_LightMap` (HSR/Genshin) textures!
