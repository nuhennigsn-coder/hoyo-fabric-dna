"""
engine_exporter.py — Multi-Engine Packed Texture Exporter for HoYo Fabric Pattern DNA (v3.2).

Repacks the canonical 7-channel Pattern DNA bundle into engine-native textures matching
channel conventions verified against `Hoyotoon/HoyoToon` and `lilxyzw/lilToon`:
  - zzz     : `_N.png` (RG=Normal, B=Shadow) + `_M.png` (R=MatID, G=Metallic, B=SpecMask)
  - wwmi    : `_NRM.png` (RG=DX Normal [flipped Y], B=Roughness, A=Metallic) + `_TypeMask.png` + `_Flow.png`
  - hsr     : `_LightMap.png` (R=Sheen, G=AO/Bias, B=Metallic, A=MatID) + `_StockRange.png`
  - genshin : `_LightMapTex.png` (R=Spec, G=AO, B=SpecMask, A=MatID) + `_NormalGL.png`
  - liltoon : `_BumpMap.png` + `_MetallicGlossMap.png` + `_AnisoDir.png` + `_MainAlpha.png`
"""
import json
import os
import numpy as np
from PIL import Image

SUPPORTED_TARGETS = ("zzz", "wwmi", "hsr", "genshin", "liltoon")

# Normalized material-ID values for engine shader Material ID slots
FABRIC_CLASS_MAT_ID = {
    "silk_satin": 0.20,
    "velvet_matte": 0.30,
    "brocade_gold": 0.85,
    "lace_sheer": 0.40,
    "leather_gloss": 0.65,
    "knit_wool": 0.15,
    "cyber_tech": 0.75,
    "organza_iridescent": 0.50,
}


def _load_l(path):
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32) / 255.0


def _load_rgb(path):
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255.0


def _load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float32) / 255.0


def _save_arr(arr01, path, mode):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode=mode).save(path)


