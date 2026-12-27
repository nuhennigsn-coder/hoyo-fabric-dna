"""
hoyo_fabric_dna_shader.py v3.0 — Blender 3.6+ True Cycles HLSL-NPR Shader for Fabric Pattern DNA.

Upgrades over v2.0:
  - FABRIC_SHADER_PROFILES calibration table for all 8 Fabric Material Classes:
      silk_satin, velvet_matte, brocade_gold, lace_sheer,
      leather_gloss, knit_wool, cyber_tech, organza_iridescent
  - Optional Anisotropic Flow Map (`flow_dir_path`) encoding fiber/pleat tangent direction
    (R=0.5+0.5*cos(2θ), G=0.5+0.5*sin(2θ), B=anisotropy_confidence) driving directional
    Angel-Ring silk sheen bands aligned with real weave & fold grain
  - Fresnel / Layer Weight Rim Glow for velvet fuzz, organza iridescence, and cyber_tech edges
  - OpenGL Tangent-Space Normal Map (`normal_gl_path`) bevel perturbation
  - 3-Stop Burnished Metallic Specular Ramp (shadow -> rich gold/silver -> champagne glint)
  - Standard View Transform compliance (ZERO raytraced ShaderNodeAmbientOcclusion)
  - Automatic darker hue-shifted Backfacing Inner Lining
  - `load_dna_bundle_material(bundle_dir, name, palette_preset=..., fabric_class=...)`
    auto-loading `{name}_shader_contract.json` and all 7 NPR channels
"""
import json
import math
import os


