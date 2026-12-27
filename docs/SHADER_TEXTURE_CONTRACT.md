# HoYoverse Fabric Texture ↔ Shader Contract v3.0

**Status:** Authoritative Specification (`hoyo-fabric-dna` v3.0.0)  
**Scope:** Canonical texture-to-shader data contract connecting Nano Banana prompt generation (`prompt_dna_architect.py`), 7-channel Pattern DNA decomposition (`pattern_dna_engine.py`), and cross-engine NPR shaders (`hoyo_fabric_dna_shader.py`, Unity/HoyoToon, Unreal/WWMI).

---

## 1. Exact 7-Channel Pattern DNA Bundle

Every decomposed fabric DNA asset `{name}` emits **7 deterministic PNG textures**, plus `{name}_shader_contract.json` (machine-readable binding manifest) and `{name}_manifest.json` (extraction & QA record).

| # | Channel Key | Filename | Mode / Bit Depth | Colorspace | Packing & Range | Shader Role |
|---|---|---|---|---|---|---|
| 1 | `neutral_value` | `{name}_neutral_value.png` | `L` (8-bit grayscale) | `Non-Color` | `[0, 1]` percentile-normalized luminance (`p2–p98` cloth, `p1–p97` lace) | Drives **3-stop Tri-Tone Cloth Ramp** (`Shadow → Mid → Highlight`) and metallic base ramp. |
| 2 | `ink_lineart` | `{name}_ink_lineart.png` | `RGBA` (8-bit/ch) | `Non-Color` | `RGB=(0,0,0)` black base; `A=[0, 1]` DoG + noise-gated stroke opacity | Independent **hue-shifted anime ink overlay**; tinted in shader to dark palette-harmonic ink. |
| 3 | `height_relief` | `{name}_height_relief.png` | `L` (8-bit grayscale) | `Non-Color` | `[0, 1]` centered at `0.50` (mid-frequency + high-frequency detail; masked by `alpha` on lace) | Relief source for Sobel normal generation, optional micro-parallax, and depth bias. |
| 4 | `normal_gl` | `{name}_normal_gl.png` | `RGB` (8-bit/ch) | `Non-Color` | OpenGL tangent-space: `R=+X`, `G=+Y` (up), `B=+Z` (out); flat=`(128,128,255)` | Wrapped Sobel normal for **3D stitched embroidery bevel** and sheen dot-product perturbation. |
| 5 | `flow_dir` | `{name}_flow_dir.png` | `RGB` (8-bit/ch) | `Non-Color` | Double-angle structure tensor: `R=0.5+0.5·cos(2θ)`, `G=0.5+0.5·sin(2θ)`, `B=anisotropy_confidence` `[0,1]` | Aligns **Angel-Ring anisotropic sheen** tangent direction with actual weave grain & pleat flow. |
| 6 | `alpha_cutout` | `{name}_alpha_cutout.png` | `L` (8-bit grayscale) | `Non-Color` | `[0, 1]` binary-friendly cutout (`0.0`=hole, `1.0`=opaque); lace edges decontaminated | Drives alpha clip (`threshold=0.45`) or sheer blend; zero-halo cutout over porcelain/pastel silk. |
| 7 | `ilm_mask` | `{name}_ilm_mask.png` | `RGBA` (8-bit/ch) | `Non-Color` | **R:** Anisotropic Sheen · **G:** Shadow/AO Cavity Bias · **B:** Metallic/Gold Thread ID · **A:** Alpha/Sheer Cutout | Master HoYoverse-style **material control mask** regulating sheen, shadow gating, metalness, and opacity. |

> **Colorspace Invariant:** All 7 Pattern DNA texture channels are **data maps** and **MUST** be sampled in `Non-Color` (linear / raw) colorspace. Palette colors (`shadow_srgb`, `mid_srgb`, `high_srgb`, `ink_srgb`, `metallic_srgb`) are defined in `sRGB` and converted to linear via exact IEC 61966-2-1 transfer function before shader evaluation.

