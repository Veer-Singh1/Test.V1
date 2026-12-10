"""Procedural sound design: every effect and the music bed are synthesised here
(no samples, nothing copyrighted). 48 kHz mono float arrays in [-1, 1].

    tr = Track(duration); tr.add(whoosh(0.8), at=3.2, db=-12); tr.write("sfx.wav")
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

SR = 48000
RNG = np.random.default_rng(11)


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def db(x):
    return 10 ** (x / 20)


def env_adsr(n, a=0.005, d=0.05, s=0.7, r=0.1, dur=None):
    dur = dur if dur is not None else n / SR
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-6), np.where(t < a + d, 1 - (1 - s) * (t - a) / max(d, 1e-6), s))
    rel = np.clip((dur - t) / max(r, 1e-6), 0, 1)
    return e * rel


def onepole_lp(x, fc):
    """One-pole low-pass; fc may be an array (time-varying cutoff, Hz)."""
    fc = np.broadcast_to(np.asarray(fc, float), x.shape)
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def bandpass(x, lo, hi):
    """FFT brick-ish band-pass with soft edges (static)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3 + 1e-9), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def resonator(x, f0, q=8.0):
    """Two-pole resonant band-pass (formants, bodies)."""
    w = 2 * np.pi * f0 / SR
    r = math.exp(-w / (2 * q))
    b1, b2 = 2 * r * math.cos(w), -r * r
    y = np.zeros_like(x)
    y1 = y2 = 0.0
    g = (1 - r)
    for i in range(len(x)):
        y0 = g * x[i] + b1 * y1 + b2 * y2
        y[i] = y0
        y2, y1 = y1, y0
    return y


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-9
    return x / m * peak


def noise(dur):
    return RNG.uniform(-1, 1, int(dur * SR))


def saw(freq, dur):
    ph = np.cumsum(np.broadcast_to(freq, (int(dur * SR),)) / SR)
    return 2 * (ph % 1.0) - 1


def sine(freq, dur):
    ph = np.cumsum(np.broadcast_to(freq, (int(dur * SR),)) / SR)
    return np.sin(2 * np.pi * ph)


# ------------------------------------------------------------------ effects
def bleep(dur=0.55, f=1000.0):
    x = sine(f, dur) * env_adsr(int(dur * SR), 0.004, 0.0, 1.0, 0.01, dur)
    return 0.8 * x


def whoosh(dur=0.9, lo=300, hi=3500, peak_at=0.6):
    n = int(dur * SR)
    t = np.arange(n) / n
    shape = np.where(t < peak_at, (t / peak_at) ** 2, ((1 - t) / (1 - peak_at)) ** 1.6)
    fc = lo + (hi - lo) * shape
    x = onepole_lp(onepole_lp(noise(dur), fc), fc * 1.4)
    return norm(x * shape, 0.8)


def tape_rewind(dur=2.2):
    t = _t(dur)
    f = 900 + 500 * np.sin(2 * np.pi * 3.1 * t) + 1400 * t / dur
    x = 0.45 * saw(f, dur) + 0.3 * saw(f * 1.5, dur) + 0.4 * onepole_lp(noise(dur), 4000)
    x = onepole_lp(x, 5000)
    am = 0.6 + 0.4 * np.sin(2 * np.pi * 11 * t)
    fade = np.clip(t / 0.08, 0, 1) * np.clip((dur - t) / 0.15, 0, 1)
    return norm(x * am * fade, 0.7)


def sneeze():
    # "ah-" (rising nasal vowel) then "CHOO" (noise burst + 'oo' body)
    d1, d2 = 0.45, 0.55
    t1 = _t(d1)
    f1 = 180 + 160 * (t1 / d1) ** 2
    ah = saw(f1, d1)
    ah = resonator(ah, 750, 5) + 0.6 * resonator(ah, 1200, 6)
    ah *= np.clip(t1 / 0.08, 0, 1) * (0.4 + 0.6 * t1 / d1)
    t2 = _t(d2)
    burst = bandpass(noise(d2), 1800, 7000) * np.exp(-t2 * 7)
    oo = resonator(saw(230 - 60 * t2 / d2, d2), 320, 6) * np.exp(-t2 * 5)
    choo = 1.2 * burst + 0.9 * oo
    return norm(np.concatenate([norm(ah, 0.45), np.zeros(int(0.03 * SR)), norm(choo, 1.0)]), 0.9)


def squeal(dur=0.8, f=1700.0, hard=1.0):
    t = _t(dur)
    vib = 1 + 0.02 * np.sin(2 * np.pi * 23 * t) + 0.01 * RNG.normal(0, 1, len(t)).cumsum() / np.sqrt(len(t))
    x = sum(a * sine(f * h * vib, dur) for a, h in ((1, 1), (0.5, 1.98), (0.3, 3.03)))
    x += 0.5 * bandpass(noise(dur), 1200, 5000)
    e = np.clip(t / 0.03, 0, 1) * np.clip((dur - t) / (0.25 * dur), 0, 1) ** 1.5
    return norm(x * e, 0.7 * hard)


