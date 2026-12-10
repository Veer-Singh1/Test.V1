"""Character performances + props, as pure functions of video time v and sim time t.

Physical beats (the sneeze, Chad's slam, Mo's swerve) follow sim time, so they stay
locked to the traffic; reactions to the narration (the facepalm) follow video time.
Idle motion uses loop-safe oscillators so frame 0 and the last frame match.
"""
from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix, Vector

from lowpoly_kit import timeline as tl
from lowpoly_kit.characters import FACES, driving

SNEEZE_T0, SNEEZE_SNAP = 19.15, 19.80     # sim seconds (brake tap at 20.0)
CHAD_SLAM = 70.85                          # sim second Chad hits the brakes


def mix_face(a, b, w):
    a = FACES[a] if isinstance(a, str) else a
    b = FACES[b] if isinstance(b, str) else b
    w = min(max(w, 0.0), 1.0)
    out = []
    for x, y in zip(a, b):
        if isinstance(x, bool):
            out.append(y if w > 0.5 else x)
        elif isinstance(x, tuple):
            out.append(tuple(xi + (yi - xi) * w for xi, yi in zip(x, y)))
        else:
            out.append(x + (y - x) * w)
    return tuple(out)


def blink(face, v, T, seed):
    """Close the eyes briefly every ~3.5 s (loop-safe)."""
    ph = (v * round(T / 3.5) / T + seed * 0.37) % 1.0
    if ph < 0.035:
        f = list(face)
        f[2] = f[2] * 0.08
        return tuple(f)
    return face


def add(rots, bone, dx=0.0, dy=0.0, dz=0.0):
    x, y, z = rots.get(bone, (0, 0, 0))
    rots[bone] = (x + dx, y + dy, z + dz)


def idle(rots, v, T, seed, amt=1.0):
    add(rots, "spine", dx=1.4 * amt * tl.loop_osc(v, 0.24, T, seed))
    add(rots, "head", dx=3 * amt * tl.loop_noise(v, T, 0.3, seed + 1), dz=7 * amt * tl.loop_noise(v, T, 0.2, seed + 2))
    add(rots, "neck", dz=2 * amt * tl.loop_noise(v, T, 0.25, seed + 3))


def smooth(x):
    return tl.smooth01(x)


# ------------------------------------------------------------------ cast
def dave(c, v, t, shot):
    A, T = shot.A, shot.T
    rage = max(tl.window(v, -1.0, A["rewind"], 0.4), tl.window(v, A["so"], T + 1.0, 0.6))
    rots = driving(grip=1.1, lean=-14 * rage)
    idle(rots, v, T, 11, 1 - 0.7 * rage)
    if rage > 0:
        add(rots, "neck", dx=-8 * rage + 3 * rage * tl.loop_osc(v, 7.5, T))
        add(rots, "head", dx=14 * rage, dz=-6 * rage + 7 * rage * tl.loop_osc(v, 5.5, T, 0.5))
        for side, sx in (("L", 1), ("R", -1)):
            add(rots, f"upper_arm.{side}", dx=15 * rage, dz=sx * 10 * rage)
            add(rots, f"forearm.{side}", dx=15 * rage + 14 * rage * tl.loop_osc(v, 3.6, T, 1.0 * sx), dz=-sx * 10 * rage)
        add(rots, "spine", dx=-3 * rage * tl.loop_osc(v, 3.6, T))
    face = mix_face("angry", "scream", rage)
    c.pose(rots, blink(face, v, T, 1) if rage < 0.5 else face)


