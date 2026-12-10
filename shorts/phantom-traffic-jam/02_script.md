# Stage 2: Script, camera path and fact-check

Status: **waiting for your edits**

Changes from Stage 1:

- **Hook:** now your #2, **Bleeped Rage** (Dave screaming at his wheel).
- **The sneeze:** moved inside the story. It becomes the answer to the mystery: we rewind and find Kev sneezing.
- **Loop:** the video ends back on Dave mid-scream, which loops into frame 1.

Length: **about 66 s**. Every time code below is an estimate at a natural narration pace. The real audio's word timings replace them automatically (see "Re-timing").

## Cast

| Character | Vehicle | Job in the story |
|---|---|---|
| **Dave** | royal-blue pickup | The hook. Stuck, screaming "#@%!" (bleeped) |
| **Kev** | orange hatchback | The cause. One sneeze, half a second on the brakes |
| **Chad** | white sports car, silly spoiler | Wrong #1: tailgater |
| **Mo** | purple van | Wrong #2: lane-hopper |
| **Nana Joy** | cream camper van, mint stripe | The fix: big gap, keeps rolling |

Background traffic uses muted dusty pastels. UI colour code: 🔴 wrong · 🟢 right · 🔵 info · 🟡 warning.

---

## 1. Narration, ready to paste into ElevenLabs (`eleven_v4`)

`eleven_v4` exists and supports these tags. Numbers are left as written ("22", "40%"), as the model guide recommends.

```
[deadpan] There's no accident. [short pause] There NEVER was.
[curious] No crash. No roadworks. And at the front? Nothing. Just open road.
[mischievously] Rewind a few minutes… [short pause] Kev sneezed.
[playful] Half a second on the brakes. That's it.
But the driver behind reacts late… and brakes HARDER.
The next one, harder still.
[excited] In heavy traffic, one tiny tap becomes a WAVE.
[amazed] Every car moves forward… [short pause] but the jam slides BACKWARDS.
[surprised] Japanese scientists tested this: 22 cars, one circle, nothing in the way. [short pause] They STILL jammed.
[sarcastic] Meet Chad. Chad tailgates. Zero gap. So when the wave hits… [pause] [laughs] he slams, and the wave gets BIGGER.
[mischievously] Mo thinks the next lane is faster. He cuts in… and the poor guy behind him slams on.
[sarcastic] Congrats, Mo. You just started a SECOND jam.
[warmly] Now watch Nana Joy. She leaves a BIG gap. The wave arrives… she doesn't stop. She just rolls.
[excited] The wave hits her gap… and dies.
[amazed] Scientists tried this with ONE self-driving car. [short pause] The waves vanished. Fuel use dropped by up to 40%.
[deadpan] So leave a gap… [short pause] or become Dave.
```

About 165 words, which is roughly 66 s at this pace.

### Alternatives

- **Hook line**
  - A: `[deadpan] Nobody crashed. [short pause] Nobody EVER crashed.`
  - B: `[curious] Kilometres of traffic. [short pause] And not one single crash.`
- **Ending line**
  - A: `[mischievously] Next time you're stuck for no reason… [short pause] somebody, somewhere, sneezed.`
  - B: `[deadpan] Be Nana. [short pause] Not Chad. [short pause] Or you'll make another Dave.`

### Voice shortlist (all English library voices in your ElevenLabs workspace)

| Voice | ID | Why |
|---|---|---|
| **Marcus, Bright, Upbeat and Clear** ⭐ default | `y0s2ExEMuum3muUnA6Zd` | Built for Shorts. Bright and punchy |
| Haven Sands | `x8xv0H8Ako6Iw3cKXLoC` | Energetic, with sarcastic flair. Great for the Chad and Mo jokes |
| Hope, upbeat and clear | `tnSpp4vdxKPjI9w0GnoV` | Female, upbeat |
| Archie, English teen youth | `kmSVBPu7loj4ayNinwWM` | Young, British. Suits "motorway" |

---

## 2. Timed script: voice, picture and sound together

