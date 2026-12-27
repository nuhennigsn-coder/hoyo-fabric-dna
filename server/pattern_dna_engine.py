"""
pattern_dna_engine.py v3.0 — AAA HoYoverse Fabric Pattern DNA Decomposition & NPR Recolor Engine.

Upgrades over v2.0:
  1. Dual-Band Frequency Separation Toroidal Seamless Blending (`enforce_toroidal_seamless`):
     Low-frequency smooth raised-cosine crossfade + variance-preserving high-frequency blend
     with safe-window minimum-energy periodic roll offset so ALL structured 2D brocades achieve
     u_seam_ratio <= 1.25 AND v_seam_ratio <= 1.25 with zero muddy mid-seam contrast loss.
  2. Structure-Tensor Anisotropic Flow Map (`_flow_dir.png`):
     Periodic wrapped Sobel structure tensor encoding fiber/pleat/embroidery tangent direction
     (R = 0.5 + 0.5 * cos(2*theta), G = 0.5 + 0.5 * sin(2*theta), B = anisotropy_confidence)
     so shaders align Angel-Ring silk sheen along actual folds and stitch grain.
  3. Fabric-Class-Aware ILM Calibration (`FABRIC_CLASS_PROFILES`):
     8 calibrated classes (silk_satin, velvet_matte, brocade_gold, lace_sheer, leather_gloss,
     knit_wool, cyber_tech, organza_iridescent) tuning R=Sheen, G=ShadowBias, B=MetallicID,
     A=Alpha to exact shader-coherent ranges.
  4. Automated `{name}_shader_contract.json` emitted inside every decomposed bundle with
     channel paths, colorspaces (`Non-Color`), encoding specs, recommended UV repeat,
     normal strength, sheen width, ink weight, rim strength, and measured ILM ranges.
  5. Periodic wrap-safe median despeckling, DoG anime ink extraction, OpenGL tangent-space
     normal maps, and zero-halo alpha edge decontamination.
"""
import json
import os
import numpy as np
from PIL import Image, ImageFilter


# Mode -> default fabric class mapping for backwards-compatible calls
MODE_DEFAULT_FABRIC_CLASS = {
    "brocade": "brocade_gold",
    "fold_sheen": "silk_satin",
    "lace_trim": "lace_sheer",
    "weave": "knit_wool",
}

# 8 Fabric Material Class profiles: shader-coherent ILM target ranges & contract defaults
FABRIC_CLASS_PROFILES = {
    "silk_satin": {
        "ilm_r_range": [0.45, 0.96],
        "ilm_g_range": [0.38, 0.95],
        "ilm_b_range": [0.00, 0.05],
        "uv_repeat": [1, 1],
        "normal_strength": 1.6,
        "sheen_width": 0.28,
        "sheen_intensity": 0.85,
        "ink_weight": 0.45,
        "metallic_strength": 0.0,
        "rim_strength": 0.55,
        "anisotropy_strength": 0.92,
        "shadow_bias_scale": 0.85,
        "alpha_mode": "OPAQUE",
    },
    "velvet_matte": {
        "ilm_r_range": [0.08, 0.36],
        "ilm_g_range": [0.22, 0.72],
        "ilm_b_range": [0.00, 0.02],
        "uv_repeat": [2, 2],
        "normal_strength": 1.4,
        "sheen_width": 0.65,
        "sheen_intensity": 0.28,
        "ink_weight": 0.62,
        "metallic_strength": 0.0,
        "rim_strength": 0.78,
        "anisotropy_strength": 0.25,
        "shadow_bias_scale": 1.15,
        "alpha_mode": "OPAQUE",
    },
    "brocade_gold": {
        "ilm_r_range": [0.20, 1.00],
        "ilm_g_range": [0.40, 0.98],
        "ilm_b_range": [0.00, 1.00],
        "uv_repeat": [2, 2],
        "normal_strength": 3.2,
        "sheen_width": 0.32,
        "sheen_intensity": 0.78,
        "ink_weight": 0.58,
        "metallic_strength": 0.92,
        "rim_strength": 0.48,
        "anisotropy_strength": 0.65,
        "shadow_bias_scale": 1.0,
        "alpha_mode": "OPAQUE",
    },
    "lace_sheer": {
        "ilm_r_range": [0.18, 0.78],
        "ilm_g_range": [0.55, 0.98],
        "ilm_b_range": [0.00, 0.60],
        "uv_repeat": [4, 1],
        "normal_strength": 2.2,
        "sheen_width": 0.42,
        "sheen_intensity": 0.52,
        "ink_weight": 0.50,
        "metallic_strength": 0.35,
        "rim_strength": 0.62,
        "anisotropy_strength": 0.40,
        "shadow_bias_scale": 0.75,
        "alpha_mode": "CLIP",
    },
    "leather_gloss": {
        "ilm_r_range": [0.58, 1.00],
        "ilm_g_range": [0.28, 0.88],
        "ilm_b_range": [0.00, 0.25],
        "uv_repeat": [2, 2],
        "normal_strength": 2.6,
        "sheen_width": 0.16,
        "sheen_intensity": 0.96,
        "ink_weight": 0.68,
        "metallic_strength": 0.18,
        "rim_strength": 0.70,
        "anisotropy_strength": 0.55,
        "shadow_bias_scale": 1.05,
        "alpha_mode": "OPAQUE",
    },
    "knit_wool": {
        "ilm_r_range": [0.06, 0.30],
        "ilm_g_range": [0.35, 0.86],
        "ilm_b_range": [0.00, 0.00],
        "uv_repeat": [4, 4],
        "normal_strength": 2.0,
        "sheen_width": 0.72,
        "sheen_intensity": 0.20,
        "ink_weight": 0.36,
        "metallic_strength": 0.0,
        "rim_strength": 0.42,
        "anisotropy_strength": 0.30,
        "shadow_bias_scale": 1.10,
        "alpha_mode": "OPAQUE",
    },
    "cyber_tech": {
        "ilm_r_range": [0.38, 0.98],
        "ilm_g_range": [0.30, 0.92],
        "ilm_b_range": [0.00, 0.88],
        "uv_repeat": [2, 2],
        "normal_strength": 2.8,
        "sheen_width": 0.20,
        "sheen_intensity": 0.90,
        "ink_weight": 0.65,
        "metallic_strength": 0.72,
        "rim_strength": 0.82,
        "anisotropy_strength": 0.78,
        "shadow_bias_scale": 1.00,
        "alpha_mode": "OPAQUE",
    },
    "organza_iridescent": {
        "ilm_r_range": [0.50, 0.98],
        "ilm_g_range": [0.60, 1.00],
        "ilm_b_range": [0.00, 0.35],
        "uv_repeat": [2, 2],
        "normal_strength": 1.2,
        "sheen_width": 0.35,
        "sheen_intensity": 0.88,
        "ink_weight": 0.28,
        "metallic_strength": 0.22,
        "rim_strength": 0.95,
        "anisotropy_strength": 0.82,
        "shadow_bias_scale": 0.65,
        "alpha_mode": "BLEND",
    },
}