def kev(c, v, t, shot):
    T = shot.T
    rots = driving()
    idle(rots, v, T, 21)
    face = FACES["neutral"]
    if SNEEZE_T0 <= t < SNEEZE_SNAP:                       # anticipation: head back, eyes squeeze
        w = smooth((t - SNEEZE_T0) / (SNEEZE_SNAP - SNEEZE_T0))
        add(rots, "head", dx=24 * w); add(rots, "neck", dx=8 * w); add(rots, "spine", dx=8 * w)
        face = mix_face("neutral", "sneeze", w)
    elif SNEEZE_SNAP <= t < SNEEZE_SNAP + 1.2:             # snap forward + damped follow-through
        x = t - SNEEZE_SNAP
        snap = min(x / 0.07, 1.0)
        ang = (24 - 58 * snap) if x < 0.07 else -34 * math.exp(-x * 4.5) * math.cos(x * 11)
        add(rots, "head", dx=ang); add(rots, "neck", dx=ang * 0.35); add(rots, "spine", dx=ang * 0.45)
        add(rots, "upper_arm.L", dx=6 * math.exp(-x * 4)); add(rots, "upper_arm.R", dx=6 * math.exp(-x * 4))
        face = mix_face("sneeze", "doh", smooth((x - 0.25) / 0.4)) if x < 0.9 else mix_face("doh", "neutral", (x - 0.9) / 0.3)
    c.pose(rots, blink(face, v, T, 2), look=(0.0, 0.0))


def chad(c, v, t, shot):
    T = shot.T
    rots = driving()
    idle(rots, v, T, 31, 0.6)
    x = t - CHAD_SLAM
    # coffee in the right hand, sipping now and then, until the slam
    sip = max(0.0, tl.loop_osc(v, 0.22, T, 2.0)) ** 3 if x < 0 else 0.0
    rots["upper_arm.R"] = (38 + 18 * sip, 0, -12)
    rots["forearm.R"] = (95 + 25 * sip, 0, 14)
    face = mix_face("smirk", "calm", sip * 0.6)
    if x >= 0:
        lurch = math.exp(-x * 3.2) * math.sin(min(x / 0.18, 1) * math.pi / 2)
        add(rots, "spine", dx=-22 * lurch); add(rots, "head", dx=-16 * lurch + 18 * math.exp(-(x - 0.25) ** 2 * 30))
        add(rots, "upper_arm.L", dx=25 * lurch); add(rots, "upper_arm.R", dx=55 * lurch, dz=20 * lurch)
        face = mix_face("shock", "angry", smooth((x - 1.6) / 0.8))
    c.pose(rots, blink(face, v, T, 3))


def mo(c, v, t, shot):
    A, T, t_mo = shot.A, shot.T, shot.sc.sim.t_mo
    rots = driving()
    idle(rots, v, T, 41)
    face, look = FACES["neutral"], (0.0, 0.0)
    eye_lane = tl.window(t, t_mo - 3.8, t_mo + 0.4, 0.5)          # eyeing the "faster" lane
    add(rots, "head", dz=-32 * eye_lane)
    if eye_lane > 0:
        face, look = mix_face("neutral", "smirk", eye_lane), (0.012 * eye_lane, 0.0)
    k = (t - (t_mo - 0.8)) / 1.6                                      # swerve: hands turn the wheel
    steer = -55 * math.sin(math.pi * min(max(k, 0), 1))
    add(rots, "upper_arm.L", dz=0.25 * steer); add(rots, "upper_arm.R", dz=0.25 * steer)
    shot.sc.car("mo")["steer"].rotation_mode = "YXZ"
    shot.sc.car("mo")["steer"].rotation_euler = (math.radians(-62), math.radians(steer * 1.6), 0)
    back = tl.window(t, t_mo + 0.6, t_mo + 1.6, 0.3)                 # glance back at the chaos
    add(rots, "head", dz=-60 * back)
    # facepalm right after "Congrats, Mo.": wind-up, THWAP, hold, release
    f0 = A["mo12_end"] - 0.2
    x = v - f0
    if 0 <= x < (A["jam12"] + 0.7 - f0):
        up = smooth(x / 0.3)
        wind = math.sin(min(x / 0.12, 1) * math.pi) * (x < 0.12)
        rel = smooth((x - (A["jam12"] + 0.3 - f0)) / 0.4)
        w = up * (1 - rel)
        rots["upper_arm.R"] = (55 + 50 * w - 15 * wind, 0, -12 + 34 * w)
        rots["forearm.R"] = (40 + 75 * w, 0, 20 - 55 * w)
        add(rots, "head", dx=-14 * w, dz=-6 * w)
        add(rots, "spine", dx=-6 * w)
        face = mix_face("neutral", "doh", w)
    c.pose(rots, blink(face, v, T, 4), look=look)


