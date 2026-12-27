#!/usr/bin/env python3
"""
fabric_dna_mcp.py v3.0 — Local Stdio MCP Server for HoYo Fabric Pattern DNA Studio.
Pure Python 3.12 stdlib + Pillow + NumPy.
Implements MCP JSON-RPC 2.0 over stdio.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prompt_dna_architect as pda
import pattern_dna_engine as pde
import hoyo_fabric_dna_shader as shader
import engine_exporter as ee


TOOLS = [
    {
        "name": "list_dna_styles",
        "description": "List available Fabric Pattern DNA styles (10), Nano Banana precision modes (10), fabric material classes (8), and default HoYoverse Tri-Tone Ramp palettes (10).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "build_dna_prompt",
        "description": "Build a color-agnostic, shader-coherent Nano Banana prompt (with Precision Guard Block) for elevated clothing Pattern DNA sheets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "description": "dna_atlas_4row | multi_trim_atlas_6band | fold_drape_strip_dna | brocade_pattern_dna | seamless_weave_dna | lace_trim_dna | anisotropic_flow_dna | fabric_corner_motif | sheer_stocking_gradient | embroidery_hero_panel",
                },
                "style": {
                    "type": "string",
                    "description": "hsr_baroque | hsr_amphoreus | hsr_xianzhou | genshin_celestial | genshin_inazuma | genshin_sumeru | gothic_thorn | zzz_techwear | hololive_idol | royal_military",
                },
                "fabric_class": {
                    "type": "string",
                    "description": "silk_satin | velvet_matte | brocade_gold | lace_sheer | leather_gloss | knit_wool | cyber_tech | organza_iridescent",
                },
                "extra_details": {"type": "string"},
                "include_guard": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "build_prompt_pack",
        "description": "Build a complete coordinated outfit Pattern DNA prompt pack (up to 10 sheets) for a given aesthetic style and fabric material class.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "style": {
                    "type": "string",
                    "default": "hsr_baroque",
                    "description": "hsr_baroque | hsr_amphoreus | hsr_xianzhou | genshin_celestial | genshin_inazuma | genshin_sumeru | gothic_thorn | zzz_techwear | hololive_idol | royal_military",
                },
                "fabric_class": {
                    "type": "string",
                    "default": "brocade_gold",
                    "description": "silk_satin | velvet_matte | brocade_gold | lace_sheer | leather_gloss | knit_wool | cyber_tech | organza_iridescent",
                },
                "extra_details": {"type": "string", "default": ""},
                "include_optional": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "decompose_pattern_dna",
        "description": "Enforce dual-band toroidal seamlessness and split a Nano Banana Pattern DNA image into 7 NPR channels (neutral_value, ink_lineart, height_relief, normal_gl, flow_dir, alpha_cutout, ilm_mask) plus `{name}_shader_contract.json`.",
        "inputSchema": {
            "type": "object",
            "required": ["input_path", "out_dir", "name"],
            "properties": {
                "input_path": {"type": "string"},
                "out_dir": {"type": "string"},
                "name": {"type": "string"},
                "mode": {"type": "string", "default": "brocade"},
                "blend_u": {"type": "boolean", "default": True},
                "blend_v": {"type": "boolean", "default": False},
                "feather_pct": {"type": "number", "default": 0.075},
                "alpha_from_dark": {"type": "boolean", "default": False},
                "upscale": {"type": "integer", "default": 1},
                "fabric_class": {
                    "type": "string",
                    "description": "silk_satin | velvet_matte | brocade_gold | lace_sheer | leather_gloss | knit_wool | cyber_tech | organza_iridescent",
                },
            },
        },
    },
    {
        "name": "slice_dna_atlas",
        "description": "Slice a 4-row Nano Banana dna_atlas_4row sheet into 4 seamless DNA assets (weave, fold_sheen, lace_trim, brocade) and decompose each into 7 NPR channels plus `{name}_shader_contract.json`.",
        "inputSchema": {
            "type": "object",
            "required": ["atlas_path", "out_dir", "name"],
            "properties": {
                "atlas_path": {"type": "string"},
                "out_dir": {"type": "string"},
                "name": {"type": "string"},
                "feather_pct": {"type": "number", "default": 0.075},
                "inner_crop_pct": {"type": "number", "default": 0.03},
                "upscale": {"type": "integer", "default": 1},
                "fabric_class": {"type": "string"},
                "fabric_class_map": {"type": "object"},
            },
        },
    },
    {
        "name": "recolor_dna_pattern",
        "description": "Instantly recolor any Pattern DNA bundle via HoYoverse Tri-Tone Ramp, custom ink & metallic thread colors, UV tiling repeat, silk bias rotation angle, and fabric class.",
        "inputSchema": {
            "type": "object",
            "required": ["bundle_dir", "name", "out_path"],
            "properties": {
                "bundle_dir": {"type": "string"},
                "name": {"type": "string"},
                "out_path": {"type": "string"},
                "palette_preset": {"type": "string"},
                "fabric_class": {"type": "string"},
                "shadow_rgb": {"type": "array", "items": {"type": "integer"}},
                "mid_rgb": {"type": "array", "items": {"type": "integer"}},
                "high_rgb": {"type": "array", "items": {"type": "integer"}},
                "ink_rgb": {"type": "array", "items": {"type": "integer"}},
                "metallic_rgb": {"type": "array", "items": {"type": "integer"}},
                "repeat_u": {"type": "integer", "default": 1},
                "repeat_v": {"type": "integer", "default": 1},
                "bias_deg": {"type": "number", "default": 0.0},
            },
        },
    },
    {
        "name": "inspect_dna_qa",
        "description": "Verify seamless wrap continuity (U and optional V seam ratios), dynamic range, ink stroke coverage, flow direction stats, and alpha cleanliness on a Pattern DNA bundle.",
        "inputSchema": {
            "type": "object",
            "required": ["bundle_dir", "name"],
            "properties": {
                "bundle_dir": {"type": "string"},
                "name": {"type": "string"},
                "check_v": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "generate_shader_contract_summary",
        "description": "Read `{name}_shader_contract.json` from a Pattern DNA bundle and return verified 7-channel paths, colorspaces, fabric-class shader profile, QA status, and Blender NPR calibration summary.",
        "inputSchema": {
            "type": "object",
            "required": ["bundle_dir", "name"],
            "properties": {
                "bundle_dir": {"type": "string"},
                "name": {"type": "string"},
            },
        },
    },
    {
        "name": "export_for_engine",
        "description": "Repack a 7-channel Pattern DNA bundle into native textures for zzz, wwmi, hsr, genshin, liltoon, or all.",
        "inputSchema": {
            "type": "object",
            "required": ["bundle_dir", "name"],
            "properties": {
                "bundle_dir": {"type": "string"},
                "name": {"type": "string"},
                "target": {"type": "string", "default": "all", "description": "zzz | wwmi | hsr | genshin | liltoon | all"},
                "out_dir": {"type": "string"},
                "fabric_class": {"type": "string"},
            },
        },
    },
]


def _handle_call(name, args):
    if name == "list_dna_styles":
        return pda.list_styles_and_modes()
    if name == "build_dna_prompt":
        return pda.build_dna_prompt(
            mode=args.get("mode", "dna_atlas_4row"),
            style=args.get("style", "hsr_baroque"),
            extra_details=args.get("extra_details", ""),
            fabric_class=args.get("fabric_class"),
            include_guard=bool(args.get("include_guard", True)),
        )
    if name == "build_prompt_pack":
        return pda.build_prompt_pack(
            style=args.get("style", "hsr_baroque"),
            fabric_class=args.get("fabric_class", "brocade_gold"),
            extra_details=args.get("extra_details", ""),
            include_optional=bool(args.get("include_optional", True)),
        )
    if name == "decompose_pattern_dna":
        return pde.decompose_pattern_dna(
            input_path=args["input_path"],
            out_dir=args["out_dir"],
            name=args["name"],
            mode=args.get("mode", "brocade"),
            blend_u=bool(args.get("blend_u", True)),
            blend_v=bool(args.get("blend_v", False)),
            feather_pct=float(args.get("feather_pct", 0.075)),
            alpha_from_dark=bool(args.get("alpha_from_dark", False)),
            upscale=int(args.get("upscale", 1)),
            fabric_class=args.get("fabric_class"),
        )
    if name == "slice_dna_atlas":
        return pde.slice_dna_atlas(
            atlas_path=args["atlas_path"],
            out_dir=args["out_dir"],
            name=args["name"],
            feather_pct=float(args.get("feather_pct", 0.075)),
            inner_crop_pct=float(args.get("inner_crop_pct", 0.03)),
            upscale=int(args.get("upscale", 1)),
            fabric_class_map=args.get("fabric_class_map"),
            fabric_class=args.get("fabric_class"),
        )
    if name == "recolor_dna_pattern":
        preset = args.get("palette_preset")
        pal = pda.DEFAULT_PALETTES.get(preset, pda.DEFAULT_PALETTES["obsidian_crimson_gold"]) if preset else None
        return pde.recolor_with_tritone_ramp(
            bundle_dir=args["bundle_dir"],
            name=args["name"],
            out_path=args["out_path"],
            shadow_rgb=args.get("shadow_rgb", pal["shadow_rgb"] if pal else [26, 18, 28]),
            mid_rgb=args.get("mid_rgb", pal["mid_rgb"] if pal else [92, 24, 40]),
            high_rgb=args.get("high_rgb", pal["high_rgb"] if pal else [216, 198, 194]),
            ink_rgb=args.get("ink_rgb", pal["ink_rgb"] if pal else [18, 10, 18]),
            metallic_rgb=args.get("metallic_rgb", pal["metallic_rgb"] if pal else [222, 178, 92]),
            repeat_u=int(args.get("repeat_u", 1)),
            repeat_v=int(args.get("repeat_v", 1)),
            bias_deg=float(args.get("bias_deg", 0.0)),
            fabric_class=args.get("fabric_class"),
        )
    if name == "inspect_dna_qa":
        return pde.inspect_dna_qa(
            bundle_dir=args["bundle_dir"],
            name=args["name"],
            check_v=bool(args.get("check_v", False)),
        )
    if name == "generate_shader_contract_summary":
        return shader.summarize_shader_contract(
            bundle_dir=args["bundle_dir"],
            name=args["name"],
        )
    if name == "export_for_engine":
        target = str(args.get("target", "all")).lower()
        if target == "all":
            return ee.export_all_engines(
                bundle_dir=args["bundle_dir"],
                name=args["name"],
                out_root=args.get("out_dir"),
                fabric_class=args.get("fabric_class"),
            )
        return ee.export_for_engine(
            bundle_dir=args["bundle_dir"],
            name=args["name"],
            target=target,
            out_dir=args.get("out_dir"),
            fabric_class=args.get("fabric_class"),
        )
    raise ValueError(f"Unknown tool: {name}")


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        req_id = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "hoyo-fabric-dna", "version": "3.2.0"},
                },
            }
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            params = req.get("params", {})
            try:
                out = _handle_call(params.get("name"), params.get("arguments", {}))
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]},
                }
            except Exception as exc:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": f"ERROR: {exc}"}], "isError": True},
                }
        else:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
