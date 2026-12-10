"""World building: render settings, dusk sky + sun, road from a centreline,
low-poly terrain, scattered props (trees, houses, lamps, pylons, signs, clouds,
birds, mountains). All flat-shaded, all fogged."""
from __future__ import annotations

import math
import random

import bpy
import numpy as np
from mathutils import Vector

from . import mats
from .geo import MeshBuilder, catenary, collection, empty, obj, wire_mesh

PALETTE = {
    "sky_top": "#9C86BE", "sky_mid": "#B9A2C4", "horizon": "#E8B4A6", "sun": "#FFC796",
    "asphalt": "#4A4458", "line": "#EFE8DA", "barrier": "#B9B2C6", "shoulder": "#5A5266",
    "grass": ["#86AD5A", "#78A353", "#93B862", "#7FA75C", "#9DBB66"],
    "tree": ["#4E8C4B", "#3F7B47", "#5E9A52", "#6AA25A"], "trunk": "#6E4C3C",
    "wall": ["#F2DCC6", "#EAC6AA", "#DCE3E8", "#F0E6C8"], "roof": ["#B5605A", "#7E6A8F", "#5E7FA0", "#A8705A"],
    "window": "#FFD08A", "mountain": "#9C8DB6", "cloud": "#F6D3CC",
}


