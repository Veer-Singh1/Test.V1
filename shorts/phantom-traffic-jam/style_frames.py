"""Stage 3: render three style frames (hook, mechanism, fix) + overlays.

    python style_frames.py [--preview] [--only hook,mechanism,fix]
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

import json  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from PIL import Image  # noqa: E402

import scene as S  # noqa: E402
from lowpoly_kit import camera, captions, world  # noqa: E402
from lowpoly_kit.characters import FACES, driving  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--preview", action="store_true")
ap.add_argument("--only", default="hook,mechanism,fix")
ap.add_argument("--out", default=str(HERE / "style_frames"))
ap.add_argument("--samples", type=int, default=None, help="override EEVEE samples (render-time benchmarks)")
args = ap.parse_args([a for a in sys.argv[1:] if a != "--"])
OUT = Path(args.out); OUT.mkdir(parents=True, exist_ok=True)

t0 = time.time()
sc = S.Scene()
print(f"scene built in {time.time() - t0:.1f}s; cast = {sc.sim.cast}", flush=True)
res = (540, 960) if args.preview else (1080, 1920)
world.setup_render(res=res, samples=args.samples or (12 if args.preview else 32))
cam = camera.make_camera()


import os  # noqa: E402
CAP_Y = 0.70  # one caption line for the whole short (above the bottom 20% UI zone)
HOOK_CAM, HOOK_TGT, HOOK_LENS = (0.55, 2.95, 2.0), (0.0, 0.0, 0.76), 28
if os.environ.get("HOOKV"):
    HOOK_CAM, HOOK_TGT, HOOK_LENS = json.loads(os.environ["HOOKV"])


def clear_glass(body, alpha=0.2):
    """Hero shots look through the glass: give this car its own, clearer copy."""
    for slot in body.material_slots:
        if slot.material and slot.material.name.startswith("glass"):
            m = slot.material.copy()
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
            slot.material = m


def cab_fill(body, seat, energy=18.0, off=(-0.35, 0.75, 0.95)):
    """Warm dusk bounce inside a hero's cab so the face reads through the glass."""
    fill = bpy.data.lights.new(f"fill_{body.name}", "POINT")
    fill.energy, fill.color, fill.shadow_soft_size = energy, (1.0, 0.78, 0.62), 0.25
    fill.use_shadow = False  # a bounce light needs no shadow; shadowed point lights cost ~4x render time here
    fl = bpy.data.objects.new(fill.name, fill); bpy.context.scene.collection.objects.link(fl)
    fl.location = W(body, Vector(seat) + Vector(off))
    return fl


def W(obj, local):
    bpy.context.view_layer.update()
    return obj.matrix_world @ Vector(local)


def px(img, co):
    """Project a world point to pixel coords in the current camera."""
    from bpy_extras.object_utils import world_to_camera_view
    v = world_to_camera_view(bpy.context.scene, cam, Vector(co))
    return v.x * img.width, (1 - v.y) * img.height


def no_bands(i, gap, v):
    return 0.0, 0.0


# ---------------------------------------------------------------- shots
def shot_hook():
    t = S.T_PRESENT
    sc.apply(t)
    dave = sc.people["dave"]
    pose = driving(grip=1.1, lean=-14)
    # fists up off the wheel (anticipation of the wheel-slam), head thrown forward
    pose.update({"neck": (-8, 0, 0), "head": (14, 0, -6), "upper_arm.L": (70, 0, 22), "upper_arm.R": (70, 0, -22),
                 "forearm.L": (55, 0, -30), "forearm.R": (55, 0, 30), "spine": (-14, 0, 3)})
    dave.pose(pose, FACES["scream"], look=(0.25, 0.0))
    for n, c in sc.people.items():
        if n != "dave":
            c.pose(driving(), FACES["neutral"])
    car = sc.car("dave")
    seat = Vector(dave.rig.location)
    body = car["body"]
    # outside, front 3/4: Dave through a clear windscreen, the stopped lane behind him (pull-back start pose)
    clear_glass(body, alpha=0.18)
    loc = W(body, Vector(HOOK_CAM))
    tgt = W(body, seat + Vector(HOOK_TGT))
    camera.aim(cam, loc, tgt, lens=HOOK_LENS, roll=math.radians(-5))
    cam.data.clip_start = 0.02
    cab_fill(body, seat)

    def overlay(img):
        mouth = px(img, W(body, seat + Vector((0, 0.15, 0.66))))
        captions.bubble(img, "#@%!", img.width * 0.70, img.height * 0.27,
                        tail_to=(mouth[0] + img.width * 0.10, mouth[1] + img.height * 0.01), size=112)
        captions.caption(img, "NO ACCIDENT.", cy=img.height * CAP_Y, size=92)
        return img
    return overlay


