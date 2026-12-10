"""Low-poly vehicles. Each car = root empty (placed by the sim) with children:
  body   (pitches on braking/accelerating; one merged mesh, brake lights use obj['brake'])
  wheels_f / wheels_r (spin about local X)
  band   (gap band on the road ahead; obj['band'] visibility, obj['gapok'] 0=red..1=green)
Local axes: +Y forward, +X right, Z up, origin on the ground between the axles."""
from __future__ import annotations

import math

import bpy

from . import mats
from .geo import MeshBuilder, empty, obj

KINDS = {
    #          L     W    gc    hb    hg    Lg   gy    r     wb
    "hatch":  (4.0, 1.75, .18, .62, .56, 2.10, -.30, .32, 2.50),
    "sedan":  (4.6, 1.80, .17, .60, .50, 2.30, -.15, .33, 2.70),
    "suv":    (4.7, 1.90, .26, .74, .62, 2.70, -.35, .38, 2.85),
    "pickup": (5.2, 1.92, .30, .80, .64, 1.90, .70, .40, 3.20),
    "sports": (4.4, 1.90, .12, .50, .42, 1.90, -.35, .33, 2.60),
    "van":    (5.0, 1.95, .22, .82, .74, 1.45, 1.45, .36, 3.10),
    "camper": (5.2, 2.05, .24, .86, .78, 1.40, 1.62, .37, 3.20),
}

DARK = "#2A2830"


def _shared():
    return {
        "tyre": mats.flat("tyre", DARK, rough=0.9),
        "hub": mats.flat("hub", "#C9C6D2", rough=0.4, metal=0.6),
        "trim": mats.flat("trim", "#3A3644", rough=0.6),
        "glass": mats.glass(),
        "head": mats.emissive("headlight", "#FFE2A8", 6.0),
        "tail": mats.emissive("brakelight", "#FF2318", prop="brake", base=1.2, gain=14.0),
        "plate": mats.flat("plate", "#F3EFE6", rough=0.5),
        "seat": mats.flat("seat", "#3B3442", rough=0.9),
        "dash": mats.flat("dash", "#2F2B36", rough=0.8),
    }


