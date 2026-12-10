# Stage 4: Preview render

Status: **waiting for your notes**

- **File:** `renders/phantom_traffic_jam_preview.mp4`
- **Format:** 540×960, 15 fps, **74.8 s**, 8 samples, with **your ElevenLabs narration** and the full sound design.
- **Earlier version:** v1, with the robotic placeholder voice (~67 s), is in the git history, commit `27b75f8`.
- **Loop:** it's one unbroken camera move. The last frame flows straight into the first, so it loops seamlessly.

The preview is for timing, story, camera and readability. It isn't for final image quality, which comes in Stage 5 (1080×1920, 30 fps, about 3× the samples). Low sample counts make the glass and the glowing gap bands grainier here.

---

## What to look at (and the mute test)

Watch it once with sound and once on mute. Each idea should still land with no audio:

| Time | Beat | What carries it with no sound |
|---|---|---|
| 0:00 | Hook: Dave screaming, "no accident" | `#@%!` bubble, camera pulls back over a huge queue |
| 0:03 | "At the front? Nothing." | fly over the queue to the jam front, cars pulling away into open road, **???** |
| 0:09 | Rewind | VHS "◀◀ REWIND", traffic runs backwards and the jam un-jams |
| 0:11 | Kev sneezes | slow-motion sneeze through his windscreen, spray, **AH-CHOO!**, **½ SECOND** |
| 0:15 | It grows | speed tags over each car behind: −7 → −18 → −29 → −45 → −55 km/h → **STOP**, red gap bands, **NO GAP = JAM** |
| 0:24 | A wave | **WAVE** riding the brake lights |
| 0:25 | Backwards | tilt-shift drone view, blue **CARS** arrow forward, yellow **JAM ~15 KM/H** arrow backward |
| 0:29 | The circle | 22 cars, nothing in the way, they still jam: **22 CARS**, **NOTHING IN THE WAY**, **JAM!** |
| 0:36 | Chad | tailgating with a red band, **TAILGATER**; the wave hits, **SLAM!**, coffee in his face |
| 0:45 | Mo | indicator blinking, he cuts in, **CUT IN!**; the poor guy slams (slow motion); facepalm; **2ND JAM** |
| 0:54 | Nana | long green band, **BIG GAP = FLOW**; her brake lights never come on; **WAVE: GONE** |
| 1:04 | The proof | the same circle with one self-driving car (mint roof sensor): **1 SELF-DRIVING CAR**, waves smooth out, **UP TO 40% LESS FUEL** |
| 1:11 | Loop | dive back down to Dave mid-scream, which is frame 1 again |

---

## How the shot is built (so you know what's easy to change)

### Narration drives everything

Every beat is tied to a word in `audio/words.json`. Examples:

| Beat | Anchor word |
|---|---|
| The sneeze | "sneezed" |
| Chad's slam | "slams" |
| The facepalm | "Congrats" |
| The self-driving car switching on | "ONE" |

A new voice file re-times the camera, the traffic, the acting, the captions, the pills and the sound effects automatically.

### One scene clock

The traffic is a real simulation. A single curve maps video time to simulation time:

| Video | Story time | Feel |
|---|---|---|
| 0:00–0:09 | now (sim 186 s →) | real time |
| 0:09–0:11 | rewinds 174 s | tape-stop, then fast rewind |
| 0:11–0:15 | the sneeze and the ½-second brake tap | slow motion (~0.3×) |
| 0:15–0:24 | the wave growing car by car | ~1–1.6× |
| 0:24–0:29 | from above | ~4× fast-forward |
| 0:42 | Chad's slam | real time |
| 0:47–0:49 | the cut-in and the slam behind it | slow motion (~0.4×) |
| 0:54–1:03 | Nana absorbing the wave | ~2× |
| 1:04–1:11 | while we're over the circle track | time-lapse back to "now" |

### The camera

- One spline through 45 keys. Its velocity never reaches zero, so the camera never stops.
- Keys can ride a moving car. Each key follows its car only while the story time is near its own moment, so rewinds and time-lapses never yank the camera.
- Handheld drift is loop-safe.
- There's a small camera kick on the two slams.

### Sound

Everything is synthesized in code (`lowpoly_kit/sfx.py`), so there are no samples and nothing copyrighted:

- **Effects:** bleeps, horns, whooshes, the tape rewind, the sneeze, tyre squeals, brake hiss, the coffee splash, a crowd "ooh", the indicator, the facepalm thwap, birds, a fizzle, chimes and a sparkle.
- **Music:** a lo-fi bed that ducks under the voice. It shifts from pad to groove to tense (Chad and Mo), back to pad (Nana), then a lift (the proof).
- **Loudness:** the mix is at -14 LUFS.

---

## Changes from the Stage 2 plan (all to keep the physics honest)