### 1.1 `ILM` Channel Packing Invariants

| Channel | Name | Meaning | Non-Negotiable Rule |
|---|---|---|---|
| `ILM.R` | Anisotropic Sheen | Specular / Angel-Ring silk intensity mask | `0.0` = strictly dead matte; `1.0` = peak anisotropic ribbon response. |
| `ILM.G` | Shadow / AO Cavity Bias | Baked cavity & fold-shadow gate | Multiply `ILM.R * ILM.G` in shader. Fabric shadow floor uses **`~0.42`** so satin sheen dims cleanly in valleys without pure-black collapse. |
| `ILM.B` | Metallic / Gold Thread ID | Embroidery / metallic foil / hardware isolation | Despeckled via median filter + smoothstep; drives 3-stop burnished metallic ramp (`Shadow → Rich Gold/Silver → Champagne Glint`). |
| `ILM.A` | Alpha / Sheer Cutout | Cutout opacity or sheer stocking/organza density | Matches `alpha_cutout`; `1.0` on opaque cloth, `[0,1]` on scalloped lace/sheer trims. |

### 1.2 Double-Angle `flow_dir` Decoding

Because fiber/pleat tangents are undirected (`θ` and `θ + π` share the same highlight orientation), `flow_dir` encodes `2θ`:

```text
gx = flow_dir.R * 2.0 - 1.0      // cos(2θ)
gy = flow_dir.G * 2.0 - 1.0      // sin(2θ)
theta = 0.5 * atan2(gy, gx)      // tangent angle in [-π/2, +π/2]
tangent = (cos(theta), sin(theta), 0.0)
confidence = flow_dir.B          // 0.0 = isotropic fallback, 1.0 = strong grain/pleat
```

When `confidence → 0.0`, shaders gracefully blend toward the default UV tangent so isotropic grounds never produce noisy sheen banding.

### 1.3 `{name}_shader_contract.json` Schema

Each decomposed bundle emits `{name}_shader_contract.json` alongside its PNGs so loaders (Blender, Unity, Unreal) configure colorspace, tiling, and material defaults automatically:

```json
{
  "contract_version": "3.0.0",
  "asset_name": "baroque_brocade",
  "mode": "brocade",
  "fabric_class": "brocade_gold",
  "resolution": [1024, 1024],
  "seamless_u": true,
  "seamless_v": true,
  "channels": {
    "neutral_value": { "path": "baroque_brocade_neutral_value.png", "colorspace": "Non-Color", "encoding": "L" },
    "ink_lineart":   { "path": "baroque_brocade_ink_lineart.png",   "colorspace": "Non-Color", "encoding": "RGBA(0,0,0,ink)" },
    "height_relief": { "path": "baroque_brocade_height_relief.png", "colorspace": "Non-Color", "encoding": "L" },
    "normal_gl":     { "path": "baroque_brocade_normal_gl.png",     "colorspace": "Non-Color", "encoding": "OpenGL(+X,+Y,+Z)" },
    "flow_dir":      { "path": "baroque_brocade_flow_dir.png",      "colorspace": "Non-Color", "encoding": "cos2t,sin2t,conf" },
    "alpha_cutout":  { "path": "baroque_brocade_alpha_cutout.png",  "colorspace": "Non-Color", "encoding": "L" },
    "ilm_mask":      { "path": "baroque_brocade_ilm_mask.png",      "colorspace": "Non-Color", "encoding": "R=Sheen,G=Shadow,B=Metal,A=Alpha" }
  },
  "recommended_shader_defaults": {
    "uv_repeat": [2.0, 2.0],
    "normal_strength": 0.65,
    "sheen_strength": 0.55,
    "sheen_width": 0.22,
    "ink_weight": 0.58,
    "metallic_strength": 0.92,
    "rim_strength": 0.22,
    "use_alpha_clip": false,
    "view_transform": "Standard",
    "raytraced_ao": false
  }
}
```

