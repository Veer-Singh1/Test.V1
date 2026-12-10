"""Render the continuous shot frame by frame (raw 3D, no overlays).

Resumable: frames that already exist are skipped, so a crash or a reclaimed machine
only costs the frame in flight. Each process renders at most --max frames and exits
(fresh memory); run_render.sh loops until everything is done.

    python render.py --preset preview            # 540x960, 15 fps, 12 samples
    python render.py --preset final              # 1080x1920, 30 fps
    python render.py --preset animatic --step 6  # tiny, every 6th frame: camera check
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

PRESETS = {
    "animatic": dict(res=(270, 480), fps=15, samples=3),
    "preview": dict(res=(540, 960), fps=15, samples=12),
    "final": dict(res=(1080, 1920), fps=30, samples=32),
}

ap = argparse.ArgumentParser()
ap.add_argument("--preset", default="preview", choices=PRESETS)
ap.add_argument("--out", default=None)
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=None)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--max", type=int, default=10**9, help="frames per process before exiting")
ap.add_argument("--samples", type=int, default=None)
ap.add_argument("--wide-samples", type=int, default=None, help="fewer samples when the camera is far away")
args = ap.parse_args([a for a in sys.argv[1:] if a != "--"])
P = PRESETS[args.preset]
OUT = Path(args.out or HERE / "frames" / args.preset / "raw")
OUT.mkdir(parents=True, exist_ok=True)

import bpy  # noqa: E402

import scene as S  # noqa: E402
import shot as SH  # noqa: E402
from lowpoly_kit import camera, world  # noqa: E402

t0 = time.time()
sc = S.Scene()
sh = SH.Shot(sc)
samples = args.samples or P["samples"]
world.setup_render(res=P["res"], samples=samples, fps=P["fps"])
cam = camera.make_camera()
n_frames = int(round(sh.T * P["fps"]))
end = min(args.end or n_frames, n_frames)
todo = [f for f in range(args.start, end, args.step) if not (OUT / f"{f:05d}.png").exists()]
print(f"[render] built in {time.time() - t0:.1f}s; {len(todo)} frames to do of {n_frames} "
      f"({P['res'][0]}x{P['res'][1]}, {P['fps']} fps, {samples} spp)", flush=True)
(OUT.parent / "meta.json").write_text(json.dumps(dict(fps=P["fps"], res=P["res"], frames=n_frames, T=sh.T)))

done = 0
for f in todo:
    if done >= args.max:
        break
    v = f / P["fps"]
    t1 = time.time()
    info = sh.pose(v, cam)
    if args.wide_samples:
        bpy.context.scene.eevee.taa_render_samples = args.wide_samples if info["height"] > 25 else samples
    bpy.context.scene.render.filepath = str(OUT / f"{f:05d}.png")
    bpy.ops.render.render(write_still=True)
    done += 1
    print(f"[frame] {f:05d} v={v:6.2f} t={info['t']:7.2f} {info['key']:<16} {time.time() - t1:5.1f}s", flush=True)
left = len(todo) - done
print(f"[render] process done: {done} frames in {time.time() - t0:.0f}s; {left} left", flush=True)
