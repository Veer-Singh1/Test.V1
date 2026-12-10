"""Materials for the low-poly kit: flat colours, N64-style distance fog baked into
every material, emissive lights driven by per-object properties, retro textures."""
from __future__ import annotations

import bpy
import numpy as np

FOG = {"color": "#E8B4A6", "start": 60.0, "end": 900.0, "max": 0.92, "strength": 1.0}
_cache: dict[str, bpy.types.Material] = {}


def lin(hexstr: str) -> tuple[float, float, float]:
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def rgba(hexstr: str, a: float = 1.0):
    return (*lin(hexstr), a)


def fog_group() -> bpy.types.NodeTree:
    """Shader node group: mixes any surface towards the horizon colour with distance."""
    if "LP_Fog" in bpy.data.node_groups:
        return bpy.data.node_groups["LP_Fog"]
    g = bpy.data.node_groups.new("LP_Fog", "ShaderNodeTree")
    g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    n, l = g.nodes, g.links
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    cam = n.new("ShaderNodeCameraData")
    mr = n.new("ShaderNodeMapRange"); mr.name = "range"
    mr.inputs["From Min"].default_value = FOG["start"]
    mr.inputs["From Max"].default_value = FOG["end"]
    mr.inputs["To Max"].default_value = FOG["max"]
    mr.interpolation_type = "SMOOTHSTEP"
    em = n.new("ShaderNodeEmission"); em.name = "fogcol"
    em.inputs["Color"].default_value = rgba(FOG["color"])
    em.inputs["Strength"].default_value = FOG["strength"]
    mix = n.new("ShaderNodeMixShader")
    l.new(cam.outputs["View Distance"], mr.inputs["Value"])
    l.new(mr.outputs["Result"], mix.inputs["Fac"])
    l.new(gi.outputs[0], mix.inputs[1])
    l.new(em.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], go.inputs[0])
    return g


def _finish(m, shader_out):
    nt = m.node_tree
    fg = nt.nodes.new("ShaderNodeGroup"); fg.node_tree = fog_group()
    nt.links.new(shader_out, fg.inputs[0])
    nt.links.new(fg.outputs[0], nt.nodes["Material Output"].inputs["Surface"])


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    for nd in list(m.node_tree.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            m.node_tree.nodes.remove(nd)
    return m


def flat(name: str, hexstr: str, rough: float = 0.85, metal: float = 0.0, spec: float = 0.35,
         emit: float = 0.0, vcol: bool = False) -> bpy.types.Material:
    key = f"flat:{name}"
    if key in _cache:
        return _cache[key]
    m = _new(name)
    nt = m.node_tree
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = rgba(hexstr)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Specular IOR Level"].default_value = spec
    if vcol:
        a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"
        nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    if emit:
        p.inputs["Emission Color"].default_value = rgba(hexstr)
        p.inputs["Emission Strength"].default_value = emit
    _finish(m, p.outputs[0])
    m.diffuse_color = rgba(hexstr)
    _cache[key] = m
    return m


def emissive(name: str, hexstr: str, strength: float = 4.0, prop: str | None = None,
             base: float = 0.0, gain: float = 1.0) -> bpy.types.Material:
    """Emission; if `prop` is given, strength = base + gain * object[prop] (per-object control)."""
    key = f"emit:{name}"
    if key in _cache:
        return _cache[key]
    m = _new(name)
    nt = m.node_tree
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = rgba(hexstr)
    e.inputs["Strength"].default_value = strength
    if prop:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "OBJECT"; at.attribute_name = prop
        ma = nt.nodes.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"
        ma.inputs[1].default_value = gain; ma.inputs[2].default_value = base
        nt.links.new(at.outputs["Fac"], ma.inputs[0])
        nt.links.new(ma.outputs[0], e.inputs["Strength"])
    _finish(m, e.outputs[0])
    _cache[key] = m
    return m


def glass(name="glass", hexstr="#1C2030", alpha=0.62) -> bpy.types.Material:
    key = f"glass:{name}"
    if key in _cache:
        return _cache[key]
    m = _new(name)
    nt = m.node_tree
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = rgba(hexstr)
    p.inputs["Roughness"].default_value = 0.15
    p.inputs["Specular IOR Level"].default_value = 0.45
    p.inputs["Alpha"].default_value = alpha
    _finish(m, p.outputs[0])
    m.surface_render_method = "DITHERED"
    _cache[key] = m
    return m


def gap_band() -> bpy.types.Material:
    """Glowing road band: colour mixes red->green by object['gapok'], visibility by object['band']."""
    if "gap:band" in _cache:
        return _cache["gap:band"]
    m = _new("gap_band")
    nt = m.node_tree
    ok = nt.nodes.new("ShaderNodeAttribute"); ok.attribute_type = "OBJECT"; ok.attribute_name = "gapok"
    vis = nt.nodes.new("ShaderNodeAttribute"); vis.attribute_type = "OBJECT"; vis.attribute_name = "band"
    mixc = nt.nodes.new("ShaderNodeMix"); mixc.data_type = "RGBA"
    mixc.inputs["A"].default_value = rgba("#FF3B30"); mixc.inputs["B"].default_value = rgba("#3BE36B")
    nt.links.new(ok.outputs["Fac"], mixc.inputs["Factor"])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.5
    nt.links.new(mixc.outputs["Result"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    # soft edges across the band (generated Y = across the strip)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    edge = nt.nodes.new("ShaderNodeMath"); edge.operation = "PINGPONG"; edge.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], edge.inputs[0])
    soft = nt.nodes.new("ShaderNodeMapRange"); soft.inputs["From Max"].default_value = 0.25
    nt.links.new(edge.outputs[0], soft.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(soft.outputs["Result"], mul.inputs[0]); nt.links.new(vis.outputs["Fac"], mul.inputs[1])
    mul2 = nt.nodes.new("ShaderNodeMath"); mul2.operation = "MULTIPLY"; mul2.inputs[1].default_value = 0.6
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    nt.links.new(mul2.outputs[0], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    _finish(m, mx.outputs[0])
    m.surface_render_method = "BLENDED"  # smooth alpha (dithered alpha speckles at low sample counts)
    _cache["gap:band"] = m
    return m


def retro_texture(name: str, base_hex: str, size: int = 32, var: float = 0.06, seed: int = 0) -> bpy.types.Image:
    """Tiny noisy texture for nearest-neighbour 'PS1' surfaces."""
    if name in bpy.data.images:
        return bpy.data.images[name]
    rng = np.random.default_rng(seed)
    c = np.array(lin(base_hex))
    noise = rng.normal(0, var, (size, size, 1))
    px = np.clip(c[None, None, :] * (1 + noise), 0, 1)
    px = np.concatenate([px, np.ones((size, size, 1))], axis=2)
    img = bpy.data.images.new(name, size, size)
    img.colorspace_settings.name = "Linear Rec.709"
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.pack()
    return img


def textured(name: str, base_hex: str, scale: float = 0.25, size: int = 32, var: float = 0.06,
             rough: float = 0.9, seed: int = 0) -> bpy.types.Material:
    key = f"tex:{name}"
    if key in _cache:
        return _cache[key]
    m = _new(name)
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = retro_texture(name + "_img", base_hex, size, var, seed)
    tx.interpolation = "Closest"
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = 0.25
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], p.inputs["Base Color"])
    _finish(m, p.outputs[0])
    _cache[key] = m
    return m