FABRIC_SHADER_PROFILES = {
    "silk_satin": {
        "description": "High-gloss liquid silk with razor-sharp anisotropic Angel-Ring sheen and subtle rim.",
        "sheen_strength": 0.72,
        "sheen_sharpness": 5.5,
        "sheen_srgb": (0.98, 0.96, 1.00),
        "ink_strength": 0.45,
        "metallic_strength": 0.85,
        "normal_strength": 0.30,
        "rim_strength": 0.22,
        "rim_power": 3.5,
        "rim_srgb": (0.95, 0.92, 1.00),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.60,
        "ilm_target_ranges": {
            "R_sheen": (0.65, 1.00),
            "G_shadow_bias": (0.35, 0.95),
            "B_metallic_id": (0.00, 0.25),
            "A_alpha": (1.00, 1.00),
        },
    },
    "velvet_matte": {
        "description": "Deep plush velvet with broad soft rim fuzz glow and suppressed specular sheen.",
        "sheen_strength": 0.16,
        "sheen_sharpness": 1.8,
        "sheen_srgb": (0.86, 0.78, 0.84),
        "ink_strength": 0.62,
        "metallic_strength": 0.80,
        "normal_strength": 0.50,
        "rim_strength": 0.55,
        "rim_power": 2.2,
        "rim_srgb": (0.92, 0.80, 0.88),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.50,
        "ilm_target_ranges": {
            "R_sheen": (0.08, 0.32),
            "G_shadow_bias": (0.20, 0.75),
            "B_metallic_id": (0.00, 0.15),
            "A_alpha": (1.00, 1.00),
        },
    },
    "brocade_gold": {
        "description": "Structured imperial brocade with crisp 3-stop burnished metallic thread ID and bevelled normal relief.",
        "sheen_strength": 0.45,
        "sheen_sharpness": 3.5,
        "sheen_srgb": (0.96, 0.94, 0.98),
        "ink_strength": 0.58,
        "metallic_strength": 0.95,
        "normal_strength": 0.55,
        "rim_strength": 0.18,
        "rim_power": 3.8,
        "rim_srgb": (1.00, 0.90, 0.70),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.58,
        "ilm_target_ranges": {
            "R_sheen": (0.30, 0.78),
            "G_shadow_bias": (0.30, 0.95),
            "B_metallic_id": (0.00, 1.00),
            "A_alpha": (1.00, 1.00),
        },
    },
    "lace_sheer": {
        "description": "Crisp alpha-clipped scalloped lace and filigree cutout trim with delicate raised threadwork.",
        "sheen_strength": 0.28,
        "sheen_sharpness": 3.0,
        "sheen_srgb": (0.96, 0.95, 0.98),
        "ink_strength": 0.68,
        "metallic_strength": 0.88,
        "normal_strength": 0.45,
        "rim_strength": 0.26,
        "rim_power": 3.2,
        "rim_srgb": (0.98, 0.96, 1.00),
        "alpha_mode": "CLIP",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.65,
        "ilm_target_ranges": {
            "R_sheen": (0.15, 0.55),
            "G_shadow_bias": (0.40, 1.00),
            "B_metallic_id": (0.00, 0.85),
            "A_alpha": (0.00, 1.00),
        },
    },
    "leather_gloss": {
        "description": "Taut high-contrast leather with sharp specular bands, bold ink weight, and dark crevices.",
        "sheen_strength": 0.82,
        "sheen_sharpness": 7.0,
        "sheen_srgb": (0.95, 0.96, 1.00),
        "ink_strength": 0.72,
        "metallic_strength": 0.90,
        "normal_strength": 0.62,
        "rim_strength": 0.34,
        "rim_power": 4.2,
        "rim_srgb": (0.85, 0.90, 1.00),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.48,
        "ilm_target_ranges": {
            "R_sheen": (0.55, 1.00),
            "G_shadow_bias": (0.18, 0.92),
            "B_metallic_id": (0.00, 0.65),
            "A_alpha": (1.00, 1.00),
        },
    },
    "knit_wool": {
        "description": "Soft tactile knitwear with minimal sheen, strong normal weave relief, and warm diffuse rim.",
        "sheen_strength": 0.08,
        "sheen_sharpness": 1.4,
        "sheen_srgb": (0.94, 0.90, 0.86),
        "ink_strength": 0.55,
        "metallic_strength": 0.35,
        "normal_strength": 0.72,
        "rim_strength": 0.28,
        "rim_power": 2.4,
        "rim_srgb": (0.96, 0.92, 0.88),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.55,
        "ilm_target_ranges": {
            "R_sheen": (0.02, 0.18),
            "G_shadow_bias": (0.25, 0.82),
            "B_metallic_id": (0.00, 0.10),
            "A_alpha": (1.00, 1.00),
        },
    },
    "cyber_tech": {
        "description": "Crisp ZZZ-style technical weave with sharp geometric bevels, high-contrast panel ink, and cyan/neon rim.",
        "sheen_strength": 0.60,
        "sheen_sharpness": 6.2,
        "sheen_srgb": (0.86, 0.97, 1.00),
        "ink_strength": 0.76,
        "metallic_strength": 0.95,
        "normal_strength": 0.68,
        "rim_strength": 0.48,
        "rim_power": 3.0,
        "rim_srgb": (0.55, 0.92, 1.00),
        "alpha_mode": "OPAQUE",
        "alpha_threshold": 0.45,
        "sheer_opacity": 1.0,
        "backface_darken": 0.52,
        "ilm_target_ranges": {
            "R_sheen": (0.40, 0.95),
            "G_shadow_bias": (0.25, 0.95),
            "B_metallic_id": (0.00, 0.95),
            "A_alpha": (1.00, 1.00),
        },
    },
    "organza_iridescent": {
        "description": "Translucent iridescent organza with luminous Fresnel rim glow and flowing silk sheen.",
        "sheen_strength": 0.64,
        "sheen_sharpness": 4.2,
        "sheen_srgb": (0.94, 0.92, 1.00),
        "ink_strength": 0.36,
        "metallic_strength": 0.78,
        "normal_strength": 0.28,
        "rim_strength": 0.68,
        "rim_power": 2.0,
        "rim_srgb": (0.78, 0.90, 1.00),
        "alpha_mode": "BLEND",
        "alpha_threshold": 0.25,
        "sheer_opacity": 0.72,
        "backface_darken": 0.72,
        "ilm_target_ranges": {
            "R_sheen": (0.50, 0.95),
            "G_shadow_bias": (0.45, 1.00),
            "B_metallic_id": (0.00, 0.45),
            "A_alpha": (0.25, 0.90),
        },
    },
}


def get_fabric_shader_profile(fabric_class="brocade_gold"):
    """Return a copy of the shader calibration profile for `fabric_class`."""
    key = fabric_class if fabric_class in FABRIC_SHADER_PROFILES else "brocade_gold"
    return dict(FABRIC_SHADER_PROFILES[key])


def _s2l_channel(c):
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def s2l(rgb):
    return (_s2l_channel(rgb[0]), _s2l_channel(rgb[1]), _s2l_channel(rgb[2]), 1.0)


def _rgb255_to_unit(rgb, fallback):
    if not rgb or len(rgb) < 3:
        return fallback
    vals = [float(v) for v in rgb[:3]]
    if any(v > 1.0 for v in vals):
        return tuple(max(0.0, min(1.0, v / 255.0)) for v in vals)
    return tuple(max(0.0, min(1.0, v)) for v in vals)