def brake_hiss(dur=0.6):
    t = _t(dur)
    x = bandpass(noise(dur), 3000, 12000) * np.exp(-t * 4)
    return norm(x, 0.5)


def horn(dur=0.5, f=392.0):
    t = _t(dur)
    sq = np.sign(sine(f, dur)) + 0.8 * np.sign(sine(f * 1.26, dur))
    x = onepole_lp(sq, 2500) * np.clip(t / 0.02, 0, 1) * np.clip((dur - t) / 0.04, 0, 1)
    return norm(x, 0.6)


def pop(f=900.0):
    d = 0.09
    t = _t(d)
    x = sine(f * (1 - 0.5 * t / d), d) * np.exp(-t * 45)
    return norm(x, 0.8)


def record_scratch(dur=0.35):
    t = _t(dur)
    f = 700 * (1 + 2.2 * np.sin(np.pi * t / dur)) * (1 - 0.6 * t / dur)
    x = 0.6 * saw(f, dur) + bandpass(noise(dur), 600, 4000)
    x = onepole_lp(x, 3500) * np.clip((dur - t) / 0.05, 0, 1)
    return norm(x, 0.7)


def splash(dur=0.7):
    t = _t(dur)
    x = onepole_lp(noise(dur), 2200) * np.exp(-t * 6)
    for _ in range(14):  # droplets
        at = RNG.uniform(0.05, dur * 0.8)
        d = 0.04
        i = int(at * SR)
        blip = sine(RNG.uniform(900, 2400) * (1 + 3 * _t(d)), d) * np.exp(-_t(d) * 80)
        x[i:i + len(blip)] += 0.4 * blip[: len(x) - i]
    return norm(x, 0.8)


def impact(dur=0.5):
    t = _t(dur)
    x = sine(70 * np.exp(-t * 6) + 40, dur) * np.exp(-t * 8) + 0.4 * onepole_lp(noise(dur), 900) * np.exp(-t * 14)
    return norm(x, 0.9)


def thwap():
    d = 0.25
    t = _t(d)
    x = 0.9 * bandpass(noise(d), 800, 6000) * np.exp(-t * 40) + sine(140 * np.exp(-t * 10), d) * np.exp(-t * 18)
    return norm(x, 0.9)


def click(f=2400.0):
    d = 0.012
    return norm(sine(f, d) * np.exp(-_t(d) * 500), 0.6)


def ooh(dur=1.4):
    t = _t(dur)
    x = np.zeros(len(t))
    for k in range(7):
        f = RNG.uniform(150, 320) * (1 + 0.06 * np.sin(2 * np.pi * RNG.uniform(3, 6) * t)) * (1 - 0.08 * t / dur)
        v = saw(f, dur)
        x += resonator(v, 330, 4) + 0.5 * resonator(v, 800, 5)
    e = np.clip(t / 0.25, 0, 1) * np.clip((dur - t) / 0.5, 0, 1)
    return norm(x * e, 0.6)


def fizzle(dur=0.6):
    t = _t(dur)
    x = onepole_lp(noise(dur), 6000 * np.exp(-t * 5) + 200) * np.exp(-t * 4)
    return norm(x, 0.6)


def chime(f=1320.0, dur=1.6):
    t = _t(dur)
    x = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dcy) for a, r, dcy in
            ((1, 1, 2.5), (0.5, 2.76, 4), (0.3, 5.4, 6), (0.2, 8.93, 9)))
    return norm(x * np.clip(t / 0.003, 0, 1), 0.6)


def sparkle(dur=1.0):
    x = np.zeros(int(dur * SR))
    for _ in range(18):
        at = RNG.uniform(0, dur * 0.85)
        b = chime(RNG.uniform(1800, 4200), 0.25) * 0.5
        i = int(at * SR)
        x[i:i + len(b)] += b[: len(x) - i]
    return norm(x, 0.5)


def bird(dur=0.35):
    t = _t(dur)
    f = 2600 + 900 * np.sin(2 * np.pi * 9 * t) + 500 * t / dur
    return norm(sine(f, dur) * np.sin(np.pi * t / dur) ** 2, 0.4)


def engine_idle(dur, f=32.0):
    t = _t(dur)
    x = onepole_lp(noise(dur), 160) * (0.6 + 0.4 * np.sin(2 * np.pi * f * t)) + 0.2 * np.sin(2 * np.pi * f * 2 * t)
    return norm(onepole_lp(x, 300), 0.5)


def road_bed(dur):
    """Distant motorway rumble / wind."""
    return norm(onepole_lp(onepole_lp(noise(dur), 220), 500), 0.4)


# ------------------------------------------------------------------ music bed
def _ep_note(f, dur, vel=1.0):
    """Soft electric-piano-ish note (FM sine with decaying index)."""
    t = _t(dur)
    idx = 1.4 * np.exp(-t * 6)
    mod = np.sin(2 * np.pi * f * t)
    x = np.sin(2 * np.pi * f * t + idx * mod) * np.exp(-t * 1.8)
    return vel * x * np.clip(t / 0.004, 0, 1) * np.clip((dur - t) / 0.08, 0, 1)


