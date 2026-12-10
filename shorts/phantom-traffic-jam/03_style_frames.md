# Stage 3: Style frames

Status: **waiting for your OK on the look**

Three stills at final quality (1080×1920, EEVEE, 32 samples), with the overlays as they will appear in the video:

| Frame | File | Moment in the video | Narration over it |
|---|---|---|---|
| Hook | `style_frames/hook.png` | 0:00, the first frame (and the last frame of the loop) | "There's no accident." |
| Mechanism | `style_frames/mechanism.png` | ~0:23, top-down over the jam | "…but the jam slides BACKWARDS." |
| Fix | `style_frames/fix.png` | ~0:52, Nana absorbing the wave | "She just rolls." |

Everything in the frames is the real scene, not a mock-up. The cars are where the traffic simulation puts them at that moment: the jam in the mechanism frame is the one Kev's sneeze created, and Nana's gap in the fix frame is her real gap (59 m) at that time.

---

## What to look at

- **Hook.**
  - Dave is screaming (`#@%!` in a comic bubble, so nothing needs a bleep).
  - The camera sits just outside his windscreen. This is the start of the pull-back: it rises over the cab and reveals the jam.
  - Stopped cars with their headlights on queue beside and behind him.
- **Mechanism.**
  - A tilt-shift drone view of the jam, with red brake lights packed together.
  - Blue arrow = cars move forward. Yellow arrow = the jam moves backward at about 15 km/h.
- **Fix.**
  - Nana's camper rolls with a glowing green gap in front of her, and you can see her through the windscreen.
  - In the video, the camera then rises to show the whole gap and the braking car ahead.

---

## Look decisions (change any of them)

- **Palette:**
  - Dusk sky from `#B9A2C4` down to `#E8B4A6`.
  - Asphalt `#4A4458`.
  - Low sun from behind-left, soft shadows, bloom on lights, and peach distance fog that also fades the mountains.
- **Retro touch:**
  - Light ordered dither (56 levels) over the whole frame.
  - Flat-shaded, chunky bevelled boxes everywhere.
  - No textures, so nothing looks smeared.
- **Driving side:** keep-left (UK-style, right-hand drive), to match the Highway Code 2-second rule cited in the script. Say if you'd rather have keep-right; it's one switch.
- **Colour code for pills and arrows**, kept the same for the whole video:

  | Colour | Meaning | Examples |
  |---|---|---|
  | Red | wrong | "NO GAP = JAM" for Chad and Mo |
  | Green | right | "BIG GAP = FLOW" |
  | Blue | info | "CARS" |
  | Yellow | warning | "JAM ~15 KM/H" |

- **Captions:**
  - Montserrat Black, white with a dark outline.
  - Always on one line at 70% of the frame height, clear of the bottom 20% (app buttons and caption bar) and the top 12%.
  - In the video they pop in 1–2 words at a time.
- **Cast colours:**

  | Character | Vehicle |
  |---|---|
  | Kev | orange hatchback |
  | Dave | blue pickup |
  | Chad | white sports car |
  | Mo | purple van |
  | Nana | cream camper with a mint stripe |

  Background cars use muted colours so the cast pops.

---

## Narration status

ElevenLabs couldn't generate the voice: the account has 12 credits left and the script needs about 1,200, so nothing was charged. As agreed, I made a **placeholder voice** with an open-source TTS, Festival, using the `cmu_us_slt_arctic_hts` voice:

- `audio/narration.wav` is 66.9 s.
- `audio/words.json` holds every word's timing.

The placeholder sounds robotic. It's only there to time the animation. When you have the real ElevenLabs file, drop it in and the whole video re-times itself, as Stage 2 §5 describes. The script text to paste into ElevenLabs is `script.txt`, or §1 of `02_script.md`.

---

## Render times measured on this machine (4 CPU cores, no GPU)

Seconds per frame, after the first frame (shader compile adds ~10 s once):

| Shot type | 540×960, 12 samples (preview) | 1080×1920, 16 samples | 1080×1920, 32 samples |
|---|---|---|---|
| Close-up through glass (hook, fix) | ~16 s | ~33 s | ~47–60 s |
| Wide / drone (mechanism) | ~8–11 s | ~22–25 s | ~42–46 s |

- **Speed fix found in this stage:** halving the shadow-map resolution made close-ups about 2.3× faster, with no visible change (the sun is soft). This is now the kit default.
- **16 vs 32 samples:** 32 is visibly cleaner on close-ups, especially through the glass. 16 is fine for wide shots, where the grain is hidden by distance and the retro dither.

**Estimates for the next stages:**

| Render | Frames | Estimate |
|---|---|---|
| Stage 4 preview (540×960, 15 fps, ~67 s) | ~1,000 | **≈3 hours** |
| Stage 5 final (1080×1920, 30 fps), 32 samples everywhere | ~2,000 | **≈26–30 hours** |
| Stage 5 final, 32 samples on close-ups and 16 on wide shots (recommended) | ~2,000 | **≈18–21 hours** |
| Stage 5 final, 16 samples everywhere | ~2,000 | **≈14–16 hours** (some shimmer through the glass) |

These are higher than the Stage 2 guess of 12–20 hours, because the real scene's close-ups cost more than the test scene did.

**This container is the bottleneck: 4 CPU cores and no GPU.** EEVEE runs on a software renderer here. A run of more than a day in a cloud session is fragile, because the container is reclaimed after inactivity. The same scripts run unchanged on any computer with Blender 5.x and a GPU, where EEVEE is usually a few seconds per frame or less, so about 1–2 hours for the whole final.

I'll confirm before starting the final render. The render script will write frames one by one, so an interrupted render can resume where it stopped.

---

## Files

- `../lowpoly_kit/`: the reusable kit.

  | Module | What it does |
  |---|---|
  | `world.py` | Road, terrain, trees, houses, lamps, power lines, gantries, sky, sun, clouds, birds |
  | `vehicles.py` | 7 car types with wheel spin, brake dive and brake lights |
  | `characters.py` | Code-rigged people with 8 faces |
  | `camera.py` | Eased moves and handheld drift |
  | `captions.py` | Pills, captions, bubbles, arrows, tilt-shift, dither |
  | `traffic.py` | The traffic simulation: Intelligent Driver Model with reaction delay, lane changes and the wave-absorbing driver |
  | `narration.py` | Placeholder TTS and word timings |
  | `mats.py`, `geo.py` | Materials and mesh helpers |

- `scene.py`: this short's world, cast and simulation. Kev sneezes at sim time 20 s, Chad's slam is at 72 s, Mo cuts in at 96 s, and Nana absorbs from about 128 s.
- `style_frames.py`: renders these three stills. Preview with `python style_frames.py --preview`; `--samples N` overrides the sample count.
- `style_frames/contact_sheet.png`: the three frames side by side.
