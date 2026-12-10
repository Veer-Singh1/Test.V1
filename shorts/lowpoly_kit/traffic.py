"""Microscopic traffic simulation: Intelligent Driver Model (IDM) with a driver
reaction delay. With a delay, a small brake tap is amplified car by car, so a
stop-and-go wave forms and travels backwards with no bottleneck: the phantom jam.

Each lane is a ring of length L (shown as a long straight-ish road, with the wrap
point far off-camera). Per-driver parameters let characters behave differently
(tailgater = small T, calm driver = big T plus smooth "jam absorption").

States are recorded at `rec_hz` and can be sampled at any (fractional) sim
time, forwards or backwards: that's how the video rewinds and slows down.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

VEH_LEN = 4.6


@dataclass
class Driver:
    v0: float = 27.0      # desired speed m/s (~97 km/h)
    T: float = 1.0        # time headway s
    a: float = 1.6        # max accel m/s^2
    b: float = 2.0        # comfortable decel
    s0: float = 2.0       # jam gap m
    tau: float = 0.8      # reaction delay s
    absorb: bool = False  # jam-absorption driver (Nana)
    look: float = 350.0   # absorber look-ahead distance m
    vmin: float = 4.0     # absorber never drops below this unless forced
    absorb_from: float = -1e9  # absorber logic switches on at this sim time (e.g. an AV taking over)
    absorb_mode: str = "crawl"  # "crawl": ease off early to a slow steady speed (Nana);
                                # "average": track the lane's mean speed with a big cushion (automated car)


@dataclass
class Event:
    kind: str             # "brake" | "lane_change"
    t: float
    lane: int
    idx: int
    dur: float = 0.0
    decel: float = 0.0
    to_lane: int = -1


@dataclass
class TrafficSim:
    L: float = 3600.0
    lanes: int = 3
    per_lane: int | list = 140   # cars per lane (int, or one count per lane)
    dt: float = 1 / 60
    rec_hz: int = 30
    t_end: float = 260.0
    drivers: dict = field(default_factory=dict)   # (lane, idx) -> Driver
    events: list = field(default_factory=list)

    def run(self, seed: int = 3):
        rng = np.random.default_rng(seed)
        base = Driver()
        # cars: global ids, lane assignment can change (lane changes)
        counts = self.per_lane if isinstance(self.per_lane, (list, tuple)) else [self.per_lane] * self.lanes
        self.counts = list(counts)
        self.first = np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(int)
        n = int(sum(counts))
        lane = np.concatenate([np.full(c, l) for l, c in enumerate(counts)])
        offs = rng.uniform(0, self.L / max(counts), self.lanes)
        s = np.zeros(n)
        self.car_id = {(l, i): int(self.first[l] + i) for l in range(self.lanes) for i in range(counts[l])}
        P = {k: np.full(n, getattr(base, k), dtype=float) for k in ("v0", "T", "a", "b", "s0", "tau")}
        absorb = np.zeros(n, bool)
        look = np.full(n, base.look); vmin = np.full(n, base.vmin); absorb_from = np.full(n, base.absorb_from)
        absorb_mode = np.full(n, base.absorb_mode, dtype=object)
        for (l, i), d in self.drivers.items():
            cid = self.car_id[(l, i)]
            for k in P:
                P[k][cid] = getattr(d, k)
            absorb[cid] = d.absorb
            look[cid], vmin[cid], absorb_from[cid] = d.look, d.vmin, d.absorb_from
            absorb_mode[cid] = d.absorb_mode
        # exact equilibrium start: per lane, find the common speed at which every driver's own
        # steady-state gap adds up to the ring length (so tailgaters and calm drivers start settled)
        v = np.zeros(n)
        for l in range(self.lanes):
            ids = np.arange(self.first[l], self.first[l] + counts[l])
            def total(vv):
                ge = (P["s0"][ids] + vv * P["T"][ids]) / np.sqrt(np.maximum(1 - (vv / P["v0"][ids]) ** 4, 1e-6))
                return np.sum(ge + VEH_LEN)
            lo, hi = 0.0, float(P["v0"][ids].min()) - 1e-3
            for _ in range(80):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if total(mid) < self.L else (lo, mid)
            vv = lo
            ge = (P["s0"][ids] + vv * P["T"][ids]) / np.sqrt(np.maximum(1 - (vv / P["v0"][ids]) ** 4, 1e-6))
            sp = ge + VEH_LEN
            s[ids] = (offs[l] + np.concatenate([[0], np.cumsum(sp[:-1])])) % self.L
            v[ids] = vv
        acc = np.zeros(n)
        steps = int(self.t_end / self.dt)
        rec_every = int(round(1 / (self.dt * self.rec_hz)))
        nrec = steps // rec_every + 1
        S = np.zeros((nrec, n), np.float32); V = np.zeros_like(S); A = np.zeros_like(S)
        LN = np.zeros((nrec, n), np.int8)
        hist_len = int(2.0 / self.dt) + 2
        hs = np.zeros((hist_len, n)); hv = np.zeros((hist_len, n)); hl = np.zeros((hist_len, n), int)
        hs[:] = s; hv[:] = v; hl[:] = lane
        delay_steps = np.clip(np.round(P["tau"] / self.dt).astype(int), 0, hist_len - 1)
        ev_brake = [e for e in self.events if e.kind == "brake"]
        ev_lc = sorted([e for e in self.events if e.kind == "lane_change"], key=lambda e: e.t)
        done_lc = set()
        engaged_until = np.full(n, -1.0)
        vfilt = np.full(n, -1.0)
        ri = 0
        for k in range(steps):
            t = k * self.dt
            # lane changes happen instantly in the sim (the visual swerve is animated separately)
            for j, e in enumerate(ev_lc):
                if j not in done_lc and t >= e.t:
                    lane[self.car_id[(e.lane, e.idx)]] = e.to_lane
                    done_lc.add(j)
            # leader in same lane = next car ahead (cyclic)
            lead = np.empty(n, int)
            for l in range(self.lanes):
                ids = np.where(lane == l)[0]
                order = ids[np.argsort(s[ids])]
                lead[order] = np.roll(order, -1)
            # delayed perception
            hidx = (k - delay_steps) % hist_len
            ds = hs[hidx, lead] - hs[hidx, np.arange(n)]
            ds = np.where(ds < 0, ds + self.L, ds)
            gap_p = np.maximum(ds - VEH_LEN, 0.1)
            v_p = hv[hidx, np.arange(n)]
            dv = v_p - hv[hidx, lead]
            sstar = P["s0"] + np.maximum(0, v_p * P["T"] + v_p * dv / (2 * np.sqrt(P["a"] * P["b"])))
            a_idm = P["a"] * (1 - (v_p / P["v0"]) ** 4 - (sstar / gap_p) ** 2)
            # jam-absorbing driver: aim at the average speed of the next ~150 m, smoothly
            if absorb.any():
                # jam-absorbing driver: drives normally until she sees slow traffic ahead, then eases
                # off EARLY to a steady crawl and keeps a big cushion (current gap / T), so the wave
                # drains away in front of her before she reaches it.
                ds_cur = (s[lead] - s) % self.L - VEH_LEN
                for cid in np.where(absorb)[0]:
                    if t < absorb_from[cid]:
                        continue
                    if absorb_mode[cid] == "average":
                        # smooth automated car: cruise at a slowly-filtered average speed of its lane and let
                        # its gap breathe, instead of copying the stop-and-go of the car ahead
                        same = np.where(lane == lane[cid])[0]
                        if vfilt[cid] < 0:
                            vfilt[cid] = float(np.mean(v[same]))
                        vfilt[cid] += (float(np.mean(v[same])) * 1.04 - vfilt[cid]) * self.dt / 25.0
                        v_tar = min(vfilt[cid], max(ds_cur[cid] - P["s0"][cid], 0.0) / 0.8)
                        a_abs = float(np.clip(0.35 * (v_tar - v[cid]), -1.5, 0.35))
                        a_idm[cid] = min(a_abs, a_idm[cid]) if ds_cur[cid] < 3 else a_abs
                        continue
                    same = np.where(lane == lane[cid])[0]
                    d_ahead = (s[same] - s[cid]) % self.L
                    m = (d_ahead > 1) & (d_ahead < look[cid])
                    if m.any() and float(np.min(v[same][m])) < 0.5 * P["v0"][cid]:
                        engaged_until[cid] = t + 12.0
                    if t < engaged_until[cid]:
                        v_tar = min(max(ds_cur[cid] - 6.0, 0.0) / 2.2, 0.42 * P["v0"][cid])
                        a_abs = float(np.clip(0.45 * (v_tar - v[cid]), -0.45, 0.5))
                        a_idm[cid] = min(a_abs, a_idm[cid]) if ds_cur[cid] < 7 else a_abs
            # instantaneous safety (no collisions in the animation)
            ds_now = (s[lead] - s) % self.L
            gap_now = ds_now - VEH_LEN
            closing = np.maximum(v - v[lead], 0.0)
            thresh = 1.5 + 0.12 * v + 1.6 * closing
            emergency = gap_now < thresh
            a_new = np.where(emergency, np.minimum(a_idm, -closing ** 2 / (2 * np.maximum(gap_now - 1.0, 0.3)) - 1.0), a_idm)
            # scripted brake taps (the sneeze etc.)
            for e in ev_brake:
                if e.t <= t < e.t + e.dur:
                    cid = self.car_id[(e.lane, e.idx)]
                    a_new[cid] = min(a_new[cid], -e.decel)
            a_new = np.clip(a_new, -9.0, P["a"] * 1.5)
            smooth = acc + (a_new - acc) * min(1.0, self.dt / 0.25)   # jerk smoothing
            acc = np.where(emergency, np.minimum(smooth, a_new), smooth)
            v = np.maximum(v + acc * self.dt, 0.0)
            s_new = s + v * self.dt
            # hard kinematic constraint: never closer than 1 m bumper-to-bumper
            ds_new = (s_new[lead] - s_new) % self.L
            over = ds_new < VEH_LEN + 1.0
            if over.any():
                s_new = np.where(over, s_new - (VEH_LEN + 1.0 - ds_new), s_new)
                v = np.where(over, np.minimum(v, v[lead]), v)
                acc = np.where(over, np.minimum(acc, -2.0), acc)
            s = s_new % self.L
            hs[k % hist_len] = s; hv[k % hist_len] = v; hl[k % hist_len] = lane
            if k % rec_every == 0:
                S[ri], V[ri], A[ri], LN[ri] = s, v, acc, lane
                ri += 1
        self.S, self.V, self.A, self.LN = S[:ri], V[:ri], A[:ri], LN[:ri]
        self.n = n
        return self

    @staticmethod
    def _v_eq(gap, d: Driver):
        lo, hi = 0.0, d.v0
        for _ in range(60):
            v = (lo + hi) / 2
            sstar = d.s0 + v * d.T
            acc = 1 - (v / d.v0) ** 4 - (sstar / gap) ** 2
            lo, hi = (v, hi) if acc > 0 else (lo, v)
        return v

    # ---- sampling -------------------------------------------------------
    def state(self, t: float):
        """Interpolated (s, v, a, lane) for all cars at sim time t."""
        f = np.clip(t * self.rec_hz, 0, len(self.S) - 1.001)
        i, w = int(f), f - int(f)
        s0, s1 = self.S[i].astype(float), self.S[i + 1].astype(float)
        ds = s1 - s0
        ds = np.where(ds < -self.L / 2, ds + self.L, ds)
        s = (s0 + w * ds) % self.L
        v = (1 - w) * self.V[i] + w * self.V[i + 1]
        a = (1 - w) * self.A[i] + w * self.A[i + 1]
        return s, v, a, self.LN[i + 1 if w > 0.5 else i]

    def odometer(self, t: float):
        """Distance travelled since t=0 per car (for wheel spin)."""
        f = np.clip(t * self.rec_hz, 0, len(self.S) - 1)
        i = int(f)
        if not hasattr(self, "_odo"):
            d = np.diff(self.S.astype(float), axis=0)
            d = np.where(d < -self.L / 2, d + self.L, d)
            self._odo = np.vstack([np.zeros((1, self.n)), np.cumsum(d, axis=0)])
        return self._odo[i] + (f - i) * (self._odo[min(i + 1, len(self._odo) - 1)] - self._odo[i])


def ring_sim(n=22, circumference=230.0, t_end=150.0, seed=5, av_from=None, av_idx=0):
    """Sugiyama-style ring (22 cars, 230 m, ~20 km/h free flow): identical drivers, one tiny brake
    tap, no bottleneck; it jams by itself within ~15 s.
    av_from: if set, car `av_idx` becomes a smooth automated car at that time (Stern et al. 2018) and
    the stop-and-go waves die out (~80 s later)."""
    sim = TrafficSim(L=circumference, lanes=1, per_lane=n, t_end=t_end, dt=1 / 30)
    human = dict(v0=11.0, T=0.8, a=0.9, b=1.5, s0=1.2)
    for i in range(n):
        sim.drivers[(0, i)] = Driver(tau=0.45, **human)
    if av_from is not None:
        sim.drivers[(0, av_idx)] = Driver(tau=0.2, absorb=True, look=circumference, absorb_from=av_from,
                                          absorb_mode="average", **human)
    sim.events.append(Event("brake", t=4.0, lane=0, idx=7, dur=0.6, decel=2.0))
    return sim.run(seed)