def summarize_shader_contract(bundle_dir, name):
    """Read and summarize `{name}_shader_contract.json` + shader profile without requiring Blender."""
    contract_path = os.path.join(bundle_dir, f"{name}_shader_contract.json")
    if not os.path.isfile(contract_path):
        raise FileNotFoundError(f"Shader contract not found: {contract_path}")
    with open(contract_path, "r", encoding="utf-8") as fh:
        contract = json.load(fh)

    fabric_class = contract.get("fabric_class", "brocade_gold")
    profile = get_fabric_shader_profile(fabric_class)

    channels = contract.get("channels", {})
    present_channels = {}
    for ch_name, ch_info in channels.items():
        if isinstance(ch_info, dict):
            filename = ch_info.get("filename") or ""
            raw_path = ch_info.get("path") or ch_info.get("file") or ""
            resolved = ""
            if filename:
                cand = os.path.join(bundle_dir, filename)
                if os.path.isfile(cand):
                    resolved = cand
            if not resolved and raw_path:
                if os.path.isabs(raw_path):
                    resolved = raw_path
                else:
                    cand_bundle = os.path.join(bundle_dir, raw_path)
                    cand_base = os.path.join(bundle_dir, os.path.basename(raw_path))
                    if os.path.isfile(cand_bundle):
                        resolved = cand_bundle
                    elif os.path.isfile(cand_base):
                        resolved = cand_base
                    elif os.path.isfile(raw_path):
                        resolved = os.path.abspath(raw_path)
                    else:
                        resolved = cand_bundle
            present_channels[ch_name] = {
                "path": resolved,
                "filename": filename or os.path.basename(resolved),
                "exists": os.path.isfile(resolved),
                "colorspace": ch_info.get("colorspace", "Non-Color"),
                "encoding": ch_info.get("encoding"),
                "packing": ch_info.get("packing"),
            }
        elif isinstance(ch_info, str):
            resolved = ch_info if os.path.isabs(ch_info) else os.path.join(bundle_dir, ch_info)
            if not os.path.isfile(resolved):
                cand_base = os.path.join(bundle_dir, os.path.basename(ch_info))
                if os.path.isfile(cand_base):
                    resolved = cand_base
            present_channels[ch_name] = {
                "path": resolved,
                "filename": os.path.basename(resolved),
                "exists": os.path.isfile(resolved),
                "colorspace": "Non-Color",
            }

    defaults = contract.get("shader_defaults", {})
    if not isinstance(defaults, dict):
        defaults = {}

    return {
        "name": name,
        "contract_path": contract_path,
        "bundle_dir": bundle_dir,
        "version": contract.get("version", "3.0"),
        "fabric_class": fabric_class,
        "shader_profile": profile,
        "view_transform": contract.get("view_transform", "Standard"),
        "raytraced_ao_allowed": False,
        "channels": present_channels,
        "channel_count": len(present_channels),
        "all_channels_exist": all(c["exists"] for c in present_channels.values()) if present_channels else False,
        "recommended_uv_repeat": defaults.get(
            "uv_repeat", contract.get("recommended_uv_repeat", contract.get("uv_repeat", [2, 2]))
        ),
        "normal_strength": defaults.get("normal_strength", contract.get("normal_strength", profile["normal_strength"])),
        "sheen_strength": defaults.get(
            "sheen_intensity",
            defaults.get("sheen_strength", contract.get("sheen_strength", profile["sheen_strength"])),
        ),
        "sheen_sharpness": defaults.get(
            "sheen_sharpness", contract.get("sheen_sharpness", profile["sheen_sharpness"])
        ),
        "sheen_width": defaults.get("sheen_width"),
        "ink_strength": defaults.get(
            "ink_weight", defaults.get("ink_strength", contract.get("ink_strength", profile["ink_strength"]))
        ),
        "metallic_strength": defaults.get(
            "metallic_strength", contract.get("metallic_strength", profile["metallic_strength"])
        ),
        "rim_strength": defaults.get("rim_strength", contract.get("rim_strength", profile["rim_strength"])),
        "alpha_mode": defaults.get("alpha_mode", contract.get("alpha_mode", profile["alpha_mode"])),
        "qa": contract.get("qa", {}),
        "ilm_measured_stats": defaults.get("ilm_measured_stats", {}),
        "raw_contract": contract,
    }