def export_for_engine(bundle_dir, name, target="zzz", out_dir=None, fabric_class=None):
    """
    Repack a verified 7-channel Pattern DNA bundle into native textures for `target`.
    Returns a dict describing all exported files and engine shader hints.
    """
    target = str(target).lower().strip()
    if target not in SUPPORTED_TARGETS:
        raise ValueError(f"Unsupported target '{target}'. Valid: {list(SUPPORTED_TARGETS)}")

    contract_path = os.path.join(bundle_dir, f"{name}_shader_contract.json")
    contract = {}
    if os.path.exists(contract_path):
        with open(contract_path, "r", encoding="utf-8") as f:
            contract = json.load(f)

    fclass = fabric_class or contract.get("fabric_class", "brocade_gold")
    mat_id = float(FABRIC_CLASS_MAT_ID.get(fclass, 0.50))

    if out_dir is None:
        out_dir = os.path.join(bundle_dir, "exports", target)
    os.makedirs(out_dir, exist_ok=True)

    # Load canonical 7-channel maps
    neutral = _load_l(os.path.join(bundle_dir, f"{name}_neutral_value.png"))
    nrm_gl = _load_rgb(os.path.join(bundle_dir, f"{name}_normal_gl.png"))
    flow = _load_rgb(os.path.join(bundle_dir, f"{name}_flow_dir.png"))
    alpha = _load_l(os.path.join(bundle_dir, f"{name}_alpha_cutout.png"))
    ilm = _load_rgba(os.path.join(bundle_dir, f"{name}_ilm_mask.png"))

    h, w = neutral.shape
    sheen = ilm[..., 0]
    shadow_ao = ilm[..., 1]
    metallic = ilm[..., 2]
    mat_id_map = np.full((h, w), mat_id, dtype=np.float32)

    files = {}
    hints = {}

    if target == "zzz":
        n_map = np.stack([nrm_gl[..., 0], nrm_gl[..., 1], shadow_ao], axis=-1)
        m_map = np.stack([mat_id_map, metallic, sheen, np.ones((h, w), dtype=np.float32)], axis=-1)
        p_n = os.path.join(out_dir, f"{name}_N.png")
        p_m = os.path.join(out_dir, f"{name}_M.png")
        _save_arr(n_map, p_n, "RGB")
        _save_arr(m_map, p_m, "RGBA")
        files = {
            "_N": {"path": p_n, "colorspace": "Non-Color", "packing": "RG=NormalGL, B=ShadowAO"},
            "_M": {"path": p_m, "colorspace": "Non-Color", "packing": "R=MatID, G=Metallic, B=SpecMask, A=1.0"},
        }
        hints = {"mat_id_value": mat_id, "use_matcap_layers": True}

    elif target == "wwmi":
        dx_g = 1.0 - nrm_gl[..., 1]  # Flip Y for DirectX / Unreal tangent space
        roughness = np.clip(1.0 - sheen, 0.05, 0.98)
        nrm_dx = np.stack([nrm_gl[..., 0], dx_g, roughness, metallic], axis=-1)
        p_nrm = os.path.join(out_dir, f"{name}_NRM.png")
        p_type = os.path.join(out_dir, f"{name}_TypeMask.png")
        p_flow = os.path.join(out_dir, f"{name}_Flow.png")
        _save_arr(nrm_dx, p_nrm, "RGBA")
        _save_arr(mat_id_map, p_type, "L")
        _save_arr(flow, p_flow, "RGB")
        files = {
            "_NRM": {"path": p_nrm, "colorspace": "Non-Color", "packing": "RG=NormalDX(flipped G), B=Roughness, A=Metallic"},
            "_TypeMask": {"path": p_type, "colorspace": "Non-Color", "packing": "L=MaterialID"},
            "_Flow": {"path": p_flow, "colorspace": "Non-Color", "packing": "RGB=double-angle tangent flow"},
        }
        hints = {"_MaskShadowOffsetStrength": 0.42, "_AnistropyNormalInt": 1.0, "normal_y_convention": "DirectX"}

    elif target == "hsr":
        lm = np.stack([sheen, shadow_ao, metallic, mat_id_map], axis=-1)
        p_lm = os.path.join(out_dir, f"{name}_LightMap.png")
        p_st = os.path.join(out_dir, f"{name}_StockRange.png")
        _save_arr(lm, p_lm, "RGBA")
        _save_arr(neutral, p_st, "L")
        files = {
            "_LightMap": {"path": p_lm, "colorspace": "Non-Color", "packing": "R=Sheen, G=AO/ShadowBias, B=Metallic, A=MatID"},
            "_StockRange": {"path": p_st, "colorspace": "Non-Color", "packing": "L=Stocking/Sheer gradient"},
        }
        hints = {"_MatCapStrengthInShadow": 0.42, "alpha_mode": contract.get("shader_defaults", {}).get("alpha_mode", "OPAQUE")}

    elif target == "genshin":
        spec_thresh = np.clip(sheen * 0.85, 0.0, 1.0)
        lm = np.stack([sheen, shadow_ao, spec_thresh, mat_id_map], axis=-1)
        p_lm = os.path.join(out_dir, f"{name}_LightMapTex.png")
        p_nrm = os.path.join(out_dir, f"{name}_NormalGL.png")
        _save_arr(lm, p_lm, "RGBA")
        _save_arr(nrm_gl, p_nrm, "RGB")
        files = {
            "_LightMapTex": {"path": p_lm, "colorspace": "Non-Color", "packing": "R=Spec, G=AO, B=SpecMask, A=MatID"},
            "_NormalGL": {"path": p_nrm, "colorspace": "Non-Color", "packing": "RGB=OpenGL Normal"},
        }
        hints = {"_MTShininess": 90.0, "_ShadowRampWidth": 1.0}

    else:  # liltoon
        main_rgba = np.stack([neutral, neutral, neutral, alpha], axis=-1)
        mg = np.stack([metallic, sheen, shadow_ao, sheen], axis=-1)
        p_main = os.path.join(out_dir, f"{name}_MainAlpha.png")
        p_bump = os.path.join(out_dir, f"{name}_BumpMap.png")
        p_mg = os.path.join(out_dir, f"{name}_MetallicGlossMap.png")
        p_aniso = os.path.join(out_dir, f"{name}_AnisoDir.png")
        _save_arr(main_rgba, p_main, "RGBA")
        _save_arr(nrm_gl, p_bump, "RGB")
        _save_arr(mg, p_mg, "RGBA")
        _save_arr(flow, p_aniso, "RGB")
        files = {
            "_MainAlpha": {"path": p_main, "colorspace": "sRGB", "packing": "RGB=NeutralValue, A=AlphaCutout"},
            "_BumpMap": {"path": p_bump, "colorspace": "Non-Color", "packing": "RGB=OpenGL Normal"},
            "_MetallicGlossMap": {"path": p_mg, "colorspace": "Non-Color", "packing": "R=Metallic, G=Smoothness, B=AO, A=Gloss"},
            "_AnisoDir": {"path": p_aniso, "colorspace": "Non-Color", "packing": "RGB=double-angle tangent flow"},
        }
        hints = {"render_pass": "Cutout" if np.any(alpha < 0.95) else "Opaque"}

    manifest = {
        "version": "3.2.0",
        "bundle_name": name,
        "fabric_class": fclass,
        "target_engine": target,
        "resolution": [w, h],
        "files": files,
        "shader_hints": hints,
    }
    mpath = os.path.join(out_dir, f"{name}_{target}_export_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    manifest["manifest_path"] = mpath
    return manifest


def export_all_engines(bundle_dir, name, out_root=None, fabric_class=None):
    """Export a single Pattern DNA bundle to all 5 supported engines at once."""
    results = {}
    for t in SUPPORTED_TARGETS:
        od = os.path.join(out_root, t) if out_root else None
        results[t] = export_for_engine(bundle_dir, name, target=t, out_dir=od, fabric_class=fabric_class)
    return results
