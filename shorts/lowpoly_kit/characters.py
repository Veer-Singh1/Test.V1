"""Stylised low-poly people: rigid body parts parented to a code-built armature
(PS1-style), plus a posable face (brows, eyes, pupils, eyelids, mouth, teeth).

    c = Character("Dave", Look(skin=..., shirt=...), coll)
    c.pose({"spine": (10, 0, 0), "upper_arm.R": (-70, 0, 0)}, face=FACES["scream"])

Angles are degrees in each bone's local space. Arms hang down at rest, so +X on
an arm bone swings it forward; spine/neck/head +X leans back."""
from __future__ import annotations

import math
from dataclasses import dataclass

import bpy
from mathutils import Matrix, Vector

from . import mats
from .geo import MeshBuilder, obj


@dataclass
class Look:
    skin: str = "#E3A98B"
    shirt: str = "#5B6A8C"
    sleeve: str | None = None
    trousers: str = "#3E3A52"
    hair: str = "#3A2A22"
    hair_style: str = "short"     # short | bald | bun | messy | slick | cap
    cap: str | None = None
    glasses: bool = False
    shades: bool = False
    beard: bool = False
    big: float = 1.0              # torso width factor
    head: float = 1.0             # head size factor


BONES = {  # name: (head, tail, parent)
    "hips": ((0, 0, 0.0), (0, 0, 0.12), None),
    "spine": ((0, 0, 0.12), (0, 0, 0.55), "hips"),
    "neck": ((0, 0, 0.55), (0, 0, 0.64), "spine"),
    "head": ((0, 0, 0.64), (0, 0, 0.98), "neck"),
    "upper_arm.L": ((-0.25, 0, 0.5), (-0.27, 0, 0.22), "spine"),
    "forearm.L": ((-0.27, 0, 0.22), (-0.28, 0, -0.04), "upper_arm.L"),
    "upper_arm.R": ((0.25, 0, 0.5), (0.27, 0, 0.22), "spine"),
    "forearm.R": ((0.27, 0, 0.22), (0.28, 0, -0.04), "upper_arm.R"),
    "thigh.L": ((-0.11, 0, 0.0), (-0.11, 0, -0.42), "hips"),
    "shin.L": ((-0.11, 0, -0.42), (-0.11, 0, -0.82), "thigh.L"),
    "thigh.R": ((0.11, 0, 0.0), (0.11, 0, -0.42), "hips"),
    "shin.R": ((0.11, 0, -0.42), (0.11, 0, -0.82), "thigh.R"),
}

FACES = {
    #            brow_ang brow_z  eye_open pupil   mouth_w mouth_h  smile  teeth
    "neutral":  (0,      0.0,    1.0,     (0, 0), 0.10,   0.025,   0.0,   False),
    "scream":   (-28,    -0.012, 1.25,    (0, 0), 0.15,   0.13,    -0.2,  True),
    "angry":    (-24,    -0.01,  0.8,     (0, 0), 0.12,   0.03,    -0.6,  False),
    "smirk":    (12,     0.006,  0.75,    (0.01, 0), 0.11, 0.025,  0.7,   False),
    "shock":    (18,     0.025,  1.35,    (0, 0), 0.08,   0.09,    0.0,   False),
    "calm":     (8,      0.004,  0.55,    (0, 0), 0.10,   0.02,    0.9,   False),
    "sneeze":   (20,     0.02,   0.0,     (0, 0), 0.12,   0.07,    0.0,   False),
    "doh":      (25,     0.02,   0.0,     (0, 0), 0.12,   0.05,    -0.5,  False),
}