def build_fabric_dna_material(
    mat_name="HoYo_Fabric_DNA_v3_Mat",
    neutral_tex_path=None,
    ink_tex_path=None,
    ilm_tex_path=None,
    normal_gl_path=None,
    flow_dir_path=None,
    shadow_srgb=(0.10, 0.07, 0.11),
    mid_srgb=(0.36, 0.09, 0.16),
    high_srgb=(0.85, 0.78, 0.76),
    ink_srgb=(0.07, 0.04, 0.07),
    metallic_srgb=(0.87, 0.70, 0.36),
    uv_scale=(2.0, 2.0, 1.0),
    bias_deg=0.0,
    fabric_class=None,
    sheen_strength=None,
    sheen_sharpness=None,
    sheen_srgb=None,
    ink_strength=None,
    metallic_strength=None,
    normal_strength=None,
    rim_strength=None,
    rim_power=None,
    rim_srgb=None,
    alpha_mode=None,
    alpha_threshold=None,
    sheer_opacity=None,
    use_alpha_clip=False,
):
    """Create a Blender material wired to a v3.0 7-channel Pattern DNA bundle.

    Strictly complies with HoYoverse Cycles NPR rules:
      - Standard view transform (never uses raytraced ShaderNodeAmbientOcclusion)
      - Exact IEC sRGB-to-linear conversion for all palette colors
      - Non-Color image spaces for all structural DNA maps
      - Anisotropic Angel-Ring sheen driven by optional `flow_dir_path`
      - Fresnel/LayerWeight rim glow for velvet, organza, and cyber_tech classes
      - Automatic darker hue-shifted Backfacing inner lining
    """
    import bpy

    prof = get_fabric_shader_profile(fabric_class or "brocade_gold")

    sheen_strength = prof["sheen_strength"] if sheen_strength is None else float(sheen_strength)
    sheen_sharpness = prof["sheen_sharpness"] if sheen_sharpness is None else float(sheen_sharpness)
    sheen_srgb = prof["sheen_srgb"] if sheen_srgb is None else tuple(sheen_srgb)
    ink_strength = prof["ink_strength"] if ink_strength is None else float(ink_strength)
    metallic_strength = prof["metallic_strength"] if metallic_strength is None else float(metallic_strength)
    normal_strength = prof["normal_strength"] if normal_strength is None else float(normal_strength)
    rim_strength = prof["rim_strength"] if rim_strength is None else float(rim_strength)
    rim_power = prof["rim_power"] if rim_power is None else float(rim_power)
    rim_srgb = prof["rim_srgb"] if rim_srgb is None else tuple(rim_srgb)
    alpha_threshold = prof["alpha_threshold"] if alpha_threshold is None else float(alpha_threshold)
    sheer_opacity = prof["sheer_opacity"] if sheer_opacity is None else float(sheer_opacity)
    backface_darken = float(prof["backface_darken"])

    if alpha_mode is None:
        if use_alpha_clip:
            alpha_mode = "CLIP"
        elif fabric_class in FABRIC_SHADER_PROFILES:
            alpha_mode = prof["alpha_mode"]
        else:
            alpha_mode = "OPAQUE"
    alpha_mode = str(alpha_mode).upper()

    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    mat["hoyo_dna_version"] = "3.0"
    mat["hoyo_fabric_class"] = fabric_class or "brocade_gold"
    mat["hoyo_view_transform"] = "Standard"
    mat["hoyo_raytraced_ao"] = False

    if alpha_mode == "CLIP":
        mat.blend_method = "CLIP"
        mat.alpha_threshold = alpha_threshold
    elif alpha_mode == "BLEND":
        mat.blend_method = "BLEND"
    else:
        mat.blend_method = "OPAQUE"

    nt = mat.node_tree
    nt.nodes.clear()

    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    n_out.location = (1460, 0)

    n_texcoord = nt.nodes.new("ShaderNodeTexCoord")
    n_texcoord.location = (-1320, 0)
    n_map = nt.nodes.new("ShaderNodeMapping")
    n_map.location = (-1120, 0)
    n_map.inputs["Scale"].default_value = uv_scale
    n_map.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(bias_deg))
    nt.links.new(n_texcoord.outputs["UV"], n_map.inputs["Vector"])

    def _load_tex(path, colorspace, loc):
        n_img = nt.nodes.new("ShaderNodeTexImage")
        n_img.location = loc
        if path and os.path.isfile(path):
            img = bpy.data.images.load(path, check_existing=True)
            img.colorspace_settings.name = colorspace
            n_img.image = img
        elif path:
            img = bpy.data.images.load(path, check_existing=True)
            img.colorspace_settings.name = colorspace
            n_img.image = img
        nt.links.new(n_map.outputs["Vector"], n_img.inputs["Vector"])
        return n_img

    # All structural DNA maps are Non-Color
    n_neutral = _load_tex(neutral_tex_path, "Non-Color", (-840, 320))
    n_ink = _load_tex(ink_tex_path, "Non-Color", (-840, 40))
    n_ilm = _load_tex(ilm_tex_path, "Non-Color", (-840, -240))
    n_nrm = _load_tex(normal_gl_path, "Non-Color", (-840, -520)) if normal_gl_path else None
    n_flow = _load_tex(flow_dir_path, "Non-Color", (-840, -800)) if flow_dir_path else None

    n_sep_ilm = nt.nodes.new("ShaderNodeSeparateColor")
    n_sep_ilm.location = (-540, -240)
    nt.links.new(n_ilm.outputs["Color"], n_sep_ilm.inputs["Color"])

    # OpenGL Tangent-Space Normal Map Bevel
    n_nmap = None
    if n_nrm is not None:
        n_nmap = nt.nodes.new("ShaderNodeNormalMap")
        n_nmap.location = (-540, -520)
        n_nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(n_nrm.outputs["Color"], n_nmap.inputs["Color"])

    # Tri-Tone Cloth Ramp (IEC sRGB-to-Linear)
    n_ramp = nt.nodes.new("ShaderNodeValToRGB")
    n_ramp.location = (-440, 320)
    cr = n_ramp.color_ramp
    cr.interpolation = "LINEAR"
    cr.elements[0].position = 0.08
    cr.elements[0].color = s2l(shadow_srgb)
    el_mid = cr.elements.new(0.50)
    el_mid.color = s2l(mid_srgb)
    cr.elements[-1].position = 0.92
    cr.elements[-1].color = s2l(high_srgb)
    nt.links.new(n_neutral.outputs["Color"], n_ramp.inputs["Fac"])

    # 3-Stop Burnished Metallic Specular Ramp
    m_sh = (metallic_srgb[0] * 0.48, metallic_srgb[1] * 0.36, metallic_srgb[2] * 0.24)
    m_sp = (
        min(1.0, metallic_srgb[0] * 0.45 + 0.55),
        min(1.0, metallic_srgb[1] * 0.45 + 0.53),
        min(1.0, metallic_srgb[2] * 0.45 + 0.48),
    )
    n_met_ramp = nt.nodes.new("ShaderNodeValToRGB")
    n_met_ramp.location = (-440, 40)
    mcr = n_met_ramp.color_ramp
    mcr.interpolation = "LINEAR"
    mcr.elements[0].position = 0.15
    mcr.elements[0].color = s2l(m_sh)
    m_el = mcr.elements.new(0.55)
    m_el.color = s2l(metallic_srgb)
    mcr.elements[-1].position = 0.92
    mcr.elements[-1].color = s2l(m_sp)
    nt.links.new(n_neutral.outputs["Color"], n_met_ramp.inputs["Fac"])

    n_met_mul = nt.nodes.new("ShaderNodeMath")
    n_met_mul.operation = "MULTIPLY"
    n_met_mul.location = (-120, -140)
    n_met_mul.inputs[1].default_value = metallic_strength
    nt.links.new(n_sep_ilm.outputs["Blue"], n_met_mul.inputs[0])

    n_mix_met = nt.nodes.new("ShaderNodeMix")
    n_mix_met.data_type = "RGBA"
    n_mix_met.location = (80, 260)
    nt.links.new(n_met_mul.outputs["Value"], n_mix_met.inputs[0])
    nt.links.new(n_ramp.outputs["Color"], n_mix_met.inputs[6])
    nt.links.new(n_met_ramp.outputs["Color"], n_mix_met.inputs[7])

    # Dynamic Fabric Angel-Ring Satin Sheen (masked in shadows by ILM.G cavity bias)
    n_sheen_mask = nt.nodes.new("ShaderNodeMath")
    n_sheen_mask.operation = "MULTIPLY"
    n_sheen_mask.location = (-120, -320)
    nt.links.new(n_sep_ilm.outputs["Red"], n_sheen_mask.inputs[0])
    nt.links.new(n_sep_ilm.outputs["Green"], n_sheen_mask.inputs[1])

    sheen_src = n_sheen_mask.outputs["Value"]

    # Anisotropic Flow Direction Angel-Ring sheen weighting (R=0.5+0.5*cos2θ, G=0.5+0.5*sin2θ, B=confidence)
    n_geom = nt.nodes.new("ShaderNodeNewGeometry")
    n_geom.location = (180, -680)

    if n_flow is not None:
        n_sep_flow = nt.nodes.new("ShaderNodeSeparateColor")
        n_sep_flow.location = (-540, -800)
        nt.links.new(n_flow.outputs["Color"], n_sep_flow.inputs["Color"])

        # Map R,G from [0,1] -> [-1,1] tangent vector
        n_rx = nt.nodes.new("ShaderNodeMapRange")
        n_rx.location = (-340, -760)
        n_rx.inputs["To Min"].default_value = -1.0
        n_rx.inputs["To Max"].default_value = 1.0
        nt.links.new(n_sep_flow.outputs["Red"], n_rx.inputs["Value"])

        n_gy = nt.nodes.new("ShaderNodeMapRange")
        n_gy.location = (-340, -900)
        n_gy.inputs["To Min"].default_value = -1.0
        n_gy.inputs["To Max"].default_value = 1.0
        nt.links.new(n_sep_flow.outputs["Green"], n_gy.inputs["Value"])

        n_comb_flow = nt.nodes.new("ShaderNodeCombineXYZ")
        n_comb_flow.location = (-140, -820)
        n_comb_flow.inputs["Z"].default_value = 0.0
        nt.links.new(n_rx.outputs["Result"], n_comb_flow.inputs["X"])
        nt.links.new(n_gy.outputs["Result"], n_comb_flow.inputs["Y"])

        n_norm_flow = nt.nodes.new("ShaderNodeVectorMath")
        n_norm_flow.operation = "NORMALIZE"
        n_norm_flow.location = (20, -820)
        nt.links.new(n_comb_flow.outputs["Vector"], n_norm_flow.inputs[0])

        # Dot with stylized key-light direction vector for Angel-Ring alignment
        n_flow_dot = nt.nodes.new("ShaderNodeVectorMath")
        n_flow_dot.operation = "DOT_PRODUCT"
        n_flow_dot.location = (180, -820)
        n_flow_dot.inputs[1].default_value = (-0.52, 0.85, 0.0)
        nt.links.new(n_norm_flow.outputs["Vector"], n_flow_dot.inputs[0])

        n_flow_abs = nt.nodes.new("ShaderNodeMath")
        n_flow_abs.operation = "ABSOLUTE"
        n_flow_abs.location = (340, -820)
        nt.links.new(n_flow_dot.outputs["Value"], n_flow_abs.inputs[0])

        n_flow_pow = nt.nodes.new("ShaderNodeMath")
        n_flow_pow.operation = "POWER"
        n_flow_pow.location = (500, -820)
        n_flow_pow.inputs[1].default_value = sheen_sharpness
        nt.links.new(n_flow_abs.outputs["Value"], n_flow_pow.inputs[0])

        # Confidence blend: mix between 1.0 (isotropic) and anisotropic band using flow.B
        n_flow_conf = nt.nodes.new("ShaderNodeMix")
        n_flow_conf.data_type = "FLOAT"
        n_flow_conf.location = (660, -760)
        n_flow_conf.inputs[2].default_value = 0.65
        nt.links.new(n_sep_flow.outputs["Blue"], n_flow_conf.inputs[0])
        nt.links.new(n_flow_pow.outputs["Value"], n_flow_conf.inputs[3])

        n_flow_mul = nt.nodes.new("ShaderNodeMath")
        n_flow_mul.operation = "MULTIPLY"
        n_flow_mul.location = (820, -600)
        nt.links.new(sheen_src, n_flow_mul.inputs[0])
        nt.links.new(n_flow_conf.outputs[0], n_flow_mul.inputs[1])
        sheen_src = n_flow_mul.outputs["Value"]

    # Normal Map bevel dot product perturbation on sheen
    if n_nmap is not None:
        n_dot = nt.nodes.new("ShaderNodeVectorMath")
        n_dot.operation = "DOT_PRODUCT"
        n_dot.location = (-280, -520)
        n_dot.inputs[1].default_value = (-0.45, 0.62, 0.64)
        nt.links.new(n_nmap.outputs["Normal"], n_dot.inputs[0])

        n_dot_clamp = nt.nodes.new("ShaderNodeMath")
        n_dot_clamp.operation = "MAXIMUM"
        n_dot_clamp.location = (-100, -520)
        n_dot_clamp.inputs[1].default_value = 0.0
        nt.links.new(n_dot.outputs["Value"], n_dot_clamp.inputs[0])

        n_bevel_mul = nt.nodes.new("ShaderNodeMath")
        n_bevel_mul.operation = "MULTIPLY"
        n_bevel_mul.location = (80, -460)
        nt.links.new(sheen_src, n_bevel_mul.inputs[0])
        nt.links.new(n_dot_clamp.outputs["Value"], n_bevel_mul.inputs[1])
        sheen_src = n_bevel_mul.outputs["Value"]

    n_sheen_amt = nt.nodes.new("ShaderNodeMath")
    n_sheen_amt.operation = "MULTIPLY"
    n_sheen_amt.location = (240, -320)
    n_sheen_amt.inputs[1].default_value = sheen_strength
    nt.links.new(sheen_src, n_sheen_amt.inputs[0])

    n_mix_sheen = nt.nodes.new("ShaderNodeMix")
    n_mix_sheen.data_type = "RGBA"
    n_mix_sheen.blend_type = "ADD"
    n_mix_sheen.location = (360, 260)
    n_mix_sheen.inputs[7].default_value = s2l(sheen_srgb)
    nt.links.new(n_sheen_amt.outputs["Value"], n_mix_sheen.inputs[0])
    nt.links.new(n_mix_met.outputs[2], n_mix_sheen.inputs[6])

    # Fresnel / Rim Velvet, Organza & Cyber Glow (normal-perturbed if available)
    n_lw = nt.nodes.new("ShaderNodeLayerWeight")
    n_lw.location = (180, -440)
    n_lw.inputs["Blend"].default_value = 0.35
    if n_nmap is not None:
        nt.links.new(n_nmap.outputs["Normal"], n_lw.inputs["Normal"])

    n_rim_pow = nt.nodes.new("ShaderNodeMath")
    n_rim_pow.operation = "POWER"
    n_rim_pow.location = (360, -440)
    n_rim_pow.inputs[1].default_value = rim_power
    nt.links.new(n_lw.outputs["Facing"], n_rim_pow.inputs[0])

    n_rim_amt = nt.nodes.new("ShaderNodeMath")
    n_rim_amt.operation = "MULTIPLY"
    n_rim_amt.location = (520, -440)
    n_rim_amt.inputs[1].default_value = rim_strength
    nt.links.new(n_rim_pow.outputs["Value"], n_rim_amt.inputs[0])

    n_mix_rim = nt.nodes.new("ShaderNodeMix")
    n_mix_rim.data_type = "RGBA"
    n_mix_rim.blend_type = "ADD"
    n_mix_rim.location = (560, 260)
    n_mix_rim.inputs[7].default_value = s2l(rim_srgb)
    nt.links.new(n_rim_amt.outputs["Value"], n_mix_rim.inputs[0])
    nt.links.new(n_mix_sheen.outputs[2], n_mix_rim.inputs[6])

    # Independent Hue-Shifted Anime Ink Overlay
    n_ink_mul = nt.nodes.new("ShaderNodeMath")
    n_ink_mul.operation = "MULTIPLY"
    n_ink_mul.location = (520, -80)
    n_ink_mul.inputs[1].default_value = ink_strength
    nt.links.new(n_ink.outputs["Alpha"], n_ink_mul.inputs[0])

    n_mix_ink = nt.nodes.new("ShaderNodeMix")
    n_mix_ink.data_type = "RGBA"
    n_mix_ink.location = (760, 260)
    n_mix_ink.inputs[7].default_value = s2l(ink_srgb)
    nt.links.new(n_ink_mul.outputs["Value"], n_mix_ink.inputs[0])
    nt.links.new(n_mix_rim.outputs[2], n_mix_ink.inputs[6])

    # Automatic darker hue-shifted Backfacing Inner Lining
    lining_rgb = (
        shadow_srgb[0] * backface_darken,
        shadow_srgb[1] * (backface_darken * 0.90),
        min(1.0, shadow_srgb[2] * (backface_darken * 1.15) + 0.04),
    )
    n_mix_back = nt.nodes.new("ShaderNodeMix")
    n_mix_back.data_type = "RGBA"
    n_mix_back.location = (960, 200)
    n_mix_back.inputs[7].default_value = s2l(lining_rgb)
    nt.links.new(n_geom.outputs["Backfacing"], n_mix_back.inputs[0])
    nt.links.new(n_mix_ink.outputs[2], n_mix_back.inputs[6])

    n_emit = nt.nodes.new("ShaderNodeEmission")
    n_emit.location = (1140, 200)
    n_emit.inputs["Strength"].default_value = 1.0
    nt.links.new(n_mix_back.outputs[2], n_emit.inputs["Color"])

    if alpha_mode == "CLIP":
        n_transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        n_transp.location = (1140, -20)
        n_alpha_gt = nt.nodes.new("ShaderNodeMath")
        n_alpha_gt.operation = "GREATER_THAN"
        n_alpha_gt.location = (960, -140)
        n_alpha_gt.inputs[1].default_value = alpha_threshold
        nt.links.new(n_ilm.outputs["Alpha"], n_alpha_gt.inputs[0])
        n_mix_sh = nt.nodes.new("ShaderNodeMixShader")
        n_mix_sh.location = (1310, 80)
        nt.links.new(n_alpha_gt.outputs["Value"], n_mix_sh.inputs["Fac"])
        nt.links.new(n_transp.outputs["BSDF"], n_mix_sh.inputs[1])
        nt.links.new(n_emit.outputs["Emission"], n_mix_sh.inputs[2])
        nt.links.new(n_mix_sh.outputs["Shader"], n_out.inputs["Surface"])
    elif alpha_mode == "BLEND":
        n_transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        n_transp.location = (1140, -20)
        n_alpha_mul = nt.nodes.new("ShaderNodeMath")
        n_alpha_mul.operation = "MULTIPLY"
        n_alpha_mul.location = (960, -140)
        n_alpha_mul.inputs[1].default_value = sheer_opacity
        nt.links.new(n_ilm.outputs["Alpha"], n_alpha_mul.inputs[0])
        n_mix_sh = nt.nodes.new("ShaderNodeMixShader")
        n_mix_sh.location = (1310, 80)
        nt.links.new(n_alpha_mul.outputs["Value"], n_mix_sh.inputs["Fac"])
        nt.links.new(n_transp.outputs["BSDF"], n_mix_sh.inputs[1])
        nt.links.new(n_emit.outputs["Emission"], n_mix_sh.inputs[2])
        nt.links.new(n_mix_sh.outputs["Shader"], n_out.inputs["Surface"])
    else:
        nt.links.new(n_emit.outputs["Emission"], n_out.inputs["Surface"])

    return mat