def shot_mechanism():
    t = S.T_SNEEZE + 62.0
    ln_now = sc.sim.state(t)[3]
    def bands(i, gap, v):
        vis = 1.0 if (gap < 60 and ln_now[i] == 1) else 0.0
        ok = float(np.clip((gap / max(v, 0.5) - 0.9) / 1.4, 0, 1)) if v > 0.5 else 0.0
        return vis, ok
    s, v, a, ln, gaps = sc.apply(t, t_ring=40.0, bands=bands)
    lane1 = np.where(ln == 1)[0]
    rel = (s[lane1] - S.S_SNEEZE + sc.sim.L / 2) % sc.sim.L - sc.sim.L / 2
    slow = lane1[v[lane1] < 3]
    relslow = (s[slow] - S.S_SNEEZE + sc.sim.L / 2) % sc.sim.L - sc.sim.L / 2
    jam_c = S.S_SNEEZE + (np.median(relslow) if len(slow) else -60)
    p_c, h = sc.road.at(np.array([jam_c]), 0.0)
    p_cam, _ = sc.road.at(np.array([jam_c - 55]), 6.0)
    loc = Vector(p_c[0]) + (Vector(p_cam[0]) - Vector(p_c[0])) + Vector((0, 0, 165))
    camera.aim(cam, loc, Vector(p_c[0]) + Vector((0, 0, 0)), lens=50)
    print(f"mechanism: jam centre s={jam_c:.0f}, stopped in lane1={len(slow)}", flush=True)

    def overlay(img):
        img = captions.tilt_shift(img, focus_y=0.5, band=0.3, radius=9)
        x = img.width
        def P(ds, off):
            return px(img, sc.road.at(np.array([jam_c + ds]), off)[0][0])
        a0, a1 = P(-8, -11.0), P(38, -11.0)          # cars: forward
        j0, j1 = P(38, 8.5), P(-8, 8.5)            # jam: backward
        captions.arrow(img, *a0, *a1, code="blue", width=24)
        captions.arrow(img, *j0, *j1, code="yellow", width=24)
        clampy = lambda y: float(np.clip(y, img.height * 0.15, img.height * 0.78))
        captions.pill(img, "CARS", "blue", a1[0], clampy(a1[1] - 0.05 * img.height), size=54)
        captions.pill(img, "JAM  ~15 KM/H", "yellow", j1[0] - 0.08 * x, clampy(j1[1] + 0.055 * img.height), size=54)
        captions.caption(img, "BACKWARDS", cy=img.height * CAP_Y, size=96, highlight=None)
        return img
    return overlay


def shot_fix():
    # a moment while Nana is absorbing: leader ahead slow/braking, her gap big, she is still rolling
    i = sc.sim.cast["nana"]
    best, best_t = -1e9, S.T_NANA
    for t in np.arange(S.T_MO + 5, S.T_PRESENT, 0.5):
        s, v, a, ln = sc.sim.state(t)
        g = sc._gaps(s, ln)
        same = np.where(ln == ln[i])[0]
        d = (s[same] - s[i]) % sc.sim.L
        d[d < 0.1] = 1e9
        lead = same[np.argmin(d)]
        lead_brake = (v[lead] < 3) or (a[lead] < -1.0)
        score = (3 if lead_brake else 0) - abs(g[i] - 38) / 10 + (2 if v[i] > 6 else -5)
        if score > best:
            best, best_t = score, t
    t = float(best_t)

    def bands(k, gap, v):
        return (1.0, float(np.clip((gap / max(v, 0.5) - 0.9) / 1.4, 0, 1))) if k == i else (0.0, 0.0)
    sc.apply(t, bands=bands)
    nana = sc.people["nana"]
    nana.pose(driving(), FACES["calm"])
    for n, c in sc.people.items():
        if n != "nana":
            c.pose(driving(), FACES["neutral"])
    car = sc.car("nana")
    root = car["root"]
    clear_glass(car["body"], alpha=0.2)
    cab_fill(car["body"], nana.rig.location, energy=22.0, off=(-0.3, 0.9, 1.0))
    gap = sc._gaps(*[sc.sim.state(t)[k] for k in (0, 3)])[i]
    loc = W(root, (2.8, 5.6, 1.7))
    tgt = W(root, (0.35, 0.8, 1.5))
    camera.aim(cam, loc, tgt, lens=24)
    print(f"fix: t={t:.1f}, Nana gap={gap:.1f} m", flush=True)

    def overlay(img):
        captions.pill(img, "BIG GAP = FLOW", "green", img.width * 0.5, img.height * 0.2, size=66)
        captions.caption(img, "She just rolls.", cy=img.height * CAP_Y, size=84)
        return img
    return overlay


SHOTS = {"hook": shot_hook, "mechanism": shot_mechanism, "fix": shot_fix}
for name in args.only.split(","):
    overlay = SHOTS[name]()
    raw = OUT / f"{name}{'_preview' if args.preview else ''}_raw.png"
    bpy.context.scene.render.filepath = str(raw)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"[{name}] rendered in {time.time() - t1:.1f}s", flush=True)
    img = Image.open(raw).convert("RGBA")
    img = overlay(img)
    img = captions.retro_dither(img, levels=56, strength=0.8)
    img.convert("RGB").save(OUT / f"{name}{'_preview' if args.preview else ''}.png")
print(f"total {time.time() - t0:.1f}s")