# ---------------------------------------------------------------- render
def setup_render(res=(1080, 1920), samples=32, fps=30, look="AgX - Medium High Contrast", bloom=True):
    # Headless software GL (Mesa llvmpipe) segfaults when Blender's timed GPU garbage collectors
    # free idle vertex buffers / textures (60 s / 120 s timers): keep everything resident.
    sysp = bpy.context.preferences.system
    sysp.texture_time_out, sysp.texture_collection_rate = 0, 3600
    sysp.vbo_time_out, sysp.vbo_collection_rate = 0, 3600
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    ee = sc.eevee
    ee.taa_render_samples = samples
    for attr, val in [("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 6),
                      ("use_raytracing", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"),
                      ("use_fast_gi", True), ("fast_gi_distance", 6.0), ("fast_gi_resolution", "2"),
                      ("horizon_quality", 0.5), ("use_gtao", True),
                      # half-res virtual shadow maps: no visible change with the soft sun, ~2.3x faster close-ups
                      ("shadow_resolution_scale", 0.5)]:
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    vs = sc.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except TypeError:
        pass
    vs.exposure = 0.0
    sc.render.film_transparent = False
    if bloom:
        _bloom_compositor()


def _bloom_compositor():
    sc = bpy.context.scene
    sc.use_nodes = True
    tree = sc.compositing_node_group if hasattr(sc, "compositing_node_group") else None
    if tree is None:
        tree = bpy.data.node_groups.new("LP_Comp", "CompositorNodeTree")
        if hasattr(sc, "compositing_node_group"):
            sc.compositing_node_group = tree
    nt = tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    rl = nt.nodes.new("CompositorNodeRLayers")
    gl = nt.nodes.new("CompositorNodeGlare")
    for k, v in [("glare_type", "BLOOM"), ("quality", "MEDIUM")]:
        if hasattr(gl, k):
            setattr(gl, k, v)
    for sock, v in [("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", 1.0), ("Strength", 0.55), ("Size", 0.6)]:
        if sock in gl.inputs:
            try:
                gl.inputs[sock].default_value = v
            except Exception:
                pass
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    if hasattr(nt, "interface") and not any(i.name == "Image" for i in nt.interface.items_tree):
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    out = nt.nodes.new("NodeGroupOutput")
    nt.links.new(gl.outputs["Image"], out.inputs[0])


def setup_sky(strength=1.25):
    sc = bpy.context.scene
    w = bpy.data.worlds.get("LP_Sky") or bpy.data.worlds.new("LP_Sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, mats.rgba(PALETTE["horizon"])
    cr.elements[1].position, cr.elements[1].color = 0.55, mats.rgba(PALETTE["sky_top"])
    e = cr.elements.new(0.16); e.color = mats.rgba(PALETTE["sky_mid"])
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def add_sun(elev=14.0, azim=-115.0, energy=4.6, angle=4.0, color=None):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy, d.angle = energy, math.radians(angle)
    d.color = mats.lin(color or PALETTE["sun"])
    o = bpy.data.objects.new("Sun", d)
    bpy.context.scene.collection.objects.link(o)
    # light points along -Z: rotate so it comes FROM elevation/azimuth
    o.rotation_euler = (math.radians(90 - elev), 0, math.radians(azim))
    return o


# ---------------------------------------------------------------- road geometry
class Road:
    """Centreline parametrised by arc length s (metres), +s = direction of travel."""

    def __init__(self, length=3600.0, amp=(55.0, 14.0), wl=(1500.0, 520.0), y0=0.0):
        ys = np.arange(-200, length + 400, 1.0)
        xs = amp[0] * np.sin(ys / wl[0] * 2 * np.pi) + amp[1] * np.sin(ys / wl[1] * 2 * np.pi + 1.0)
        pts = np.stack([xs, ys + y0], 1)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        self.sarr = np.concatenate([[0], np.cumsum(seg)]) - 200.0
        self.pts = pts
        self.length = length

    def at(self, s, offset=0.0, z=0.0):
        """World position and heading (radians, 0 = +Y) at arc length s, lateral offset (+ = right)."""
        s = np.asarray(s, float)
        x = np.interp(s, self.sarr, self.pts[:, 0]); y = np.interp(s, self.sarr, self.pts[:, 1])
        x2 = np.interp(s + 1.0, self.sarr, self.pts[:, 0]); y2 = np.interp(s + 1.0, self.sarr, self.pts[:, 1])
        dx, dy = x2 - x, y2 - y
        n = np.hypot(dx, dy)
        tx, ty = dx / n, dy / n
        px, py = x + ty * offset, y - tx * offset  # right normal
        heading = np.arctan2(-tx, ty)  # Blender Z rotation so local +Y points along travel
        return np.stack([px, py, np.full_like(px, z)], -1), heading

    def nearest_s(self, x, y):
        d = (self.pts[:, 0] - x) ** 2 + (self.pts[:, 1] - y) ** 2
        i = int(np.argmin(d))
        dx, dy = x - self.pts[i, 0], y - self.pts[i, 1]
        return self.sarr[i], math.sqrt(d[i])


LANE_W = 3.6
LANES = [-LANE_W, 0.0, LANE_W]          # our carriageway (keep-left: lane 0 is the left/slow lane)
ONCOMING = [10.2, 13.8, 17.4]           # opposite carriageway lane centres


def ribbon(road: Road, s0, s1, o0, o1, z, mat, step=6.0, name="ribbon", coll=None):
    mb = MeshBuilder()
    ss = np.arange(s0, s1 + step, step)
    pa, _ = road.at(ss, o0, z); pb, _ = road.at(ss, o1, z)
    for i in range(len(ss) - 1):
        mb.quad([tuple(pa[i]), tuple(pb[i]), tuple(pb[i + 1]), tuple(pa[i + 1])], mat)
    return obj(name, mb.to_mesh(name), coll=coll)


def build_road(road: Road, s0=-150, s1=3750, coll=None):
    coll = coll or collection("Road")
    asph = mats.textured("asphalt", PALETTE["asphalt"], scale=0.5, size=64, var=0.08, seed=2)
    shoulder = mats.textured("shoulder", PALETTE["shoulder"], scale=0.5, size=64, var=0.08, seed=3)
    line = mats.flat("roadline", PALETTE["line"], rough=0.6)
    barrier = mats.flat("barrier", PALETTE["barrier"], rough=0.5, metal=0.3)
    median = mats.flat("median", "#7F9F58")
    ribbon(road, s0, s1, -8.6, 6.1, 0.0, asph, name="road_main", coll=coll)
    ribbon(road, s0, s1, 7.9, 21.0, 0.0, asph, name="road_oncoming", coll=coll)
    ribbon(road, s0, s1, 6.1, 7.9, 0.03, median, name="median", coll=coll)
    ribbon(road, s0, s1, -8.6, -5.5, 0.005, shoulder, name="hard_shoulder", coll=coll)
    # solid edge lines + dashed lane lines
    for off in (-5.45, 5.75, 8.25, 19.6):
        ribbon(road, s0, s1, off - 0.09, off + 0.09, 0.012, line, name=f"edge_{off}", coll=coll)
    mb = MeshBuilder()
    for off in (-LANE_W / 2, LANE_W / 2, 12.0, 15.6):
        for s in np.arange(s0, s1, 13.0):
            p, h = road.at(np.array([s, s + 6.0]), off, 0.014)
            a, b = p[0], p[1]
            d = Vector(b - a); n = Vector((d.y, -d.x, 0)).normalized() * 0.08
            A, B = Vector(a), Vector(b)
            mb.quad([tuple(A - n), tuple(A + n), tuple(B + n), tuple(B - n)], line)
    obj("lane_dashes", mb.to_mesh("lane_dashes"), coll=coll)
    # central steel barrier (two rails on posts)
    mb = MeshBuilder()
    for s in np.arange(s0, s1, 4.0):
        p, h = road.at(np.array([s]), 7.0, 0.0)
        mb.box((p[0][0], p[0][1], 0.35), (0.1, 0.1, 0.7), barrier, rot=(0, 0, float(h[0])))
    for zz in (0.5, 0.72):
        ss = np.arange(s0, s1, 8.0)
        pp, hh = road.at(ss, 7.0, zz)
        for i in range(len(ss) - 1):
            mid = (pp[i] + pp[i + 1]) / 2
            mb.box(tuple(mid), (0.06, 8.05, 0.14), barrier, rot=(0, 0, float(hh[i])))
    obj("median_barrier", mb.to_mesh("median_barrier"), coll=coll)


# ---------------------------------------------------------------- terrain
def build_terrain(road: Road, x_half=1400, y0=-600, y1=4400, cell=36.0, seed=1, coll=None, flat_zones=()):
    """flat_zones: [(x, y, radius)] areas levelled to ground height (car parks etc.)."""
    coll = coll or collection("Terrain")
    rng = np.random.default_rng(seed)
    xs = np.arange(-x_half, x_half + cell, cell)
    ys = np.arange(y0, y1 + cell, cell)
    X, Y = np.meshgrid(xs, ys)
    X = X + rng.uniform(-cell * 0.3, cell * 0.3, X.shape)
    Y = Y + rng.uniform(-cell * 0.3, cell * 0.3, Y.shape)
    # rolling hills: sum of sines + noise
    H = (14 * np.sin(X / 210 + 1.3) * np.sin(Y / 260) + 9 * np.sin(X / 95 + Y / 140) +
         rng.normal(0, 1.6, X.shape))
    H += 0.00002 * (np.abs(X) ** 2)  # rise towards the edges
    # flatten a corridor around the road (both carriageways)
    cx = np.interp(Y, road.pts[:, 1], road.pts[:, 0])
    d = np.abs(X - (cx + 6))
    corridor = np.clip((d - 34) / 80, 0, 1) ** 1.5
    H = H * corridor - 0.25
    H = np.maximum(H, -0.25 + 0 * H) * (corridor > 0) + (-0.25) * (corridor <= 0)
    for (zx, zy, zr) in flat_zones:
        dz = np.hypot(X - zx, Y - zy)
        H = H * np.clip((dz - zr) / 60.0, 0, 1) ** 1.5 + (-0.25) * (1 - np.clip((dz - zr) / 60.0, 0, 1) ** 1.5)
    me = bpy.data.meshes.new("terrain")
    ny, nx = X.shape
    verts = np.stack([X, Y, H], -1).reshape(-1, 3)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            if (i + j) % 2:
                faces += [(a, a + 1, a + nx + 1), (a, a + nx + 1, a + nx)]
            else:
                faces += [(a, a + 1, a + nx), (a + 1, a + nx + 1, a + nx)]
    me.from_pydata(verts.tolist(), [], faces)
    me.update()
    col = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    pal = [mats.rgba(c) for c in PALETTE["grass"]]
    data = np.zeros((len(me.loops), 4), np.float32)
    for p in me.polygons:
        c = pal[rng.integers(len(pal))]
        for li in p.loop_indices:
            data[li] = c
    col.data.foreach_set("color", data.ravel())
    me.materials.append(mats.flat("grass", PALETTE["grass"][0], rough=0.95, vcol=True))
    for p in me.polygons:
        p.use_smooth = False
    o = obj("terrain", me, coll=coll)

    def height(x, y):
        # bilinear sample of the (unjittered) field is close enough for prop placement
        j = np.clip(((y - y0) / cell), 0, ny - 1.001); i = np.clip(((x + x_half) / cell), 0, nx - 1.001)
        return float(H[int(j), int(i)])
    return o, height


# ---------------------------------------------------------------- props
def tree_meshes():
    trunk = mats.flat("trunk", PALETTE["trunk"])
    leaves = [mats.flat(f"leaf{i}", c, rough=0.9) for i, c in enumerate(PALETTE["tree"])]
    out = []
    for i, lf in enumerate(leaves):
        mb = MeshBuilder()  # pine
        mb.cyl((0, 0, 0.9), 0.28, 1.8, trunk, verts=5)
        mb.cone((0, 0, 3.2), 2.2, 3.4, lf, verts=6)
        mb.cone((0, 0, 5.0), 1.6, 2.8, lf, verts=6)
        mb.cone((0, 0, 6.5), 1.0, 2.0, lf, verts=6)
        out.append(mb.to_mesh(f"pine{i}"))
        mb = MeshBuilder()  # round
        mb.cyl((0, 0, 1.2), 0.3, 2.4, trunk, verts=5)
        mb.blob((0, 0, 4.0), 2.4, lf, subdiv=1, scale=(1, 1, 0.9), jitter=0.12, seed=i)
        mb.blob((0.9, 0.4, 3.4), 1.5, lf, subdiv=1, jitter=0.12, seed=i + 10)
        out.append(mb.to_mesh(f"round{i}"))
    return out


def scatter_trees(road: Road, height_fn, n=1400, seed=4, coll=None, s_range=(-200, 4000), exclude=()):
    coll = coll or collection("Trees")
    rng = random.Random(seed)
    meshes = tree_meshes()
    placed = []
    tries = 0
    while len(placed) < n and tries < n * 6:
        tries += 1
        s = rng.uniform(*s_range)
        side = rng.choice((-1, 1))
        off = side * (rng.expovariate(1 / 120) + (22 if side < 0 else 36))
        if side > 0:
            off += 0
        p, h = road.at(np.array([s]), off)
        x, y = p[0][0], p[0][1]
        if abs(off) > 1300 or any(math.hypot(x - ex, y - ey) < er for (ex, ey, er) in exclude):
            continue
        o = obj(f"tree{len(placed)}", rng.choice(meshes), coll=coll, loc=(x, y, height_fn(x, y) - 0.2))
        sc = rng.uniform(0.75, 1.5)
        o.scale = (sc, sc, sc * rng.uniform(0.9, 1.2))
        o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        placed.append(o)
    return placed


def house_mesh(i, rng):
    wall = mats.flat(f"wall{i}", PALETTE["wall"][i % 4])
    roof = mats.flat(f"roof{i}", PALETTE["roof"][(i * 3) % 4], rough=0.7)
    win = mats.emissive("window_lit", PALETTE["window"], 3.5)
    door = mats.flat("door", "#6B4E5E")
    w, d, h = rng.uniform(6, 9), rng.uniform(6, 8), rng.uniform(3.5, 5.5)
    mb = MeshBuilder()
    mb.box((0, 0, h / 2), (w, d, h), wall, bevel=0.06)
    mb.prism((0, 0, h), (w + 0.6, d + 0.8, rng.uniform(2.2, 3.2)), roof)
    for k in range(int(w // 2.5)):
        x = -w / 2 + 1.4 + k * 2.4
        for sy in (-1, 1):
            mb.box((x, sy * (d / 2 + 0.02), h * 0.6), (0.9, 0.06, 1.0), win)
    mb.box((w / 2 - 1.2, -d / 2 - 0.02, 1.0), (1.0, 0.06, 2.0), door)
    mb.box((-w / 4, 0.6, h + 1.6), (0.6, 0.6, 1.6), wall)  # chimney
    return mb.to_mesh(f"house{i}")


def scatter_houses(road: Road, height_fn, clusters, seed=7, coll=None):
    """clusters: list of (s, offset, count)."""
    coll = coll or collection("Houses")
    rng = random.Random(seed)
    meshes = [house_mesh(i, rng) for i in range(8)]
    out = []
    for (s, off, cnt) in clusters:
        for k in range(cnt):
            ss, oo = s + rng.uniform(-60, 60), off + rng.uniform(-40, 40)
            p, h = road.at(np.array([ss]), oo)
            x, y = p[0][0], p[0][1]
            o = obj(f"house_{len(out)}", rng.choice(meshes), coll=coll, loc=(x, y, height_fn(x, y) - 0.1))
            o.rotation_euler = (0, 0, float(h[0]) + rng.choice((0, math.pi / 2, math.pi)) + rng.uniform(-0.2, 0.2))
            out.append(o)
    return out


def street_lamps(road: Road, s0, s1, step=55.0, coll=None):
    coll = coll or collection("Lamps")
    pole = mats.flat("lamp_pole", "#8E879C", rough=0.4, metal=0.5)
    bulb = mats.emissive("lamp_bulb", "#FFD9A0", 9.0)
    mb = MeshBuilder()
    mb.cyl((0, 0, 5.0), 0.1, 10.0, pole, verts=6)
    for sx in (-1, 1):
        mb.box((sx * 1.2, 0, 9.9), (2.4, 0.12, 0.12), pole)
        mb.box((sx * 2.3, 0, 9.75), (0.55, 0.3, 0.16), bulb)
    me = mb.to_mesh("lamp")
    out = []
    for s in np.arange(s0, s1, step):
        p, h = road.at(np.array([s]), 7.0)
        o = obj(f"lamp_{int(s)}", me, coll=coll, loc=tuple(p[0]))
        o.rotation_euler = (0, 0, float(h[0]) + math.pi / 2)
        out.append(o)
    return out


def power_line(road: Road, height_fn, s0, s1, offset=-70.0, step=140.0, coll=None):
    coll = coll or collection("Power")
    steel = mats.flat("pylon", "#8D879A", rough=0.5, metal=0.4)
    wire = mats.flat("wire", "#3D3946", rough=0.6)
    mb = MeshBuilder()
    for sx in (-1, 1):  # A-frame lattice-ish legs
        mb.box((sx * 1.6, 0, 9), (0.3, 0.3, 18.5), steel, rot=(0, math.radians(sx * -6), 0))
    for z, wdt in ((17.5, 8.0), (13.0, 6.5), (8.5, 4.5)):
        mb.box((0, 0, z), (wdt, 0.3, 0.3), steel)
    for z in (6.0, 11.0, 15.5):
        mb.box((0, 0, z), (3.4, 0.22, 0.22), steel, rot=(0, math.radians(35), 0))
    me = mb.to_mesh("pylon")
    tops = []
    for s in np.arange(s0, s1, step):
        p, h = road.at(np.array([s]), offset)
        x, y = p[0][0], p[0][1]
        z0 = height_fn(x, y)
        o = obj(f"pylon_{int(s)}", me, coll=coll, loc=(x, y, z0))
        o.rotation_euler = (0, 0, float(h[0]) + math.pi / 2)
        ang = float(h[0])
        right = Vector((math.cos(ang), math.sin(ang), 0))
        tops.append([Vector((x, y, z0)) + right * dx + Vector((0, 0, z)) for dx, z in
                     ((-3.8, 17.4), (3.8, 17.4), (-3.1, 12.9), (3.1, 12.9))])
    lines = []
    for a, b in zip(tops[:-1], tops[1:]):
        for k in range(4):
            lines.append(catenary(a[k], b[k], sag=3.2, n=8))
    obj("power_wires", wire_mesh("power_wires", lines, 0.05, wire), coll=coll)


def gantry(road: Road, s, coll=None):
    """Overhead motorway sign gantry with blank, logo-free panels."""
    coll = coll or collection("Signs")
    steel = mats.flat("gantry", "#9B95A8", rough=0.4, metal=0.5)
    panel = mats.flat("sign_blue", "#2E5DA8", rough=0.5)
    white = mats.flat("sign_white", "#F4F1EA", rough=0.5)
    amber = mats.emissive("sign_amber", "#FFB347", 4.0)
    mb = MeshBuilder()
    for x in (-9.2, 7.0):
        mb.box((x, 0, 3.5), (0.35, 0.35, 7.0), steel)
    mb.box((-1.1, 0, 7.0), (16.6, 0.3, 0.3), steel)
    mb.box((-1.1, 0.3, 6.4), (16.6, 0.2, 0.2), steel)
    for i, x in enumerate((-3.6, 0.0, 3.6)):
        mb.box((x, -0.25, 6.0), (2.6, 0.1, 1.6), panel, bevel=0.03)
        for k, w in enumerate((1.8, 1.3, 1.6)):
            mb.box((x, -0.31, 6.45 - k * 0.42), (w, 0.03, 0.16), white)
    mb.box((-6.8, -0.25, 6.1), (1.2, 0.1, 1.2), mats.flat("sign_black", "#1E1C24"))
    for dx in (-0.3, 0.3):
        for dz in (-0.3, 0.3):
            mb.box((-6.8 + dx, -0.31, 6.1 + dz), (0.14, 0.03, 0.14), amber)
    p, h = road.at(np.array([s]), 0.0)
    o = obj(f"gantry_{int(s)}", mb.to_mesh("gantry"), coll=coll, loc=tuple(p[0]))
    o.rotation_euler = (0, 0, float(h[0]))
    return o


def mountains(center=(0, 1800), radius=2600, n=26, seed=9, coll=None):
    coll = coll or collection("Mountains")
    rng = random.Random(seed)
    m1 = mats.flat("mountain", PALETTE["mountain"], rough=1.0)
    m2 = mats.flat("mountain_snow", "#E9DDEA", rough=1.0)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.1, 0.1)
        r = radius * rng.uniform(0.9, 1.25)
        mb = MeshBuilder()
        hgt = rng.uniform(260, 520)
        mb.cone((0, 0, hgt / 2), rng.uniform(380, 620), hgt, m1, verts=rng.choice((5, 6, 7)))
        if hgt > 420:
            mb.cone((0, 0, hgt * 0.9), rng.uniform(60, 90), hgt * 0.2, m2, verts=5)
        o = obj(f"mtn{i}", mb.to_mesh(f"mtn{i}"), coll=coll,
                loc=(center[0] + r * math.cos(a), center[1] + r * math.sin(a), -20))
        o.rotation_euler = (0, 0, rng.uniform(0, 6))
        out.append(o)
    return out


def clouds(area=((-1500, 1500), (-500, 4200)), n=34, seed=11, coll=None):
    coll = coll or collection("Clouds")
    rng = random.Random(seed)
    m = mats.flat("cloud", PALETTE["cloud"], rough=1.0, emit=0.35)
    out = []
    for i in range(n):
        mb = MeshBuilder()
        for k in range(rng.randint(3, 6)):
            mb.blob((rng.uniform(-40, 40), rng.uniform(-14, 14), rng.uniform(-3, 6)), rng.uniform(14, 26), m,
                    subdiv=1, scale=(1.4, 1.0, 0.55), jitter=0.1, seed=i * 10 + k)
        o = obj(f"cloud{i}", mb.to_mesh(f"cloud{i}"), coll=coll,
                loc=(rng.uniform(*area[0]), rng.uniform(*area[1]), rng.uniform(220, 420)))
        o["drift"] = rng.uniform(1.5, 4.0)
        out.append(o)
    return out


def bird_mesh():
    m = mats.flat("bird", "#3A3446", rough=0.8)
    mb = MeshBuilder()
    mb.box((0, 0, 0), (0.12, 0.35, 0.1), m)
    return mb.to_mesh("bird_body"), m


def birds(flocks, seed=13, coll=None):
    """flocks: list of (x, y, z, count). Each bird = body + two flapping wings (animated in runtime)."""
    coll = coll or collection("Birds")
    rng = random.Random(seed)
    body_me, m = bird_mesh()
    wmb = MeshBuilder(); wmb.box((0.3, 0, 0), (0.6, 0.18, 0.03), m)
    wing_me = wmb.to_mesh("bird_wing")
    out = []
    for fi, (x, y, z, cnt) in enumerate(flocks):
        for k in range(cnt):
            b = obj(f"bird{fi}_{k}", body_me, coll=coll,
                    loc=(x + rng.uniform(-12, 12), y + rng.uniform(-12, 12), z + rng.uniform(-3, 3)))
            wl = obj(b.name + "_wl", wing_me, parent=b, coll=coll); wl.scale = (-1, 1, 1)
            wr = obj(b.name + "_wr", wing_me, parent=b, coll=coll)
            b["phase"] = rng.uniform(0, 6.28)
            b.scale = (2.2, 2.2, 2.2)
            out.append((b, wl, wr))
    return out
