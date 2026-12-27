"""
prompt_dna_architect.py — v3.0 Nano Banana Prompt Architect for HoYoverse Fabric Pattern DNA.

Instead of asking image generation for a single flat painted skirt/bodice (locked to one
palette, one shape, and one lighting setup), this module crafts orthographic, color-agnostic,
monochrome/value-separated PATTERN DNA prompts engineered for maximum UV reuse and direct
shader coherence — just like HoYoverse directional hair textures (root->mid->tip + vertical
grain + Angel-Ring sheen).

v3.0 additions:
- 8 Fabric Material Classes (`FABRIC_CLASSES`) with prompt descriptors & shader-coherent defaults.
- 10 Aesthetic World `STYLE_MOTIFS`.
- 10 Nano Banana precision `MODE_META` modes (including 6-band trim atlas, anisotropic flow,
  fabric corner motif, sheer stocking gradient, and embroidery hero panel).
- Precision Guard Block (`build_precision_guard`) enforcing neutral grayscale value separation,
  zero baked colored GI / directional sunlight, orthographic flat 2D UV flow, pure #000000
  alpha keying for cutout/lace modes, clean non-muddy dynamic range, and zero text/watermarks.
- `build_prompt_pack(style, fabric_class)` returning a complete coordinated outfit DNA set.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

VERSION = "3.0"

# ---------------------------------------------------------------------------
# 1. Fabric Material Classes (8 shader-coherent archetypes)
# ---------------------------------------------------------------------------

FABRIC_CLASSES: dict[str, dict[str, Any]] = {
    "silk_satin": {
        "label": "Silk Satin (High Angel-Ring Sheen)",
        "prompt_descriptor": (
            "ultra-smooth liquid silk satin weave with taut continuous vertical highlights, "
            "crisp high-contrast Angel-Ring specular ribbon across rounded fold crests, "
            "refined razor-thin micro-twill sheen lines, zero fuzzy pilling"
        ),
        "value_profile": "clean bright mid-gray base (0.48-0.62) with sharp crisp luminous crests (0.86-0.96) and controlled valley troughs (0.20-0.30)",
        "negative_traits": "fuzzy wool, matte chalky dust, heavy burlap slubs, blotchy stains",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.78, 1.00],
            "ilm_g_shadow_bias_range": [0.32, 0.72],
            "ilm_b_metallic_id_range": [0.00, 0.12],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.88,
            "anisotropic_strength": 0.90,
            "normal_strength": 0.55,
            "ink_weight": 0.35,
            "rim_intensity": 0.65,
            "rim_power": 3.2,
            "backface_darken": 0.78,
            "specular_shift": 0.12,
        },
    },
    "velvet_matte": {
        "label": "Velvet Matte (Deep Plush Grazing Rim)",
        "prompt_descriptor": (
            "plush dense matte silk velvet pile with soft directional brushed nap, "
            "deep light-absorbing fold valleys, broad velvety edge sheen transitions, "
            "zero glossy plastic specular streaks"
        ),
        "value_profile": "rich dark-neutral mid-gray base (0.26-0.42) with deep soft valleys (0.10-0.18) and broad muted pile highlights (0.58-0.72)",
        "negative_traits": "mirror gloss, plastic specular hotspots, hard metallic reflection, crisp linen grid",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.18, 0.42],
            "ilm_g_shadow_bias_range": [0.18, 0.58],
            "ilm_b_metallic_id_range": [0.00, 0.05],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.25,
            "anisotropic_strength": 0.35,
            "normal_strength": 0.45,
            "ink_weight": 0.48,
            "rim_intensity": 0.85,
            "rim_power": 2.1,
            "backface_darken": 0.62,
            "specular_shift": 0.0,
        },
    },
    "brocade_gold": {
        "label": "Brocade & Gold Thread (Dual Matte/Metallic ID)",
        "prompt_descriptor": (
            "heavy jacquard royal brocade combining recessed matte woven ground with sharply raised "
            "metallic zari/gold-thread relief embroidery, distinct value separation between cloth base "
            "and embossed ornament bevels"
        ),
        "value_profile": "flat dark-mid matte ground (0.22-0.36) strictly separated from luminous high-value raised motifs (0.78-0.96) with crisp ink bevels (0.06-0.14)",
        "negative_traits": "muddy low-contrast ornament, soft blurry edges, painted gradients inside gold thread, melted filigree",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.45, 0.92],
            "ilm_g_shadow_bias_range": [0.22, 0.82],
            "ilm_b_metallic_id_range": [0.65, 1.00],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.72,
            "anisotropic_strength": 0.60,
            "normal_strength": 1.15,
            "ink_weight": 0.60,
            "rim_intensity": 0.55,
            "rim_power": 3.0,
            "backface_darken": 0.70,
            "specular_shift": 0.08,
        },
    },
    "lace_sheer": {
        "label": "Lace Sheer (Binary/Soft Cutout Alpha)",
        "prompt_descriptor": (
            "razor-sharp delicate embroidered lacework and fine bobbinet tulle webbing with crisp "
            "interlocking picot loops, uniform pure-white opaque thread silhouettes and clean airy cutouts"
        ),
        "value_profile": "pure #000000 empty cutout voids strictly separated from crisp bright thread cores (0.85-1.00) and semi-translucent fine net mesh (0.38-0.55)",
        "negative_traits": "gray haze in background, noisy JPEG dust in cutouts, blurred thread edges, solid opaque backing",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.28, 0.58],
            "ilm_g_shadow_bias_range": [0.40, 0.85],
            "ilm_b_metallic_id_range": [0.00, 0.25],
            "ilm_a_alpha_range": [0.00, 1.00],
            "sheen_sharpness": 0.42,
            "anisotropic_strength": 0.25,
            "normal_strength": 0.85,
            "ink_weight": 0.40,
            "rim_intensity": 0.45,
            "rim_power": 2.6,
            "backface_darken": 0.90,
            "specular_shift": 0.0,
        },
    },
    "leather_gloss": {
        "label": "Leather Gloss (Tight Anisotropic Specular)",
        "prompt_descriptor": (
            "sleek structured anime patent/semi-gloss calfskin leather with crisp micro-pebble grain, "
            "tight stitched seam channels, clean angular crease highlights, and taut tension panels"
        ),
        "value_profile": "controlled dark-mid neutral base (0.30-0.46) with tight razor-sharp bright crease streaks (0.88-0.98) and deep crisp seam grooves (0.06-0.14)",
        "negative_traits": "woven thread cloth, fluffy wool, porous canvas, soft watercolor wash",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.85, 1.00],
            "ilm_g_shadow_bias_range": [0.15, 0.65],
            "ilm_b_metallic_id_range": [0.10, 0.30],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.94,
            "anisotropic_strength": 0.82,
            "normal_strength": 0.78,
            "ink_weight": 0.68,
            "rim_intensity": 0.75,
            "rim_power": 4.2,
            "backface_darken": 0.58,
            "specular_shift": 0.18,
        },
    },
    "knit_wool": {
        "label": "Knit Wool (Soft Tactile Loop Micro-Relief)",
        "prompt_descriptor": (
            "clean stylized fine-gauge ribbed knit wool and cable stitch structure with even repeating "
            "V-shaped knit loops, soft rounded yarn relief, and matte diffuse cozy anime shading"
        ),
        "value_profile": "balanced warm-neutral mid-gray range (0.38-0.68) with soft rounded yarn crests (0.72-0.80) and tight rhythmic stitch crevices (0.20-0.30)",
        "negative_traits": "sharp mirror highlights, metallic sheen, flat plastic surface, jagged digital noise",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.08, 0.28],
            "ilm_g_shadow_bias_range": [0.25, 0.68],
            "ilm_b_metallic_id_range": [0.00, 0.00],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.18,
            "anisotropic_strength": 0.20,
            "normal_strength": 0.95,
            "ink_weight": 0.38,
            "rim_intensity": 0.50,
            "rim_power": 2.2,
            "backface_darken": 0.72,
            "specular_shift": 0.0,
        },
    },
    "cyber_tech": {
        "label": "Cyber Techwear (Synthetic Ripstop & Panel Seams)",
        "prompt_descriptor": (
            "high-tech synthetic tactical ripstop nylon micro-grid combined with matte carbon-weave "
            "inserts, crisp laser-cut geometric seam channels, and precision technical specular edges"
        ),
        "value_profile": "clean slate-gray base (0.32-0.52) with crisp micro-grid value ticks (0.58-0.68), dark chamfered panel seams (0.08-0.16), and clean glossy accents (0.82-0.94)",
        "negative_traits": "vintage floral embroidery, organic frayed linen, soft watercolor folds, antique patina",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.62, 0.95],
            "ilm_g_shadow_bias_range": [0.28, 0.78],
            "ilm_b_metallic_id_range": [0.35, 0.75],
            "ilm_a_alpha_range": [1.00, 1.00],
            "sheen_sharpness": 0.80,
            "anisotropic_strength": 0.75,
            "normal_strength": 0.88,
            "ink_weight": 0.72,
            "rim_intensity": 0.70,
            "rim_power": 3.8,
            "backface_darken": 0.65,
            "specular_shift": 0.15,
        },
    },
    "organza_iridescent": {
        "label": "Organza Iridescent (Translucent Luminous Sheen)",
        "prompt_descriptor": (
            "whisper-thin crisp translucent silk organza with glassy fine cross-weave filaments, "
            "ethereal razor-light fold crests, delicate sheer overlap layering, and shimmering Fresnel edge glow"
        ),
        "value_profile": "high luminous neutral base (0.58-0.78) with crisp airy highlights (0.90-0.98) and gentle semi-transparent dips (0.30-0.46)",
        "negative_traits": "heavy opaque wool, thick matte canvas, muddy dark shadows, coarse burlap",
        "shader_defaults": {
            "ilm_r_sheen_range": [0.68, 0.96],
            "ilm_g_shadow_bias_range": [0.55, 0.92],
            "ilm_b_metallic_id_range": [0.15, 0.45],
            "ilm_a_alpha_range": [0.25, 0.85],
            "sheen_sharpness": 0.78,
            "anisotropic_strength": 0.85,
            "normal_strength": 0.38,
            "ink_weight": 0.25,
            "rim_intensity": 0.95,
            "rim_power": 1.8,
            "backface_darken": 0.94,
            "specular_shift": 0.22,
        },
    },
}

# ---------------------------------------------------------------------------
# 2. Aesthetic World Style Motifs (10 HoYoverse / VTuber / Couture worlds)
# ---------------------------------------------------------------------------

STYLE_MOTIFS: dict[str, dict[str, Any]] = {
    "hsr_baroque": {
        "label": "HSR Baroque Royal",
        "recommended_palette": "obsidian_crimson_gold",
        "weave": "fine diagonal royal silk satin twill with crisp subtle directional fibers",
        "fold": "sculpted glossy satin vertical anime pleats with crisp zigzag Angel-Ring specular ribbon highlight",
        "trim": "ornate scalloped baroque filigree lace border with diamond gem bezels and curling acanthus scrolls",
        "brocade": "interlocking baroque acanthus damask, fleur-de-lis crests, and tiny star diamond medallions",
        "corner": "symmetrical curved baroque acanthus flourish converging into a faceted royal crest finial",
        "hero_panel": "central regal fleur-de-lis coat-of-arms framed by cascading pearl swags, scrolled filigree pillars, and sunburst diamonds",
        "stocking": "opaque matte thigh-high band fading smoothly into fine diamond mesh dotted with miniature fleur-de-lis garter lace",
    },
    "hsr_amphoreus": {
        "label": "HSR Amphoreus Greco-Roman",
        "recommended_palette": "amphoreus_ivory_gold",
        "weave": "luminous pleated sheer chiton linen-silk weave with delicate vertical slub grain",
        "fold": "soft flowing Greco-Roman vertical drapery flutes with crisp anime highlight ridge crests",
        "trim": "clean Greek meander key border interwoven with stylized laurel leaf embroidery",
        "brocade": "repeating geometric Greek meander medallions, olive laurel arcs, and celestial sun rosettes",
        "corner": "orthogonal Greek key mitered corner anchored by a blooming laurel rosette medallion",
        "hero_panel": "tall classical temple-arch medallion enclosing a stylized amphora sunburst, laurel wreaths, and orbiting planetary arcs",
        "stocking": "delicate Greco-Roman crisscrossed ribbon wrap fading upward into smooth sheer silk and a laurel-key thighband",
    },
    "hsr_xianzhou": {
        "label": "HSR Xianzhou Cloud & Silk",
        "recommended_palette": "jade_emerald",
        "weave": "refined Chinese cloud-silk damask satin with subtle horizontal slub shimmer",
        "fold": "graceful wide flowing hanfu sleeve drapes with elongated silky crescent sheen ribbons",
        "trim": "scalloped ruyi-cloud key border paired with knotted tassel cord loops and lotus-petal edging",
        "brocade": "interlocking swirling ruyi auspicious clouds, bamboo lattice arcs, stylized cranes, and jade ring medallions",
        "corner": "sweeping ruyi-cloud scroll framing a crisp lotus blossom and endless-knot corner seal",
        "hero_panel": "elongated vertical silk scroll composition featuring twin ascending cloud ribbons, a luminous lotus medallion, and delicate bamboo sprigs",
        "stocking": "sheer misty gradient rising from dark opaque instep through swirling cloud-line lattice to a knotted silk cuff",
    },
    "genshin_celestial": {
        "label": "Genshin Celestial / Fontaine",
        "recommended_palette": "fontaine_sapphire",
        "weave": "ultra-smooth anime opera satin micro-grain with delicate diagonal cross-hatch sheen",
        "fold": "sharp layered pleated anime skirt folds with luminous cel-shaded specular halo band",
        "trim": "scalloped Victorian lace ruffle interwoven with four-point star eyelets and pearl beading",
        "brocade": "interlocking astrolabe rings, four-point stars, crescent moons, and delicate compass lines",
        "corner": "sweeping celestial astrolabe arc meeting at a sharp four-point star compass rose with orbiting pearls",
        "hero_panel": "symmetrical hydro-opera crest combining twin crescent moons, an armillary sphere, ribbon bow scrollwork, and hanging star charms",
        "stocking": "smooth translucent nylon fading upward into crisp diamond starlight garter lace with a tiny astrolabe thigh band",
    },
    "genshin_inazuma": {
        "label": "Genshin Inazuma Kimono",
        "recommended_palette": "inazuma_violet_sakura",
        "weave": "fine Japanese chirimen silk crepe with delicate diagonal twill sheen",
        "fold": "crisp layered obi and wide kimono sleeve folds with angular cel-shaded highlight bands",
        "trim": "stylized seigaiha wave-scallop border with braided kumihimo cord trim and sakura petal cutouts",
        "brocade": "repeating geometric seigaiha ocean waves, five-petal sakura blossoms, electro mitsudomoe rings, and delicate fan motifs",
        "corner": "folded origami fan radiating curved seigaiha waves and crisp drifting sakura blossom silhouettes",
        "hero_panel": "formal kimono back-panel emblem featuring a soaring crane crest, overlapping gold-trimmed fans, thunder-swirl rings, and cascading sakura",
        "stocking": "smooth gradient tabi-inspired sheer weave transitioning into stylized diamond netting with a kumihimo-tied sakura garter",
    },
    "genshin_sumeru": {
        "label": "Genshin Sumeru Dendro",
        "recommended_palette": "sumeru_forest_amber",
        "weave": "breathable fine desert silk-cotton gauze with subtle geometric woven diamond ribs",
        "fold": "layered flowing scarf and wrap skirt pleats with warm rhythmic highlight ridges",
        "trim": "pointed Islamic arabesque scalloped border with teardrop filigree beads and leaf-vein eyelets",
        "brocade": "interlocking eight-point star tessellations, curling dendro lotus vines, crescent arches, and fine leaf-vein filigree",
        "corner": "pointed ogee botanical arch framing a symmetrical lotus rosette and curling tendril flourishes",
        "hero_panel": "tall arched courtyard sanctuary panel displaying a stylized tree-of-life lotus mandala, concentric geometric stars, and hanging leaf drops",
        "stocking": "airy translucent weave accented by diagonal botanical vine climbing lines and an ornate pointed-arch ankle/thigh band",
    },
    "gothic_thorn": {
        "label": "Gothic Rose & Thorn",
        "recommended_palette": "obsidian_crimson_gold",
        "weave": "plush matte velvet weave with faint vertical directional pile grain",
        "fold": "deep dramatic vertical anime drapery folds with sharp crisp valley ink accents",
        "trim": "delicate gothic pointed-arch scalloped lace with tiny rosebud cutouts and eyelet mesh",
        "brocade": "interlocking gothic rose blooms, curling thorny vines, and diamond filigree lattice",
        "corner": "sharp cathedral trefoil arch entwined with thorny briar vines and a blooming stylized dark rose",
        "hero_panel": "ornate cathedral stained-glass rose window medallion framed by symmetrical thorny briars, bat-wing scrollwork, and hanging cross-diamond drops",
        "stocking": "opaque matte base fading smoothly into fine gothic fishnet-diamond web crowned by pointed-arch rosebud lace garter",
    },
    "zzz_techwear": {
        "label": "ZZZ Urban Techwear",
        "recommended_palette": "zzz_signal_mono",
        "weave": "clean matte tactical ripstop grid and fine athletic ribbed knit texture",
        "fold": "crisp angular cel-shaded jacket crease lines with tight stitched panel seams",
        "trim": "geometric hazard stripe webbing, clean double topstitching, and technical buckle strap ticks",
        "brocade": "minimalist seamless hexagonal micro-circuit grid with subtle diagonal chevron accents",
        "corner": "chamfered 45-degree technical L-bracket corner with micro-barcode ticks, crosshairs, and rivet marks",
        "hero_panel": "modular cyberpunk tactical chest decal patch featuring geometric chevron shields, angular circuit bus lines, and clean warning-frame borders",
        "stocking": "high-opacity matte athletic compression knit stepping down via geometric halftone micro-dot gradient to sheer paneling with diagonal strap seams",
    },
    "hololive_idol": {
        "label": "Hololive Idol Stage Couture",
        "recommended_palette": "idol_pastel_prism",
        "weave": "crisp glossy idol stage satin with micro-shimmer diagonal twill for stage lights",
        "fold": "bouncy flared pleated idol skirt folds with wide luminous double Angel-Ring specular ribbons",
        "trim": "layered bubbly scalloped frill lace interwoven with ribbon-bow eyelets, tiny hearts, and four-point sparkles",
        "brocade": "playful repeating musical notes, ribbon bows, faceted hearts, shooting stars, and diamond sparkle confetti",
        "corner": "perky curved ribbon-bow corner cluster surrounded by sparkling four-point stars and scalloped pearl arcs",
        "hero_panel": "symmetric center-stage bodice crest with a giant stylized satin bow, winged heart emblem, radiating sparkle rays, and hanging musical charms",
        "stocking": "soft pastel-neutral smooth sheen fading seamlessly into translucent diamond lace topped by scalloped bow-ribbon garters",
    },
    "royal_military": {
        "label": "Royal Military Dress Uniform",
        "recommended_palette": "military_navy_brass",
        "weave": "dense structured wool-twill cavalry serge with razor-clean diagonal rib lines",
        "fold": "tailored sharp vertical greatcoat pleats with crisp pressed ridge highlights and structured creases",
        "trim": "braided bullion gold-cord piping border with symmetrical laurel loops, chevron ticks, and anchor studs",
        "brocade": "formal repeating braided frog-closure loops, crossed-sword diamond crests, chevron ranks, and laurel sprigs",
        "corner": "crisp right-angle bullion braided miter corner enclosing a disciplined heraldic star-and-laurel insignia",
        "hero_panel": "symmetrical ceremonial tunic front panel displaying tiered braided frog-cord rows, heraldic twin-wing crest, rank chevrons, and medal rosettes",
        "stocking": "opaque structured matte compression band stepping cleanly through fine vertical micro-rib lines into a crisp bullion-striped thigh cuff",
    },
}

# ---------------------------------------------------------------------------
# 3. Nano Banana Precision Modes (10 modes)
# ---------------------------------------------------------------------------

MODE_META: dict[str, dict[str, Any]] = {
    "dna_atlas_4row": {
        "aspect_ratio": "1:1",
        "resolution": "2048x2048",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": False,
        "default_fabric_class": "brocade_gold",
        "recommended_uv_repeat": [1.0, 1.0],
        "description": "4-row modular Hair-Style Fabric Pattern DNA Atlas (Weave + Fold/Sheen + Lace Trim + Brocade Tile).",
    },
    "multi_trim_atlas_6band": {
        "aspect_ratio": "1:1",
        "resolution": "2048x2048",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": True,
        "default_fabric_class": "lace_sheer",
        "recommended_uv_repeat": [2.0, 1.0],
        "description": "6-band horizontal coordinated trim library (piping, scallop lace, bullion cord, eyelet ribbon, jewel bezel, hem fringe).",
    },
    "fold_drape_strip_dna": {
        "aspect_ratio": "16:9",
        "resolution": "2048x1024",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": False,
        "default_fabric_class": "silk_satin",
        "recommended_uv_repeat": [2.0, 1.0],
        "description": "Hair-clump equivalent for clothing: stylized neutral anime fold & satin Angel-Ring sheen strip.",
    },
    "brocade_pattern_dna": {
        "aspect_ratio": "1:1",
        "resolution": "2048x2048",
        "seamless_u": True,
        "seamless_v": True,
        "alpha_cutout": False,
        "default_fabric_class": "brocade_gold",
        "recommended_uv_repeat": [4.0, 4.0],
        "description": "4-way toroidal seamless color-agnostic brocade/embroidery DNA tile for unlimited recolor & UV scale.",
    },
    "seamless_weave_dna": {
        "aspect_ratio": "1:1",
        "resolution": "1024x1024",
        "seamless_u": True,
        "seamless_v": True,
        "alpha_cutout": False,
        "default_fabric_class": "silk_satin",
        "recommended_uv_repeat": [6.0, 6.0],
        "description": "4-way toroidal seamless directional anime fabric micro-weave grain (hair-strand equivalent).",
    },
    "lace_trim_dna": {
        "aspect_ratio": "16:9",
        "resolution": "2048x1024",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": True,
        "default_fabric_class": "lace_sheer",
        "recommended_uv_repeat": [3.0, 1.0],
        "description": "Seamless horizontal scalloped lace/filigree cutout strip on pure #000000 background for lossless alpha extraction.",
    },
    "anisotropic_flow_dna": {
        "aspect_ratio": "16:9",
        "resolution": "2048x1024",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": False,
        "default_fabric_class": "silk_satin",
        "recommended_uv_repeat": [2.0, 1.0],
        "description": "Ultra-clean directional fiber & tension-fold flow guide optimized for structure-tensor flow_dir.png extraction.",
    },
    "fabric_corner_motif": {
        "aspect_ratio": "1:1",
        "resolution": "1024x1024",
        "seamless_u": False,
        "seamless_v": False,
        "alpha_cutout": True,
        "default_fabric_class": "brocade_gold",
        "recommended_uv_repeat": [1.0, 1.0],
        "description": "Isolated right-angle L-shaped corner embroidery applique on pure #000000 key for collars, capes, lapels, and hems.",
    },
    "sheer_stocking_gradient": {
        "aspect_ratio": "9:16",
        "resolution": "1024x2048",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": True,
        "default_fabric_class": "organza_iridescent",
        "recommended_uv_repeat": [1.0, 1.0],
        "description": "Seamless-U vertical stocking/sleeve opacity & micro-denier gradient from cuff lace down to opaque base.",
    },
    "embroidery_hero_panel": {
        "aspect_ratio": "3:4",
        "resolution": "1536x2048",
        "seamless_u": False,
        "seamless_v": False,
        "alpha_cutout": True,
        "default_fabric_class": "brocade_gold",
        "recommended_uv_repeat": [1.0, 1.0],
        "description": "Centered bilateral-symmetric hero crest/panel embroidery medallion isolated on pure #000000 for bodices, capes, and obi backs.",
    },
    "metallic_trim_bars": {
        "aspect_ratio": "1:1",
        "resolution": "1024x1024",
        "seamless_u": True,
        "seamless_v": False,
        "alpha_cutout": False,
        "default_fabric_class": "brocade_gold",
        "recommended_uv_repeat": [1.0, 1.0],
        "description": "Dedicated parallel metallic gradient & bevel trim bars (inspired by official HSR Aglaea/Acheron 4K corner hardware bars) for buckles, piping, and gold borders.",
    },
}

# ---------------------------------------------------------------------------
# 4. Default Tri-Tone Recolor Palettes
# ---------------------------------------------------------------------------

DEFAULT_PALETTES: dict[str, dict[str, Any]] = {
    "obsidian_crimson_gold": {
        "label": "Aurelia — Obsidian / Crimson / Gold",
        "shadow_rgb": [26, 18, 28],
        "mid_rgb": [92, 24, 40],
        "high_rgb": [216, 198, 194],
        "ink_rgb": [18, 10, 18],
        "metallic_rgb": [222, 178, 92],
    },
    "fontaine_sapphire": {
        "label": "Fontaine — Ivory / Cerulean / Royal Blue",
        "shadow_rgb": [38, 56, 128],
        "mid_rgb": [112, 162, 224],
        "high_rgb": [244, 246, 252],
        "ink_rgb": [22, 32, 74],
        "metallic_rgb": [232, 198, 118],
    },
    "castorice_lavender": {
        "label": "Castorice — Deep Plum / Lavender / Silver",
        "shadow_rgb": [54, 40, 88],
        "mid_rgb": [156, 134, 206],
        "high_rgb": [238, 232, 248],
        "ink_rgb": [32, 20, 56],
        "metallic_rgb": [214, 220, 236],
    },
    "amphoreus_ivory_gold": {
        "label": "Amphoreus — Warm Bronze / Ivory / Antique Gold",
        "shadow_rgb": [104, 78, 58],
        "mid_rgb": [196, 176, 148],
        "high_rgb": [248, 242, 228],
        "ink_rgb": [58, 38, 26],
        "metallic_rgb": [234, 192, 98],
    },
    "jade_emerald": {
        "label": "Xianzhou — Deep Pine / Jade / Mist White",
        "shadow_rgb": [18, 54, 52],
        "mid_rgb": [56, 138, 124],
        "high_rgb": [228, 242, 236],
        "ink_rgb": [12, 32, 32],
        "metallic_rgb": [228, 196, 112],
    },
    "inazuma_violet_sakura": {
        "label": "Inazuma — Deep Indigo / Electro Violet / Sakura",
        "shadow_rgb": [42, 26, 78],
        "mid_rgb": [118, 72, 168],
        "high_rgb": [244, 214, 232],
        "ink_rgb": [24, 14, 48],
        "metallic_rgb": [230, 192, 126],
    },
    "sumeru_forest_amber": {
        "label": "Sumeru — Deep Moss / Sage Teal / Warm Amber",
        "shadow_rgb": [28, 58, 42],
        "mid_rgb": [76, 132, 98],
        "high_rgb": [238, 230, 204],
        "ink_rgb": [16, 36, 26],
        "metallic_rgb": [226, 180, 88],
    },
    "zzz_signal_mono": {
        "label": "ZZZ — Carbon / Concrete / Signal Amber",
        "shadow_rgb": [24, 26, 32],
        "mid_rgb": [74, 80, 92],
        "high_rgb": [226, 228, 232],
        "ink_rgb": [12, 14, 18],
        "metallic_rgb": [242, 168, 44],
    },
    "idol_pastel_prism": {
        "label": "Idol — Sky Berry / Pearl Pink / Crisp White",
        "shadow_rgb": [88, 92, 158],
        "mid_rgb": [196, 148, 218],
        "high_rgb": [250, 246, 252],
        "ink_rgb": [52, 42, 96],
        "metallic_rgb": [244, 216, 158],
    },
    "military_navy_brass": {
        "label": "Military — Midnight Navy / Slate / Burnished Brass",
        "shadow_rgb": [18, 28, 52],
        "mid_rgb": [48, 66, 108],
        "high_rgb": [222, 226, 236],
        "ink_rgb": [10, 16, 32],
        "metallic_rgb": [220, 182, 96],
    },
}

# ---------------------------------------------------------------------------
# 5. Precision Guard Block (shader coherence rules for Nano Banana)
# ---------------------------------------------------------------------------


def build_precision_guard(
    mode: str,
    fabric_class: str,
) -> dict[str, str]:
    """Return a structured Precision Guard Block + negative prompt for Nano Banana."""
    meta = MODE_META[mode]
    fclass = FABRIC_CLASSES[fabric_class]

    alpha_clause = (
        "EXACT PURE #000000 BLACK BACKGROUND KEY (RGB 0,0,0 flat, zero gradient, zero gray haze, zero vignette, zero anti-aliased noise halo) for instant lossless alpha cutout extraction; "
        if meta["alpha_cutout"]
        else "NO empty cutout margins or black outer borders — active fabric value fills 100% of the canvas edge-to-edge; "
    )

    seam_clause = (
        "4-way toroidal seamless periodic boundaries (left edge matches right edge AND top edge matches bottom edge seamlessly); "
        if (meta["seamless_u"] and meta["seamless_v"])
        else (
            "Horizontal seamless periodic wrap (left edge connects seamlessly to right edge with continuous pattern flow); "
            if meta["seamless_u"]
            else "Centered crisp symmetrical placement with generous clean breathing margin around the silhouette; "
        )
    )

    guard = (
        "PRECISION SHADER-COHERENCE GUARD: "
        "Strictly neutral monochrome grayscale value map (R=G=B across the entire canvas, zero chromatic tinting, zero sepia/blue color cast). "
        "ZERO baked colored global illumination, ZERO directional sunlight angle, ZERO raking cast shadows, ZERO ambient occlusion vignette darkening at frame corners. "
        "Flat orthographic 2D UV game texture sheet oriented straight-on with zero perspective warp, zero foreshortening, and uniform texel density. "
        f"{alpha_clause}"
        f"{seam_clause}"
        f"Clean non-muddy dynamic range: {fclass['value_profile']}. "
        "Crisp intentional anime ink-ready edges with zero compression artifacts, zero text labels, zero legends, zero borders/frames, zero watermarks, zero mannequin/body/3D render mockups."
    )

    negative = (
        "color, RGB tint, warm yellow light, cool blue GI, directional sunlight, cast shadow, vignette, "
        "perspective distortion, angled photo, 3D mannequin, character body, folded cloth lying on table, "
        "text, typography, letters, numbers, grid labels, watermark, signature, frame border, blurry, muddy midtones, "
        f"JPEG artifacts, {fclass['negative_traits']}"
    )
    if meta["alpha_cutout"]:
        negative += ", dark gray background, textured backdrop, ambient haze, drop shadow behind lace"

    return {"guard": guard, "negative": negative}


# ---------------------------------------------------------------------------
# 6. Prompt Builder (backwards-compatible + v3.0 fabric_class support)
# ---------------------------------------------------------------------------


def build_dna_prompt(
    mode: str = "dna_atlas_4row",
    style: str = "hsr_baroque",
    extra_details: str = "",
    fabric_class: str | None = None,
    include_guard: bool = True,
) -> dict[str, Any]:
    """Build a Nano Banana prompt optimized for neutral, shader-coherent Pattern DNA sheets.

    Backwards-compatible with v1/v2 calls:
        build_dna_prompt(mode, style, extra_details)
    """
    if mode not in MODE_META:
        raise ValueError(f"Unknown mode '{mode}'. Valid: {list(MODE_META.keys())}")
    if style not in STYLE_MOTIFS:
        raise ValueError(f"Unknown style '{style}'. Valid: {list(STYLE_MOTIFS.keys())}")

    meta = MODE_META[mode]
    motif = STYLE_MOTIFS[style]

    resolved_class = fabric_class or meta["default_fabric_class"]
    if resolved_class not in FABRIC_CLASSES:
        raise ValueError(
            f"Unknown fabric_class '{resolved_class}'. Valid: {list(FABRIC_CLASSES.keys())}"
        )
    fclass = FABRIC_CLASSES[resolved_class]

    material_clause = f"Material class ({fclass['label']}): {fclass['prompt_descriptor']}."

    if mode == "dna_atlas_4row":
        body = (
            "Modular 4-band horizontal anime game fabric pattern atlas divided cleanly into 4 equal-height stacked horizontal strips "
            "(25% height each, strictly straight horizontal dividing edges, zero padding margins around outer frame). "
            f"TOP BAND (row 1, 0%-25%): Seamless tileable directional micro-weave grain — {motif['weave']}, even mid-gray value. "
            f"SECOND BAND (row 2, 25%-50%): Seamless left-to-right stylized anime cloth fold & satin sheen strip — {motif['fold']}, "
            "acting like a hair-strand Angel-Ring specular map in clean grayscale values. "
            f"THIRD BAND (row 3, 50%-75%): Seamless left-to-right crisp pure-white cutout lace/embroidery trim band — {motif['trim']}, "
            "isolated cleanly on a solid pure black (#000000) background for razor-sharp alpha extraction. "
            f"BOTTOM BAND (row 4, 75%-100%): Seamless repeating interlocking brocade ornament pattern — {motif['brocade']}, "
            "raised bright silver-white embroidery motif over smooth dark-neutral matte cloth base."
        )
    elif mode == "multi_trim_atlas_6band":
        body = (
            "Modular 6-band horizontal coordinated anime trim library divided strictly into 6 equal-height stacked horizontal strips "
            "(~16.67% height each, strictly horizontal alignment, edge-to-edge left-to-right seamless wrapping per band). "
            f"All 6 trims share the {motif['label']} design language and are drawn in crisp pure-white/light-gray thread values "
            "isolated cleanly against a flat solid pure black (#000000) background: "
            "BAND 1: ultra-thin tailored piping/double-stitch border; "
            f"BAND 2: primary scalloped lace trim — {motif['trim']}; "
            "BAND 3: braided metallic bullion cord & repeating knot chain; "
            "BAND 4: delicate eyelet ribbon insertion strip with alternating diamond holes; "
            "BAND 5: miniature bezel-set gem & pearl stud border row; "
            "BAND 6: ornate hanging hem fringe / pointed scalloped drop edge."
        )
    elif mode == "fold_drape_strip_dna":
        body = (
            "Seamless left-to-right horizontal stylized anime fabric fold and drapery value strip (clothing equivalent of an anime hair clump texture). "
            f"Features {motif['fold']}. Top edge is slightly lighter mid-gray transitioning smoothly downward into slightly deeper shadow mid-gray "
            "with a continuous crisp glowing white zigzag silk Angel-Ring highlight band across the upper-middle third and delicate vertical fabric grain lines."
        )
    elif mode == "brocade_pattern_dna":
        body = (
            "4-way toroidal seamless repeating 2D textile brocade and embroidery value map tile (repeats cleanly left-to-right and top-to-bottom). "
            f"Features {motif['brocade']}. Balanced dark-mid charcoal matte cloth ground with luminous raised light-gray to crisp white embroidered motifs, "
            "sharp dark ink inner bevel lines, clean flat technical game asset readability suitable for real-time Tri-Tone Ramp & ILM Metallic ID separation."
        )
    elif mode == "seamless_weave_dna":
        body = (
            "4-way toroidal seamless repeating 2D directional anime fabric micro-weave grain tile (repeats cleanly left-to-right and top-to-bottom). "
            f"Features {motif['weave']}. Subtle, even mid-gray luminance range (no distracting blobs or vignettes) designed to tile cleanly at 2x to 8x UV scale."
        )
    elif mode == "lace_trim_dna":
        body = (
            "Seamless left-to-right horizontal anime scalloped lace and embroidery cutout border strip. "
            f"Features {motif['trim']}. Drawn strictly in crisp pure white threads and delicate light-gray lace mesh shading "
            "isolated cleanly against a flat solid pure black (#000000) background for instant lossless alpha cutout extraction."
        )
    elif mode == "anisotropic_flow_dna":
        body = (
            "Ultra-clean horizontal anime fabric directional fiber & tension-fold flow map source strip (engineered for structure-tensor tangent extraction). "
            f"Features smooth, continuous, strongly aligned sweeping thread/pleat striations matching {motif['fold']}. "
            "Long uninterrupted grayscale contour ridges and fine parallel grain lines with high directional coherence, zero cross-noise, zero speckled blobs, "
            "and uniform gentle contrast across the entire strip so anisotropic Angel-Ring specular sheen follows the fabric curvature cleanly."
        )
    elif mode == "fabric_corner_motif":
        body = (
            "Isolated crisp symmetrical right-angle L-shaped corner embroidery applique decal positioned cleanly in the upper-left corner "
            "with its two ornate tapering arms extending horizontally rightward and vertically downward, framed inside a spacious flat pure black (#000000) canvas. "
            f"Features {motif['corner']}. High-relief luminous white/silver thread shading with razor-sharp dark ink inner grooves for clean height/normal/metallic-ID extraction."
        )
    elif mode == "sheer_stocking_gradient":
        body = (
            "Seamless left-to-right vertical anime stocking / sheer sleeve opacity & micro-denier DNA texture strip oriented top-to-bottom. "
            f"Features {motif['stocking']}. TOP (0%-18%): crisp intricate white lace/garter cuff band on pure #000000 key; "
            "MIDDLE (18%-65%): silky ultra-smooth vertical gradient transitioning from airy translucent micro-mesh (mid-dark gray) into fine shimmering knit; "
            "BOTTOM (65%-100%): dense opaque smooth fabric base with clean subtle vertical tension-sheen highlights along the center."
        )
    elif mode == "metallic_trim_bars":
        body = (
            "Modular orthographic sheet of 8 cleanly stacked horizontal parallel metallic hardware & bevel gradient trim bars "
            "filling the canvas edge-to-edge (inspired by official Honkai: Star Rail 4K character corner metal strips). "
            f"Each bar features crisp linear specular reflection bands, subtle brushed metal grain, and clean engraved grooves matching {motif['trim']}. "
            "Top-to-bottom progression from wide polished armor-bevel bars to ultra-thin piping cord strips, flat smooth grayscale metallic gradients ready for 3-stop burnished gold/silver ramping."
        )
    else:  # embroidery_hero_panel
        body = (
            "Centered strictly bilateral-symmetric hero bodice/cape embroidery crest panel isolated completely on a flat solid pure black (#000000) background. "
            f"Features {motif['hero_panel']}. Rendered as a crisp raised high-relief silver-white jacquard/metallic embroidery map with delicate dark ink "
            "contour channels separating overlapping ribbons, leaves, and faceted gem bezels so Metallic ID, Height Relief, and OpenGL Normal maps extract razor-cleanly."
        )

    guard_bundle = build_precision_guard(mode, resolved_class)
    extra_clean = extra_details.strip()
    parts = [body, material_clause]
    if extra_clean:
        parts.append(extra_clean)
    if include_guard:
        parts.append(guard_bundle["guard"])
    prompt = " ".join(parts)

    return {
        "version": VERSION,
        "mode": mode,
        "style": style,
        "style_label": motif["label"],
        "fabric_class": resolved_class,
        "fabric_label": fclass["label"],
        "recommended_aspect_ratio": meta["aspect_ratio"],
        "recommended_resolution": meta["resolution"],
        "recommended_uv_repeat": list(meta["recommended_uv_repeat"]),
        "seamless_u": meta["seamless_u"],
        "seamless_v": meta["seamless_v"],
        "alpha_cutout_mode": meta["alpha_cutout"],
        "description": meta["description"],
        "shader_defaults": deepcopy(fclass["shader_defaults"]),
        "guard_block": guard_bundle["guard"],
        "negative_prompt": guard_bundle["negative"],
        "prompt": prompt,
    }


# ---------------------------------------------------------------------------
# 7. Coordinated Outfit DNA Prompt Pack Builder
# ---------------------------------------------------------------------------

_OUTFIT_PACK_SLOTS: list[dict[str, Any]] = [
    {
        "slot": "hero_atlas",
        "mode": "dna_atlas_4row",
        "purpose": "Master 4-band reference atlas unifying weave, fold sheen, lace trim, and brocade motifs.",
        "target_garment_zones": ["global_reference", "skirt", "bodice"],
        "use_pack_class": True,
        "optional": False,
    },
    {
        "slot": "primary_brocade",
        "mode": "brocade_pattern_dna",
        "purpose": "4-way toroidal seamless ornament tile for main coat, skirt panels, or cape lining.",
        "target_garment_zones": ["skirt_main", "coat_tail", "cape_outer"],
        "use_pack_class": True,
        "optional": False,
    },
    {
        "slot": "secondary_weave",
        "mode": "seamless_weave_dna",
        "purpose": "High-frequency micro-weave base tile for sleeves, trousers, collars, and secondary panels.",
        "target_garment_zones": ["sleeves", "bodice_base", "lining"],
        "use_pack_class": True,
        "optional": False,
    },
    {
        "slot": "drape_fold_strip",
        "mode": "fold_drape_strip_dna",
        "purpose": "Hair-clump equivalent stylized anime fold & Angel-Ring specular ribbon strip.",
        "target_garment_zones": ["pleated_skirt", "cape_drape", "wide_sleeves"],
        "override_class": "silk_satin",
        "optional": False,
    },
    {
        "slot": "anisotropic_flow",
        "mode": "anisotropic_flow_dna",
        "purpose": "Clean directional flow guide driving `_flow_dir.png` structure-tensor Angel-Ring alignment.",
        "target_garment_zones": ["silk_panels", "sash", "pleats"],
        "override_class": "silk_satin",
        "optional": False,
    },
    {
        "slot": "lace_trim",
        "mode": "lace_trim_dna",
        "purpose": "Pure #000000 keyed horizontal scalloped cutout border for cuffs, hems, and ruffles.",
        "target_garment_zones": ["skirt_hem", "sleeve_cuff", "collar_frill"],
        "override_class": "lace_sheer",
        "optional": False,
    },
    {
        "slot": "multi_trim_atlas",
        "mode": "multi_trim_atlas_6band",
        "purpose": "Coordinated 6-band trim library (piping, scallop lace, bullion cord, eyelet ribbon, jewel row, fringe).",
        "target_garment_zones": ["piping", "seams", "ribbons", "hem_fringe"],
        "override_class": "lace_sheer",
        "optional": False,
    },
    {
        "slot": "corner_motif",
        "mode": "fabric_corner_motif",
        "purpose": "Symmetrical L-shaped corner applique for cape points, lapels, and collar tabs.",
        "target_garment_zones": ["cape_corners", "lapels", "collar_points"],
        "override_class": "brocade_gold",
        "optional": True,
    },
    {
        "slot": "embroidery_panel",
        "mode": "embroidery_hero_panel",
        "purpose": "Centered bilateral-symmetric hero crest for corset front, obi back, or cape medallion.",
        "target_garment_zones": ["bodice_front", "cape_back", "obi"],
        "override_class": "brocade_gold",
        "optional": True,
    },
    {
        "slot": "sheer_stocking",
        "mode": "sheer_stocking_gradient",
        "purpose": "Vertical alpha/denier gradient sheet for stockings, opera gloves, or sheer armlets.",
        "target_garment_zones": ["stockings", "gloves", "sheer_sleeves"],
        "override_class": "organza_iridescent",
        "optional": True,
    },
]


def build_prompt_pack(
    style: str = "hsr_baroque",
    fabric_class: str = "brocade_gold",
    extra_details: str = "",
    include_optional: bool = True,
) -> dict[str, Any]:
    """Return a complete coordinated outfit Pattern DNA prompt pack."""
    if style not in STYLE_MOTIFS:
        raise ValueError(f"Unknown style '{style}'. Valid: {list(STYLE_MOTIFS.keys())}")
    if fabric_class not in FABRIC_CLASSES:
        raise ValueError(
            f"Unknown fabric_class '{fabric_class}'. Valid: {list(FABRIC_CLASSES.keys())}"
        )

    motif = STYLE_MOTIFS[style]
    fclass = FABRIC_CLASSES[fabric_class]
    rec_palette_key = motif["recommended_palette"]
    palette_data = deepcopy(DEFAULT_PALETTES.get(rec_palette_key, DEFAULT_PALETTES["obsidian_crimson_gold"]))

    slots: list[dict[str, Any]] = []
    prompts_by_mode: dict[str, dict[str, Any]] = {}

    for spec in _OUTFIT_PACK_SLOTS:
        if spec["optional"] and not include_optional:
            continue
        slot_class = fabric_class if spec.get("use_pack_class") else spec["override_class"]
        dna = build_dna_prompt(
            mode=spec["mode"],
            style=style,
            extra_details=extra_details,
            fabric_class=slot_class,
        )
        slots.append(
            {
                "slot": spec["slot"],
                "mode": spec["mode"],
                "material_class": slot_class,
                "optional": spec["optional"],
                "purpose": spec["purpose"],
                "target_garment_zones": list(spec["target_garment_zones"]),
                "dna_prompt": dna,
            }
        )
        prompts_by_mode[spec["mode"]] = dna

    return {
        "version": VERSION,
        "style": style,
        "style_label": motif["label"],
        "fabric_class": fabric_class,
        "fabric_label": fclass["label"],
        "recommended_palette": rec_palette_key,
        "palette_data": palette_data,
        "shader_defaults": deepcopy(fclass["shader_defaults"]),
        "total_sheets": len(slots),
        "precision_guard_summary": (
            "All sheets enforce monochrome neutral R=G=B values, zero baked directional GI/sunlight, "
            "orthographic flat UV flow, exact #000000 background keying on alpha/lace/decal modes, "
            "and shader-coherent dynamic ranges calibrated for ILM channel packing."
        ),
        "slots": slots,
        "prompts_by_mode": prompts_by_mode,
    }


# ---------------------------------------------------------------------------
# 8. Discovery Helper (backwards-compatible + v3.0 fabric_classes)
# ---------------------------------------------------------------------------


def list_styles_and_modes() -> dict[str, Any]:
    """Return available aesthetic styles, Nano Banana modes, fabric classes, and palettes."""
    return {
        "version": VERSION,
        "styles": {k: v["label"] for k, v in STYLE_MOTIFS.items()},
        "modes": {
            k: {
                "aspect_ratio": v["aspect_ratio"],
                "resolution": v["resolution"],
                "seamless_u": v["seamless_u"],
                "seamless_v": v["seamless_v"],
                "alpha_cutout": v["alpha_cutout"],
                "default_fabric_class": v["default_fabric_class"],
                "description": v["description"],
            }
            for k, v in MODE_META.items()
        },
        "fabric_classes": {
            k: {
                "label": v["label"],
                "shader_defaults": deepcopy(v["shader_defaults"]),
            }
            for k, v in FABRIC_CLASSES.items()
        },
        "default_palettes": {k: v["label"] for k, v in DEFAULT_PALETTES.items()},
    }
