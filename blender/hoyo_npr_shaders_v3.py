"""HoYoverse Cycles HLSL-NPR Pipeline v3 (Blender 3.6 LTS).

Extracted & distilled from production Steps #6-#12 on Astral Starlight:
- 3D arc-length UV un-squashing for curved bust shells
- 24-pt BVH-projected flat-ribbon shoulder straps with Laplacian smoothing
- Peplum-over-skirt per-angle radial clearance + continuous piping rebuild
- Sleek tailored detached anime sleeves (sapphire cuffs + gathered ivory puff)
- 7 specialized Cycles HLSL-NPR shaders:
    * Porcelain skin (3-stop coral SSS terminator + Cycles raytraced cavity AO)
    * Silk + gold filigree (2-step cel + BakedAO + subtle N·H sheen)
    * Matte velvet pleats (deeper cool shadow + stronger AO)
    * Sheer anime nylon (facing center warm skin-tint + REPEAT seam wrap)
    * Satin/leather (focused N·H highlight + Fresnel rim)
    * Metallic cel-gold (bronze->gold + crisp N·H specular band)
    * Crystal gem (Fresnel emissive)
- Backfacing-safe Cycles Solidify ink outline (never applied to HoYoBody skin!)
"""

import math
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

LIGHT_DIR = Vector((-0.38, -0.82, 0.42)).normalized()


