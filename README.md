# HoYo Fabric Pattern DNA Studio (`v3.1`)

> **Hair-style directional & color-agnostic Pattern DNA textures for 3D anime clothing** — engineered for **Nano Banana** image generation, calibrated against official HoYoverse HSR 4K/2K diffuse standards, and built to plug cleanly into **Blender 3.6+ Cycles HLSL-NPR**, **Unity/HoyoToon**, and **Unreal/WWMI**.

![HoYo Fabric Pattern DNA v3.0 Verification Sheet](assets/previews/dna_v3_verification_sheet.png)

## Why Pattern DNA instead of one-off garment textures?
Traditional AI clothing textures bake **one color palette, one garment shape, and one lighting angle** into a single rigid image. **Pattern DNA** applies the exact modular philosophy of **HoYoverse hair textures** (directional grain + tri-tone ramp + Angel-Ring sheen + UV-flow reuse) to **3D anime clothing**:

1. **Generate once** — neutral monochrome value sheets via Nano Banana (`generate_image`) with strict shader-coherence guards.
2. **Decompose automatically** — 7 calibrated `Non-Color` NPR channels + `{name}_shader_contract.json`:
   - `*_neutral_value.png` (`L`) — Tri-Tone Cloth Ramp luminance driver
   - `*_ink_lineart.png` (`RGBA`) — clean *Difference-of-Gaussians* structural ink (hue-shiftable)
   - `*_height_relief.png` (`L`) — relief centered at `0.50`
   - `*_normal_gl.png` (`RGB`) — wrapped Sobel OpenGL tangent-space normal map (flip `G` for Unreal/WWMI)
   - `*_flow_dir.png` (`RGB`) — structure-tensor double-angle tangent flow (`cos(2θ), sin(2θ), confidence`) for anisotropic **Angel-Ring** satin sheen
   - `*_alpha_cutout.png` (`L`) — zero-halo cutout mask with periodic edge color decontamination
   - `*_ilm_mask.png` (`RGBA`) — `R=Sheen`, `G=Shadow/AO Cavity Bias`, `B=Metallic/Gold Thread ID`, `A=Alpha`
3. **Reuse infinitely (`<0.2 s`, zero extra AI calls)** — instant Tri-Tone Ramp recoloring, 3-stop burnished metallic embroidery, UV repeat scaling, and `45°` silk bias cuts.

## What's Inside
- **`server/prompt_dna_architect.py`** — **11 Nano Banana modes** (incl. `dna_atlas_4row`, `multi_trim_atlas_6band`, `anisotropic_flow_dna`, `brocade_pattern_dna`, `lace_trim_dna`, `metallic_trim_bars`), **10 aesthetic worlds**, **8 fabric material classes**, **10 palettes**, and `build_prompt_pack()`.
- **`server/pattern_dna_engine.py`** — dual-band FFT toroidal seamless blending (`u_seam_ratio` & `v_seam_ratio <= 1.25`), structure-tensor `flow_dir` extraction, fabric-class ILM calibration, official HSR luminance headroom (`L[28..236]`), and optional saturation restraint.
- **`server/hoyo_fabric_dna_shader.py`** — Blender 3.6+ True Cycles HLSL-NPR shader (`Standard` view transform, zero raytraced `ShaderNodeAmbientOcclusion`, anisotropic Angel-Ring sheen, Fresnel rim glow, automatic darker `Backfacing` inner lining, and `load_dna_bundle_material()`).
- **`server/fabric_dna_mcp.py`** — stdio MCP JSON-RPC 2.0 server exposing 8 tools.
- **`docs/SHADER_TEXTURE_CONTRACT.md`** — formal 7-channel Texture ↔ Shader Contract & cross-engine mapping table.
- **`docs/OFFICIAL_TEXTURE_FORENSICS.md`** — aggregate statistical analysis of official HoYoverse HSR & Hololive high-res textures (no copyrighted assets included).

## Live Verification Highlights
![Live v3.0 Unseen Tests](assets/previews/dna_v3_live_tests.png)

| Bundle | Mode / Class | Resolution | `u_seam_ratio` | `v_seam_ratio` | `avg_u_diff` | QA |
|---|---|---:|---:|---:|---:|---|
| `celestial` | `brocade_pattern_dna` / `brocade_gold` | `2048×2048` | `0.50` | `0.48` | `8.78` | PASS |
| `baroque_brocade` | `brocade_pattern_dna` / `brocade_gold` | `1024×240` | `0.39` | `0.66` | `9.70` | PASS |
| `baroque_fold_sheen` | `fold_drape_strip_dna` / `silk_satin` | `1024×240` | `0.17` | 1D strip | `1.55` | PASS |
| `inazuma_brocade_gold` | `brocade_pattern_dna` / `brocade_gold` | `1024×1024` | `0.25` | `0.35` | `6.52` | PASS |
| `amphoreus_flow_silk` | `anisotropic_flow_dna` / `silk_satin` | `1344×756` | `0.60` | 1D strip | `4.23` | PASS |
| `gothic_lace_sheer` | `lace_trim_dna` / `lace_sheer` | `1344×756` | `0.48` | 1D strip | `0.55` | PASS |

## Quick Start (Python)
```bash
pip install numpy pillow
python3 -c "
import sys
sys.path.insert(0, 'server')
import prompt_dna_architect as pda
import pattern_dna_engine as pde

prompt = pda.build_dna_prompt(mode='brocade_pattern_dna', style='genshin_inazuma', fabric_class='brocade_gold')
print(prompt['recommended_aspect_ratio'], prompt['prompt'][:240])
"
```

## License
Code, prompts, and original Pattern DNA sample sheets are original to this project. Forensic statistics in `docs/` report only aggregate numerical measurements for shader calibration; no proprietary game models or textures are distributed in this repository.