def nana(c, v, t, shot):
    T = shot.T
    rots = driving(grip=0.95)
    idle(rots, v, T, 51, 0.8)
    add(rots, "head", dz=4 * tl.loop_osc(v, 0.4, T), dx=2 * tl.loop_osc(v, 0.8, T, 1.0))
    happy = tl.window(v, shot.A["rolls"] - 0.3, shot.A["dies"] + 0.6, 0.4)
    face = mix_face("calm", "smirk", 0.35 * happy)
    c.pose(rots, blink(face, v, T, 5))


ACTS = {"dave": dave, "kev": kev, "chad": chad, "mo": mo, "nana": nana}


# ------------------------------------------------------------------ props
def _local_to_world(sc, who, t, local):
    (x, y, z), h = sc.car_pose(sc.sim.cast[who], t)
    lx, ly, lz = local
    return Vector((x + lx * math.cos(h) - ly * math.sin(h), y + lx * math.sin(h) + ly * math.cos(h), z + lz))


def props(sc, v, t, shot):
    rng = np.random.default_rng(7)
    # Kev's sneeze spray: puffs from his mouth towards the windscreen, then gone
    seat = sc.people["kev"].rig.location
    x = t - SNEEZE_SNAP
    for k, o in enumerate(sc.spray):
        d = rng.normal(0, 1, 3) * (0.18, 0.08, 0.08) + (0, 1.0, 0.05)
        sp = rng.uniform(1.2, 2.6)
        if 0 <= x < 0.9:
            dist = min(sp * x, 0.62 + rng.uniform(-0.05, 0.05))
            local = (seat.x + d[0] * dist, seat.y + 0.12 + d[1] * dist, seat.z + 0.8 + d[2] * dist - 0.3 * x * x)
            o.location = _local_to_world(sc, "kev", t, local)
            s = (1.0 + 2.2 * x) * max(0.0, 1 - (x / 0.9) ** 2)
            o.scale = (s, s, s)
        else:
            o.location = (0, 0, -500)
    # Chad's coffee: cup flies off the hand into the windscreen; splash ends up on Chad
    cup = sc.cup
    farm, rest = sc.cup_rest
    x = t - CHAD_SLAM
    cs = sc.people["chad"].rig.location
    if x < 0.12:
        if cup.parent != farm:
            cup.parent = farm
            cup.matrix_parent_inverse = Matrix.Identity(4)
        cup.location, cup.rotation_euler = rest, (0, 0, 0)
    else:
        cup.parent = None
        y = min(x - 0.12, 0.5)
        local = (cs.x + 0.2, cs.y + 0.45 + min(2.6 * y + 4.0 * y * y, 0.5), cs.z + 0.55 + 0.5 * y - 4.9 * max(y - 0.2, 0) ** 2)
        cup.location = _local_to_world(sc, "chad", t, local)
        cup.rotation_euler = (min(x, 0.6) * 9.0, 0.0, min(x, 0.6) * 3.0)
    for k, o in enumerate(sc.splash):
        if x < 0.2 or x > 6.0:
            o.location = (0, 0, -500)
            continue
        r = rng.normal(0, 1, 3)
        w = smooth((x - 0.2) / 0.25)
        start = (cs.x + 0.2, cs.y + 0.95, cs.z + 0.6)
        end = (cs.x + 0.06 * r[0], cs.y + 0.17 + 0.02 * r[1], cs.z + 0.72 + 0.05 * r[2])   # on his face/shades
        p = tuple(a + (b - a) * w for a, b in zip(start, end))
        o.location = _local_to_world(sc, "chad", t, (p[0], p[1], p[2] + 0.15 * math.sin(math.pi * w)))
        s = 0.8 + 0.6 * abs(r[0])
        o.scale = (s, s * 0.6, s)
    # Mo's right indicator: on while he eyes lane 2 and swerves
    on = (shot.sc.sim.t_mo - 3.6) <= t < (shot.sc.sim.t_mo + 1.0)
    for b in sc.blinkers:
        b["blink"] = 1.0 if (on and (t * 1.6) % 1.0 < 0.5) else 0.0


def perform(sc, shot, v, t):
    for name, c in sc.people.items():
        ACTS[name](c, v, t, shot)
    props(sc, v, t, shot)