| # | Time (s) | Voiceover | On screen (pills / captions) | SFX |
|---|---|---|---|---|
| 1 | 0.0–3.0 | There's no accident. There NEVER was. | Dave mid-scream, speech bubble **"#@%!"** | **BLEEP** (0.0–0.6), car horns |
| 2 | 3.3–7.2 | No crash. No roadworks. And at the front? Nothing. Just open road. | 🟡 **"???"** over the empty front of the jam | whoosh (fly-over), engines idling |
| 3 | 7.5–10.0 | Rewind a few minutes… Kev sneezed. | 🔵 **"◀◀ REWIND"** (VHS style) | tape-rewind warble |
| — | 10.0–10.9 | *(Kev's sneeze)* | 🟡 **"AH-CHOO!"** | big cartoon sneeze, slow-mo whoomp |
| 4 | 11.0–13.4 | Half a second on the brakes. That's it. | 🔵 **"½ SECOND"** | tyre chirp, brake hiss |
| 5 | 13.6–16.4 | But the driver behind reacts late… and brakes HARDER. | red gap bands light up under the cars | harder brake squeal |
| 6 | 16.6–18.0 | The next one, harder still. | 🔴 **"NO GAP = JAM"** | squeal, louder |
| 7 | 18.3–21.2 | In heavy traffic, one tiny tap becomes a WAVE. | 🔴 **"WAVE"** riding the brake lights | rising whoosh |
| 8 | 21.5–25.0 | Every car moves forward… but the jam slides BACKWARDS. | arrows: cars **→** jam **←**, 🔵 **"JAM ◀ ~15 KM/H"** | soft "tick-tick" of brake lights |
| 9 | 25.3–31.0 | Japanese scientists tested this: 22 cars, one circle, nothing in the way. They STILL jammed. | 🔵 **"22 CARS"**, 🔵 **"NOTHING IN THE WAY"**, 🔴 **"JAM!"** | pop, pop, record-scratch on "STILL" |
| 10 | 31.4–38.6 | Meet Chad. Chad tailgates. Zero gap. So when the wave hits… he slams, and the wave gets BIGGER. | 🔴 **"TAILGATER"**, 🔴 **"SLAM!"** (≈35.4) | screech + coffee **SPLASH**, crowd "ooh" |
| 11 | 38.9–44.2 | Mo thinks the next lane is faster. He cuts in… and the poor guy behind him slams on. | 🟡 **"CUT IN!"** | blinker click, swerve, screech, horn |
| 12 | 44.5–48.2 | Congrats, Mo. You just started a SECOND jam. | 🔴 **"2ND JAM"**, then Mo's facepalm as his old lane drives off | facepalm **THWAP**, cars whooshing past |
| 13 | 48.4–53.6 | Now watch Nana Joy. She leaves a BIG gap. The wave arrives… she doesn't stop. She just rolls. | 🟢 **"BIG GAP = FLOW"**, green gap band | calm hum, birds |
| 14 | 53.8–55.8 | The wave hits her gap… and dies. | 🟢 **"WAVE: GONE ✓"** | soft "pff" fizzle, a chime |
| 15 | 56.1–62.4 | Scientists tried this with ONE self-driving car. The waves vanished. Fuel use dropped by up to 40%. | 🔵 **"1 SELF-DRIVING CAR"**, 🟢 **"UP TO 40% LESS FUEL"** | sparkle, music lifts |
| 16 | 62.7–65.8 | So leave a gap… or become Dave. | push into Dave's face, **"#@%!"** | **BLEEP**, which leads straight back to frame 1 |

**Mute test:** each idea also has its own image.

| Idea | What shows it without sound |
|---|---|
| No crash | empty front of the jam + "???" |
| The cause | sneeze + "AH-CHOO!" |
| Amplification | brake lights getting brighter, red bands, "NO GAP = JAM" |
| Backwards wave | the arrows |
| It's real | the circle of cars |
| The two mistakes | the SLAM and CUT IN pills |
| The fix | the green band and "BIG GAP = FLOW" |
| The proof | the 40% pill |

---

## 3. Camera path: one unbroken move

**Pre-production plan:** the whole move is one keyframe track with Bezier ease-in/out on every segment. Low-amplitude noise on location and rotation gives a handheld feel, and the lens is animated too. **The camera never stops.** Its slowest moment is a slow push-in.

**Time-warp trick:** the traffic runs on a real traffic simulation, so a single "scene clock" curve can run it forwards, backwards (the rewind) or in slow motion (the sneeze). The camera itself never cuts.

| Time (s) | Camera | Lens | What we see |
|---|---|---|---|
| 0.0–1.0 | Inside Dave's cab, close on his face, already drifting backwards (frame 1 is mid-action) | 35mm | Dave screaming, veins popping, fists on the wheel, "#@%!" bubble |
| 1.0–3.0 | Pulls back **through the windscreen**, rises and keeps pulling back | 35 → 24 | Dave's blue pickup becomes one dot in a sea of stopped cars and red brake lights to the horizon |
| 3.0–7.2 | Cranes up to ~35 m, tilts forward and **flies along the queue** with a strong ease-in/out (whoosh) | 24 | We pass hundreds of stopped cars and arrive at the front: cars simply pull away into empty road. No crash, no cones |
| 7.2–10.0 | **Rewind:** the scene clock runs backwards and the camera keeps gliding forward down the road | 24 → 35 | Cars reverse, the jam shrinks and slides forward, everything un-jams back to one orange hatchback |
| 10.0–11.0 | Swoops down to Kev's side window. **Speed ramp to ~0.2×** | 50 | The sneeze in slow motion: head whips, squash & stretch, a puff of spray. His foot taps the brake and both brake lights flash |
| 11.0–13.4 | Snaps back to normal speed and **orbits 180°** to behind Kev's car | 50 → 35 | Kev's brake lights fill the frame, then fade as he drives on |
| 13.4–18.0 | **Relay fly-through backwards** at bumper height, from car to car up the queue | 35 | Car 2 dips harder, car 3 nearly stops. Red gap bands flare under each one |
| 18.0–25.0 | **Cranes straight up** into a top-down **tilt-shift miniature** view | 50 → 85 | A red blob of brake lights crawls backwards while the cars stream forwards through it |
| 25.0–31.0 | Still high, **slides sideways** over a car park beside the motorway | 85 | The circle track: 22 tiny cars going round, then a jam forms on its own |
| 31.0–38.6 | **Dives back down** into lane 1, behind Chad's white car glued to a bumper. Small shake on the slam, then eases back | 85 → 35 | Wave arrives, Chad slams: nose dives, coffee in his face. The three cars behind him brake even harder |
| 38.6–48.2 | **Hand-off:** drifts across lanes to ride alongside Mo's purple van, then rises a little | 35 → 28 | Mo swerves into a small gap. The car behind slams on and a new red wave sprouts in that lane. Two waves visible. His old lane flows away: facepalm |
| 48.2–55.8 | Glides upstream at ~8 m, then drops to a low tracking shot beside Nana Joy | 28 → 50 | Long green band ahead of her. The wave arrives, but her brake lights never come on. Behind her, everyone keeps rolling |
| 55.8–62.4 | **Big crane up and arc** back over the circle track | 24 | Lanes flowing below. On the circle, one car with a mint roof sensor smooths everyone out |
| 62.4–65.8 | **Dives** down to Dave's lane (still tailgate-jammed) and **pushes through his windscreen** to frame 1 | 24 → 35 | Dave mid-scream, identical to frame 1, so the video loops seamlessly |

---

## 4. Fact-check list

| # | Claim (where it appears) | Status | Source |
|---|---|---|---|
| 1 | Jams can form with **no bottleneck**. In heavy traffic a tiny fluctuation grows until the flow breaks down (lines 7, 9) | ✅ | Sugiyama et al., "Traffic jams without bottlenecks", *New J. Phys.* 10, 033001 (2008). [IOP](https://iopscience.iop.org/article/10.1088/1367-2630/10/3/033001/pdf), [Semantic Scholar](https://www.semanticscholar.org/paper/Traffic-jams-without-bottlenecks%E2%80%94experimental-for-a-Sugiyama-Fukui/50751265856cdaeb0b755947f23b85f1c7b55f4c) |
| 2 | **Japanese** scientists, **22 cars, one circle** (230 m, asked to hold ~30 km/h), and they still jammed (line 9) | ✅ | Same paper; corresponding author at Nagoya University. Press release: [EurekAlert](https://www.eurekalert.org/news-releases/677375) |
| 3 | Each driver reacts late and brakes harder, so the slowdown grows (lines 5–7) | ✅ (qualitative) | Paper 1 (tiny fluctuations grow). Treiber & Helbing, empirical congested traffic ([arXiv cond-mat/0002177](https://ar5iv.labs.arxiv.org/html/cond-mat/0002177)). No number is claimed |
| 4 | The jam slides **backwards** while cars move forwards, **~15 km/h** (line 8 pill) | ✅ | Treiber & Helbing report isolated stop-and-go waves moving upstream at about 15 km/h ([arXiv cond-mat/0002177](https://ar5iv.labs.arxiv.org/html/cond-mat/0002177)). A 2025 review gives 10–20 km/h ([arXiv 2504.11372](https://arxiv.org/pdf/2504.11372)). The pill says "~15" |
| 5 | Cutting into a small gap forces the car behind to brake and can **start a new wave** (lines 11–12) | ✅ | Ahn & Cassidy (2007), "Freeway traffic oscillations and vehicle lane-change maneuvers", observed oscillations forming when drivers squeezed into neighbouring lanes ([TRID](https://trid.trb.org/view/820158), [Berkeley ITS](https://its.berkeley.edu/publications/freeway-traffic-oscillations-and-vehicle-lane-change-maneuvers)) |
| 6 | Leaving a big gap and rolling instead of stopping can **absorb** a wave (lines 13–14) | ✅ | Known as "jam-absorption driving". Review: [arXiv 2504.11372](https://arxiv.org/pdf/2504.11372) |
| 7 | **One self-driving car** among ~20 human drivers on a ring track made the waves vanish, and **fuel use fell by up to 40%** (line 15) | ✅ with caveat | Stern et al., "Dissipation of stop-and-go waves via control of autonomous vehicles: Field experiments", *Transportation Research Part C* 89: 205–221 (2018). [arXiv 1705.01693](https://arxiv.org/abs/1705.01693); [Univ. of Illinois news](https://cee.illinois.edu/news/experiments-show-few-self-driving-cars-can-dramatically-improve-traffic-flow). **Caveat:** "up to" is the best case versus waves being present, measured on a test track in Tucson, not on a real motorway. The script says "up to" and doesn't claim it for motorways |
| 8 | Tailgating is officially discouraged: keep at least a **2-second gap** (not narrated; for the caption or pinned comment) | ✅ | UK Highway Code, rule 126 ([theorytest.org.uk](https://theorytest.org.uk/hwc/highway-code/rule-126.html)); [National Highways](https://nationalhighways.co.uk/road-safety/tailgating/) |

**Deliberately not claimed:**

- **"The next lane only looks faster."** It's disputed ([Redelmeier & Tibshirani 1999](https://sciencedaily.com/releases/1999/08/990830184718.htm) vs [Bostrom](https://plus.maths.org/content/cars-next-lane-really-do-go-faster)). Mo only *thinks* it's faster.
- **"2 km", "20 minutes" or any reaction-time number.** These aren't stated as facts. "A few minutes" in line 3 is story time and is physically plausible: a ~1 km jam front at ~15 km/h takes about 4 minutes.

---

## 5. Re-timing to your audio

- **Each line has an ID (1–16)** and each animation event is anchored to a word.

  | Event | Anchor word |
  |---|---|
  | Sneeze | end of "sneezed" |
  | SLAM | the `[pause]` after "hits…" |
  | Facepalm | end of "jam" in line 12 |

- **When you send a new audio file**, I run forced alignment against the script text to get every word's timestamp. ElevenLabs' alignment endpoint is reachable from here; a local aligner is the backup. The camera keyframes, the scene clock, the caption pops and the pills then all move to the new timings, with no hand re-keying.

---

## 6. Render test results (this cloud container, 4 CPU cores, no GPU)

- **EEVEE works.** Blender 5.3.1 runs as a Python module here, and EEVEE renders through Mesa's software OpenGL. A test scene with 120 cars, 150 trees, soft sun shadows and a dusk sky:

  | Resolution | Samples | Time per frame |
  |---|---|---|
  | 540×960 | 16 | ≈5–7 s |
  | 1080×1920 | 32 | ≈22 s |

- **Fog:** Blender 5's world-volume fog blacked out the sky in this setup. I'll use classic N64-style **distance fog in the materials** instead, which is cheaper and more on-style. Bloom will come from the compositor.

- **Estimates for the real scene** (characters, more props; to be re-measured in Stage 3):

  | Render | Frames | Estimate |
  |---|---|---|
  | Stage 4 preview (540×960, 15 fps, 66 s) | ~990 | **≈2–3 hours** |
  | Stage 5 final (1080×1920, 30 fps) | ~1,980 | **≈12–20 hours** at 32 samples, roughly half at 16 samples |

  I'll confirm before starting either. Renders are written frame by frame and can resume if interrupted.
