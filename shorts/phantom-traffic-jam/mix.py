"""Sound design + mix: narration, synthesised SFX on story beats, a lo-fi bed ducked
under the voice. Every cue time comes from the narration anchors / scene clock.

    python mix.py   ->  audio/sfx.wav, audio/music.wav, audio/mix.wav (-14 LUFS)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

import bpy  # noqa: E402,F401  (provides mathutils)
import acting  # noqa: E402
import scene as S  # noqa: E402
import shot as SH  # noqa: E402
from lowpoly_kit import sfx  # noqa: E402

sc = S.Scene()
sh = SH.Shot(sc)
A, T = sh.A, sh.T
t_mo = sc.sim.t_mo


def v_of_t(target, lo, hi):
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sh.clock(mid) < target else (lo, mid)
    return (lo + hi) / 2


V_SNAP = v_of_t(acting.SNEEZE_SNAP, A["sneezed"], A["half"] + 0.5)
V_BRAKE = v_of_t(S.T_SNEEZE, A["sneezed"], A["thats"])
V_CHAD = v_of_t(acting.CHAD_SLAM, A["hits"], A["bigger_end"])
V_BLINK0 = v_of_t(t_mo - 3.6, A["bigger"], A["cuts"] + 0.5)
V_BLINK1 = v_of_t(t_mo + 1.0, A["cuts"], A["congrats"])
F = sh.kev_followers

fx = sfx.Track(T)
amb = sfx.Track(T)
# ---- 1 hook: bleep over the scream (also closes the loop), horns, idling engines
for at in (0.0, T - 0.49):
    fx.add(sfx.bleep(0.49), at, -8)
for at, f in ((0.45, 392), (1.35, 349), (2.2, 440), (T - 0.9, 392)):
    fx.add(sfx.horn(0.45, f), at, -17)
amb.add(sfx.engine_idle(7.5), 0.0, -16)
amb.add(sfx.engine_idle(4.0), T - 4.0, -16)
amb.add(sfx.road_bed(T), 0.0, -24)
# ---- 2 fly-over to the empty front
fx.add(sfx.whoosh(1.3, 250, 3000, 0.55), 2.5, -13)
fx.add(sfx.whoosh(1.0, 300, 2500, 0.5), 4.4, -17)
# ---- 3 rewind, sneeze, brake tap
fx.add(sfx.tape_rewind(A["sneezed"] - A["rewind"] + 0.1), A["rewind"] - 0.05, -14)
fx.add(sfx.sneeze(), V_SNAP - 0.48, -7)
fx.add(sfx.impact(0.6), V_SNAP, -15)
fx.add(sfx.squeal(0.3, 1900, 0.45), V_BRAKE, -18)
fx.add(sfx.brake_hiss(0.5), V_BRAKE + 0.1, -20)
# ---- 5-7 the wave grows: each brake harder and louder
fx.add(sfx.squeal(0.45, 1750, 0.6), A["harder1"] - 0.1, -17)
fx.add(sfx.squeal(0.6, 1650, 0.8), A["harder2"] - 0.1, -14)
fx.add(sfx.whoosh(1.4, 200, 4000, 0.85), A["tap"] - 0.6, -15)
fx.add(sfx.squeal(0.9, 1550, 1.0), A["wave"] - 0.15, -11)
# ---- 8 brake-light ticks from above
k = A["every"]
while k < A["japanese"] - 0.3:
    fx.add(sfx.click(1800), k, -24)
    k += 0.3
# ---- 9 the circle experiment
fx.add(sfx.whoosh(1.2, 250, 2200, 0.5), A["japanese"] - 0.9, -18)
fx.add(sfx.pop(900), A["cars22"], -12)
fx.add(sfx.pop(1100), A["nothing2"], -12)
fx.add(sfx.record_scratch(), A["still"] - 0.05, -10)
# ---- 10 Chad's slam
fx.add(sfx.squeal(1.0, 1600, 1.0), V_CHAD - 0.05, -9)
fx.add(sfx.impact(0.5), V_CHAD + 0.05, -12)
fx.add(sfx.splash(0.8), V_CHAD + 0.25, -9)
fx.add(sfx.ooh(1.5), V_CHAD + 0.5, -15)
fx.add(sfx.squeal(0.7, 1500, 0.9), A["bigger"] - 0.1, -14)
fx.add(sfx.whoosh(1.3, 250, 3200, 0.5), A["bigger_end"] - 0.3, -14)   # swoop back to Mo
# ---- 11-12 Mo
k = V_BLINK0
while k < V_BLINK1:
    fx.add(sfx.click(2600), k, -16)
    fx.add(sfx.click(2000), k + 0.31, -16)
    k += 0.625
fx.add(sfx.squeal(0.5, 1800, 0.7), A["cuts"] + 0.1, -16)
fx.add(sfx.squeal(1.0, 1650, 1.0), A["slams_on"] - 0.12, -9)
fx.add(sfx.horn(0.8, 330), A["slams_on"] + 0.5, -13)
fx.add(sfx.thwap(), A["mo12_end"] + 0.1, -6)
fx.add(sfx.whoosh(0.8, 400, 2600, 0.4), A["second"] - 0.4, -18)
# ---- 13-14 Nana: birds, the wave fizzles
for at in (A["now"] + 0.4, A["big"] + 0.2, A["rolls"] - 0.2, A["dies"] + 0.6):
    fx.add(sfx.bird(0.3), at, -20)
    fx.add(sfx.bird(0.25), at + 0.35, -22)
fx.add(sfx.fizzle(0.7), A["dies"] - 0.05, -13)
fx.add(sfx.chime(1320), A["dies"] + 0.25, -14)
# ---- 15 the self-driving car
fx.add(sfx.sparkle(1.2), A["one"], -15)
fx.add(sfx.chime(1760, 1.2), A["vanished"] + 0.2, -17)
fx.add(sfx.chime(1980, 1.4), A["forty"] - 0.1, -14)
# ---- 16 dive back to Dave
fx.add(sfx.whoosh(1.4, 250, 3500, 0.75), A["gap16"] - 0.6, -13)

bed = sfx.music(T, bpm=96, sections=[
    (0.0, 0.0, "pad"), (A["no2"] - 0.1, 0.7, "pad"), (A["half"] - 0.2, 1.0, "groove"), (A["meet"] - 0.2, 1.0, "tense"),
    (A["now"] - 0.2, 0.85, "pad"), (A["scientists"] - 0.2, 1.0, "lift"), (A["so"], 0.5, "pad")])
vo = sfx.read_wav(HERE / "audio" / "narration.wav")
n = len(fx.x)
vo = vo[:n] if len(vo) >= n else np.pad(vo, (0, n - len(vo)))
bed = bed[:n] if len(bed) >= n else np.pad(bed, (0, n - len(bed)))
bed = sfx.duck(bed, vo, depth_db=-8.0)
ts = np.arange(n) / sfx.SR
fade = np.clip(ts / 0.05, 0, 1) * np.clip((T - ts) / 0.4, 0, 1)
mix = 1.0 * vo + sfx.db(-15) * bed * fade + fx.x + amb.x
sfx.write_wav(HERE / "audio" / "sfx.wav", fx.x * 0.5)
sfx.write_wav(HERE / "audio" / "music.wav", bed * 0.5)
raw = HERE / "audio" / "mix_raw.wav"
sfx.write_wav(raw, mix / max(1.0, float(abs(mix).max())) * 0.95)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000", "-ac", "1", str(HERE / "audio" / "mix.wav")], check=True)
print(f"mix: {T:.2f}s  snap={V_SNAP:.2f} chad={V_CHAD:.2f} blink={V_BLINK0:.2f}-{V_BLINK1:.2f}")