def _clear_and_output(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (980, 0)
    return nt, out


def _add_ndoth(nt, geo_node, light_dir=LIGHT_DIR, x=-680, y=-340):
    lvec = nt.nodes.new("ShaderNodeCombineXYZ")
    lvec.location = (x, y)
    lvec.inputs["X"].default_value = light_dir.x
    lvec.inputs["Y"].default_value = light_dir.y
    lvec.inputs["Z"].default_value = light_dir.z

    vadd = nt.nodes.new("ShaderNodeVectorMath")
    vadd.operation = "ADD"
    vadd.location = (x + 170, y + 20)
    nt.links.new(lvec.outputs["Vector"], vadd.inputs[0])
    nt.links.new(geo_node.outputs["Incoming"], vadd.inputs[1])

    vnorm = nt.nodes.new("ShaderNodeVectorMath")
    vnorm.operation = "NORMALIZE"
    vnorm.location = (x + 330, y + 20)
    nt.links.new(vadd.outputs["Vector"], vnorm.inputs[0])

    ndoth = nt.nodes.new("ShaderNodeVectorMath")
    ndoth.operation = "DOT_PRODUCT"
    ndoth.location = (x + 490, y + 20)
    nt.links.new(geo_node.outputs["Normal"], ndoth.inputs[0])
    nt.links.new(vnorm.outputs["Vector"], ndoth.inputs[1])
    return ndoth.outputs["Value"]


def _add_fresnel_rim(nt, color_socket, pos0=0.68, pos1=0.85, rim_color=(0.14, 0.14, 0.16), x=520, y=60):
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (x - 420, y - 340)
    lw.inputs["Blend"].default_value = 0.35

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (x - 220, y - 340)
    ramp.color_ramp.elements[0].position = pos0
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = pos1
    ramp.color_ramp.elements[1].color = (*rim_color, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "ADD"
    mix.location = (x + 60, y)
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(color_socket, mix.inputs[6])
    nt.links.new(ramp.outputs["Color"], mix.inputs[7])
    return mix.outputs[2]


def build_porcelain_skin_ao_shader(mat_name="HoYo_PorcelainSkin", ao_distance=0.075, ao_samples=8):
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    nt, out = _clear_and_output(mat)

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-680, 120)
    vdot = nt.nodes.new("ShaderNodeVectorMath")
    vdot.operation = "DOT_PRODUCT"
    vdot.location = (-460, 120)
    vdot.inputs[1].default_value = (LIGHT_DIR.x, LIGHT_DIR.y, LIGHT_DIR.z)
    nt.links.new(geo.outputs["Normal"], vdot.inputs[0])

    cel = nt.nodes.new("ShaderNodeValToRGB")
    cel.location = (-220, 140)
    cel.color_ramp.elements[0].position = 0.04
    cel.color_ramp.elements[0].color = (0.85, 0.66, 0.64, 1.0)
    cel.color_ramp.elements.new(0.09).color = (0.94, 0.74, 0.69, 1.0)
    cel.color_ramp.elements[2].position = 0.16
    cel.color_ramp.elements[2].color = (1.00, 0.92, 0.88, 1.0)
    nt.links.new(vdot.outputs["Value"], cel.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = ao_samples
    ao.location = (-460, -160)
    ao.inputs["Distance"].default_value = ao_distance

    ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ao_ramp.location = (-220, -160)
    ao_ramp.color_ramp.elements[0].position = 0.18
    ao_ramp.color_ramp.elements[0].color = (0.86, 0.68, 0.67, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.85
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (160, 100)
    mix_ao.inputs["Factor"].default_value = 1.0
    nt.links.new(cel.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])

    rim_out = _add_fresnel_rim(nt, mix_ao.outputs[2], 0.74, 0.89, (0.09, 0.08, 0.10), x=420, y=80)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (700, 80)
    nt.links.new(rim_out, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def build_cel_gold_shader(mat_name="Astral_Gold"):
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    nt, out = _clear_and_output(mat)

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-740, 40)
    vdot = nt.nodes.new("ShaderNodeVectorMath")
    vdot.operation = "DOT_PRODUCT"
    vdot.location = (-500, 120)
    vdot.inputs[1].default_value = (LIGHT_DIR.x, LIGHT_DIR.y, LIGHT_DIR.z)
    nt.links.new(geo.outputs["Normal"], vdot.inputs[0])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-280, 120)
    ramp.color_ramp.elements[0].position = 0.02
    ramp.color_ramp.elements[0].color = (0.42, 0.26, 0.09, 1.0)
    ramp.color_ramp.elements[1].position = 0.22
    ramp.color_ramp.elements[1].color = (0.94, 0.75, 0.36, 1.0)
    nt.links.new(vdot.outputs["Value"], ramp.inputs["Fac"])

    ndoth = _add_ndoth(nt, geo, LIGHT_DIR, x=-740, y=-220)
    spec = nt.nodes.new("ShaderNodeValToRGB")
    spec.location = (20, -200)
    spec.color_ramp.elements[0].position = 0.78
    spec.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    spec.color_ramp.elements[1].position = 0.85
    spec.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ndoth, spec.inputs["Fac"])

    mix_s = nt.nodes.new("ShaderNodeMix")
    mix_s.data_type = "RGBA"
    mix_s.blend_type = "MIX"
    mix_s.location = (360, 40)
    mix_s.inputs[7].default_value = (1.0, 0.96, 0.78, 1.0)
    nt.links.new(spec.outputs["Color"], mix_s.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_s.inputs[6])

    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (640, 40)
    nt.links.new(mix_s.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def build_fabric_class_shader(
    mat_name,
    tex_img,
    ao_img=None,
    map_loc_y=0.0,
    map_scale_y=1.0,
    cel_pos0=0.05,
    cel_pos1=0.14,
    shd_col=(0.48, 0.50, 0.72),
    lit_col=(1.06, 1.04, 1.00),
    ao_min=0.68,
    rim_color=(0.14, 0.14, 0.16),
    silk_sheen=0.0,
    sheer_nylon=False,
    tex_ext="EXTEND",
):
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    nt, out = _clear_and_output(mat)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1040, 220)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-840, 220)
    mapping.inputs["Location"].default_value = (0.0, map_loc_y, 0.0)
    mapping.inputs["Scale"].default_value = (1.0, map_scale_y, 1.0)
    nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-580, 260)
    tex.image = tex_img
    tex.extension = tex_ext
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    cur_base = tex.outputs["Color"]

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-840, -140)

    if sheer_nylon:
        lw_s = nt.nodes.new("ShaderNodeLayerWeight")
        lw_s.location = (-580, 500)
        lw_s.inputs["Blend"].default_value = 0.40
        sheer_r = nt.nodes.new("ShaderNodeValToRGB")
        sheer_r.location = (-360, 500)
        sheer_r.color_ramp.elements[0].position = 0.0
        sheer_r.color_ramp.elements[0].color = (0.14, 0.14, 0.14, 1.0)
        sheer_r.color_ramp.elements[1].position = 0.55
        sheer_r.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(lw_s.outputs["Facing"], sheer_r.inputs["Fac"])
        mix_sh = nt.nodes.new("ShaderNodeMix")
        mix_sh.data_type = "RGBA"
        mix_sh.blend_type = "MIX"
        mix_sh.location = (-100, 320)
        mix_sh.inputs[7].default_value = (0.95, 0.80, 0.78, 1.0)
        nt.links.new(sheer_r.outputs["Color"], mix_sh.inputs["Factor"])
        nt.links.new(cur_base, mix_sh.inputs[6])
        cur_base = mix_sh.outputs[2]

    vdot = nt.nodes.new("ShaderNodeVectorMath")
    vdot.operation = "DOT_PRODUCT"
    vdot.location = (-560, -140)
    vdot.inputs[1].default_value = (LIGHT_DIR.x, LIGHT_DIR.y, LIGHT_DIR.z)
    nt.links.new(geo.outputs["Normal"], vdot.inputs[0])

    cel = nt.nodes.new("ShaderNodeValToRGB")
    cel.location = (-340, -140)
    cel.color_ramp.elements[0].position = cel_pos0
    cel.color_ramp.elements[0].color = (*shd_col, 1.0)
    cel.color_ramp.elements[1].position = cel_pos1
    cel.color_ramp.elements[1].color = (*lit_col, 1.0)
    nt.links.new(vdot.outputs["Value"], cel.inputs["Fac"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = "RGBA"
    mix_c.blend_type = "MULTIPLY"
    mix_c.location = (80, 180)
    mix_c.inputs["Factor"].default_value = 1.0
    nt.links.new(cur_base, mix_c.inputs[6])
    nt.links.new(cel.outputs["Color"], mix_c.inputs[7])
    cur_out = mix_c.outputs[2]

    if ao_img is not None:
        ao_tex = nt.nodes.new("ShaderNodeTexImage")
        ao_tex.location = (-580, 0)
        ao_tex.image = ao_img
        ao_tex.extension = "REPEAT"
        nt.links.new(tc.outputs["UV"], ao_tex.inputs["Vector"])
        ao_map = nt.nodes.new("ShaderNodeMapRange")
        ao_map.location = (-260, 0)
        ao_map.inputs["To Min"].default_value = ao_min
        ao_map.inputs["To Max"].default_value = 1.0
        nt.links.new(ao_tex.outputs["Color"], ao_map.inputs["Value"])
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.location = (260, 160)
        mix_ao.inputs["Factor"].default_value = 1.0
        nt.links.new(cur_out, mix_ao.inputs[6])
        nt.links.new(ao_map.outputs["Result"], mix_ao.inputs[7])
        cur_out = mix_ao.outputs[2]

    if silk_sheen > 0.0:
        ndoth = _add_ndoth(nt, geo, LIGHT_DIR, x=-640, y=-420)
        sh_r = nt.nodes.new("ShaderNodeValToRGB")
        sh_r.location = (40, -400)
        sh_r.color_ramp.elements[0].position = 0.86
        sh_r.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        sh_r.color_ramp.elements[1].position = 0.94
        sh_r.color_ramp.elements[1].color = (silk_sheen, silk_sheen, silk_sheen * 0.96, 1.0)
        nt.links.new(ndoth, sh_r.inputs["Fac"])
        mix_sh = nt.nodes.new("ShaderNodeMix")
        mix_sh.data_type = "RGBA"
        mix_sh.blend_type = "ADD"
        mix_sh.location = (420, 140)
        mix_sh.inputs["Factor"].default_value = 1.0
        nt.links.new(cur_out, mix_sh.inputs[6])
        nt.links.new(sh_r.outputs["Color"], mix_sh.inputs[7])
        cur_out = mix_sh.outputs[2]

    cur_out = _add_fresnel_rim(nt, cur_out, 0.68, 0.85, rim_color, x=580, y=100)
    em = nt.nodes.new("ShaderNodeEmission")
    em.location = (790, 80)
    nt.links.new(cur_out, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def get_or_create_ink_material(mat_name="Astral_InkOutline", color=(0.055, 0.065, 0.13)):
    """Backfacing-safe Cycles Solidify ink outline.
    On Solidify(use_flip_normals=True): Backfacing==1 is the near camera-facing wall (Transparent),
    Backfacing==0 is the far inner wall visible as the silhouette rim (Ink)."""
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    nt, out = _clear_and_output(mat)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], mix.inputs["Fac"])
    nt.links.new(em.outputs["Emission"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def unsquash_uv_arc_length(mesh_obj):
    """Recompute UV.y along each vertical column using cumulative 3D arc length."""
    me = mesh_obj.data
    uv = me.uv_layers.active
    if not uv:
        return
    cols = {}
    for p in me.polygons:
        for li in p.loop_indices:
            u = round(uv.data[li].uv.x, 4)
            cols.setdefault(u, set()).add(me.loops[li].vertex_index)
    v_map = {}
    for u, vset in cols.items():
        vlist = sorted(vset, key=lambda idx: me.vertices[idx].co.z)
        if len(vlist) < 2:
            continue
        arc = [0.0]
        for k in range(1, len(vlist)):
            arc.append(arc[-1] + (me.vertices[vlist[k]].co - me.vertices[vlist[k - 1]].co).length)
        if arc[-1] < 1e-6:
            continue
        for k, vi in enumerate(vlist):
            v_map[(u, vi)] = arc[k] / arc[-1]
    for p in me.polygons:
        for li in p.loop_indices:
            key = (round(uv.data[li].uv.x, 4), me.loops[li].vertex_index)
            if key in v_map:
                uv.data[li].uv.y = v_map[key]
    me.update()