def _kick():
    d = 0.35
    t = _t(d)
    return np.sin(2 * np.pi * (45 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9)


def _snare():
    d = 0.22
    t = _t(d)
    return 0.6 * bandpass(noise(d), 1200, 8000) * np.exp(-t * 18) + 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25)


def _hat(open_=False):
    d = 0.18 if open_ else 0.05
    t = _t(d)
    return bandpass(noise(d), 7000, 16000) * np.exp(-t * (14 if open_ else 70))


def music(dur, bpm=96, sections=None):
    """Lo-fi bed. sections: list of (t_start, level 0..1, 'mode') where mode is
    'pad' (chords only), 'groove' (+bass/drums), 'tense' (minor, ticking), 'lift' (+open hats, higher voicing)."""
    sections = sections or [(0.0, 1.0, "groove")]
    out = np.zeros(int(dur * SR) + SR)
    beat = 60 / bpm
    # I - vi - IV - V-ish in F, jazzy sevenths; tense swaps to a minor loop
    prog = {"maj": [(65.41, [0, 4, 7, 11]), (55.0, [0, 3, 7, 10]), (58.27, [0, 4, 7, 11]), (49.0, [0, 4, 7, 10])],
            "min": [(55.0, [0, 3, 7, 10]), (58.27, [0, 4, 7, 11]), (49.0, [0, 3, 7, 10]), (51.91, [0, 4, 7, 10])]}

    def mode_at(t):
        cur = sections[0]
        for s in sections:
            if t >= s[0]:
                cur = s
        return cur
    bar = 4 * beat
    nbars = int(dur / bar) + 1
    for b in range(nbars):
        t0 = b * bar
        _, lvl, mode = mode_at(t0)
        if lvl <= 0:
            continue
        root, ivs = prog["min" if mode == "tense" else "maj"][b % 4]
        up = 2.0 if mode == "lift" else 1.0
        for hit in (0, 1.5, 2.5) if mode != "pad" else (0,):
            st = t0 + hit * beat
            for iv in ivs:
                f = root * 4 * up * 2 ** (iv / 12)
                n = _ep_note(f, bar - hit * beat if mode == "pad" else 1.4 * beat, 0.16 * lvl)
                i = int(st * SR)
                out[i:i + len(n)] += n[: len(out) - i]
        if mode in ("groove", "tense", "lift"):
            for k, (bt, f) in enumerate(((0, root), (1.5, root), (2, root * 1.5), (3, root * 2 ** (10 / 12)))):
                st = t0 + bt * beat
                n = np.tanh(2 * _ep_note(f * 2, 0.9 * beat, 0.5 * lvl))
                i = int(st * SR)
                out[i:i + len(n)] += n[: len(out) - i]
            for bt in range(8):
                st = t0 + bt * beat / 2
                i = int(st * SR)
                parts = []
                if bt in (0, 5):
                    parts.append(0.55 * _kick())
                if bt in (2, 6):
                    parts.append(0.35 * _snare())
                parts.append((0.10 if mode != "lift" else 0.14) * _hat(open_=(mode == "lift" and bt % 2 == 1)))
                if mode == "tense":
                    parts.append(0.12 * np.concatenate([click(3200), np.zeros(10)]))
                for p_ in parts:
                    out[i:i + len(p_)] += lvl * p_[: len(out) - i]
    crackle = np.zeros_like(out)
    idx = RNG.integers(0, len(out), int(dur * 25))
    crackle[idx] = RNG.uniform(-0.15, 0.15, len(idx))
    out += onepole_lp(crackle, 3000) * 0.5
    return out[: int(dur * SR)]


# ------------------------------------------------------------------ mixing
class Track:
    def __init__(self, dur):
        self.x = np.zeros(int(dur * SR) + 1)

    def add(self, sig, at, gain_db=0.0, pan=None):
        i = int(round(at * SR))
        if i >= len(self.x):
            return
        if i < 0:
            sig, i = sig[-i:], 0
        n = min(len(sig), len(self.x) - i)
        self.x[i:i + n] += db(gain_db) * sig[:n]


def envelope(x, attack=0.05, release=0.35, win=0.02):
    """RMS envelope (for side-chain ducking)."""
    w = int(win * SR)
    r = np.sqrt(np.convolve(x ** 2, np.ones(w) / w, mode="same"))
    out = np.empty_like(r)
    acc = 0.0
    a, b = 1 - math.exp(-1 / (attack * SR)), 1 - math.exp(-1 / (release * SR))
    for i in range(0, len(r)):
        c = a if r[i] > acc else b
        acc += c * (r[i] - acc)
        out[i] = acc
    return out


def duck(bed, key, depth_db=-9.0, thresh=0.02):
    e = envelope(key)
    g = np.where(e > thresh, db(depth_db), 1.0)
    g = onepole_lp(g.astype(float), 6.0)
    return bed * g


def read_wav(path):
    with wave.open(str(path)) as w:
        sr, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    if sr != SR:
        a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
    return a


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
