"""Phantom Traffic Jam: the one continuous shot.

Everything is a function of video time v and is anchored to narration words
(audio/words.json), so a new voice file re-times the clock, the camera, the acting
and the overlays with no hand re-keying.

    sc = scene.Scene(); shot = Shot(sc); info = shot.pose(v)   # poses world + camera
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from mathutils import Vector

import acting
import scene as S
from lowpoly_kit import timeline as tl
from lowpoly_kit.geo import look_at_rot
from lowpoly_kit.narration import load_timing, word_time

HERE = Path(__file__).resolve().parent


class Shot:
    def __init__(self, sc, audio_dir=HERE / "audio"):
        self.sc = sc
        self.words, self.lines = load_timing(audio_dir)
        self.A = A = self._anchors()
        self.T = A["dave_end"] + 0.55            # loop point: last frame flows into frame 0
        sim = sc.sim
        self.kev_followers = self._followers("kev", S.T_SNEEZE, 6)
        self.poor = self._followers("mo", sim.t_mo + 0.05, 1, lane=2)[0]
        self._tables()
        self.clock = tl.Warp(self._clock_points(), slope0=1.0, slope1=1.0)
        self.ring_h = tl.Warp([(A["japanese"] - 1.2, 0.0), (A["cars22"], 6.0), (A["still"], 18.0),
                               (A["meet"] + 0.5, 23.0)], slope0=1.0, slope1=1.0)
        self.ring_a = tl.Warp([(A["dies"], 22.0), (A["one"], S.RING_AV_FROM), (A["vanished"], 118.0),
                               (A["forty"], 140.0)], slope0=1.0, slope1=1.0)
        self.path = tl.CameraPath(self._bind(self._keys()), loop=True)

    # ------------------------------------------------------------- anchors
    def W(self, line, word, edge="start", nth=0):
        return word_time(self.words, line, word, edge, nth)

    def _anchors(self):
        W = self.W
        return dict(
            accident=W(1, "accident"), no2=W(2, "No"), front=W(2, "front?"), nothing=W(2, "Nothing"), road=W(2, "road", "end"),
            rewind=W(3, "Rewind"), kev=W(3, "Kev"), sneezed=W(3, "sneezed"), sneezed_end=W(3, "sneezed", "end"),
            half=W(4, "Half"), thats=W(4, "That's"), but=W(5, "But"), behind=W(5, "behind"),
            harder1=W(5, "HARDER"), next=W(6, "next"), harder2=W(6, "harder"), tap=W(7, "tap"), wave=W(7, "WAVE"),
            every=W(8, "Every"), moves=W(8, "moves"), jam8=W(8, "jam"), forward=W(8, "forward"), backwards=W(8, "BACKWARDS"),
            japanese=W(9, "Japanese"), cars22=W(9, "22"), nothing2=W(9, "nothing"), still=W(9, "STILL"),
            jammed=W(9, "jammed", "end"), meet=W(10, "Meet"), tailgates=W(10, "tailgates"), zero=W(10, "Zero"),
            hits=W(10, "hits"), slams=W(10, "slams"), bigger=W(10, "BIGGER"), bigger_end=W(10, "BIGGER", "end"),
            mo=W(11, "Mo"), faster=W(11, "faster"), cuts=W(11, "cuts"), poor=W(11, "poor"), slams_on=W(11, "slams"),
            congrats=W(12, "Congrats"), mo12_end=W(12, "Mo.", "end"), second=W(12, "SECOND"), jam12=W(12, "jam", "end"),
            now=W(13, "Now"), nana=W(13, "Nana"), big=W(13, "BIG"), arrives=W(13, "arrives"),
            doesnt=W(13, "doesn't"), rolls=W(13, "rolls"), hits14=W(14, "hits"), dies=W(14, "dies"),
            scientists=W(15, "Scientists"), one=W(15, "ONE"), vanished=W(15, "vanished"), fuel=W(15, "Fuel"),
            forty=W(15, "40%"), so=W(16, "So"), gap16=W(16, "gap"), become=W(16, "become"),
            dave_end=W(16, "Dave", "end"),
        )

    def _followers(self, name, t, n, lane=None):
        sim = self.sc.sim
        s, v, a, ln = sim.state(t)
        i = sim.cast[name]
        l = ln[i] if lane is None else lane
        same = np.where(ln == l)[0]
        d = (s[i] - s[same]) % sim.L
        d[d < 0.1] = 1e9
        return [int(j) for j in same[np.argsort(d)[:n]]]

    # ------------------------------------------------------------- jam tables (smoothed anchors)
    def _tables(self):
        sim = self.sc.sim
        L = sim.L

        def smooth(y, w=9):
            k = np.ones(w) / w
            yp = np.pad(y, (w // 2, w // 2), mode="edge")
            return np.convolve(yp, k, mode="valid")

        # lane-1 jam centre (mechanism shot); before anything stops: the slowest car near the sneeze
        tt = np.arange(20.0, 80.0, 0.25)
        jc = []
        for t in tt:
            s, v, a, ln = sim.state(t)
            l1 = np.where(ln == 1)[0]
            rel = (s[l1] - S.S_SNEEZE + L / 2) % L - L / 2
            near = l1[(rel > -450) & (rel < 80)]
            stopped = near[v[near] < 3]
            if len(stopped) >= 2:
                r = (s[stopped] - S.S_SNEEZE + L / 2) % L - L / 2
                jc.append(S.S_SNEEZE + float(np.median(r)))
            else:
                k = near[np.argmin(v[near])]
                jc.append(S.S_SNEEZE + float((s[k] - S.S_SNEEZE + L / 2) % L - L / 2))
        self._jc_t, self._jc = tt, smooth(np.array(jc), 17)
        # front of the present-day jam (lanes 0/1, ahead of Dave)
        tt = np.arange(176.0, 205.0, 0.25)
        dave = sim.cast["dave"]
        fr = []
        for t in tt:
            s, v, a, ln = sim.state(t)
            m = np.where((ln <= 1) & (v < 3))[0]
            d = (s[m] - s[dave] + L / 2) % L - L / 2
            m = m[(d > -50) & (d < 700)]
            fr.append(s[dave] + float(((s[m] - s[dave] + L / 2) % L - L / 2).max()) if len(m) else s[dave] + 200)
        self._fr_t, self._fr = tt, smooth(np.array(fr), 9)

    def jam_centre(self, t):
        return float(np.interp(t, self._jc_t, self._jc))

    def jam_front(self, t):
        return float(np.interp(t, self._fr_t, self._fr))

    # ------------------------------------------------------------- scene clock (video -> sim seconds)
    def _clock_points(self):
        A, sim = self.A, self.sc.sim
        P = S.T_PRESENT
        t_mo = sim.t_mo
        return [
            (0.0, P),
            (A["rewind"] - 0.3, P + A["rewind"] - 0.3),               # real time over the open road
            (A["rewind"] + 0.1, P + A["rewind"] - 0.05),              # tape stop...
            (A["rewind"] + 0.7, P - 20.0),                            # ...and rewind
            (A["kev"] - 0.15, 70.0),
            (A["sneezed"] + 0.05, 19.0),                              # rewind lands just before the sneeze
            (A["sneezed_end"] + 0.25, 19.5),                          # slow motion (sneeze ~19.8)
            (A["half"] - 0.05, 20.0),                                 # brake tap starts on "Half"
            (A["thats"], 20.55),                                      # ...half a second, stretched
            (A["behind"], 22.0),
            (A["harder1"], 23.2),                                     # follower 1 at its lowest speed
            (A["harder2"], 25.3),                                     # follower 2
            (A["wave"], 31.3),                                        # follower 6 stops: a WAVE
            (A["every"], 33.0),
            (A["backwards"], 47.0),                                   # fast-forward from above
            (A["japanese"], 51.0),
            (A["meet"], 64.0),
            (A["hits"], 69.6),
            (A["slams"], 71.0),                                       # Chad's slam (sim 71.0)
            (A["bigger_end"], 75.0),
            (A["mo"] + 0.6, t_mo - 3.4),                              # hand-off to Mo (time-lapse)
            (A["cuts"], t_mo - 0.8),                                  # swerve starts on "cuts"
            (A["slams_on"], t_mo + 0.25),                             # the poor guy slams (slow motion)
            (A["congrats"], t_mo + 1.7),
            (A["second"], t_mo + 4.9),
            (A["jam12"], t_mo + 6.1),
            (A["nana"], 110.0),
            (A["big"], 115.5),
            (A["arrives"], 118.0),                                    # the wave reaches her lane
            (A["doesnt"], 120.5),
            (A["rolls"], 122.5),
            (A["hits14"], 125.0),
            (A["dies"], 129.0),                                       # leader speeds up again
            (A["one"], 134.0),
            (A["fuel"] + 0.6, P - (self.T - A["fuel"] - 0.6)),       # time-lapse while over the ring
            (self.T, P),                                              # = frame 0 (seamless loop)
        ]

    # ------------------------------------------------------------- anchor helpers
    def _cid(self, who):
        return self.sc.sim.cast[who] if isinstance(who, str) else int(who)

    def C(self, who, local):
        """Car-local offset (x right, y forward, z up) riding car `who`; called with a sim time."""
        def f(t):
            (x, y, z), h = self.sc.car_pose(self._cid(who), t)
            lx, ly, lz = local
            return Vector((x + lx * math.cos(h) - ly * math.sin(h), y + lx * math.sin(h) + ly * math.cos(h), z + lz))
        return f

    def seat(self, name, extra=(0, 0, 0)):
        p = self.sc.people[name].rig.location
        return (p.x + extra[0], p.y + extra[1], p.z + extra[2])

    def R(self, s, off=0.0, z=0.0):
        """Road point; s may be a callable of sim time (rides the jam)."""
        def f(t):
            ss = s(t) if callable(s) else s
            p, _ = self.sc.road.at(np.array([ss]), off)
            return Vector((p[0][0], p[0][1], z))
        return f

    def RG(self, dx, dy, z):
        """Point relative to the circle-track centre."""
        cx, cy = self.sc.ring_center
        return lambda t: Vector((cx + dx, cy + dy, self.sc.ring_z + z))

    # ------------------------------------------------------------- camera keys
    def _keys(self):
        A, K, C, R, RG, seat = self.A, tl.Key, self.C, self.R, self.RG, self.seat
        T = self.T
        f = self.kev_followers
        jc, front = self.jam_centre, self.jam_front
        d_face = seat("dave", (0, 0, 0.76))
        return [
            K(0.0, C("dave", (0.55, 2.95, 2.0)), C("dave", d_face), 28, 0, 0.012, "hook"),
            K(1.15, C("dave", (0.9, 5.4, 2.7)), C("dave", seat("dave", (0, -0.6, 0.7))), 27, 0, 0.02, "pull back"),
            K(2.4, C("dave", (2.4, 13.0, 7.5)), C("dave", (0, -16, 0.5)), 24, -2, 0.05, "rise: the queue"),
            K(3.4, C("dave", (5.0, 24.0, 19.0)), C("dave", (13, 30, 0)), 24, -4, 0.08, "turn over the jam"),
            K(4.8, R(lambda t: front(t) - 110, 3, 30), R(lambda t: front(t) + 15, 0, 0), 24, -2, 0.1, "fly the queue"),
            K(6.5, R(lambda t: front(t) + 50, 2, 24), R(lambda t: front(t) + 190, 0, 0), 24, 0, 0.1, "open road"),
            K(8.1, R(2880, 4, 13), R(2950, 0, 0.6), 30, 0, 0.08, "rewind glide"),
            K(A["sneezed"] + 0.1, C("kev", (3.4, 2.6, 1.6)), C("kev", seat("kev", (0, 0.1, 0.72))), 40, 0, 0.03, "Kev"),
            K(A["half"] - 0.4, C("kev", (1.05, 2.45, 1.38)), C("kev", seat("kev", (0, 0.05, 0.74))), 45, 0, 0.015, "sneeze"),
            K(A["thats"] - 0.6, C("kev", (3.0, -2.6, 1.4)), C("kev", (0.2, -0.6, 0.9)), 42, 0, 0.03, "orbit"),
            K(A["but"] - 0.1, C("kev", (1.3, -7.8, 1.5)), C("kev", (0, -1.0, 0.8)), 35, 0, 0.04, "brake lights"),
            K(A["behind"] + 0.5, C(f[0], (0.9, -7.0, 2.6)), C(f[0], (0, 1.5, 0.7)), 35, 0, 0.05, "follower 1"),
            K(A["harder1"] + 0.2, C(f[1], (0.9, -7.5, 2.7)), C(f[1], (0, 1.5, 0.7)), 35, 0, 0.05, "follower 2"),
            K(A["harder2"], C(f[2], (1.0, -8.0, 3.0)), C(f[2], (0, 2.5, 0.7)), 35, 0, 0.05, "follower 3"),
            K(A["tap"] - 1.0, C(f[3], (1.6, -10.0, 4.5)), C(f[3], (0, 6.0, 0.5)), 34, 0, 0.06, "follower 4"),
            K(A["wave"] + 0.1, C(f[5], (5.0, -26, 16)), C(f[5], (0, 14, 0)), 32, 0, 0.08, "the wave"),
            K(A["forward"], R(lambda t: jc(t) - 50, -1, 80), R(lambda t: jc(t) + 4, -1.5, 0), 42, 0, 0.15, "crane up"),
            K(A["backwards"] + 0.4, R(lambda t: jc(t) - 60, -1, 150), R(lambda t: jc(t) + 8, -1.5, 0), 50, 0, 0.2, "top-down"),
            K(A["cars22"] - 0.3, RG(0, -40, 105), RG(0, 2, 0), 32, 0, 0.2, "slide to ring"),
            K(A["nothing2"] + 0.2, RG(4, -82, 44), RG(0, 0, 0), 26, 0, 0.12, "ring"),
            K(A["jammed"], RG(12, -74, 36), RG(0, 2, 0), 26, 0, 0.1, "ring jam"),
            K(A["tailgates"] - 0.2, C("chad", (-6.0, -26, 19.0)), C("chad", (0, 6, 0.5)), 30, 0, 0.06, "meet Chad"),
            K(A["zero"] + 0.6, C("chad", (2.7, 2.6, 1.6)), C("chad", seat("chad", (0, 0.15, 0.62))), 30, 0, 0.03, "tailgater"),
            K(A["slams"] - 0.2, C("chad", (1.0, 2.75, 1.22)), C("chad", seat("chad", (0, 0.15, 0.64))), 32, 0, 0.02, "slam"),
            K(A["bigger"], C("chad", (3.0, -14.0, 13.0)), C("chad", (0, -50, 0.5)), 28, 0, 0.06, "bigger: look back"),
            K(A["mo"] + 0.45, C("mo", (4.0, -20, 22)), C("mo", (0, 14, 0.5)), 28, 0, 0.1, "to Mo (fly back)"),
            K(A["faster"] - 0.4, C("mo", (3.4, 2.2, 2.3)), C("mo", seat("mo", (0, 0, 0.7))), 30, 0, 0.04, "Mo"),
            K(A["cuts"] + 0.15, C("mo", (4.2, -1.2, 2.3)), C("mo", (0, 2.5, 1.2)), 28, 0, 0.04, "cut in"),
            K(A["slams_on"] + 0.1, C(self.poor, (2.9, 8.6, 2.0)), C(self.poor, (0, 0, 0.9)), 30, 0, 0.04, "poor guy"),
            K(A["congrats"] + 0.5, C("mo", (3.0, 1.6, 1.9)), C("mo", seat("mo", (0, 0, 0.72))), 32, 0, 0.03, "congrats"),
            K(A["mo12_end"] - 0.15, C("mo", (3.1, 1.1, 2.0)), C("mo", seat("mo", (0, 0, 0.70))), 31, 0, 0.03, "facepalm"),
            K(A["mo12_end"] + 0.5, C("mo", (3.2, 0.7, 2.2)), C("mo", seat("mo", (0, 0, 0.66))), 30, 0, 0.03, "doh",
              ease=0.15),                                              # hold on Mo through the THWAP
            K(A["second"] + 0.15, C("mo", (6.0, -28, 24.0)), C("mo", (0, -70, 0)), 26, 0, 0.08, "second jam"),
            K(A["nana"] + 0.45, C("nana", (6.0, 80, 34)), C("nana", (0, 18, 0)), 28, 0, 0.12, "glide to Nana"),
            K(A["big"] + 0.3, C("nana", (3.0, 12, 4.0)), C("nana", (0.3, 1.0, 1.2)), 30, 0, 0.05, "big gap"),
            K(A["doesnt"], C("nana", (2.8, 5.6, 1.7)), C("nana", (0.35, 0.8, 1.5)), 24, 0, 0.04, "rolls"),
            K(A["rolls"] + 0.3, C("nana", (3.2, 1.2, 1.6)), C("nana", seat("nana", (0, 0, 0.7))), 30, 0, 0.03, "smile"),
            K(A["hits14"] + 0.4, C("nana", (-2.2, -11, 7.0)), C("nana", (0, 60, 1)), 28, 0, 0.06, "wave dies"),
            K(A["scientists"], C("nana", (6.0, -26, 26)), C("nana", (0, 80, 0)), 26, 0, 0.1, "crane up"),
            K(A["one"] + 0.4, RG(30, -84, 40), RG(0, 0, 0), 26, 0, 0.12, "ring AV"),
            K(A["vanished"] + 0.2, RG(-6, -80, 30), RG(0, 2, 0), 26, 0, 0.1, "ring smooth"),
            K(A["forty"] - 0.3, RG(-40, -66, 34), RG(0, 0, 0), 26, 0, 0.1, "ring arc"),
            K((A["forty"] + A["gap16"]) / 2 + 0.2, C("dave", (-45, 170, 80)), C("dave", (0, 40, 0)), 26, 0, 0.12, "high over"),
            K(A["gap16"] + 0.4, C("dave", (9.0, 42, 46)), C("dave", (0, 0, 0)), 26, 0, 0.1, "dive to Dave"),
            K(A["become"] - 0.1, C("dave", (2.6, 10.5, 5.2)), C("dave", d_face), 27, 0, 0.04, "push in"),
            K(T - 1.15, C("dave", (0.9, 5.4, 2.7)), C("dave", seat("dave", (0, -0.6, 0.7))), 27, 0, 0.02, "through glass"),
            K(T, C("dave", (0.55, 2.95, 2.0)), C("dave", d_face), 28, 0, 0.012, "loop"),
        ]

    SLACK = {"Kev": 1.0}   # keys reached straight out of the rewind ride their car only briefly

    def _bind(self, keys, slack=4.0):
        """A key rides its anchor only within +-slack sim-seconds of its own moment; outside that
        (rewinds, time-lapses) it holds still, so neighbouring keys never yank the camera."""
        for k in keys:
            t_key = float(self.clock(k.v))
            sl = self.SLACK.get(k.note, slack)
            for name in ("eye", "tgt"):
                fn = getattr(k, name)
                setattr(k, name, (lambda fn=fn, t_key=t_key, sl=sl: fn(min(max(self._t, t_key - sl), t_key + sl))))
        return keys

    # ------------------------------------------------------------- per-frame state
    def t_sim(self, v):
        return float(self.clock(v))

    def ring_state(self, v):
        """(t_ring, use_av_ring)."""
        if v >= self.A["dies"] - 0.5:
            return float(self.ring_a(v)), True
        return float(self.ring_h(v)), False

    def bands(self, v, t, eye=None):
        A, sim = self.A, self.sc.sim
        sel = None
        if A["but"] - 0.4 <= v < A["every"]:
            sel, force = set(self.kev_followers), 0.0
        elif A["tailgates"] - 0.5 <= v < A["mo"]:
            sel, force = {sim.cast["chad"]}, 0.0
        elif A["cuts"] <= v < A["congrats"] + 0.5:
            sel, force = {self.poor}, 0.0
        elif A["big"] - 0.4 <= v < A["scientists"]:
            sel, force = {sim.cast["nana"]}, 1.0
        if sel is None:
            return None

        def f(i, gap, spd):
            if i not in sel:
                return 0.0, 0.0
            ok = force if force is not None else float(np.clip((gap / max(spd, 0.5) - 0.9) / 1.4, 0, 1))
            vis = 0.85
            if eye is not None:  # a band running under the lens floods the frame: fade it out
                (x, y, z), h = self.sc.car_pose(i, t)
                d = 2.5 + gap / 2
                mx, my = x - d * math.sin(h), y + d * math.cos(h)
                near = math.hypot(eye.x - mx, eye.y - my) - gap / 2
                vis *= tl.smooth01((near - 3.0) / 8.0) if eye.z < 12 else 1.0
            return vis, ok
        return f

    def pose(self, v, cam):
        """Pose the whole world + camera for video time v. Returns a dict for overlays/sfx."""
        sc = self.sc
        t = self._t = self.t_sim(v)
        tr, av = self.ring_state(v)
        c = self.path(v)
        s, spd, acc, ln, gaps = sc.apply(t, t_ring=tr, bands=self.bands(v, t, c["eye"]), ring_av=av)
        acting.perform(sc, self, v, t)
        eye, tgt = c["eye"], c["tgt"]
        eye.z = max(eye.z, 0.9)  # spline undershoot must never put the lens in the tarmac
        dist = (tgt - eye).length
        hl, hr = tl.handheld(v, self.T, c["shake"], 0.0012 + c["shake"] * 0.01)
        kick = tl.impulse(v, self.A["slams"], 0.5, 0.06) + tl.impulse(v, self.A["slams_on"], 0.45, 0.05)
        eye = eye + hl + Vector((0, 0, kick))
        cam.location = eye
        rot = look_at_rot(eye, tgt, math.radians(c["roll"]))
        cam.rotation_euler = (rot[0] + hr.x + kick * 0.6, rot[1] + hr.y, rot[2] + hr.z)
        cam.data.lens = c["lens"]
        cam.data.clip_start = 0.02 if dist < 6 else (0.1 if dist < 60 else 0.5)
        return dict(v=v, t=t, t_ring=tr, ring_av=av, s=s, spd=spd, acc=acc, ln=ln, gaps=gaps,
                    eye=eye, tgt=tgt, lens=c["lens"], key=c["key"], height=eye.z - tgt.z)