- **Mo's cut-in**
  - **Problem:** in the first sim run, Mo changed lanes while already stopped, so the car behind him "teleported" to a stop.
  - **Fix:** the sim now runs twice and picks a real moment when Mo is still rolling (~19 km/h) and there's a 22 m gap. The car behind brakes hard, and four cars in that lane stop: a genuine second jam.
- **Facepalm**
  - **Problem:** in the simulation, Mo's old lane doesn't drive off.
  - **Fix:** he glances back at the chaos he caused and facepalms on "Congrats, Mo".
- **Circle track**
  - **Retuned:**
    - 22 cars on 230 m.
    - Free flow at about 20 km/h.
    - A stop-and-go jam forms by itself about 15 s after one tiny tap, as in Sugiyama et al.
  - **Self-driving car:** it cruises at a slowly averaged speed with a big cushion, like the controller in Stern et al. 2018. The waves die out.
  - **Moved:** the car park now sits beside the jam, so the camera reaches it with a short glide instead of a fast swing.
- **Speed tags:** I added these during the relay ("−29 km/h" … "STOP"). They make "each driver brakes harder" readable on mute, which brake lights alone didn't.

---

## Your ElevenLabs narration and re-timing

Your take (72.8 s) is in. `python retime.py <take>` did the following:

1. **Lead-in:** added 0.35 s of silence at the start, so the opening bleep (Dave's `#@%!`) plays before "There's".
2. **Alignment:** aligned every word to the script with the local forced aligner (`lowpoly_kit/align.py`). Two improvements were needed for a different voice:
   - It now shrinks the long holds in the placeholder reference before aligning.
   - It removes a consistent ~0.13 s early bias and snaps line openings to real speech onsets.
   - **Check:** all 16 line starts and ends land within 150 ms of the real pauses in your recording, most within 100 ms.
3. **Hand fixes:** two places where your take ad-libs were checked against the waveform and fixed in `audio/align_fixes.json`:

   | Spot | What the take does | Original error |
   |---|---|---|
   | "he slams" | comes after the `[laughs]` | 0.3 s |
   | "Congraats, Mo." | stretches the word | 0.5 s |

4. **Holds:** inserted two short silences, as the placeholder had, so the jokes have room. Each goes at the quietest point right after the word:

   | Where | Added | What plays in it |
   |---|---|---|
   | after "Kev sneezed." | 0.7 s | the slow-motion AH-CHOO |
   | after "Congrats, Mo." | 0.6 s | the facepalm THWAP |

5. **Result:** the video is now **74.8 s**, still inside the 45–75 s target. The sound mix was rebuilt to the new timing.

Then three camera hand-offs that became too fast at this pacing were smoothed:

- **Chad → Mo:** now a rising fly-back along the growing queue, with a whoosh.
- **Mo → Nana:** a high glide that starts over the second jam.
- **Circle track → Dave:** gets a high waypoint and more time.

After checking the finished render, one beat was re-shot. Your take stretches "Congraaats… Mo.", so the camera had already left Mo when his facepalm landed. It now stays on him from "Congrats" through the THWAP and its hold, then rises to the second jam. A new `ease` option on camera keys (`lowpoly_kit/timeline.py`) slows the camera through a key without stopping it. Only the 134 frames around that beat (0:48–0:57) were re-rendered.

## Render stats (this machine: 4 CPU cores, no GPU)

- **Preview v2 (this one):** 1,122 frames at 8 samples, three render workers. Total time: **about 2 h 25 min**, plus 18 min to re-render the 134 frames around the facepalm.
- **Preview v1:**
  - 1,008 frames.
  - Two render workers in parallel.
  - About 12 s per frame on close-ups and less on wide shots.
  - Total time: **about 2 h 55 min**, with 2–3 workers in parallel (5–9 frames a minute). The first 330 frames used 12 samples and the rest 8, to finish closer to the 3-hour estimate.
- **Crashes:** the software renderer crashes now and then (a Mesa/llvmpipe segfault). The driver script (`run_render.sh`) restarts it, and only the frame in flight is lost.
- **Final (Stage 5) estimate:** 2,244 frames at 1080×1920 (74.8 s at 30 fps), about 20–24 hours on this machine. As noted in Stage 3, a computer with a GPU would do it in roughly 1–2 hours with the same scripts.

---

## Files

| Path | What |
|---|---|
| `shot.py` | The whole shot: narration anchors, scene clock, camera keys, gap-band rules |
| `acting.py` | Performances and props (sneeze spray, coffee, indicator) |
| `compose.py` | Overlays: captions (1–2 words, emphasis in yellow), pills, bubbles, speed tags, arrows, VHS, tilt-shift, dither |
| `mix.py` | Sound design and mix → `audio/mix.wav` |
| `render.py`, `run_render.sh` | Resumable, crash-proof frame renderer |
| `retime.py` | Swap in a new narration take and re-time everything |
| `../lowpoly_kit/timeline.py` | Reusable: time warp, never-stopping camera spline, loop-safe noise |
| `../lowpoly_kit/sfx.py` | Reusable: the procedural sound library |