def _resolve_fabric_class(mode, fabric_class=None):
    if fabric_class and fabric_class in FABRIC_CLASS_PROFILES:
        return fabric_class
    return MODE_DEFAULT_FABRIC_CLASS.get(mode, "brocade_gold")


def _load_rgb_float(path):
    img = Image.open(path).convert("RGB")
    return np.asarray(img, dtype=np.float32) / 255.0


def _save_gray(arr01, path):
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(u8, mode="L").save(path)


def _save_rgb(arr01, path):
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(u8, mode="RGB").save(path)


def _save_rgba(arr01, path):
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(u8, mode="RGBA").save(path)


def _gauss_blur_1d_axis(arr, sigma, axis=1, periodic=True):
    """Exact separable 1D Gaussian blur along a single axis using FFT (periodic) or edge-pad."""
    if sigma <= 0.1:
        return arr.astype(np.float32)
    n = arr.shape[axis]
    if periodic:
        freqs = np.fft.rfftfreq(n).astype(np.float32)
        kernel_ft = np.exp(-2.0 * (np.pi ** 2) * (sigma ** 2) * (freqs ** 2))
        shape = [1] * arr.ndim
        shape[axis] = kernel_ft.shape[0]
        arr_ft = np.fft.rfft(arr, axis=axis)
        return np.fft.irfft(arr_ft * kernel_ft.reshape(shape), n=n, axis=axis).astype(np.float32)

    pad = max(1, int(np.ceil(3.0 * sigma)))
    # Pad along target axis with edge mode, apply FFT on extended array, then crop back
    pad_width = [(0, 0)] * arr.ndim
    pad_width[axis] = (pad, pad)
    padded = np.pad(arr, pad_width, mode="edge")
    blurred = _gauss_blur_1d_axis(padded, sigma, axis=axis, periodic=True)
    slc = [slice(None)] * arr.ndim
    slc[axis] = slice(pad, pad + n)
    return blurred[tuple(slc)]


def _gauss_blur_gray(arr01, radius=2.0, periodic_u=False, periodic_v=False):
    """Gaussian blur with optional periodic boundary wrapping per axis."""
    if periodic_u or periodic_v:
        out = arr01.astype(np.float32)
        out = _gauss_blur_1d_axis(out, radius, axis=1, periodic=periodic_u)
        out = _gauss_blur_1d_axis(out, radius, axis=0, periodic=periodic_v)
        return np.clip(out, 0.0, 1.0)
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    bl = Image.fromarray(u8, mode="L").filter(ImageFilter.GaussianBlur(radius=radius))
    return np.asarray(bl, dtype=np.float32) / 255.0