### 1.4 Automated QA Gate Invariants

| Metric | Pass Condition | Purpose |
|---|---|---|
| Seamless U | `avg_u_seam_diff_255 <= 15.0` **OR** `u_seam_ratio <= 1.25` | Dual-band toroidal wrap continuity at `u=0 ↔ u=1` without muddy mid-seam contrast loss. |
| Seamless V (4-way tiles) | `avg_v_seam_diff_255 <= 15.0` **OR** `v_seam_ratio <= 1.25` | Toroidal wrap continuity at `v=0 ↔ v=1` for `brocade`, `weave`, and 4-way tiles. |
| Dynamic Range | `dynamic_range_255 >= 45.0` (`p98 - p2`) | Prevents flat/washed value maps that collapse Tri-Tone Ramp separation. |
| Colorspace Compliance | All 7 channels `Non-Color`; zero sRGB-encoded data maps | Preserves linear math for Sobel normals, `cos(2θ)` flow vectors, and `ILM` masks. |

---

## 2. Fabric Material Class Calibration Table (8 Classes)

All extraction calibration (`pattern_dna_engine.py`), prompt presets (`prompt_dna_architect.py`), and shader profiles (`hoyo_fabric_dna_shader.py`) share these exact 8 `fabric_class` IDs.

| `fabric_class` | `ILM.R` (Sheen) | `ILM.G` (Shadow Bias) | `ILM.B` (Metal ID) | `ILM.A` (Alpha) | Angel-Ring Sheen Sharpness (`width` / `power`) | Normal Strength | Ink Weight | Rim Behavior |
|---|---|---|---|---|---|---|---|---|
| `silk_satin` | `0.55 – 0.95` | `0.42 – 0.96` | `0.00 – 0.15` | `1.00` | Tight ribbon (`0.14` / sharp crisp band) | `0.25 – 0.35` | `0.45 – 0.55` | Soft cool/warm Fresnel lip (`0.28–0.38`) enhancing glossy folds |
| `velvet_matte` | `0.04 – 0.22` | `0.28 – 0.80` | `0.00 – 0.08` | `1.00` | Broad diffuse lift (`0.58` / near-matte) | `0.30 – 0.42` | `0.62 – 0.72` | Strong **grazing plush rim** (`0.50–0.65`, tinted toward highlight) |
| `brocade_gold` | `0.22 – 0.96` | `0.42 – 1.00` | `0.00 – 0.98` (bimodal motif) | `1.00` | Medium-sharp (`0.22` / crisp on thread) | `0.55 – 0.75` | `0.55 – 0.65` | Subtle metallic-tinted edge glint (`0.20–0.30`) |
| `lace_sheer` | `0.28 – 0.82` (×`α`) | `0.55 – 0.98` | `0.00 – 0.60` (×`α`) | `0.00 – 1.00` (cutout) | Crisp thread sheen (`0.24`) | `0.45 – 0.60` | `0.58 – 0.68` | Delicate airy backlit rim (`0.35–0.45`, alpha-weighted) |
| `leather_gloss` | `0.45 – 0.90` | `0.36 – 0.95` | `0.00 – 0.35` (buckles/studs) | `1.00` | Razor-sharp hard spec (`0.10` / stepped cel) | `0.48 – 0.62` | `0.68 – 0.78` | Tight high-contrast specular rim (`0.42–0.55`) |
| `knit_wool` | `0.02 – 0.16` | `0.32 – 0.86` | `0.00` | `1.00` | Suppressed / very wide (`0.70`) | `0.58 – 0.78` | `0.50 – 0.62` | Soft powdery Fresnel fuzz (`0.38–0.48`) |
| `cyber_tech` | `0.38 – 0.85` | `0.40 – 0.98` | `0.15 – 0.85` (traces/trim) | `1.00` | Anisotropic linear streak (`0.16` / stepped) | `0.50 – 0.68` | `0.62 – 0.72` | Sharp neon/cool-shifted tech rim (`0.45–0.60`) |
| `organza_iridescent` | `0.48 – 0.98` | `0.52 – 1.00` | `0.00 – 0.30` (shimmer) | `0.25 – 0.85` (sheer) | Dual-band airy sheen (`0.18` / iridescent tint) | `0.18 – 0.28` | `0.30 – 0.42` | Strong **hue-shifted iridescent Fresnel** (`0.60–0.80`) |