class Character:
    def __init__(self, name: str, look: Look, coll=None):
        self.name, self.look, self.coll = name, look, coll
        arm_data = bpy.data.armatures.new(name + "_rig")
        self.rig = bpy.data.objects.new(name + "_rig", arm_data)
        (coll or bpy.context.scene.collection).objects.link(self.rig)
        self._build_bones()
        self.parts: dict[str, bpy.types.Object] = {}
        self._build_body()
        self._build_face()

    # -- rig -------------------------------------------------------------
    def _build_bones(self):
        bpy.context.view_layer.objects.active = self.rig
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        self.rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        eb = self.rig.data.edit_bones
        for n, (h, t, par) in BONES.items():
            b = eb.new(n)
            b.head, b.tail = Vector(h), Vector(t)
            b.roll = 0.0
            if par:
                b.parent = eb[par]
                b.use_connect = False
        bpy.ops.object.mode_set(mode="OBJECT")
        for pb in self.rig.pose.bones:
            pb.rotation_mode = "XYZ"

    def _attach(self, name: str, mesh, bone: str):
        o = obj(f"{self.name}_{name}", mesh, coll=self.coll)
        o.parent = self.rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        b = self.rig.data.bones[bone]
        o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
        self.parts[name] = o
        return o

    # -- body ------------------------------------------------------------
    def _build_body(self):
        L = self.look
        skin = mats.flat(f"skin_{L.skin}", L.skin, rough=0.7)
        shirt = mats.flat(f"cloth_{L.shirt}", L.shirt, rough=0.9)
        sleeve = mats.flat(f"cloth_{L.sleeve or L.shirt}", L.sleeve or L.shirt, rough=0.9)
        trou = mats.flat(f"cloth_{L.trousers}", L.trousers, rough=0.9)
        shoe = mats.flat("shoe", "#2C2733", rough=0.8)
        k = L.big
        mb = MeshBuilder(); mb.box((0, 0, 0.06), (0.36 * k, 0.24, 0.2), trou, bevel=0.03)
        self._attach("hips", mb.to_mesh(f"{self.name}_hips"), "hips")
        mb = MeshBuilder(); mb.box((0, 0, 0.34), (0.46 * k, 0.28 * (0.9 + 0.1 * k), 0.46), shirt, bevel=0.06, taper=(1.08, 1.0))
        mb.box((0, 0, 0.6), (0.11, 0.11, 0.1), skin)  # neck
        self._attach("torso", mb.to_mesh(f"{self.name}_torso"), "spine")
        for side, sx in (("L", -1), ("R", 1)):
            mb = MeshBuilder(); mb.box((sx * 0.26, 0, 0.36), (0.13, 0.13, 0.3), sleeve, bevel=0.03)
            self._attach(f"uarm.{side}", mb.to_mesh(f"{self.name}_uarm{side}"), f"upper_arm.{side}")
            mb = MeshBuilder(); mb.box((sx * 0.275, 0, 0.1), (0.11, 0.11, 0.24), sleeve if L.sleeve else skin, bevel=0.025)
            mb.box((sx * 0.28, 0, -0.07), (0.12, 0.11, 0.11), skin, bevel=0.03)  # fist
            self._attach(f"farm.{side}", mb.to_mesh(f"{self.name}_farm{side}"), f"forearm.{side}")
            mb = MeshBuilder(); mb.box((sx * 0.11, 0, -0.2), (0.16, 0.17, 0.42), trou, bevel=0.03)
            self._attach(f"thigh.{side}", mb.to_mesh(f"{self.name}_thigh{side}"), f"thigh.{side}")
            mb = MeshBuilder(); mb.box((sx * 0.11, 0, -0.62), (0.14, 0.15, 0.4), trou, bevel=0.03)
            mb.box((sx * 0.11, 0.06, -0.8), (0.15, 0.27, 0.08), shoe, bevel=0.02)
            self._attach(f"shin.{side}", mb.to_mesh(f"{self.name}_shin{side}"), f"shin.{side}")

    # -- face ------------------------------------------------------------
    def _build_face(self):
        L = self.look
        h = L.head
        skin = mats.flat(f"skin_{L.skin}", L.skin, rough=0.7)
        hair = mats.flat(f"hair_{L.hair}", L.hair, rough=0.9)
        white = mats.flat("eye_white", "#F7F4EE", rough=0.4)
        black = mats.flat("pupil", "#17141C", rough=0.3)
        mouth = mats.flat("mouth", "#5A1E2A", rough=0.8)
        teeth = mats.flat("teeth", "#F5F1E6", rough=0.4)
        hz = 0.8  # head centre height
        fy = 0.155 * h  # face front (local +Y is forward for the character)
        mb = MeshBuilder()
        mb.box((0, 0, hz), (0.34 * h, 0.31 * h, 0.34 * h), skin, bevel=0.045)
        mb.box((0, fy + 0.02, hz - 0.01), (0.07, 0.05, 0.08), skin, bevel=0.015)  # nose
        for sx in (-1, 1):
            mb.box((sx * 0.175 * h, 0, hz), (0.04, 0.08, 0.1), skin, bevel=0.01)  # ears
        st = L.hair_style
        if st in ("short", "messy", "slick", "bun"):
            mb.box((0, -0.02, hz + 0.15 * h), (0.36 * h, 0.34 * h, 0.09), hair, bevel=0.03)
            mb.box((0, -0.16 * h, hz + 0.04), (0.36 * h, 0.06, 0.24 * h), hair, bevel=0.02)
            for sx in (-1, 1):
                mb.box((sx * 0.172 * h, -0.04, hz + 0.08), (0.03, 0.2 * h, 0.14), hair)
        if st == "messy":
            for i, (x, y) in enumerate(((-0.08, 0.06), (0.05, 0.1), (0.1, -0.05), (-0.03, -0.08))):
                mb.box((x * h, y * h, hz + 0.21 * h), (0.09, 0.09, 0.08), hair, rot=(0.3 * i, 0.4, 0.2 * i))
        if st == "slick":
            mb.box((0, 0.06, hz + 0.2 * h), (0.3 * h, 0.2 * h, 0.05), hair, rot=(0.25, 0, 0))
        if st == "bun":
            mb.blob((0, -0.1 * h, hz + 0.24 * h), 0.09, hair, subdiv=1)
        if st == "cap" or L.cap:
            capm = mats.flat(f"cap_{L.cap}", L.cap or "#444")
            mb.box((0, -0.01, hz + 0.16 * h), (0.37 * h, 0.35 * h, 0.12), capm, bevel=0.03)
            mb.box((0, fy + 0.07, hz + 0.12 * h), (0.3 * h, 0.16, 0.025), capm)
        if L.beard:
            mb.box((0, fy - 0.03, hz - 0.12 * h), (0.3 * h, 0.06, 0.12), hair, bevel=0.02)
        if L.glasses or L.shades:
            fr = mats.flat("frames", "#2A2633", rough=0.4)
            lens = mats.flat("shades", "#1A1820", rough=0.1, spec=0.9) if L.shades else None
            for sx in (-1, 1):
                if lens:
                    mb.box((sx * 0.07 * h, fy + 0.035, hz + 0.03), (0.11, 0.02, 0.07), lens)
                else:
                    for dz, w_, hh in ((0.045, 0.11, 0.015), (-0.01, 0.11, 0.015)):
                        mb.box((sx * 0.07 * h, fy + 0.035, hz + 0.017 + dz - 0.02), (w_, 0.015, hh), fr)
            mb.box((0, fy + 0.035, hz + 0.04), (0.06, 0.015, 0.015), fr)
        self._attach("head", mb.to_mesh(f"{self.name}_head"), "head")
        # movable face features (separate objects, re-posed by set_face)
        self.face = {}
        for sx, side in ((-1, "L"), (1, "R")):
            mb = MeshBuilder(); mb.box((0, 0, 0), (0.07, 0.02, 0.07), white)
            e = self._attach(f"eye.{side}", mb.to_mesh(f"{self.name}_eye{side}"), "head")
            e.location = (sx * 0.07 * h, fy + 0.005, hz + 0.03)
            mb = MeshBuilder(); mb.box((0, 0, 0), (0.035, 0.02, 0.04), black)
            p = self._attach(f"pupil.{side}", mb.to_mesh(f"{self.name}_pup{side}"), "head")
            p.location = (sx * 0.07 * h, fy + 0.012, hz + 0.03)
            mb = MeshBuilder(); mb.box((0, 0, 0), (0.09, 0.025, 0.022), hair)
            b = self._attach(f"brow.{side}", mb.to_mesh(f"{self.name}_brow{side}"), "head")
            b.location = (sx * 0.075 * h, fy + 0.012, hz + 0.09)
            self.face[f"eye.{side}"], self.face[f"pupil.{side}"], self.face[f"brow.{side}"] = e, p, b
        mb = MeshBuilder(); mb.box((0, 0, 0), (1.0, 0.02, 1.0), mouth)
        m = self._attach("mouth", mb.to_mesh(f"{self.name}_mouth"), "head")
        m.location = (0, fy + 0.004, hz - 0.085)
        mb = MeshBuilder(); mb.box((0, 0, 0), (1.0, 0.022, 0.25), teeth)
        t = self._attach("teeth", mb.to_mesh(f"{self.name}_teeth"), "head")
        mb = MeshBuilder()
        for sx in (-1, 1):
            mb.box((sx * 0.5, 0, 0), (0.25, 0.02, 0.35), mouth)
        c = self._attach("corners", mb.to_mesh(f"{self.name}_corners"), "head")
        self.face.update({"mouth": m, "teeth": t, "corners": c})
        self.h, self.fy, self.hz = h, fy, hz
        self.set_face(FACES["neutral"])

    def set_face(self, f, look=(0.0, 0.0)):
        brow_ang, brow_z, eye_open, pupil, mw, mh, smile, teeth = f
        h, fy, hz = self.h, self.fy, self.hz
        for sx, side in ((-1, "L"), (1, "R")):
            b = self.face[f"brow.{side}"]
            b.location = (sx * 0.075 * h, fy + 0.012, hz + 0.095 + brow_z)
            b.rotation_euler = (0, math.radians(brow_ang) * sx, 0)
            e = self.face[f"eye.{side}"]
            e.scale = (1, 1, max(eye_open, 0.08))
            p = self.face[f"pupil.{side}"]
            p.location = (sx * 0.07 * h + pupil[0] + look[0], fy + 0.012, hz + 0.03 + pupil[1] + look[1])
            p.scale = (1, 1, max(min(eye_open, 1.0), 0.0) + 1e-3)
            p.hide_render = eye_open < 0.15
        m = self.face["mouth"]
        m.scale = (mw * h, 1, mh)
        m.location = (0, fy + 0.004, hz - 0.085 - mh * 0.35)
        t = self.face["teeth"]
        t.scale = (mw * h * 0.85, 1, mh)
        t.location = (0, fy + 0.008, hz - 0.085 - mh * 0.35 + mh * 0.38)
        t.hide_render = not teeth
        c = self.face["corners"]
        c.scale = (mw * h * 1.05, 1, 0.03)
        c.location = (0, fy + 0.006, hz - 0.085 + 0.012 * smile)
        c.rotation_euler = (0, 0, 0)
        c.hide_render = abs(smile) < 0.3

    def pose(self, rots: dict, face=None, look=(0.0, 0.0)):
        for pb in self.rig.pose.bones:
            r = rots.get(pb.name, (0, 0, 0))
            pb.rotation_euler = tuple(math.radians(a) for a in r)
        if face is not None:
            self.set_face(face, look)

    def place(self, parent, loc, rot=(0, 0, 0), scale=1.0):
        self.rig.parent = parent
        self.rig.location = loc
        self.rig.rotation_euler = rot
        self.rig.scale = (scale, scale, scale)


# Handy poses -----------------------------------------------------------
SEATED = {"thigh.L": (85, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-80, 0, 0), "shin.R": (-80, 0, 0)}


def driving(grip=1.0, lean=0.0):
    """Hands on a wheel in front of the chest."""
    d = dict(SEATED)
    d.update({"spine": (-lean, 0, 0), "upper_arm.L": (55 * grip, 0, 12), "upper_arm.R": (55 * grip, 0, -12),
              "forearm.L": (40, 0, -20), "forearm.R": (40, 0, 20)})
    return d