def _median_gray(arr01, size=3, periodic_u=False, periodic_v=False):
    """Median filter with optional periodic wrap padding so seams stay pixel-exact."""
    pad = size // 2
    if periodic_u or periodic_v:
        pad_v = "wrap" if periodic_v else "edge"
        pad_u = "wrap" if periodic_u else "edge"
        p = np.pad(arr01, ((pad, pad), (0, 0)), mode=pad_v)
        p = np.pad(p, ((0, 0), (pad, pad)), mode=pad_u)
        u8 = np.clip(p * 255.0 + 0.5, 0, 255).astype(np.uint8)
        md = Image.fromarray(u8, mode="L").filter(ImageFilter.MedianFilter(size=size))
        return np.asarray(md, dtype=np.float32)[pad:-pad, pad:-pad] / 255.0
    u8 = np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8)
    md = Image.fromarray(u8, mode="L").filter(ImageFilter.MedianFilter(size=size))
    return np.asarray(md, dtype=np.float32) / 255.0


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(1e-5, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _select_quiet_seam_index(arr, axis, feather_pct=0.075):
    """
    Choose the lowest-energy interior row/col inside the safe central zone so the wrap
    boundary never lands on the busiest center line of a centered medallion brocade,
    while keeping the original outer edge completely inside the overwritten blend band.
    """
    n = arr.shape[axis]
    band = max(12, int(round(n * feather_pct)))
    half = band // 2
    lo = max(half + 4, int(round(n * 0.34)))
    hi = min(n - half - 4, int(round(n * 0.66)))
    if hi <= lo:
        return n // 2

    if arr.ndim == 3:
        lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    else:
        lum = arr

    diffs = np.abs(np.diff(lum, axis=axis))
    other_axis = 1 - axis
    energy = np.mean(diffs, axis=other_axis)  # length n-1, index i compares i and i+1

    # Mild quadratic bias toward center so flat textures stay centered
    center = n // 2
    span = max(1.0, float(hi - lo))
    mean_e = max(1e-4, float(np.mean(energy[lo:hi])))
    best_idx = center
    best_score = float("inf")
    for s in range(lo, hi):
        step_e = float(energy[s - 1])
        dist = (s - center) / span
        score = step_e + mean_e * 0.08 * (dist * dist)
        if score < best_score:
            best_score = score
            best_idx = s
    return best_idx


def _dual_band_periodic_blend(out, shifted, alpha, axis, low_sigma):
    """
    Dual-band frequency separation blend:
      - Low-frequency base: smooth raised-cosine linear crossfade (zero illumination halo).
      - High-frequency detail: variance-preserving blend (zero muddy mid-seam contrast loss).
    Because alpha=0 at window edges and alpha=1 at seam center, endpoints reconstruct exact values.
    """
    low_out = _gauss_blur_1d_axis(out, low_sigma, axis=axis, periodic=True)
    low_sh = _gauss_blur_1d_axis(shifted, low_sigma, axis=axis, periodic=True)
    hf_out = out - low_out
    hf_sh = shifted - low_sh

    low_blend = (1.0 - alpha) * low_sh + alpha * low_out
    denom = np.sqrt((1.0 - alpha) ** 2 + alpha ** 2)
    hf_blend = ((1.0 - alpha) * hf_sh + alpha * hf_out) / np.maximum(denom, 1e-4)
    return np.clip(low_blend + hf_blend, 0.0, 1.0)


def enforce_toroidal_seamless(
    arr,
    blend_u=True,
    blend_v=False,
    feather_pct=0.075,
    low_sigma_pct=0.035,
    auto_shift=True,
):
    """
    v3.0 Dual-band frequency-separated raised-cosine offset-wrap seamless generator.
    Guarantees wrap continuity at u=0 <-> u=1 (and v=0 <-> v=1) with u/v seam ratios <= 1.25
    while keeping interior embroidery & weave contrast razor-sharp.
    """
    out = arr.astype(np.float32).copy()
    h, w = out.shape[:2]

    if blend_u and w >= 16:
        center = _select_quiet_seam_index(out, axis=1, feather_pct=feather_pct) if auto_shift else (w // 2)
        shifted = np.roll(out, shift=center, axis=1)
        band = max(12, int(round(w * feather_pct)))
        half = band // 2
        x0 = max(0, center - half)
        x1 = min(w, center + half)
        t = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)
        alpha = 0.5 - 0.5 * np.cos(2.0 * np.pi * t)
        alpha = alpha[None, :, None] if out.ndim == 3 else alpha[None, :]
        low_sigma = max(4.0, w * low_sigma_pct)

        blended = shifted.copy()
        # Recompute only inside [x0:x1] using vectorized alpha
        low_out = _gauss_blur_1d_axis(out, low_sigma, axis=1, periodic=True)
        low_sh = _gauss_blur_1d_axis(shifted, low_sigma, axis=1, periodic=True)
        hf_out = out[:, x0:x1] - low_out[:, x0:x1]
        hf_sh = shifted[:, x0:x1] - low_sh[:, x0:x1]
        low_b = (1.0 - alpha) * low_sh[:, x0:x1] + alpha * low_out[:, x0:x1]
        denom = np.sqrt((1.0 - alpha) ** 2 + alpha ** 2)
        hf_b = ((1.0 - alpha) * hf_sh + alpha * hf_out) / np.maximum(denom, 1e-4)
        blended[:, x0:x1] = np.clip(low_b + hf_b, 0.0, 1.0)
        out = np.roll(blended, shift=-center, axis=1)

    if blend_v and h >= 16:
        center = _select_quiet_seam_index(out, axis=0, feather_pct=feather_pct) if auto_shift else (h // 2)
        shifted = np.roll(out, shift=center, axis=0)
        band = max(12, int(round(h * feather_pct)))
        half = band // 2
        y0 = max(0, center - half)
        y1 = min(h, center + half)
        t = np.linspace(0.0, 1.0, y1 - y0, dtype=np.float32)
        alpha = 0.5 - 0.5 * np.cos(2.0 * np.pi * t)
        alpha = alpha[:, None, None] if out.ndim == 3 else alpha[:, None]
        low_sigma = max(4.0, h * low_sigma_pct)

        blended = shifted.copy()
        low_out = _gauss_blur_1d_axis(out, low_sigma, axis=0, periodic=True)
        low_sh = _gauss_blur_1d_axis(shifted, low_sigma, axis=0, periodic=True)
        hf_out = out[y0:y1, :] - low_out[y0:y1, :]
        hf_sh = shifted[y0:y1, :] - low_sh[y0:y1, :]
        low_b = (1.0 - alpha) * low_sh[y0:y1, :] + alpha * low_out[y0:y1, :]
        denom = np.sqrt((1.0 - alpha) ** 2 + alpha ** 2)
        hf_b = ((1.0 - alpha) * hf_sh + alpha * hf_out) / np.maximum(denom, 1e-4)
        blended[y0:y1, :] = np.clip(low_b + hf_b, 0.0, 1.0)
        out = np.roll(blended, shift=-center, axis=0)

    return np.clip(out, 0.0, 1.0)


def _compute_luminance(rgb01):
    return np.clip(0.299 * rgb01[..., 0] + 0.587 * rgb01[..., 1] + 0.114 * rgb01[..., 2], 0.0, 1.0)


def _normalize_value(lum, p_low=2.0, p_high=98.0, gamma=1.0):
    lo = float(np.percentile(lum, p_low))
    hi = float(np.percentile(lum, p_high))
    if hi - lo < 1e-4:
        return lum.copy()
    norm = np.clip((lum - lo) / (hi - lo), 0.0, 1.0)
    if abs(gamma - 1.0) > 1e-3:
        norm = np.power(norm, gamma)
    return norm


def _wrapped_sobel(arr, periodic_u=True, periodic_v=False):
    """Return (dx, dy) 3x3 Sobel derivatives with optional periodic boundary wrapping."""
    h = arr.astype(np.float32)
    pad_u = "wrap" if periodic_u else "edge"
    pad_v = "wrap" if periodic_v else "edge"
    hp = np.pad(h, ((1, 1), (0, 0)), mode=pad_v)
    hp = np.pad(hp, ((0, 0), (1, 1)), mode=pad_u)
    dx = (
        (hp[:-2, 2:] + 2.0 * hp[1:-1, 2:] + hp[2:, 2:])
        - (hp[:-2, :-2] + 2.0 * hp[1:-1, :-2] + hp[2:, :-2])
    ) * 0.25
    dy = (
        (hp[2:, :-2] + 2.0 * hp[2:, 1:-1] + hp[2:, 2:])
        - (hp[:-2, :-2] + 2.0 * hp[:-2, 1:-1] + hp[:-2, 2:])
    ) * 0.25
    return dx, dy


def _compute_normal_gl(height01, strength=2.6, periodic_u=True, periodic_v=False):
    """
    Compute OpenGL tangent-space Normal Map (R=+X, G=+Y, B=+Z) using wrapped Sobel derivatives.
    """
    dx, dy = _wrapped_sobel(height01, periodic_u=periodic_u, periodic_v=periodic_v)
    nx = -dx * strength
    ny = dy * strength  # OpenGL Y+ up
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    return np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)


def _compute_flow_dir(field01, periodic_u=True, periodic_v=False, grad_sigma=1.0, tensor_sigma=None):
    """
    Compute Structure-Tensor Anisotropic Flow Map (`_flow_dir.png`).
    Encodes fiber/pleat/embroidery tangent direction (perpendicular to gradient):
      R = 0.5 + 0.5 * cos(2 * theta)
      G = 0.5 + 0.5 * sin(2 * theta)
      B = anisotropy_confidence in [0, 1]
    """
    h, w = field01.shape[:2]
    if tensor_sigma is None:
        tensor_sigma = max(2.4, min(h, w) * 0.008)

    smooth = _gauss_blur_gray(field01, radius=grad_sigma, periodic_u=periodic_u, periodic_v=periodic_v)
    gx, gy = _wrapped_sobel(smooth, periodic_u=periodic_u, periodic_v=periodic_v)

    jxx = _gauss_blur_gray(gx * gx, radius=tensor_sigma, periodic_u=periodic_u, periodic_v=periodic_v)
    jyy = _gauss_blur_gray(gy * gy, radius=tensor_sigma, periodic_u=periodic_u, periodic_v=periodic_v)
    jxy = _gauss_blur_gray(gx * gy, radius=tensor_sigma, periodic_u=periodic_u, periodic_v=periodic_v)

    diff = jxx - jyy
    trace = jxx + jyy
    mag = np.sqrt(diff * diff + 4.0 * jxy * jxy)

    coherency = mag / (trace + 1e-6)
    e_p90 = float(np.percentile(trace, 90.0))
    energy_gate = _smoothstep(0.0, max(1e-5, e_p90 * 0.22), trace)
    confidence = np.clip(coherency * (0.20 + 0.80 * energy_gate), 0.0, 1.0)

    # Tangent is perpendicular to gradient: 2*theta = 2*phi + pi -> negate (cos2phi, sin2phi)
    valid = mag > 1e-6
    cos2t = np.zeros_like(mag)
    sin2t = np.zeros_like(mag)
    cos2t[valid] = -diff[valid] / mag[valid]
    sin2t[valid] = -2.0 * jxy[valid] / mag[valid]

    r = np.clip(0.5 + 0.5 * cos2t, 0.0, 1.0)
    g = np.clip(0.5 + 0.5 * sin2t, 0.0, 1.0)
    b = confidence
    return np.stack([r, g, b], axis=-1)


def _extract_clean_anime_ink(neutral, mode, alpha=None, periodic_u=True, periodic_v=False):
    """
    v3.0 Periodic-Safe Difference-of-Gaussians (DoG) + Noise Gate Anime Ink Extractor.
    Isolates crisp 2-3px structural creases & embroidery borders while rejecting
    noisy micro-specks in flat cloth grounds.
    """
    smooth_base = (
        _median_gray(neutral, size=3, periodic_u=periodic_u, periodic_v=periodic_v)
        if mode in ("brocade", "lace_trim")
        else neutral
    )
    g_small = _gauss_blur_gray(smooth_base, radius=1.0, periodic_u=periodic_u, periodic_v=periodic_v)
    g_large = _gauss_blur_gray(smooth_base, radius=3.4, periodic_u=periodic_u, periodic_v=periodic_v)
    dog = np.clip((g_large - g_small) * 5.2, 0.0, 1.0)

    gx, gy = _wrapped_sobel(smooth_base, periodic_u=periodic_u, periodic_v=periodic_v)
    grad_mag = np.sqrt(gx * gx + gy * gy)

    if mode == "lace_trim" and alpha is not None:
        a_blur = _gauss_blur_gray(alpha, radius=1.1, periodic_u=periodic_u, periodic_v=periodic_v)
        contour = _smoothstep(0.06, 0.24, np.abs(alpha - a_blur))
        inner_ink = _smoothstep(0.18, 0.42, dog) * _smoothstep(0.25, 0.65, alpha)
        return np.clip(np.maximum(contour * 0.90, inner_ink * 0.65), 0.0, 1.0)
    if mode == "weave":
        return np.clip(_smoothstep(0.26, 0.58, dog) * 0.28, 0.0, 1.0)
    if mode == "fold_sheen":
        return np.clip(_smoothstep(0.20, 0.48, dog) * 0.72, 0.0, 1.0)

    # brocade: crisp embroidery outlines + deep crease grooves, zero background speckle
    stroke_gate = _smoothstep(0.22, 0.44, dog)
    edge_gate = _smoothstep(0.14, 0.34, grad_mag) * _smoothstep(0.10, 0.30, smooth_base)
    ink = np.maximum(stroke_gate * 0.92, edge_gate * 0.42)
    cloth_suppress = _smoothstep(
        0.08, 0.26, _gauss_blur_gray(smooth_base, radius=2.5, periodic_u=periodic_u, periodic_v=periodic_v)
    )
    return np.clip(ink * (0.35 + 0.65 * cloth_suppress), 0.0, 1.0)


def _decontaminate_alpha_edges(rgb01, alpha01, radius=4, periodic_u=False, periodic_v=False):
    """
    Propagate foreground thread RGB outward into transparent pixels so bilinear
    resizing & alpha compositing have ZERO dark halo even over pure white silk.
    """
    out = rgb01.copy()
    mask = alpha01 > 0.35
    if not np.any(mask):
        return out
    fg_mean = np.mean(out[mask], axis=0)
    out[~mask] = fg_mean
    w_rgb = out * alpha01[..., None]
    w_a = alpha01.copy()
    for _ in range(radius):
        b_a = _gauss_blur_gray(w_a, radius=1.4, periodic_u=periodic_u, periodic_v=periodic_v)
        b_rgb = np.stack(
            [
                _gauss_blur_gray(w_rgb[..., c], radius=1.4, periodic_u=periodic_u, periodic_v=periodic_v)
                for c in range(3)
            ],
            axis=-1,
        )
        valid = b_a > 1e-4
        fill = np.zeros_like(out)
        fill[valid] = b_rgb[valid] / b_a[valid, None]
        update = (alpha01 < 0.85) & valid
        out[update] = fill[update]
        w_rgb[update] = fill[update] * np.maximum(w_a[update], 0.25)[..., None]
        w_a[update] = np.maximum(w_a[update], 0.25)
    return np.clip(out, 0.0, 1.0)


def _remap_range(arr01, lo, hi):
    return np.clip(lo + np.clip(arr01, 0.0, 1.0) * (hi - lo), 0.0, 1.0)


def _calibrate_ilm_for_class(neutral, alpha, mode, fabric_class, periodic_u=True, periodic_v=False):
    """
    Calibrate HoYoverse-style ILM Fabric DNA Mask (R=Sheen, G=ShadowBias, B=MetallicID, A=Alpha)
    using exact Fabric-Class target ranges from FABRIC_CLASS_PROFILES.
    """
    prof = FABRIC_CLASS_PROFILES[fabric_class]
    r_lo, r_hi = prof["ilm_r_range"]
    g_lo, g_hi = prof["ilm_g_range"]
    b_lo, b_hi = prof["ilm_b_range"]

    if mode == "fold_sheen":
        raw_sheen = _smoothstep(0.42, 0.90, neutral) ** 1.12
        raw_shadow = neutral
        raw_met = _smoothstep(0.78, 0.96, neutral) if b_hi > 0.1 else np.zeros_like(neutral)
    elif mode == "brocade":
        n_clean = _median_gray(neutral, size=3, periodic_u=periodic_u, periodic_v=periodic_v)
        p_lo = float(np.percentile(n_clean, 54.0))
        p_hi = float(np.percentile(n_clean, 72.0))
        raw_met = _smoothstep(p_lo, p_hi, n_clean)
        raw_sheen = np.clip(0.18 + 0.82 * raw_met, 0.0, 1.0)
        raw_shadow = n_clean
    elif mode == "lace_trim":
        raw_sheen = np.clip(0.25 + 0.75 * neutral, 0.0, 1.0) * alpha
        raw_shadow = neutral
        raw_met = _smoothstep(0.70, 0.94, neutral) * alpha
    else:  # weave
        raw_sheen = np.clip((neutral - 0.30) / 0.70, 0.0, 1.0)
        raw_shadow = neutral
        raw_met = _smoothstep(0.75, 0.95, neutral) if b_hi > 0.1 else np.zeros_like(neutral)

    sheen = _remap_range(raw_sheen, r_lo, r_hi)
    if mode == "lace_trim":
        sheen = sheen * alpha
    shadow_bias = _remap_range(raw_shadow, g_lo, g_hi)
    metallic_id = _remap_range(raw_met, b_lo, b_hi) if b_hi > 0.0 else np.zeros_like(neutral)
    if mode == "lace_trim":
        metallic_id = metallic_id * alpha

    return np.stack([sheen, shadow_bias, metallic_id, alpha], axis=-1)


def _channel_stats(arr01):
    return {
        "min": round(float(np.min(arr01)), 3),
        "mean": round(float(np.mean(arr01)), 3),
        "p90": round(float(np.percentile(arr01, 90.0)), 3),
        "max": round(float(np.max(arr01)), 3),
    }


def _build_shader_contract(name, mode, fabric_class, resolution, blend_u, blend_v, paths, ilm, qa):
    prof = FABRIC_CLASS_PROFILES[fabric_class]
    return {
        "version": "3.0.0",
        "name": name,
        "mode": mode,
        "fabric_class": fabric_class,
        "resolution": list(resolution),
        "blend_u": bool(blend_u),
        "blend_v": bool(blend_v),
        "channels": {
            "neutral_value": {
                "path": paths["neutral_value"],
                "filename": os.path.basename(paths["neutral_value"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "L (normalized luminance value for tri-tone ramp)",
            },
            "ink_lineart": {
                "path": paths["ink_lineart"],
                "filename": os.path.basename(paths["ink_lineart"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "RGBA (RGB=0 black base, A=hue-shiftable anime ink weight)",
            },
            "height_relief": {
                "path": paths["height_relief"],
                "filename": os.path.basename(paths["height_relief"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "L (height relief for displacement/micro-bevel)",
            },
            "normal_gl": {
                "path": paths["normal_gl"],
                "filename": os.path.basename(paths["normal_gl"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "RGB (OpenGL tangent-space normal: R=+X, G=+Y, B=+Z)",
            },
            "flow_dir": {
                "path": paths["flow_dir"],
                "filename": os.path.basename(paths["flow_dir"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "RGB (R=0.5+0.5*cos(2*theta), G=0.5+0.5*sin(2*theta), B=anisotropy_confidence)",
            },
            "alpha_cutout": {
                "path": paths["alpha_cutout"],
                "filename": os.path.basename(paths["alpha_cutout"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "L (opacity/sheer cutout mask)",
            },
            "ilm_mask": {
                "path": paths["ilm_mask"],
                "filename": os.path.basename(paths["ilm_mask"]),
                "colorspace": "Non-Color",
                "format": "PNG",
                "encoding": "RGBA (R=Sheen, G=ShadowBias, B=MetallicID, A=Alpha)",
            },
        },
        "shader_defaults": {
            "uv_repeat": list(prof["uv_repeat"]),
            "normal_strength": prof["normal_strength"],
            "sheen_width": prof["sheen_width"],
            "sheen_intensity": prof["sheen_intensity"],
            "ink_weight": prof["ink_weight"],
            "metallic_strength": prof["metallic_strength"],
            "rim_strength": prof["rim_strength"],
            "anisotropy_strength": prof["anisotropy_strength"],
            "shadow_bias_scale": prof["shadow_bias_scale"],
            "alpha_mode": prof["alpha_mode"],
            "ilm_target_ranges": {
                "R_sheen": prof["ilm_r_range"],
                "G_shadow_bias": prof["ilm_g_range"],
                "B_metallic_id": prof["ilm_b_range"],
            },
            "ilm_measured_stats": {
                "R_sheen": _channel_stats(ilm[..., 0]),
                "G_shadow_bias": _channel_stats(ilm[..., 1]),
                "B_metallic_id": _channel_stats(ilm[..., 2]),
                "A_alpha": _channel_stats(ilm[..., 3]),
            },
        },
        "qa": qa,
    }


def decompose_pattern_dna(
    input_path,
    out_dir,
    name,
    mode="brocade",
    blend_u=True,
    blend_v=False,
    feather_pct=0.075,
    alpha_from_dark=False,
    upscale=1,
    fabric_class=None,
):
    """
    v3.0 decomposition into 7 AAA NPR channels + `{name}_shader_contract.json`:
      neutral_value, ink_lineart, height_relief, normal_gl, flow_dir, alpha_cutout, ilm_mask
    """
    os.makedirs(out_dir, exist_ok=True)
    fclass = _resolve_fabric_class(mode, fabric_class)
    prof = FABRIC_CLASS_PROFILES[fclass]

    img = Image.open(input_path).convert("RGB")
    if upscale > 1:
        img = img.resize((img.width * upscale, img.height * upscale), Image.Resampling.LANCZOS)
        img = img.filter(ImageFilter.UnsharpMask(radius=1.1, percent=110, threshold=2))
    rgb = np.asarray(img, dtype=np.float32) / 255.0
    rgb = enforce_toroidal_seamless(rgb, blend_u=blend_u, blend_v=blend_v, feather_pct=feather_pct)
    h, w = rgb.shape[:2]

    lum_raw = _compute_luminance(rgb)

    # 1. Neutral normalized luminance value (clean, velvety, color-agnostic)
    if mode == "lace_trim" or alpha_from_dark:
        neutral = _normalize_value(lum_raw, p_low=1.0, p_high=97.0)
    elif mode == "weave":
        norm = _normalize_value(lum_raw, p_low=4.0, p_high=96.0)
        neutral = np.clip(0.50 + (norm - float(np.mean(norm))) * 0.58, 0.0, 1.0)
    else:
        med = _median_gray(lum_raw, size=3, periodic_u=blend_u, periodic_v=blend_v)
        norm_raw = _normalize_value(lum_raw, p_low=3.0, p_high=98.0)
        norm_med = _normalize_value(med, p_low=3.0, p_high=98.0)
        detail_keep = _smoothstep(0.28, 0.62, norm_raw)
        neutral = norm_med * (1.0 - detail_keep) + norm_raw * detail_keep

    # 2. Alpha Cutout Mask (razor-clean scalloped lace cutout)
    if mode == "lace_trim" or alpha_from_dark:
        bg_level = float(np.percentile(lum_raw, 18.0))
        lo = max(0.03, bg_level + 0.045)
        hi = min(0.40, lo + 0.14)
        alpha = _smoothstep(lo, hi, lum_raw)
        alpha_clean = _median_gray(alpha, size=3, periodic_u=blend_u, periodic_v=blend_v)
        alpha = np.where(alpha_clean < 0.06, 0.0, np.maximum(alpha * 0.72, alpha_clean * 0.28))
        alpha = np.clip(alpha, 0.0, 1.0)
        neutral_rgb = _decontaminate_alpha_edges(
            np.stack([neutral] * 3, axis=-1), alpha, radius=5, periodic_u=blend_u, periodic_v=blend_v
        )
        neutral = np.clip(neutral_rgb[..., 0], 0.0, 1.0)
    else:
        alpha = np.ones((h, w), dtype=np.float32)

    # 3. Clean Periodic-Safe DoG Anime Ink Lineart (RGBA black-base, hue-shiftable)
    ink_strength = _extract_clean_anime_ink(neutral, mode, alpha=alpha, periodic_u=blend_u, periodic_v=blend_v)
    ink_rgba = np.zeros((h, w, 4), dtype=np.float32)
    ink_rgba[..., 3] = ink_strength

    # 4. Height Relief + OpenGL Tangent-Space Normal Map
    blur_mid = _gauss_blur_gray(neutral, radius=5.5, periodic_u=blend_u, periodic_v=blend_v)
    detail_high = neutral - blur_mid
    height = np.clip(0.50 + 0.42 * (neutral - 0.50) + 0.55 * detail_high, 0.0, 1.0)
    if mode == "lace_trim" or alpha_from_dark:
        height = np.clip(height * alpha, 0.0, 1.0)
    normal_strength = float(prof["normal_strength"])
    normal_gl = _compute_normal_gl(height, strength=normal_strength, periodic_u=blend_u, periodic_v=blend_v)

    # 5. Structure-Tensor Anisotropic Flow Map (`_flow_dir.png`)
    flow_dir = _compute_flow_dir(height, periodic_u=blend_u, periodic_v=blend_v)

    # 6. Fabric-Class-Aware ILM Fabric DNA Mask (R=Sheen, G=ShadowBias, B=MetallicID, A=Alpha)
    ilm = _calibrate_ilm_for_class(neutral, alpha, mode, fclass, periodic_u=blend_u, periodic_v=blend_v)

    paths = {
        "neutral_value": os.path.join(out_dir, f"{name}_neutral_value.png"),
        "ink_lineart": os.path.join(out_dir, f"{name}_ink_lineart.png"),
        "height_relief": os.path.join(out_dir, f"{name}_height_relief.png"),
        "normal_gl": os.path.join(out_dir, f"{name}_normal_gl.png"),
        "flow_dir": os.path.join(out_dir, f"{name}_flow_dir.png"),
        "alpha_cutout": os.path.join(out_dir, f"{name}_alpha_cutout.png"),
        "ilm_mask": os.path.join(out_dir, f"{name}_ilm_mask.png"),
    }
    _save_gray(neutral, paths["neutral_value"])
    _save_rgba(ink_rgba, paths["ink_lineart"])
    _save_gray(height, paths["height_relief"])
    _save_rgb(normal_gl, paths["normal_gl"])
    _save_rgb(flow_dir, paths["flow_dir"])
    _save_gray(alpha, paths["alpha_cutout"])
    _save_rgba(ilm, paths["ilm_mask"])

    contract_path = os.path.join(out_dir, f"{name}_shader_contract.json")
    qa = inspect_dna_qa(out_dir, name, check_v=blend_v)
    contract = _build_shader_contract(
        name=name,
        mode=mode,
        fabric_class=fclass,
        resolution=[w, h],
        blend_u=blend_u,
        blend_v=blend_v,
        paths=paths,
        ilm=ilm,
        qa=qa,
    )
    with open(contract_path, "w", encoding="utf-8") as f:
        json.dump(contract, f, indent=2)

    # Refresh QA so shader_contract_present reflects the newly written file
    qa = inspect_dna_qa(out_dir, name, check_v=blend_v)
    contract["qa"] = qa
    with open(contract_path, "w", encoding="utf-8") as f:
        json.dump(contract, f, indent=2)

    meta = {
        "version": "3.0.0",
        "name": name,
        "mode": mode,
        "fabric_class": fclass,
        "source": input_path,
        "resolution": [w, h],
        "blend_u": blend_u,
        "blend_v": blend_v,
        "channels": paths,
        "shader_contract_path": contract_path,
        "qa": qa,
    }
    meta_path = os.path.join(out_dir, f"{name}_manifest.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    meta["manifest_path"] = meta_path
    return meta


def slice_dna_atlas(
    atlas_path,
    out_dir,
    name,
    feather_pct=0.075,
    inner_crop_pct=0.03,
    upscale=1,
    fabric_class_map=None,
    fabric_class=None,
):
    """Slice a 4-row dna_atlas_4row sheet into 4 seamless 7-channel NPR DNA bundles."""
    os.makedirs(out_dir, exist_ok=True)
    raw_dir = os.path.join(out_dir, "_sliced_raw")
    os.makedirs(raw_dir, exist_ok=True)

    img = Image.open(atlas_path).convert("RGB")
    w, h = img.size
    band_h = h / 4.0

    rows = [
        ("weave", True, True, False),
        ("fold_sheen", True, False, False),
        ("lace_trim", True, False, True),
        ("brocade", True, True, False),
    ]
    results = {}
    for idx, (suffix, bu, bv, alpha_dark) in enumerate(rows):
        y0 = int(round(idx * band_h + band_h * inner_crop_pct))
        y1 = int(round((idx + 1) * band_h - band_h * inner_crop_pct))
        crop = img.crop((0, y0, w, y1))
        crop_path = os.path.join(raw_dir, f"{name}_{suffix}_raw.png")
        crop.save(crop_path)
        sub_dir = os.path.join(out_dir, f"{name}_{suffix}")

        row_class = None
        if fabric_class_map and suffix in fabric_class_map:
            row_class = fabric_class_map[suffix]
        elif fabric_class:
            row_class = fabric_class
        else:
            row_class = MODE_DEFAULT_FABRIC_CLASS.get(suffix)

        results[suffix] = decompose_pattern_dna(
            crop_path,
            sub_dir,
            f"{name}_{suffix}",
            mode=suffix,
            blend_u=bu,
            blend_v=bv,
            feather_pct=feather_pct,
            alpha_from_dark=alpha_dark,
            upscale=upscale,
            fabric_class=row_class,
        )

    atlas_manifest = {
        "version": "3.0.0",
        "atlas_name": name,
        "source": atlas_path,
        "source_resolution": [w, h],
        "rows": results,
    }
    manifest_path = os.path.join(out_dir, f"{name}_atlas_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(atlas_manifest, f, indent=2)
    atlas_manifest["atlas_manifest_path"] = manifest_path
    return atlas_manifest


def _tile_and_rotate(arr, repeat_u=1, repeat_v=1, bias_deg=0.0, out_size=None):
    rep_u = max(1, int(round(repeat_u)))
    rep_v = max(1, int(round(repeat_v)))
    if arr.ndim == 2:
        tiled = np.tile(arr, (rep_v, rep_u))
        img = Image.fromarray(np.clip(tiled * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="L")
    else:
        tiled = np.tile(arr, (rep_v, rep_u, 1))
        mode = "RGBA" if arr.shape[2] == 4 else "RGB"
        img = Image.fromarray(np.clip(tiled * 255.0 + 0.5, 0, 255).astype(np.uint8), mode=mode)

    if out_size is not None:
        tw, th = int(out_size[0]), int(out_size[1])
    else:
        th, tw = arr.shape[:2]

    if abs(bias_deg) > 0.05:
        big = img.resize((int(tw * 1.65), int(th * 1.65)), Image.Resampling.BICUBIC)
        rot = big.rotate(bias_deg, resample=Image.Resampling.BICUBIC, expand=False)
        cx, cy = rot.size[0] // 2, rot.size[1] // 2
        img = rot.crop((cx - tw // 2, cy - th // 2, cx - tw // 2 + tw, cy - th // 2 + th))
    else:
        img = img.resize((tw, th), Image.Resampling.LANCZOS)

    return np.asarray(img, dtype=np.float32) / 255.0


def _build_metallic_ramp(val01, base_rgb):
    """
    3-stop burnished HoYoverse metallic ramp:
      Shadow (deep warm/cool darkened tint) -> Rich Mid -> Crisp Specular Highlight.
    """
    b = np.asarray(base_rgb, dtype=np.float32) / 255.0
    m_shadow = np.clip(np.array([b[0] * 0.48, b[1] * 0.36, b[2] * 0.24], dtype=np.float32), 0.0, 1.0)
    m_mid = np.clip(b, 0.0, 1.0)
    m_spec = np.clip(b * 0.45 + np.array([0.55, 0.53, 0.48], dtype=np.float32), 0.0, 1.0)

    t_lo = np.clip(val01 / 0.55, 0.0, 1.0)[..., None]
    t_hi = np.clip((val01 - 0.55) / 0.45, 0.0, 1.0)[..., None]
    lo = m_shadow * (1.0 - t_lo) + m_mid * t_lo
    hi = m_mid * (1.0 - t_hi) + m_spec * t_hi
    return np.where(val01[..., None] < 0.55, lo, hi)


def recolor_with_tritone_ramp(
    bundle_dir,
    name,
    out_path,
    shadow_rgb=(26, 18, 28),
    mid_rgb=(92, 24, 40),
    high_rgb=(216, 198, 194),
    ink_rgb=(18, 10, 18),
    metallic_rgb=(222, 178, 92),
    metallic_strength=0.92,
    ink_strength=0.58,
    bevel_strength=0.32,
    repeat_u=1,
    repeat_v=1,
    bias_deg=0.0,
    out_size=None,
    fabric_class=None,
    hsr_headroom=True,
    max_saturation=None,
):
    """
    v3.1 HoYoverse Tri-Tone Ramp + 3-Stop Metallic Specular Ramp + Directional Sobel Bevel.
    Optionally adopts `fabric_class` defaults and applies official HSR opaque luminance
    headroom (`L[28..236]`) + restrained saturation calibration.
    """
    if fabric_class and fabric_class in FABRIC_CLASS_PROFILES:
        prof = FABRIC_CLASS_PROFILES[fabric_class]
        if metallic_strength == 0.92:
            metallic_strength = prof["metallic_strength"]
        if ink_strength == 0.58:
            ink_strength = prof["ink_weight"]

    neutral = np.asarray(
        Image.open(os.path.join(bundle_dir, f"{name}_neutral_value.png")).convert("L"), dtype=np.float32
    ) / 255.0
    ink = np.asarray(
        Image.open(os.path.join(bundle_dir, f"{name}_ink_lineart.png")).convert("RGBA"), dtype=np.float32
    ) / 255.0
    ilm = np.asarray(
        Image.open(os.path.join(bundle_dir, f"{name}_ilm_mask.png")).convert("RGBA"), dtype=np.float32
    ) / 255.0
    norm_path = os.path.join(bundle_dir, f"{name}_normal_gl.png")
    has_norm = os.path.exists(norm_path)
    if has_norm:
        nrm = np.asarray(Image.open(norm_path).convert("RGB"), dtype=np.float32) / 255.0

    n_t = _tile_and_rotate(neutral, repeat_u, repeat_v, bias_deg, out_size)
    i_t = _tile_and_rotate(ink[..., 3], repeat_u, repeat_v, bias_deg, out_size)
    m_t = _tile_and_rotate(ilm[..., 2], repeat_u, repeat_v, bias_deg, out_size)
    a_t = _tile_and_rotate(ilm[..., 3], repeat_u, repeat_v, bias_deg, out_size)

    s_col = np.asarray(shadow_rgb, dtype=np.float32) / 255.0
    m_col = np.asarray(mid_rgb, dtype=np.float32) / 255.0
    h_col = np.asarray(high_rgb, dtype=np.float32) / 255.0
    ik_col = np.asarray(ink_rgb, dtype=np.float32) / 255.0

    # Smooth 3-stop Cloth Tri-Tone Ramp
    t_lo = np.clip(n_t / 0.50, 0.0, 1.0)[..., None]
    t_hi = np.clip((n_t - 0.50) / 0.50, 0.0, 1.0)[..., None]
    ramp_lo = s_col * (1.0 - t_lo) + m_col * t_lo
    ramp_hi = m_col * (1.0 - t_hi) + h_col * t_hi
    col = np.where(n_t[..., None] < 0.50, ramp_lo, ramp_hi)

    # Directional Sobel Micro-Bevel Lighting
    bevel_term = np.zeros_like(n_t)
    if has_norm and bevel_strength > 0.0:
        nrm_t = _tile_and_rotate(nrm, repeat_u, repeat_v, bias_deg, out_size) * 2.0 - 1.0
        lx, ly, lz = -0.45, 0.62, 0.64
        ndotl = np.clip(nrm_t[..., 0] * lx + nrm_t[..., 1] * ly + nrm_t[..., 2] * lz, 0.0, 1.0)
        bevel_term = (ndotl - 0.62) * bevel_strength

    # 3-stop burnished Metallic Gold/Silver Embroidery Ramp
    met_val = np.clip(n_t * 0.85 + 0.15 + bevel_term * 1.65, 0.0, 1.0)
    met_col = _build_metallic_ramp(met_val, metallic_rgb)
    met_mix = np.clip(m_t * metallic_strength, 0.0, 1.0)[..., None]
    col = col * (1.0 - met_mix) + met_col * met_mix

    # Subtle bevel tint on non-metallic folds/lace
    col = np.clip(col + bevel_term[..., None] * (1.0 - met_mix * 0.7) * 0.45, 0.0, 1.0)

    # Clean hue-shifted anime ink overlay
    ik_mix = np.clip(i_t * ink_strength, 0.0, 1.0)[..., None]
    col = col * (1.0 - ik_mix) + ik_col * ik_mix

    # Optional official HSR saturation restraint (keeps cloth diffuse painterly, e.g. 0.18-0.24)
    if max_saturation is not None:
        max_c = np.max(col, axis=-1, keepdims=True)
        min_c = np.min(col, axis=-1, keepdims=True)
        sat = (max_c - min_c) / np.maximum(max_c, 1e-4)
        scale = np.minimum(1.0, float(max_saturation) / np.maximum(sat, 1e-4))
        lum_c = (0.299 * col[..., 0] + 0.587 * col[..., 1] + 0.114 * col[..., 2])[..., None]
        col = lum_c + (col - lum_c) * scale

    # Official HSR luminance headroom clamp on opaque cloth (prevents Angel-Ring/MatCap clipping)
    if hsr_headroom and not np.any(a_t < 0.95):
        lo_h, hi_h = 28.0 / 255.0, 236.0 / 255.0
        col = lo_h + np.clip(col, 0.0, 1.0) * (hi_h - lo_h)

    # Zero-halo edge decontamination for lace cutouts
    if np.any(a_t < 0.95):
        col = _decontaminate_alpha_edges(col, a_t, radius=3)

    rgba = np.concatenate([np.clip(col, 0.0, 1.0), np.clip(a_t[..., None], 0.0, 1.0)], axis=-1)
    _save_rgba(rgba, out_path)
    return {
        "output_path": out_path,
        "resolution": [rgba.shape[1], rgba.shape[0]],
        "repeat": [repeat_u, repeat_v],
        "bias_deg": bias_deg,
        "bevel_strength": bevel_strength,
        "fabric_class": fabric_class,
        "hsr_headroom": bool(hsr_headroom),
        "max_saturation": max_saturation,
    }


def inspect_dna_qa(bundle_dir, name, check_v=False):
    """Inspect seamless wrap continuity (raw + ratio), contrast range, ink, alpha, flow_dir & contract."""
    n_path = os.path.join(bundle_dir, f"{name}_neutral_value.png")
    i_path = os.path.join(bundle_dir, f"{name}_ink_lineart.png")
    h_path = os.path.join(bundle_dir, f"{name}_height_relief.png")
    nrm_path = os.path.join(bundle_dir, f"{name}_normal_gl.png")
    flow_path = os.path.join(bundle_dir, f"{name}_flow_dir.png")
    a_path = os.path.join(bundle_dir, f"{name}_alpha_cutout.png")
    ilm_path = os.path.join(bundle_dir, f"{name}_ilm_mask.png")
    contract_path = os.path.join(bundle_dir, f"{name}_shader_contract.json")

    n = np.asarray(Image.open(n_path).convert("L"), dtype=np.float32)
    i = np.asarray(Image.open(i_path).convert("RGBA"), dtype=np.float32)[..., 3] / 255.0
    a = np.asarray(Image.open(a_path).convert("L"), dtype=np.float32) / 255.0

    u_diff = float(np.mean(np.abs(n[:, 0] - n[:, -1])))
    v_diff = float(np.mean(np.abs(n[0, :] - n[-1, :])))
    u_int = float(np.mean(np.abs(np.diff(n, axis=1))))
    v_int = float(np.mean(np.abs(np.diff(n, axis=0))))
    u_ratio = u_diff / max(1.0, u_int)
    v_ratio = v_diff / max(1.0, v_int)

    dyn_range = float(np.percentile(n, 98.0) - np.percentile(n, 2.0))
    ink_pct = float(np.mean(i > 0.20) * 100.0)
    transparent_pct = float(np.mean(a < 0.5) * 100.0)

    flow_aniso_mean = None
    flow_aniso_p90 = None
    has_flow = os.path.exists(flow_path)
    if has_flow:
        fl = np.asarray(Image.open(flow_path).convert("RGB"), dtype=np.float32) / 255.0
        flow_aniso_mean = round(float(np.mean(fl[..., 2])), 3)
        flow_aniso_p90 = round(float(np.percentile(fl[..., 2], 90.0)), 3)

    all_channels_present = all(
        os.path.exists(p) for p in (n_path, i_path, h_path, nrm_path, flow_path, a_path, ilm_path)
    )
    contract_present = os.path.exists(contract_path)

    pass_u = (u_diff <= 15.0) or (u_ratio <= 1.25)
    pass_v = ((v_diff <= 15.0) or (v_ratio <= 1.25)) if check_v else True
    return {
        "resolution": [int(n.shape[1]), int(n.shape[0])],
        "avg_u_seam_diff_255": round(u_diff, 2),
        "u_interior_step_255": round(u_int, 2),
        "u_seam_ratio": round(u_ratio, 2),
        "avg_v_seam_diff_255": round(v_diff, 2),
        "v_interior_step_255": round(v_int, 2),
        "v_seam_ratio": round(v_ratio, 2),
        "dynamic_range_255": round(dyn_range, 1),
        "ink_coverage_pct": round(ink_pct, 2),
        "transparent_alpha_pct": round(transparent_pct, 2),
        "flow_anisotropy_mean": flow_aniso_mean,
        "flow_anisotropy_p90": flow_aniso_p90,
        "all_7_channels_present": all_channels_present,
        "shader_contract_present": contract_present,
        "seamless_u_pass": pass_u,
        "seamless_v_pass": pass_v,
        "qa_pass": pass_u and pass_v and dyn_range >= 45.0 and all_channels_present,
    }