> **Shadow Masking Rule:** In all classes, `sheen_final = ILM.R * ILM.G * sheen_strength * normal_bevel_term * flow_aniso_term`. Velvet and knit keep `ILM.R` suppressed on flat normals and push silhouette brightness to Fresnel rim instead of glossy interior hotspots.

---

## 3. Nano Banana Precision Prompt-Engineering Rules

To guarantee AI-generated sheets decompose cleanly into shader-coherent 7-channel maps without baking unwanted lighting or palette locks, every Nano Banana (`generate_image`) prompt **MUST** enforce the following **Precision Guard Block**:

1. **Strict Monochrome / Neutral Value Separation**
   - Generate grayscale / neutral value-separated maps only (`#000000`–`#FFFFFF`).
   - **Ban:** RGB saturation, baked gold/blue/red dye palettes, color-graded mood filters, iridescent rainbow bakes (iridescence is synthesized in-shader via Fresnel ramp).
   - Keep cloth mid-tones balanced (`~0.35–0.55` value) with distinct darker valley grooves and bright raised embroidery motifs so `p2–p98` normalization yields `dynamic_range_255 >= 45`.

2. **Zero Baked Directional GI & Cast Shadows**
   - **Ban:** directional sunlight, key-to-fill side gradients, vignette falloff, ambient cast shadows, subsurface color bleed, bloom/glow halation.
   - Lighting must be strictly flat ambient albedo/height readability so `height_relief`, `normal_gl`, and `ILM.G` remain free of fake side-lighting artifacts.

3. **Orthographic Flat 2D UV Projection**
   - Edge-to-edge top-down orthographic UV texture sheet filling 100% of frame.
   - **Ban:** perspective foreshortening, curved drapery mockups, mannequins, character bodies, 3D cloth simulations, studio backdrops, border frames, text labels, legends, or watermarks.

4. **Periodic Boundary Guidance**
   - **Horizontal strips** (`fold_drape_strip_dna`, `lace_trim_dna`, `dna_atlas_4row` bands, `multi_trim_atlas_6band` rows): explicitly specify *continuous seamless left-to-right horizontal repeat with matching motif phase and height at left/right edges*.
   - **4-way tiles** (`brocade_pattern_dna`, `seamless_weave_dna`, `anisotropic_flow_dna`): explicitly specify *4-way toroidal seamless repeat matching both left↔right and top↔bottom edges with even motif density across corners*.

5. **Pure Black / Chroma Alpha Key (Cutout & Lace Modes)**
   - For `lace_trim_dna`, `sheer_stocking_gradient` cutouts, and Row 3 of `dna_atlas_4row`: mandate **flat solid pure `#000000` black background** with **zero gray gradients or vignette**, and crisp white/light-gray threads (`#CFCFCF`–`#FFFFFF`) so alpha extraction + edge decontamination produce zero-halo cutouts.

6. **Clean Structural Stroke Separation**
   - Request crisp, continuous anime thread/fold contours rather than photorealistic fuzzy noise, canvas compression grain, or JPEG-like speckles — maximizes DoG `ink_lineart` cleanliness and despeckled `ILM.B` metallic isolation.

---

## 4. Cross-Engine Mapping Table

