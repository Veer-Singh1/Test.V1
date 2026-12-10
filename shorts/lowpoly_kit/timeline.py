"""Generic timeline helpers: time-warp curves, a never-stopping camera spline whose
keys can ride moving objects, loop-safe oscillators.

Everything is a function of video time `v` (seconds), so any frame can be rendered
on its own, in any order, and a new narration file re-times the whole video.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from mathutils import Vector


# --------------------------------------------------------------------- time warp
class Warp:
    """Monotone-per-segment cubic (Fritsch-Carlson) through (x, y) points.

    Used for the scene clock: video time -> simulation time. Flat spots become
    smooth stops; a local maximum is a smooth "tape stop" before a rewind.
    `slope0` / `slope1` pin the end slopes (e.g. 1.0 for real-time at a loop point).
    """

    def __init__(self, pts, slope0=None, slope1=None):
        pts = sorted(pts)
        self.x = np.array([p[0] for p in pts], float)
        self.y = np.array([p[1] for p in pts], float)
        h = np.diff(self.x)
        d = np.diff(self.y) / h
        m = np.zeros_like(self.x)
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, 0.5 * (d[:-1] + d[1:]), 0.0)
        m[0] = d[0] if slope0 is None else slope0
        m[-1] = d[-1] if slope1 is None else slope1
        for k in range(len(d)):  # Fritsch-Carlson limiter keeps each segment monotone
            if d[k] == 0:
                m[k] = m[k + 1] = 0.0
                continue
            a, b = m[k] / d[k], m[k + 1] / d[k]
            if a < 0:
                m[k] = 0.0
            if b < 0:
                m[k + 1] = 0.0
            r = a * a + b * b
            if r > 9:
                tau = 3 / math.sqrt(r)
                m[k], m[k + 1] = tau * a * d[k], tau * b * d[k]
        self.m = m

    def __call__(self, x):
        x = float(x)
        if x <= self.x[0]:
            return self.y[0] + self.m[0] * (x - self.x[0])
        if x >= self.x[-1]:
            return self.y[-1] + self.m[-1] * (x - self.x[-1])
        k = int(np.searchsorted(self.x, x) - 1)
        h = self.x[k + 1] - self.x[k]
        u = (x - self.x[k]) / h
        h00, h10, h01, h11 = 2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u, -2 * u**3 + 3 * u**2, u**3 - u**2
        return h00 * self.y[k] + h10 * h * self.m[k] + h01 * self.y[k + 1] + h11 * h * self.m[k + 1]

    def rate(self, x, dx=1e-3):
        return (self(x + dx) - self(x - dx)) / (2 * dx)


# --------------------------------------------------------------------- camera
@dataclass
class Key:
    """One camera key. eye/tgt are callables returning world points *now*, so a key can
    ride a moving car; the spline is rebuilt from the current anchor positions each frame."""
    v: float
    eye: Callable[[], Vector]
    tgt: Callable[[], Vector]
    lens: float = 35.0
    roll: float = 0.0          # degrees
    shake: float = 0.03        # handheld amplitude (metres at the eye)
    note: str = ""
    ease: float = 1.0          # <1 slows the camera through this key (it still never stops)


def _hermite(p0, p1, m0, m1, u, h):
    h00, h10, h01, h11 = 2 * u**3 - 3 * u**2 + 1, u**3 - 2 * u**2 + u, -2 * u**3 + 3 * u**2, u**3 - u**2
    return h00 * p0 + h10 * h * m0 + h01 * p1 + h11 * h * m1


class CameraPath:
    """Cardinal spline in time through the keys (velocity never zero at keys: the camera
    never stops). `loop=True` makes the first and last key share their tangent, so the
    last frame flows into the first."""

    def __init__(self, keys: list[Key], loop=True, tension=0.85):
        self.keys = sorted(keys, key=lambda k: k.v)
        self.loop, self.tension = loop, tension
        self.T = self.keys[-1].v - self.keys[0].v

    def _nb(self, i):
        """Key index i (may be out of range when looping) -> (key, time offset)."""
        n = len(self.keys)
        if 0 <= i < n:
            return self.keys[i], 0.0
        if not self.loop:
            return self.keys[min(max(i, 0), n - 1)], 0.0
        if i < 0:  # keys[-1] == keys[0], so step over the duplicate
            return self.keys[n - 1 + i], -self.T
        return self.keys[i - n + 1], self.T

    def segment(self, v):
        ks = self.keys
        if v <= ks[0].v:
            return 0, 0.0
        if v >= ks[-1].v:
            return len(ks) - 2, 1.0
        k = max(i for i in range(len(ks) - 1) if ks[i].v <= v)
        return k, (v - ks[k].v) / (ks[k + 1].v - ks[k].v)

    def __call__(self, v):
        k, u = self.segment(v)
        idx = [k - 1, k, k + 1, k + 2]
        if self.loop and k == 0:
            idx[0] = -1
        if self.loop and k + 2 >= len(self.keys):
            idx[3] = len(self.keys)
        nb = [self._nb(i) for i in idx]
        tv = [key.v + off for key, off in nb]
        h = tv[2] - tv[1]
        e1, e2 = nb[1][0].ease, nb[2][0].ease
        out = {}
        for name in ("eye", "tgt"):
            P = [Vector(getattr(key, name)()) for key, _ in nb]
            m1 = (P[2] - P[0]) / (tv[2] - tv[0]) * self.tension * e1
            m2 = (P[3] - P[1]) / (tv[3] - tv[1]) * self.tension * e2
            out[name] = _hermite(P[1], P[2], m1, m2, u, h)
        for name in ("lens", "roll", "shake"):
            P = [getattr(key, name) for key, _ in nb]
            m1 = (P[2] - P[0]) / (tv[2] - tv[0]) * self.tension
            m2 = (P[3] - P[1]) / (tv[3] - tv[1]) * self.tension
            out[name] = float(_hermite(P[1], P[2], m1, m2, u, h))
        out["key"] = self.keys[k].note
        return out


# --------------------------------------------------------------------- loop-safe motion
def loop_osc(v, hz, period, phase=0.0):
    """sin() whose frequency is snapped to a whole number of cycles per `period`,
    so anything driven by it is identical on the first and last frame of a loop."""
    n = max(1, round(hz * period))
    return math.sin(2 * math.pi * n * v / period + phase)


def loop_noise(v, period, base_hz=0.35, seed=0, octaves=3):
    """Smooth, deterministic, loop-safe noise in [-1, 1] (sum of snapped sines)."""
    rng = np.random.default_rng(seed)
    acc, norm = 0.0, 0.0
    for o in range(octaves):
        hz = base_hz * (1.9 ** o) * rng.uniform(0.8, 1.25)
        amp = 0.55 ** o
        acc += amp * loop_osc(v, hz, period, rng.uniform(0, 6.283))
        norm += amp
    return acc / norm


def handheld(v, period, amp_loc, amp_rot, seed=3):
    loc = Vector([loop_noise(v, period, 0.22, seed + j) for j in range(3)]) * amp_loc
    rot = Vector([loop_noise(v, period, 0.3, seed + 10 + j) for j in range(3)]) * amp_rot
    return loc, rot


def impulse(v, t0, dur=0.45, amp=1.0, hz=11.0):
    """Decaying shake after an event at t0 (camera hit, slam)."""
    x = v - t0
    if x < 0 or x > dur:
        return 0.0
    return amp * math.exp(-5.5 * x / dur) * math.sin(2 * math.pi * hz * x)


def smooth01(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def window(v, a, b, ramp=0.25):
    """1 inside [a, b], easing in/out over `ramp` seconds."""
    return smooth01((v - a) / ramp + 1) * smooth01((b - v) / ramp + 1) if ramp > 0 else float(a <= v <= b)
