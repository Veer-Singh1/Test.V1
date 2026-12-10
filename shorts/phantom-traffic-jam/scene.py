"""Phantom Traffic Jam: scene assembly.

Builds the traffic sim with the story's characters, the world around the action,
every car and person, and `Scene.apply(t_sim, t_ring)` which poses everything for
a given simulation time. Camera, captions and timing live in separate modules.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

import bpy  # noqa: E402

from lowpoly_kit import geo, mats, vehicles, world  # noqa: E402
from lowpoly_kit.characters import FACES, Character, Look, driving  # noqa: E402
from lowpoly_kit.traffic import VEH_LEN, Driver, Event, TrafficSim, ring_sim  # noqa: E402

# ------------------------------------------------------------------ story constants
T_SNEEZE = 20.0          # sim time of Kev's sneeze
S_SNEEZE = 2950.0        # where on the road he sneezes
T_CHAD = 72.0            # wave reaches Chad
T_MO = 96.0              # Mo cuts into lane 2
T_NANA = 128.0           # Mo's wave reaches Nana
T_PRESENT = 186.0        # "now": Dave screaming (frame 1 / loop)
RING_POS = (2470.0, -190.0)   # (s, lateral offset) of the circle-track car park
PER_LANE = [140, 140, 108]   # dense lanes 0/1, lighter overtaking lane 2
LANE2 = dict(T=1.3, a=2.2, tau=0.8)  # calmer overtaking-lane drivers: waves travel but don't grow

BG_COLORS = ["#A7B8C9", "#C9B6A7", "#9FB3A5", "#C4B9D0", "#D8CFC0", "#8E9AAF", "#B0A08F",
             "#A3A9B8", "#D3C4B8", "#B7C4C2", "#C9C3D9", "#9E98AA"]
BG_KINDS = ["sedan"] * 5 + ["hatch"] * 4 + ["suv"] * 3 + ["pickup"] + ["van"]

CHARS = {
    "kev":  dict(kind="hatch", color="#F28C28", look=Look(skin="#D9A07E", shirt="#2E8C9A", hair="#4A3022", hair_style="messy")),
    "dave": dict(kind="pickup", color="#2F5BD3", look=Look(skin="#E89A80", shirt="#6E7B8E", hair="#2B211C", hair_style="bald", beard=True, big=1.25)),
    "chad": dict(kind="sports", color="#F4F1EC", look=Look(skin="#E8B496", shirt="#F7F7F7", hair="#D2A85E", hair_style="slick", shades=True)),
    "mo":   dict(kind="van", color="#7B4FC9", look=Look(skin="#A9775C", shirt="#F2B33D", hair="#1F1A1A", cap="#7B4FC9", hair_style="short")),
    "nana": dict(kind="camper", color="#F3E6C8", accent="#7FD8BE", look=Look(skin="#EBC2A6", shirt="#7FD8BE", hair="#DCD6E0", hair_style="bun", glasses=True)),
}


def lane_offset(l):
    return world.LANES[int(l)]


# ------------------------------------------------------------------ simulation
def build_sim():
    """Cast the story from free-flow kinematics (equilibrium start), then run the real sim."""
    lane2 = {(2, i): Driver(**LANE2) for i in range(PER_LANE[2])}
    probe = TrafficSim(per_lane=PER_LANE, t_end=0.2)
    probe.drivers.update(lane2)
    probe.run()
    S0, V0 = probe.S[0].astype(float), probe.V[0].astype(float)
    L = probe.L

    def rel(x):
        return (x - S_SNEEZE + L / 2) % L - L / 2

    first = probe.first

    def pick(lane, t, target):
        ids = np.arange(first[lane], first[lane] + PER_LANE[lane])
        r = rel(S0[ids] + V0[ids] * t)
        return int(ids[np.argmin(np.abs(r - target))])

    kev = pick(1, T_SNEEZE, 0.0)
    symp = pick(0, T_SNEEZE + 1.3, 6.0)
    chad = pick(1, T_CHAD, -175.0)
    mo = pick(1, T_MO, -285.0)
    nana = pick(2, T_MO, -880.0)
    drivers = dict(lane2)
    drivers.update({(1, chad - first[1]): Driver(T=0.45),
                    (2, nana - first[2]): Driver(T=3.0, a=1.2, tau=0.8, absorb=True, look=650.0)})
    sim = TrafficSim(per_lane=PER_LANE, t_end=T_PRESENT + 40)
    sim.drivers.update(drivers)
    sim.events += [Event("brake", t=T_SNEEZE, lane=1, idx=kev - first[1], dur=0.5, decel=4.0),
                   Event("brake", t=T_SNEEZE + 1.3, lane=0, idx=symp - first[0], dur=0.6, decel=2.6),
                   Event("lane_change", t=T_MO, lane=1, idx=mo - first[1], to_lane=2)]
    sim.run()
    s, v, a, ln = sim.state(T_PRESENT)
    l0 = np.where(ln == 0)[0]
    stopped = l0[v[l0] < 0.3]
    order = stopped[np.argsort(rel(s[stopped]))]
    dave = int(order[len(order) // 2]) if len(order) else int(l0[0])
    sim.cast = {"kev": kev, "chad": chad, "mo": mo, "nana": nana, "dave": dave}
    sim.v_eq = float(V0.mean())
    sim.rel = rel
    return sim


# ------------------------------------------------------------------ scene
class Scene:
    def __init__(self, quality="final"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.q = quality
        self.sim = build_sim()
        self.ring = ring_sim()
        self.road = world.Road()
        self._build_world()
        self._build_traffic()
        self._build_ring()
        self._build_people()

    # -- world ----------------------------------------------------------
    def _build_world(self):
        world.setup_sky()
        self.sun = world.add_sun(elev=13, azim=-128)
        world.build_road(self.road, s0=1200, s1=3700)
        terr, self.height = world.build_terrain(self.road, y0=600, y1=4300, cell=34.0)
        world.scatter_trees(self.road, self.height, n=1500, s_range=(1100, 3900))
        world.scatter_houses(self.road, self.height,
                             [(2250, -320, 7), (2700, 260, 9), (3150, -260, 6), (1900, 330, 5), (3350, 420, 6)])
        world.street_lamps(self.road, 1500, 3600)
        world.power_line(self.road, self.height, 1300, 3800, offset=-82)
        world.gantry(self.road, 2790)
        world.gantry(self.road, 2140)
        world.mountains(center=(0, 2600), radius=2300)
        self.clouds = world.clouds(area=((-1300, 1300), (1400, 4300)))
        self.birds = world.birds([(-60, 2900, 38, 7), (90, 2480, 45, 9), (-120, 2350, 30, 6)])

    # -- cars -----------------------------------------------------------
    def _build_traffic(self):
        rng = random.Random(21)
        coll = geo.collection("Traffic")
        self.cars = []
        cast_by_id = {v: k for k, v in self.sim.cast.items() if k in CHARS}
        for cid in range(self.sim.n):
            if cid in cast_by_id:
                spec = CHARS[cast_by_id[cid]]
                car = vehicles.make_car(f"car_{cast_by_id[cid]}", spec["kind"], spec["color"], coll=coll,
                                        accent=spec.get("accent"), interior=True, unique=True)
                car["cast"] = cast_by_id[cid]
            else:
                car = vehicles.make_car(f"car{cid:03d}", rng.choice(BG_KINDS), rng.choice(BG_COLORS), coll=coll)
                vehicles.add_simple_driver(car, coll=coll, skin=rng.choice(["#E3A98B", "#C98E6C", "#8D5B43", "#F0C4A6"]),
                                           shirt=rng.choice(["#5B6A8C", "#8C5B5B", "#5B8C6E", "#B0A060", "#6E5B8C"]),
                                           hair=rng.choice(["#3A2A22", "#1C1A1A", "#8A6A3A", "#B9B2B0"]))
                car["cast"] = None
            vehicles.add_gap_band(car, coll=coll)
            self.cars.append(car)
        # oncoming carriageway: free-flowing (no jam), purely decorative
        self.oncoming = []
        for k in range(110):
            car = vehicles.make_car(f"onc{k:03d}", rng.choice(BG_KINDS), rng.choice(BG_COLORS), coll=coll)
            car["s0"], car["lane"], car["v"] = rng.uniform(0, 3600), rng.randrange(3), rng.uniform(24, 30)
            self.oncoming.append(car)
        self.lc_mo = self.sim.cast["mo"]

    def _build_ring(self):
        coll = geo.collection("Ring")
        s, off = RING_POS
        p, h = self.road.at(np.array([s]), off)
        cx, cy = p[0][0], p[0][1]
        self.ring_center = (cx, cy)
        z = self.height(cx, cy) + 0.05
        self.ring_z = z
        R = 230.0 / (2 * math.pi)
        self.ring_R = R
        asph = mats.textured("asphalt", world.PALETTE["asphalt"], scale=0.5, size=64)
        line = mats.flat("roadline", world.PALETTE["line"])
        grass = mats.flat("ring_grass", "#93B862")
        cone = mats.flat("cone", "#FF8A3D")
        mb = geo.MeshBuilder()
        mb.box((0, 0, -0.05), (2 * R + 34, 2 * R + 34, 0.12), asph)  # car park slab
        mb.cyl((0, 0, 0.02), R - 3.2, 0.08, grass, verts=32)
        n = 48
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 0.5) / n
            for rr in (R - 3.0, R + 3.0):
                if rr < R:
                    continue
                mb.box(((rr) * math.cos(a0), rr * math.sin(a0), 0.03), (0.2, 2.2, 0.02), line, rot=(0, 0, a0))
        for i in range(16):
            a = 2 * math.pi * i / 16
            mb.cone(((R + 4.5) * math.cos(a), (R + 4.5) * math.sin(a), 0.35), 0.25, 0.7, cone, verts=6)
        # tiny control tower + bleacher with spectators
        mb.box((R + 12, R + 6, 2.5), (4, 4, 5), mats.flat("tower", "#E9D8C8"), bevel=0.1)
        mb.box((R + 12, R + 6, 5.4), (5, 5, 0.6), mats.flat("tower_roof", "#B5605A"))
        o = geo.obj("ring_track", mb.to_mesh("ring_track"), coll=coll, loc=(cx, cy, z))
        self.ring_cars = []
        rng = random.Random(5)
        for i in range(self.ring.n):
            car = vehicles.make_car(f"ring{i:02d}", rng.choice(["hatch", "sedan"]), rng.choice(BG_COLORS), coll=coll)
            vehicles.add_simple_driver(car, coll=coll)
            self.ring_cars.append(car)

    # -- people -----------------------------------------------------------
    def _build_people(self):
        coll = geo.collection("People")
        self.people = {}
        for car in self.cars:
            name = car["cast"]
            if not name:
                continue
            c = Character(name, CHARS[name]["look"], coll=coll)
            seat = list(vehicles.seat_point(car))
            hg = vehicles.KINDS[car["kind"]][4]
            if hg:  # keep the head under the roof (sports cars are low)
                seat[2] = min(seat[2], car["zt"] + hg - 0.98 * 0.92)
            c.place(car["body"], (seat[0], seat[1], seat[2] + 0.02), scale=0.92)
            c.pose(driving(), FACES["neutral"])
            self.people[name] = c
            # steering wheel in front of every hero
            sw = geo.obj(f"{name}_wheel", vehicles.steering_wheel_mesh(f"{name}_steer"), parent=car["body"], coll=coll,
                         loc=(seat[0], seat[1] + 0.5, seat[2] + 0.42))
            sw.rotation_euler = (math.radians(-62), 0, 0)
            car["steer"] = sw
        # Chad's coffee
        cup = geo.MeshBuilder()
        cup.cyl((0, 0, 0.06), 0.045, 0.13, mats.flat("cup", "#F5F1EA"), verts=8)
        cup.cyl((0, 0, 0.135), 0.05, 0.02, mats.flat("lid", "#6B4E3C"), verts=8)
        self.cup = geo.obj("chad_cup", cup.to_mesh("cup"), coll=coll)
        self.cup.parent = self.people["chad"].parts["farm.R"]
        self.cup.location = (0.29, 0.0, -0.05)  # in the forearm's rest space (world-rest coords)

    # ------------------------------------------------------------------ per-frame
    def apply(self, t, t_ring=None, bands=None, sneeze=0.0):
        """Pose the whole world for sim time t. bands: callable(car_index, gap, v) -> (vis, ok) or None."""
        sim = self.sim
        s, v, a, ln = sim.state(t)
        odo = sim.odometer(t)
        lead_gap = self._gaps(s, ln)
        mo = self.lc_mo
        for i, car in enumerate(self.cars):
            off = lane_offset(ln[i])
            if i == mo:  # animate Mo's swerve across ~1.6 s around the lane change
                k = np.clip((t - (T_MO - 1.0)) / 1.6, 0, 1)
                k = k * k * (3 - 2 * k)
                off = lane_offset(1) + k * (lane_offset(2) - lane_offset(1))
            p, h = self.road.at(np.array([s[i]]), off)
            r = car["root"]
            r.location = tuple(p[0])
            r.rotation_euler = (0, 0, float(h[0]) + (0.12 * math.sin(math.pi * np.clip((t - (T_MO - 1.0)) / 1.6, 0, 1)) * -1 if i == mo else 0.0))
            car["pivot"].rotation_euler = (float(np.clip(a[i] * 0.013, -0.075, 0.03)), 0, 0)
            ang = -odo[i] / car["r"]
            car["wf"].rotation_euler = (ang, 0, 0)
            car["wr"].rotation_euler = (ang, 0, 0)
            brake = np.clip((-a[i] - 0.4) / 2.2, 0, 1)
            if v[i] < 0.4:
                brake = max(brake, 0.75)
            car["body"]["brake"] = float(brake)
            b = car["band"]
            if bands is not None:
                vis, ok = bands(i, lead_gap[i], v[i])
                b["band"], b["gapok"] = float(vis), float(ok)
                b.scale = (2.6, max(lead_gap[i] - 0.4, 0.1), 1)
                b.hide_render = vis <= 0.01
            else:
                b.hide_render = True
        for car in self.oncoming:
            sc = (car["s0"] - car["v"] * t) % 3600
            p, h = self.road.at(np.array([sc]), world.ONCOMING[car["lane"]])
            car["root"].location = tuple(p[0])
            car["root"].rotation_euler = (0, 0, float(h[0]) + math.pi)
            ang = sc / car["r"]
            car["wf"].rotation_euler = car["wr"].rotation_euler = (ang, 0, 0)
        # ring
        tr = t if t_ring is None else t_ring
        rs, rv, ra, _ = self.ring.state(tr)
        cx, cy = self.ring_center
        for i, car in enumerate(self.ring_cars):
            th = rs[i] / self.ring_R
            car["root"].location = (cx + self.ring_R * math.cos(th), cy + self.ring_R * math.sin(th), self.ring_z)
            car["root"].rotation_euler = (0, 0, th)
            car["body"]["brake"] = float(np.clip((-ra[i] - 0.3) / 1.5, 0, 1) if rv[i] > 0.3 else 0.75)
            car["pivot"].rotation_euler = (float(np.clip(ra[i] * 0.015, -0.07, 0.03)), 0, 0)
        # clouds drift, birds flap
        for c in self.clouds:
            c.location.x = c.get("x0", c.location.x)
            c["x0"] = c.get("x0", c.location.x)
            c.location.x = c["x0"] + c["drift"] * t
        for (b, wl, wr) in self.birds:
            ph = b["phase"] + t * 11
            flap = 0.7 * math.sin(ph)
            wl.rotation_euler = (0, flap, 0)
            wr.rotation_euler = (0, -flap, 0)
            b["y0"] = b.get("y0", b.location.y)
            b.location.y = b["y0"] + 9 * t
        return s, v, a, ln, lead_gap

    def _gaps(self, s, ln):
        gaps = np.full(len(s), 99.0)
        for l in range(3):
            ids = np.where(ln == l)[0]
            o = ids[np.argsort(s[ids])]
            ss = s[o]
            g = (np.roll(ss, -1) - ss) % self.sim.L - VEH_LEN
            gaps[o] = g
        return gaps

    def car(self, name):
        return next(c for c in self.cars if c["cast"] == name)

    def world_of(self, name, t):
        """World position + heading of a cast member's car at sim time t."""
        s, v, a, ln = self.sim.state(t)
        i = self.sim.cast[name]
        p, h = self.road.at(np.array([s[i]]), lane_offset(ln[i]))
        return p[0], float(h[0]), s[i], v[i]