How the exact same 7-channel Pattern DNA bundle + `_shader_contract.json` maps across target NPR rendering pipelines:

| DNA Channel / Feature | Blender 3.6+ Cycles HLSL-NPR (`hoyo_fabric_dna_shader.py`) | Unity (HoyoToon / miHoYo NPR) | Unreal Engine 5 (WWMI / Toon Cloth) |
|---|---|---|---|
| **Color / View Transform** | **`Standard` view transform** (NEVER `Filmic`/`AgX`). Exact IEC sRGB→Linear conversion. | Linear color space; ACES disabled / custom HoYo LUT tone curve. | Tone Curve disabled / custom NPR post-process (`r.Tonemapper.Film` off). |
| **Ambient Occlusion** | **ZERO raytraced `ShaderNodeAmbientOcclusion`** (prevents inverted-hull Solidify artifacts). Use `ILM.G` + baked vertex colors only. | No SSAO on character cloth; use `ILM.G` (`LightMap.G`) + vertex color AO. | No DFAO/Lumen AO bleed on cloth; drive shadow gate from `ILM.G`. |
| `neutral_value` | `ShaderNodeValToRGB` (3-stop Tri-Tone Cloth Ramp `Shadow → Mid → High`) | Base ramp LUT lookup (`_MainTex` luminance → `_RampMap` U coordinate) | `CurveLinearColorAtlas` or 3-stop `Lerp` chain driven by `neutral_value.R` |
| `ink_lineart` | `A` channel mixes hue-shifted `ink_srgb` (`ShaderNodeMix` RGBA) | Inner line overlay (`_InnerLineTex.A` × `_LineColor`) | `Lerp(ShadedColor, InkColor, InkTex.A * InkWeight)` |
| `normal_gl` | `ShaderNodeNormalMap` (OpenGL `+Y`) → dot product with key light dir for embroidery bevel | Tangent-space `_BumpMap` (direct OpenGL `+Y` match) | Tangent-space Normal (**flip Green `G = 1 - G`** for DirectX `-Y` convention!) |
| `flow_dir` | Decode `2θ = atan2(2G-1, 2R-1)`; rotate anisotropic Angel-Ring tangent weighted by `B` | Anisotropic hair/fabric shift tangent (`_AnisoShiftMap` / `flow_dir.RG`, mask=`B`) | Custom HLSL `Tangent = cos(θ)*T + sin(θ)*B`, lerp by `flow_dir.B` |
| `ILM.R` (Sheen) | Multiplied with `ILM.G`, `sheen_strength`, bevel & flow terms → `ADD` Angel-Ring highlight | `_LightMap.R` (Specular/Aniso intensity mask) | Specular / Angel-Ring ribbon mask |
| `ILM.G` (Shadow Bias) | Multiplies sheen (`~0.42` shadow floor); biases Tri-Tone shadow threshold | `_LightMap.G` (Shadow AO / cavity gate) | Shadow ramp bias & specular cavity gate |
| `ILM.B` (Metallic ID) | Mixes 3-stop burnished metallic ramp (`Shadow → Gold → Glint`) | `_LightMap.B` (MatCap / Metallic Ramp selector) | Metallic MatCap / 3-stop specular mask |
| `ILM.A` / `alpha_cutout` | `ShaderNodeMixShader` (`Transparent BSDF` ↔ `Emission`) with `CLIP` threshold `0.45` | `_MainTex.A` / Alpha Clip (`_Cutoff = 0.45`) or Transparent queue (organza) | Masked Opacity Mask (`Clip = 0.45`) or Translucent (organza/sheer) |
| **Backfacing Inner Lining** | `ShaderNodeNewGeometry.Backfacing` → darker hue-shifted shadow lining (`shadow * (0.62, 0.56, 0.72+0.04)`) | Double-sided pass with darkened backface tint (`_BackFaceColor`) | `TwoSidedSign` node (`< 0` selects darker hue-shifted lining color) |