def body_mesh(kind: str, color: str, name: str, accent: str | None = None, interior: bool = False):
    L, W, gc, hb, hg, Lg, gy, r, wb = KINDS[kind]
    S = _shared()
    paint = mats.flat(f"paint_{color}", color, rough=0.35, spec=0.6)
    acc = mats.flat(f"paint_{accent}", accent, rough=0.4) if accent else paint
    mb = MeshBuilder()
    zt = gc + hb  # top of lower body
    # lower body (nose slightly lower via taper) + glass greenhouse + roof
    mb.box((0, 0, gc + hb / 2), (W, L, hb), paint, bevel=0.1, taper=(0.97, 0.985))
    if kind == "pickup":
        # bed walls behind the cab, open top
        bl = (L / 2 + (gy - Lg / 2)) - 0.1
        by = -L / 2 + bl / 2
        for sx in (-1, 1):
            mb.box((sx * (W / 2 - 0.06), by, zt + 0.2), (0.12, bl, 0.4), paint, bevel=0.03)
        mb.box((0, -L / 2 + 0.06, zt + 0.2), (W, 0.12, 0.4), paint, bevel=0.03)
        mb.box((0, by, zt - 0.02), (W - 0.24, bl - 0.1, 0.06), S["trim"])
    tall = kind in ("van", "camper")
    mb.box((0, gy, zt + hg / 2), (W * 0.9, Lg, hg), S["glass"], taper=(0.86, 0.62 if tall else 0.72),
           taper_y_shift=-0.18 if tall else 0.0)
    mb.box((0, gy - (0.18 if tall else 0.05 * Lg), zt + hg + 0.03), (W * (0.82 if tall else 0.76), Lg * 0.74, 0.07),
           paint, bevel=0.03)
    for sx in (-1, 1):  # B pillars (thin posts on each side, not a wall)
        mb.box((sx * W * 0.41, gy - (0.1 if not tall else 0.45), zt + hg / 2), (0.07, 0.12, hg * 0.95), paint)
    if tall:
        # tall load / living box behind the cab
        y0, y1 = -L / 2, gy - Lg / 2 + 0.35
        mb.box((0, (y0 + y1) / 2, zt + (hg + 0.06) / 2), (W, y1 - y0, hg + 0.06), paint, bevel=0.1)
        if kind == "camper":
            mb.box((0, (y0 + y1) / 2 - 0.2, zt + hg + 0.28), (W * 0.86, (y1 - y0) * 0.7, 0.42), paint, bevel=0.08)
            for sx in (-1, 1):
                mb.box((sx * (W / 2 + 0.01), (y0 + y1) / 2, zt - 0.12), (0.03, y1 - y0 + 1.0, 0.24), acc)  # stripe
                mb.box((sx * (W / 2 + 0.012), (y0 + y1) / 2 + 0.2, zt + hg * 0.55), (0.03, 1.3, 0.48), S["glass"])
            mb.box((0, -L / 2 - 0.05, zt + 0.5), (0.7, 0.1, 0.7), S["trim"], bevel=0.05)  # spare wheel
        else:
            for sx in (-1, 1):
                mb.box((sx * (W / 2 + 0.01), (y0 + y1) / 2, zt + hg * 0.45), (0.03, (y1 - y0) * 0.8, 0.45), acc)
    if kind == "sports":
        mb.box((0, -L / 2 + 0.25, zt + 0.42), (W * 0.95, 0.35, 0.06), S["trim"])
        for sx in (-1, 1):
            mb.box((sx * 0.6, -L / 2 + 0.25, zt + 0.2), (0.06, 0.1, 0.4), S["trim"])
        mb.box((0, 0.2, zt + 0.005), (0.35, L * 0.95, 0.012), mats.flat("stripe_dark", "#22202A", rough=0.4))
    # bumpers, lights, plate, mirrors
    mb.box((0, L / 2 - 0.05, gc + 0.12), (W * 1.01, 0.16, 0.22), S["trim"], bevel=0.04)
    mb.box((0, -L / 2 + 0.05, gc + 0.12), (W * 1.01, 0.16, 0.22), S["trim"], bevel=0.04)
    lz = gc + min(hb * 0.7, 0.62)
    for sx in (-1, 1):
        mb.box((sx * W * 0.34, L / 2 + 0.01, lz), (W * 0.2, 0.06, 0.12), S["head"])
        mb.box((sx * W * 0.36, -L / 2 - 0.01, lz), (W * 0.18, 0.06, 0.16), S["tail"])
        mz = zt + (hg * 0.3 if hg else -hb * 0.2)
        my = (gy + Lg * 0.38) if Lg else (L / 2 - 1.1)
        mb.box((sx * (W / 2 + 0.1), my, mz), (0.18, 0.1, 0.12), paint, bevel=0.02)
    mb.box((0, -L / 2 - 0.02, gc + 0.3), (0.5, 0.04, 0.12), S["plate"])
    if interior:
        cab_y = gy if Lg else L / 2 - 1.4
        for sx in (-1, 1):
            mb.box((sx * 0.42, cab_y - 0.35, zt - 0.05), (0.55, 0.55, 0.16), S["seat"], bevel=0.04)
            mb.box((sx * 0.42, cab_y - 0.62, zt + 0.3), (0.55, 0.14, 0.7), S["seat"], bevel=0.04,
                   rot=(math.radians(-12), 0, 0))
        mb.box((0, cab_y + (Lg * 0.36 if Lg else 0.55), zt + 0.08), (W * 0.86, 0.5, 0.2), S["dash"], bevel=0.04)
    return mb.to_mesh(name)


def wheel_pair_mesh(kind: str, name: str):
    L, W, gc, hb, hg, Lg, gy, r, wb = KINDS[kind]
    S = _shared()
    mb = MeshBuilder()
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.12)
        mb.cyl((x, 0, 0), r, 0.26, S["tyre"], verts=10, rot=(0, math.radians(90), 0))
        mb.cyl((x + sx * 0.135, 0, 0), r * 0.55, 0.02, S["hub"], verts=6, rot=(0, math.radians(90), 0))
    return mb.to_mesh(name)


def steering_wheel_mesh(name="steer"):
    S = _shared()
    mb = MeshBuilder()
    n, R = 10, 0.19
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        mb.box((R * math.cos(am), 0, R * math.sin(am)), (0.045, 0.045, 2 * R * math.sin(math.pi / n) + 0.01),
               S["trim"], rot=(0, -am + math.pi / 2, 0))
    mb.box((0, 0, 0), (0.09, 0.06, 0.09), S["trim"])
    mb.box((0, 0, -0.1), (0.03, 0.03, 0.2), S["trim"])
    mb.box((0, 0.2, 0), (0.05, 0.4, 0.05), S["trim"], rot=(0, 0, 0))  # column
    return mb.to_mesh(name)


