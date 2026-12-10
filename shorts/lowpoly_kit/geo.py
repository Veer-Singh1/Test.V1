"""Low-poly mesh builder: chunky bevelled boxes, prisms, cylinders, cones and blobs
merged into ONE mesh per object (fast to render, flat-shaded facets)."""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


class MeshBuilder:
    def __init__(self):
        self.bm = bmesh.new()
        self.mats: list = []

    def _mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _tag(self, before: set, mat):
        mi = self._mi(mat)
        for f in self.bm.faces:
            if f not in before:
                f.material_index = mi

    def box(self, loc, size, mat, bevel=0.0, rot=(0, 0, 0), taper=(1.0, 1.0), taper_y_shift=0.0):
        """Box centred at loc. taper scales the TOP face (x, y); taper_y_shift slides it along y."""
        before = set(self.bm.faces)
        m = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        for v in verts:
            x, y, z = v.co
            if z > 0:
                x *= taper[0]; y = y * taper[1] + taper_y_shift / max(size[1], 1e-6)
            v.co = m @ Vector((x * size[0], y * size[1], z * size[2]))
        if bevel > 0:
            edges = list({e for v in verts for e in v.link_edges})
            bmesh.ops.bevel(self.bm, geom=edges + verts, offset=bevel, segments=1, affect="EDGES",
                            profile=0.5, clamp_overlap=True)
        self._tag(before, mat)
        return self

    def prism(self, loc, size, mat, rot=(0, 0, 0)):
        """Triangular roof prism: ridge along X, base size (x, y), height z."""
        before = set(self.bm.faces)
        m = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2]
        pts = [(-sx, -sy, 0), (-sx, sy, 0), (-sx, 0, sz), (sx, -sy, 0), (sx, sy, 0), (sx, 0, sz)]
        vs = [self.bm.verts.new(m @ Vector(p)) for p in pts]
        for f in [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]:
            self.bm.faces.new([vs[i] for i in f])
        self._tag(before, mat)
        return self

    def cyl(self, loc, radius, depth, mat, verts=8, rot=(0, 0, 0), r2=None):
        before = set(self.bm.faces)
        m = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=verts,
                              radius1=radius, radius2=radius if r2 is None else r2, depth=depth, matrix=m)
        self._tag(before, mat)
        return self

    def cone(self, loc, radius, depth, mat, verts=6, rot=(0, 0, 0)):
        return self.cyl(loc, radius, depth, mat, verts, rot, r2=0.0)

    def blob(self, loc, radius, mat, subdiv=1, scale=(1, 1, 1), rot=(0, 0, 0), jitter=0.0, seed=0):
        import random
        rnd = random.Random(seed)
        before = set(self.bm.faces)
        m = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius, matrix=m)
        if jitter:
            for v in res["verts"]:
                v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * jitter * radius
        self._tag(before, mat)
        return self

    def quad(self, pts, mat):
        before = set(self.bm.faces)
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        self.bm.faces.new(vs)
        self._tag(before, mat)
        return self

    def to_mesh(self, name: str) -> bpy.types.Mesh:
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = False
        return me


def obj(name: str, mesh, parent=None, loc=(0, 0, 0), coll=None) -> bpy.types.Object:
    o = bpy.data.objects.new(name, mesh)
    o.location = loc
    (coll or bpy.context.scene.collection).objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def empty(name: str, loc=(0, 0, 0), parent=None, coll=None, size=0.5) -> bpy.types.Object:
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    o.location = loc
    (coll or bpy.context.scene.collection).objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def collection(name: str, parent=None) -> bpy.types.Collection:
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or bpy.context.scene.collection).children:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def look_at_rot(src, dst, roll=0.0) -> Euler:
    d = Vector(dst) - Vector(src)
    q = d.to_track_quat("-Z", "Y")
    e = q.to_euler()
    if roll:
        e.rotate_axis("Z", roll)
    return e


def catenary(p0, p1, sag, n=10):
    p0, p1 = Vector(p0), Vector(p1)
    pts = []
    for i in range(n + 1):
        t = i / n
        p = p0.lerp(p1, t)
        p.z -= sag * 4 * t * (1 - t)
        pts.append(p)
    return pts


def wire_mesh(name, polylines, radius, mat, sides=3):
    """Thin tube mesh along polylines (power lines)."""
    mb = MeshBuilder()
    for pl in polylines:
        for a, b in zip(pl[:-1], pl[1:]):
            mid = (a + b) / 2
            d = b - a
            length = d.length
            rot = d.to_track_quat("Z", "Y").to_euler()
            mb.cyl(tuple(mid), radius, length, mat, verts=sides, rot=tuple(rot))
    return mb.to_mesh(name)


def deg(x):
    return math.radians(x)
