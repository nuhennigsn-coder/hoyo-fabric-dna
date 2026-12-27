---
name: hoyo-fabric-dna
description: Generate elevated, color-agnostic, hair-style directional & toroidal seamless clothing Pattern DNA sheets with Nano Banana, decompose them into 7-channel shader-coherent NPR bundles (+ `_shader_contract.json`), calibrate across 8 fabric material classes, recolor infinitely with Tri-Tone Ramps, and auto-wire into Blender 3.6+ Cycles HLSL-NPR shaders.
---
# HoYo Fabric Pattern DNA Workflow (v3.0)

Unlike monolithic garment textures or hardcoded colored trim sheets, **Fabric Pattern DNA** brings the flexibility of **HoYoverse hair textures** (directional grain + tri-tone ramp + anisotropic Angel-Ring sheen + UV-flow reuse) to **3D anime clothing**.

See [`docs/SHADER_TEXTURE_CONTRACT.md`](../../docs/SHADER_TEXTURE_CONTRACT.md) for the authoritative channel-packing, colorspace, and cross-engine specification.

## 8 Fabric Material Classes
`silk_satin`, `velvet_matte`, `brocade_gold`, `lace_sheer`, `leather_gloss`, `knit_wool`, `cyber_tech`, `organza_iridescent` — each calibrated with target `ILM` ranges, Angel-Ring sheen sharpness, normal bevel strength, ink weight, Fresnel/rim behavior, and alpha mode (`OPAQUE` / `CLIP` / `BLEND`).

## Step-by-Step Pipeline

1. **Discover Styles, Modes & Classes (`list_dna_styles`):**
   Inspect available aesthetic worlds, 10 Nano Banana precision modes, 8 fabric classes, and default Tri-Tone Ramp palettes.

2. **Build Precision DNA Prompts (`build_dna_prompt` / `build_prompt_pack`):**
   - Pass `mode`, `style`, and `fabric_class` to `build_dna_prompt`, or call `build_prompt_pack(style, fabric_class)` for a coordinated outfit DNA set.
   - Every prompt includes the **Precision Guard Block**: neutral monochrome value separation, zero baked colored GI or directional sunlight, orthographic flat 2D UV flow, periodic boundary guidance, pure `#000000` background key for lace/cutouts, and zero text/watermarks.

3. **Generate Raw Neutral DNA Sheet via Nano Banana (`generate_image`):**
   Pass the prompt and `recommended_aspect_ratio` directly to `generate_image`.

4. **Decompose into 7-Channel NPR DNA Bundle (+ `_shader_contract.json`):**
   - 4-row atlas: `slice_dna_atlas(atlas_path, out_dir, name, upscale=...)`
   - Single tile/strip: `decompose_pattern_dna(input_path, out_dir, name, mode=..., fabric_class=..., upscale=...)`
   Outputs (ALL sampled as `Non-Color`):
   - `{name}_neutral_value.png` (`L`, luminance for Tri-Tone Ramp recoloring)
   - `{name}_ink_lineart.png` (`RGBA`, black base with `A`=hue-shiftable anime ink)
   - `{name}_height_relief.png` (`L`, centered `0.50` embroidery/fold relief)
   - `{name}_normal_gl.png` (`RGB`, OpenGL `+X/+Y/+Z` tangent-space normal bevel)
   - `{name}_flow_dir.png` (`RGB`, double-angle `0.5+0.5*cos(2θ)`, `0.5+0.5*sin(2θ)`, `B=anisotropy_confidence` for Angel-Ring sheen alignment)
   - `{name}_alpha_cutout.png` (`L`, clean cutout/sheer mask)
   - `{name}_ilm_mask.png` (`RGBA`: `R=Sheen`, `G=Shadow/AO Cavity Bias`, `B=Metallic/Gold Thread ID`, `A=Alpha/Sheer Cutout`)
   - `{name}_shader_contract.json` (channel paths, colorspace, recommended UV repeat, normal/sheen/ink/rim calibration)

5. **Verify Seamlessness & Signal Quality (`inspect_dna_qa`):**
   Confirm `qa_pass: true`, `u_seam_ratio <= 1.25` (and `v_seam_ratio <= 1.25` for 4-way tiles), and healthy dynamic range (`>= 45.0 / 255`).

6. **Instant Multi-Palette & UV-Flow Reuse (`recolor_dna_pattern`):**
   Re-tint ANY neutral DNA bundle into unlimited HoYoverse character colorways, UV tile repeats (`repeat_u`, `repeat_v`), and silk bias angles (`bias_deg=45`) with zero extra AI calls.

7. **Inspect Contract & Auto-Wire Blender 3.6+ NPR (`generate_shader_contract_summary` / `server/hoyo_fabric_dna_shader.py`):**
   Call `load_dna_bundle_material(bundle_dir, name, palette_preset=..., fabric_class=...)` to read `{name}_shader_contract.json` and build a `Standard`-view-transform Cycles HLSL-NPR material with anisotropic `flow_dir` Angel-Ring sheen, Fresnel/rim velvet & organza glow, 3-stop burnished metallic ramp, OpenGL normal bevel, hue-shifted ink overlay, and darker `Backfacing` inner lining.