_mesh_cache: dict = {}


def make_car(name: str, kind: str, color: str, coll=None, accent=None, interior=False, unique=False):
    """Build (or instance) a car. Background cars share meshes per (kind, colour)."""
    L, W, gc, hb, hg, Lg, gy, r, wb = KINDS[kind]
    key = (kind, color, accent, interior)
    if unique or key not in _mesh_cache:
        _mesh_cache[key] = (body_mesh(kind, color, f"body_{kind}_{color}", accent, interior),
                            wheel_pair_mesh(kind, f"wheels_{kind}"))
    bmesh_, wmesh = _mesh_cache[key]
    root = empty(name, coll=coll, size=1.0)
    pivot = empty(name + "_pivot", loc=(0, 0, r), parent=root, coll=coll, size=0.2)  # body pitches here
    body = obj(name + "_body", bmesh_, parent=pivot, loc=(0, 0, -r), coll=coll)
    wf = obj(name + "_wf", wmesh, parent=root, loc=(0, wb / 2, r), coll=coll)
    wr = obj(name + "_wr", wmesh, parent=root, loc=(0, -wb / 2, r), coll=coll)
    body["brake"] = 0.0
    root["kind"], root["len"], root["r"] = kind, L, r
    return {"root": root, "pivot": pivot, "body": body, "wf": wf, "wr": wr, "L": L, "W": W, "r": r,
            "gy": gy, "Lg": Lg, "zt": gc + hb, "kind": kind}


_band_mesh = None


def add_gap_band(car: dict, coll=None):
    """Unit strip (x: -0.5..0.5 * width, y: 0..1) at the car's front bumper; scale.y = gap length."""
    global _band_mesh
    if _band_mesh is None:
        mb = MeshBuilder()
        mb.quad([(-0.5, 0, 0), (0.5, 0, 0), (0.5, 1, 0), (-0.5, 1, 0)], mats.gap_band())
        _band_mesh = mb.to_mesh("gap_band")
    b = obj(car["root"].name + "_band", _band_mesh, parent=car["root"], loc=(0, car["L"] / 2 + 0.2, 0.04), coll=coll)
    b.scale = (2.6, 1.0, 1.0)
    b["band"], b["gapok"] = 0.0, 0.0
    car["band"] = b
    return b


def add_simple_driver(car: dict, coll=None, skin="#E2A98A", shirt="#5B6A8C", hair="#3A2A22"):
    """Cheap head+torso silhouette for background cars (RHD: driver on the right)."""
    key = ("driver", skin, shirt, hair)
    if key not in _mesh_cache:
        mb = MeshBuilder()
        mb.box((0, 0, 0.28), (0.42, 0.26, 0.5), mats.flat(f"shirt_{shirt}", shirt), bevel=0.05, taper=(0.85, 0.9))
        mb.box((0, 0, 0.7), (0.24, 0.24, 0.28), mats.flat(f"skin_{skin}", skin), bevel=0.04)
        mb.box((0, -0.02, 0.86), (0.26, 0.26, 0.08), mats.flat(f"hair_{hair}", hair), bevel=0.02)
        _mesh_cache[key] = mb.to_mesh("driver_simple")
    zt = car["zt"]
    cab_y = car["gy"] - 0.25 if car["Lg"] else car["L"] / 2 - 1.75
    z = zt - 0.38 if car["Lg"] else KINDS[car["kind"]][2] + 0.55
    d = obj(car["root"].name + "_drv", _mesh_cache[key], parent=car["body"], loc=(0.42, cab_y, z), coll=coll)
    d.scale = (0.85, 0.85, 0.85)
    return d


def seat_point(car: dict, side: float = 0.42):
    """Local (body-space) hip position of the driver seat (right-hand drive)."""
    zt = car["zt"]
    cab_y = car["gy"] - 0.25 if car["Lg"] else car["L"] / 2 - 1.75
    z = zt - 0.38 if car["Lg"] else KINDS[car["kind"]][2] + 0.55
    return (side, cab_y, z)


def clear_glass(body, alpha=0.22):
    """Hero cars: give this body its own, clearer glass so the driver reads through it."""
    for slot in body.material_slots:
        if slot.material and slot.material.name.startswith("glass"):
            m = slot.material.copy()
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
            slot.material = m