def load_dna_bundle_material(
    bundle_dir,
    name,
    palette_preset=None,
    fabric_class=None,
    mat_name=None,
    uv_scale=None,
    bias_deg=0.0,
    **overrides,
):
    """Auto-load `{name}_shader_contract.json` and build a calibrated v3.0 Blender material."""
    summary = summarize_shader_contract(bundle_dir, name)
    ch = summary["channels"]

    def _ch_path(key, fallback_suffix):
        if key in ch and ch[key].get("path"):
            return ch[key]["path"]
        cand = os.path.join(bundle_dir, f"{name}_{fallback_suffix}.png")
        return cand if os.path.isfile(cand) else None

    eff_class = fabric_class or summary["fabric_class"]
    prof = get_fabric_shader_profile(eff_class)

    # Palette resolution (optional import of prompt_dna_architect)
    shadow_srgb = overrides.pop("shadow_srgb", (0.10, 0.07, 0.11))
    mid_srgb = overrides.pop("mid_srgb", (0.36, 0.09, 0.16))
    high_srgb = overrides.pop("high_srgb", (0.85, 0.78, 0.76))
    ink_srgb = overrides.pop("ink_srgb", (0.07, 0.04, 0.07))
    metallic_srgb = overrides.pop("metallic_srgb", (0.87, 0.70, 0.36))

    if palette_preset:
        try:
            import prompt_dna_architect as pda

            pal = pda.DEFAULT_PALETTES.get(palette_preset)
            if pal:
                shadow_srgb = _rgb255_to_unit(pal.get("shadow_rgb"), shadow_srgb)
                mid_srgb = _rgb255_to_unit(pal.get("mid_rgb"), mid_srgb)
                high_srgb = _rgb255_to_unit(pal.get("high_rgb"), high_srgb)
                ink_srgb = _rgb255_to_unit(pal.get("ink_rgb"), ink_srgb)
                metallic_srgb = _rgb255_to_unit(pal.get("metallic_rgb"), metallic_srgb)
        except Exception:
            pass

    if uv_scale is None:
        rep = summary.get("recommended_uv_repeat", [2, 2])
        if isinstance(rep, (list, tuple)) and len(rep) >= 2:
            uv_scale = (float(rep[0]), float(rep[1]), 1.0)
        else:
            uv_scale = (2.0, 2.0, 1.0)

    resolved_name = mat_name or f"HoYo_DNA_{name}_{eff_class}_Mat"

    return build_fabric_dna_material(
        mat_name=resolved_name,
        neutral_tex_path=_ch_path("neutral_value", "neutral_value"),
        ink_tex_path=_ch_path("ink_lineart", "ink_lineart"),
        ilm_tex_path=_ch_path("ilm_mask", "ilm_mask"),
        normal_gl_path=_ch_path("normal_gl", "normal_gl"),
        flow_dir_path=_ch_path("flow_dir", "flow_dir"),
        shadow_srgb=shadow_srgb,
        mid_srgb=mid_srgb,
        high_srgb=high_srgb,
        ink_srgb=ink_srgb,
        metallic_srgb=metallic_srgb,
        uv_scale=uv_scale,
        bias_deg=bias_deg,
        fabric_class=eff_class,
        sheen_strength=overrides.pop("sheen_strength", summary.get("sheen_strength", prof["sheen_strength"])),
        sheen_sharpness=overrides.pop("sheen_sharpness", summary.get("sheen_sharpness", prof["sheen_sharpness"])),
        ink_strength=overrides.pop("ink_strength", summary.get("ink_strength", prof["ink_strength"])),
        metallic_strength=overrides.pop("metallic_strength", summary.get("metallic_strength", prof["metallic_strength"])),
        normal_strength=overrides.pop("normal_strength", summary.get("normal_strength", prof["normal_strength"])),
        rim_strength=overrides.pop("rim_strength", summary.get("rim_strength", prof["rim_strength"])),
        **overrides,
    )
