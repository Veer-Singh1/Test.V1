"""Overlay pass: word-synced captions, colour-coded pills, bubbles, speed tags, arrows,
VHS rewind, tilt-shift and retro dither on top of the raw 3D frames.

Rebuilds the scene and replays the timeline (no rendering) to know where things are
on screen, so overlays can be changed without re-rendering any 3D.

    python compose.py --preset preview [--clean] [--only 120,300] [--encode]
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

ap = argparse.ArgumentParser()
ap.add_argument("--preset", default="preview")
ap.add_argument("--clean", action="store_true", help="no word captions (for platform auto-captions)")
ap.add_argument("--only", default=None, help="comma list of frame numbers")
ap.add_argument("--encode", action="store_true")
ap.add_argument("--skip-existing", action="store_true", help="only frames whose composite is missing or stale")
ap.add_argument("--audio", default=str(HERE / "audio" / "mix.wav"))
args = ap.parse_args([a for a in sys.argv[1:] if a != "--"])
FR = HERE / "frames" / args.preset
RAW = FR / "raw"
COMP = FR / ("comp_clean" if args.clean else "comp")
COMP.mkdir(parents=True, exist_ok=True)
meta = json.loads((FR / "meta.json").read_text())
FPS, (RW, RH) = meta["fps"], meta["res"]

import bpy  # noqa: E402,F401
from mathutils import Vector  # noqa: E402

import scene as S  # noqa: E402
import shot as SH  # noqa: E402
from lowpoly_kit import camera, captions as cap  # noqa: E402
from lowpoly_kit import timeline as tl  # noqa: E402

sc = S.Scene()
sh = SH.Shot(sc)
cam = camera.make_camera()
A, T = sh.A, sh.T
EMPH = {"NEVER", "HARDER", "WAVE", "BACKWARDS", "STILL", "BIGGER", "SECOND", "BIG", "ONE", "40%"}


# ------------------------------------------------------------------ captions (1-2 words at a time)
def chunks(words):
    out, i = [], 0
    while i < len(words):
        w = words[i]
        grp = [w]
        clean = lambda x: x["word"].strip(".,:?!…")
        if (i + 1 < len(words) and words[i + 1]["line"] == w["line"] and not w["word"][-1] in ".,:?!…"
                and clean(w) not in EMPH and clean(words[i + 1]) not in EMPH
                and words[i + 1]["start"] - w["end"] < 0.2 and len(w["word"]) + len(words[i + 1]["word"]) <= 13):
            grp.append(words[i + 1])
        out.append(grp)
        i += len(grp)
    res = []
    for k, g in enumerate(out):
        start, end = g[0]["start"] - 0.04, g[-1]["end"]
        nxt = out[k + 1][0]["start"] - 0.04 if k + 1 < len(out) else end + 0.6
        text = " ".join(x["word"] for x in g).upper().replace("…", "").rstrip(",.:")
        emph = any(x["word"].strip(".,:?!…") in EMPH for x in g)
        res.append((start, min(nxt, end + 0.45), text, emph))
    return res


CAPS = chunks(sh.words)
CAP_Y = 0.70


def draw_caption(img, v):
    for (a, b, text, emph) in CAPS:
        if a <= v < b:
            s = cap.pop_scale(v - a, 0.2)
            cap.caption(img, text, cy=img.height * CAP_Y, size=96, scale=s, highlight="yellow" if emph else None)
            return


# ------------------------------------------------------------------ projection (no depsgraph needed)
def project(p):
    """World point -> (x, y, in_front) pixel coords for the current camera pose."""
    R = cam.rotation_euler.to_matrix()
    d = R.transposed() @ (Vector(p) - cam.location)
    if d.z >= -0.05:
        return None
    k = cam.data.lens * max(IMG_W, IMG_H) / 36.0
    return IMG_W / 2 + d.x / -d.z * k, IMG_H / 2 - d.y / -d.z * k


def on_screen(xy, margin=0.05):
    return xy is not None and -margin * IMG_W < xy[0] < (1 + margin) * IMG_W and -margin * IMG_H < xy[1] < (1 + margin) * IMG_H


def clampy(y):
    return float(np.clip(y, IMG_H * 0.15, IMG_H * 0.62))  # keep the caption band (0.70) clear


def clampx(x, pad=0.18):
    return float(np.clip(x, IMG_W * pad, IMG_W * (1 - pad)))


def env(v, a, b, pop=0.28, out=0.16):
    """Pop-in at a, quick shrink-out at b."""
    if v < a or v > b:
        return 0.0
    return cap.pop_scale(v - a, pop) * tl.smooth01((b - v) / out)


def carpt(who, local, t):
    return sh.C(who, local)(t)


def v_of_t(t_target, lo, hi):
    """Invert the scene clock on [lo, hi] (monotone there)."""
    for _ in range(50):
        mid = (lo + hi) / 2
        if sh.clock(mid) < t_target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


V_SNAP = v_of_t(19.8, A["sneezed"], A["half"] + 0.5)
SIM = sc.sim
V_EQ = {}


def speed_drop(i, t):
    """Largest speed loss (km/h) of car i since the sneeze."""
    if i not in V_EQ:
        V_EQ[i] = float(SIM.state(19.5)[1][i])
    tt = np.arange(19.6, max(t, 19.7), 0.2)
    vmin = min(float(SIM.state(x)[1][i]) for x in tt)
    return (V_EQ[i] - vmin) * 3.6, float(SIM.state(t)[1][i]) * 3.6


# ------------------------------------------------------------------ VHS rewind look
def vhs(img, v, strength):
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w, _ = a.shape
    sh_px = max(1, int(3 * w / 540 * strength))
    a[:, :, 0] = np.roll(a[:, :, 0], sh_px, axis=1)
    a[:, :, 2] = np.roll(a[:, :, 2], -sh_px, axis=1)
    lines = (np.arange(h) % max(2, int(3 * w / 540)) == 0)[:, None, None]
    a = np.where(lines, a * (1 - 0.18 * strength), a)
    rng = np.random.default_rng(int(v * 100))
    y0 = int((v * 0.9 % 1.0) * h)
    band = slice(y0, min(h, y0 + int(h * 0.04)))
    a[band] = np.roll(a[band], int(rng.integers(8, 24) * w / 540 * strength), axis=1) * 1.08
    a = a * (1 - 0.06 * strength) + 10 * strength
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(out)
    k = w / 1080
    if (v * 2) % 1.0 < 0.7:
        x0, y0 = 70 * k, h * 0.15
        for j in range(2):
            ox = x0 + j * 46 * k
            d.polygon([(ox + 44 * k, y0 - 26 * k), (ox + 44 * k, y0 + 26 * k), (ox, y0)], fill=(255, 255, 255))
        d.text((x0 + 120 * k, y0 - 34 * k), "REWIND", font=cap.font(62 * k), fill=(255, 255, 255))
    return out


# ------------------------------------------------------------------ the cue sheet
def overlay(img, v, info):
    t = info["t"]
    H, Wd = img.height, img.width
    sim = SIM
    # tilt-shift miniature when the camera is high above the road
    ts = tl.smooth01((info["height"] - 45) / 50)
    if ts > 0.02:
        img = cap.tilt_shift(img, focus_y=0.5, band=0.34, radius=9 * ts)
    # VHS rewind
    vh = tl.window(v, A["rewind"] + 0.05, A["sneezed"] - 0.1, 0.25)
    if vh > 0.02:
        img = vhs(img, v, vh)

    # 1/16  Dave's "#@%!" bubble (start of the video and the loop end)
    for a, b in ((-1.0, A["no2"] - 0.1), (A["become"] - 0.1, T + 1.0)):
        if a <= v <= b:
            mouth = project(carpt("dave", sh.seat("dave", (0, 0.18, 0.74)), t))
            s = 1.0 if (v < 0.3 or v > T - 0.3) else env(v, a, b, 0.25, 0.2)
            if mouth and s > 0:
                jit = 3 * math.sin(v * 70) * Wd / 540
                cap.bubble(img, "#@%!", Wd * 0.70 + jit, H * 0.27, tail_to=(mouth[0] + Wd * 0.09, mouth[1]),
                           size=112, scale=s, jitter=jit)
    # 2  the empty front
    cap.pill(img, "???", "yellow", Wd * 0.5, H * 0.2, scale=env(v, A["front"], A["road"] + 0.35), size=80)
    # 3  AH-CHOO!
    s = env(v, V_SNAP - 0.02, V_SNAP + 1.15, 0.2)
    if s:
        head = project(carpt("kev", sh.seat("kev", (0, 0.1, 1.0)), t))
        x, y = (head if head else (Wd * 0.5, H * 0.3))
        cap.pill(img, "AH-CHOO!", "yellow", clampx(x + Wd * 0.12), clampy(y - H * 0.12), scale=s, size=84, rotate=-7)
    # 4  half a second
    cap.pill(img, "½ SECOND", "blue", Wd * 0.5, H * 0.18, scale=env(v, A["half"], A["thats"] + 0.5), size=70)
    # 5-7  speed-drop tags over the cars as the wave grows
    if A["but"] - 0.2 <= v < A["every"]:
        placed = []
        for i in [sim.cast["kev"]] + sh.kev_followers:
            drop, spd = speed_drop(i, t)
            if drop < 2.5:
                continue
            p = project(carpt(i, (0, 0, 2.3), t))
            if not on_screen(p, -0.08):
                continue
            x, y = clampx(p[0], 0.14), clampy(p[1])
            if any(abs(x - px_) < Wd * 0.3 and abs(y - py_) < H * 0.035 for px_, py_ in placed):
                continue
            placed.append((x, y))
            stop = spd < 2.0
            code = "red" if (stop or drop > 30) else ("yellow" if drop > 12 else "blue")
            txt = "STOP" if stop else f"-{drop:.0f} KM/H"
            cap.pill(img, txt, code, x, y, size=50, scale=env(v, A["but"] - 0.2, A["every"]))
    cap.pill(img, "NO GAP = JAM", "red", Wd * 0.5, H * 0.17, scale=env(v, A["next"] - 0.1, A["tap"] - 0.2), size=66)
    s = env(v, A["wave"] - 0.1, A["forward"] - 0.2)
    if s:
        p = project(sh.R(sh.jam_centre(t), 0, 1.5)(t))
        x, y = p if on_screen(p) else (Wd * 0.5, H * 0.3)
        cap.pill(img, "WAVE", "red", clampx(x), clampy(y - H * 0.06), size=78, scale=s, rotate=3 * math.sin(v * 9))
    # 8  cars forward, jam backwards
    if A["forward"] - 0.4 <= v < A["japanese"] - 0.2:
        jc = sh.jam_centre(t)
        P = lambda ds, off: project(sh.R(jc + ds, off, 0.5)(t))
        sa = env(v, A["moves"], A["japanese"] - 0.2)
        sj = env(v, A["jam8"], A["japanese"] - 0.2)
        a0, a1, j0, j1 = P(-14, -9.5), P(34, -9.5), P(34, 7.0), P(-14, 7.0)
        if sa and a0 and a1:
            ex = (a0[0] + (a1[0] - a0[0]) * min(1, sa), a0[1] + (a1[1] - a0[1]) * min(1, sa))
            cap.arrow(img, *a0, *ex, code="blue", width=24)
            cap.pill(img, "CARS", "blue", a1[0], clampy(a1[1] - 0.05 * H), size=54, scale=sa)
        if sj and j0 and j1:
            ex = (j0[0] + (j1[0] - j0[0]) * min(1, sj), j0[1] + (j1[1] - j0[1]) * min(1, sj))
            cap.arrow(img, *j0, *ex, code="yellow", width=24)
            cap.pill(img, "JAM  ~15 KM/H", "yellow", clampx(j1[0] - 0.08 * Wd), clampy(j1[1] + 0.055 * H), size=54, scale=sj)
    # 9  the circle experiment
    cap.pill(img, "22 CARS", "blue", Wd * 0.5, H * 0.16, scale=env(v, A["cars22"], A["still"] - 0.1), size=64)
    cap.pill(img, "NOTHING IN THE WAY", "blue", Wd * 0.5, H * 0.235, scale=env(v, A["nothing2"], A["still"] - 0.1), size=52)
    cap.pill(img, "JAM!", "red", Wd * 0.5, H * 0.2, scale=env(v, A["still"], A["meet"] - 0.05), size=96, rotate=-4)
    # 10  Chad
    s = env(v, A["tailgates"], A["hits"])
    if s:
        p = project(carpt("chad", (0, 0, 1.9), t))
        x, y = p if on_screen(p) else (Wd * 0.5, H * 0.25)
        cap.pill(img, "TAILGATER", "red", clampx(x), clampy(y - H * 0.08), size=60, scale=s)
    cap.pill(img, "SLAM!", "red", Wd * 0.5, H * 0.22, scale=env(v, A["slams"], A["bigger_end"] + 0.2, 0.18), size=110,
             rotate=-8 + 2 * math.sin(v * 30))
    # 11-12  Mo
    s = env(v, A["cuts"], A["slams_on"] + 0.4)
    if s:
        p = project(carpt("mo", (0, 0, 3.0), t))
        x, y = p if on_screen(p) else (Wd * 0.5, H * 0.25)
        cap.pill(img, "CUT IN!", "yellow", clampx(x), clampy(y - H * 0.06), size=70, scale=s, rotate=-5)
    cap.pill(img, "2ND JAM", "red", Wd * 0.5, H * 0.2, scale=env(v, A["second"] - 0.1, A["jam12"] + 0.6), size=86)
    # 13-14  Nana
    cap.pill(img, "BIG GAP = FLOW", "green", Wd * 0.5, H * 0.2, scale=env(v, A["big"], A["hits14"] - 0.2), size=66)
    cap.pill(img, "WAVE: GONE", "green", Wd * 0.5, H * 0.2, scale=env(v, A["dies"] - 0.05, A["scientists"] + 0.5), size=72)
    # 15  the self-driving car
    s = env(v, A["one"], A["vanished"])
    if s:
        rs, _, _, _ = sc.ring_av.state(max(info["t_ring"], 0))
        th = rs[0] / sc.ring_R
        cx, cy = sc.ring_center
        p = project((cx + sc.ring_R * math.cos(th), cy + sc.ring_R * math.sin(th), sc.ring_z + 1.6))
        bx, by = Wd * 0.5, H * 0.18
        if on_screen(p, 0.0):
            cap.arrow(img, bx, by + H * 0.035, p[0], p[1] - H * 0.012, code="blue", width=14)
        cap.pill(img, "1 SELF-DRIVING CAR", "blue", bx, by, size=54, scale=s)
    cap.pill(img, "UP TO 40% LESS FUEL", "green", Wd * 0.5, H * 0.2, scale=env(v, A["fuel"], A["so"] - 0.1), size=58)
    return img


# ------------------------------------------------------------------ main loop
frames = sorted(int(p.stem) for p in RAW.glob("*.png"))
if args.only:
    frames = [int(x) for x in args.only.split(",")]
if args.skip_existing:
    frames = [f for f in frames if not (COMP / f"{f:05d}.png").exists()
              or (COMP / f"{f:05d}.png").stat().st_mtime < (RAW / f"{f:05d}.png").stat().st_mtime]
t0 = time.time()
for n, f in enumerate(frames):
    v = f / FPS
    img = Image.open(RAW / f"{f:05d}.png").convert("RGBA")
    IMG_W, IMG_H = img.size
    info = sh.pose(v, cam)
    img = overlay(img, v, info)
    if not args.clean:
        draw_caption(img, v)
    img = cap.retro_dither(img, levels=56, strength=0.8)
    img.convert("RGB").save(COMP / f"{f:05d}.png")
    if n % 50 == 0:
        print(f"[compose] {n}/{len(frames)} frame {f} ({time.time() - t0:.0f}s)", flush=True)
print(f"[compose] {len(frames)} frames in {time.time() - t0:.0f}s", flush=True)

if args.encode:
    name = f"phantom_traffic_jam_{args.preset}{'_clean' if args.clean else ''}.mp4"
    out = HERE / "renders" / name
    out.parent.mkdir(exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(COMP / "%05d.png")]
    if Path(args.audio).exists():
        cmd += ["-i", args.audio, "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{len(list(COMP.glob('*.png'))) / FPS:.3f}", str(out)]
    subprocess.run(cmd, check=True)
    print(f"[compose] wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")
