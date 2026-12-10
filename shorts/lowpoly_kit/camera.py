"""Camera helpers: one camera for the whole shot, aimed with look-at targets,
animated lens, DOF, eased keyframe paths and low-amplitude handheld drift."""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector

from .geo import look_at_rot


def make_camera(name="ShotCam", lens=35.0, clip_end=6000.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "AUTO"
    cd.sensor_width = 36.0
    cd.clip_start, cd.clip_end = 0.05, clip_end
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def aim(cam, loc, target, lens=None, roll=0.0, focus=None, fstop=None):
    cam.location = Vector(loc)
    cam.rotation_euler = look_at_rot(loc, target, roll)
    if lens:
        cam.data.lens = lens
    dof = cam.data.dof
    if fstop:
        dof.use_dof = True
        dof.aperture_fstop = fstop
        dof.focus_distance = focus if focus else (Vector(target) - Vector(loc)).length
    else:
        dof.use_dof = False


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ease_in_out(x, p=2.2):
    """Symmetric ease (Bezier-like) with adjustable sharpness."""
    x = np.clip(x, 0, 1)
    return np.where(x < 0.5, 0.5 * (2 * x) ** p, 1 - 0.5 * (2 * (1 - x)) ** p)


def handheld(t, amp_loc=0.012, amp_rot=0.0025, seed=3):
    """Deterministic low-frequency drift (sum of incommensurate sines)."""
    rng = np.random.default_rng(seed)
    fr = rng.uniform(0.15, 0.6, (6, 3)); ph = rng.uniform(0, 6.28, (6, 3))
    loc = sum(np.sin(2 * np.pi * fr[k, 0] * t + ph[k, 0]) for k in range(3)) / 3
    lv = Vector([sum(math.sin(2 * math.pi * fr[k, j] * t + ph[k, j]) for k in range(3)) / 3 for j in range(3)])
    rv = Vector([sum(math.sin(2 * math.pi * fr[k + 3, j] * t + ph[k + 3, j]) for k in range(3)) / 3 for j in range(3)])
    return lv * amp_loc, rv * amp_rot
