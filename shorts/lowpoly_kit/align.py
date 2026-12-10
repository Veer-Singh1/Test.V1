"""Local forced alignment, no models or network: map the word timings of a reference
reading (our Festival placeholder, whose word times are known exactly) onto a new
recording of the same script (e.g. the ElevenLabs take) with MFCC + dynamic time warping.

    python -m lowpoly_kit.align new_take.wav ref.wav ref_words.json out_words.json

Accurate to roughly a frame or two (10-30 ms) on clean narration, which is plenty for
driving animation. Pauses/tempo can differ freely between the two readings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HOP = 0.020   # 20 ms frames
WIN = 0.040


def _read(path):
    from .sfx import read_wav
    return read_wav(path)


def mfcc(x, sr=48000, n_mels=32, n_ceps=13):
    x = np.append(x[0], x[1:] - 0.97 * x[:-1])
    hop, win = int(HOP * sr), int(WIN * sr)
    n = 1 + max(0, (len(x) - win) // hop)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx] * np.hamming(win)
    nfft = 1 << (win - 1).bit_length()
    spec = np.abs(np.fft.rfft(frames, nfft)) ** 2
    fmax = sr / 2
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    imel = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = imel(np.linspace(mel(60), mel(min(8000, fmax)), n_mels + 2))
    bins = np.floor((nfft + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, nfft // 2 + 1))
    for m in range(1, n_mels + 1):
        a, b, c = bins[m - 1], bins[m], bins[m + 1]
        fb[m - 1, a:b] = (np.arange(a, b) - a) / max(b - a, 1)
        fb[m - 1, b:c] = (c - np.arange(b, c)) / max(c - b, 1)
    logmel = np.log(spec @ fb.T + 1e-10)
    k = np.arange(n_ceps)[:, None]
    dct = np.cos(np.pi / n_mels * (np.arange(n_mels) + 0.5)[None, :] * k)
    c = logmel @ dct.T
    energy = logmel.mean(1, keepdims=True)
    feats = np.hstack([c[:, 1:], energy])
    feats = (feats - feats.mean(0)) / (feats.std(0) + 1e-8)
    d = np.gradient(feats, axis=0)
    return np.hstack([feats, 0.5 * d])


def dtw_path(A, B, band=0.15):
    """Classic DTW with a Sakoe-Chiba band (fraction of length). Returns index pairs."""
    n, m = len(A), len(B)
    w = max(int(band * max(n, m)), abs(n - m) + 10)
    D = np.full((n + 1, m + 1), np.inf)
    D[0, 0] = 0.0
    P = np.zeros((n + 1, m + 1), np.int8)
    for i in range(1, n + 1):
        jc = int(i * m / n)
        lo, hi = max(1, jc - w), min(m, jc + w)
        d = np.linalg.norm(B[lo - 1:hi] - A[i - 1], axis=1)
        for jj, j in enumerate(range(lo, hi + 1)):
            opts = (D[i - 1, j - 1], D[i - 1, j] + 0.2 * d[jj], D[i, j - 1] + 0.2 * d[jj])
            k = int(np.argmin(opts))
            D[i, j] = d[jj] + opts[k]
            P[i, j] = k
    i, j, path = n, m, []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        k = P[i, j]
        if k == 0:
            i, j = i - 1, j - 1
        elif k == 1:
            i -= 1
        else:
            j -= 1
    return np.array(path[::-1])


def compress_pauses(x, words, max_gap=0.22, sr=48000):
    """Shrink long pauses in the reference (e.g. story holds baked into the placeholder) so DTW
    doesn't have to absorb them; returns audio + a map compressed-time -> original-time."""
    cuts = []  # (orig_start, orig_end) spans to remove
    for a, b in zip(words, words[1:]):
        gap = b["start"] - a["end"]
        if gap > max_gap:
            mid = (a["end"] + b["start"]) / 2
            cuts.append((mid - (gap - max_gap) / 2, mid + (gap - max_gap) / 2))
    keep, src_t, dst_t, pos, removed = [], [0.0], [0.0], 0, 0.0
    for c0, c1 in cuts:
        i0, i1 = int(c0 * sr), int(c1 * sr)
        keep.append(x[pos:i0])
        src_t += [c0 - removed, c0 - removed]
        dst_t += [c0, c1]
        removed += c1 - c0
        pos = i1
    keep.append(x[pos:])
    end = len(x) / sr
    src_t.append(end - removed); dst_t.append(end)
    return np.concatenate(keep), np.array(src_t), np.array(dst_t)


def align(new_wav, ref_wav, ref_words):
    ref_x, cmp_t, orig_t = compress_pauses(_read(ref_wav), ref_words)
    to_cmp = lambda t: float(np.interp(t, orig_t, cmp_t))
    ref_words = [dict(w, start=to_cmp(w["start"]), end=to_cmp(w["end"])) for w in ref_words]
    A, B = mfcc(ref_x), mfcc(_read(new_wav))
    path = dtw_path(A, B)
    ref_t, new_t = path[:, 0] * HOP, path[:, 1] * HOP
    # monotone map ref-time -> new-time (median over duplicates)
    uniq = np.unique(ref_t)
    mapped = np.array([np.median(new_t[ref_t == u]) for u in uniq])
    mapped = np.maximum.accumulate(mapped)

    def f(t):
        return float(np.interp(t, uniq, mapped))
    out = []
    for w in ref_words:
        nw = dict(w)
        nw["start"], nw["end"] = f(w["start"]), max(f(w["end"]), f(w["start"]) + 0.05)
        out.append(nw)
    return refine_onsets(out, _read(new_wav))


def onsets(x, sr=48000, quiet_db=-45.0, min_quiet=0.25):
    """Times where speech resumes after >= min_quiet s of quiet."""
    hop = int(0.01 * sr)
    n = len(x) // hop
    db = 20 * np.log10(np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
    quiet = db < quiet_db
    out, run = [], 0
    for i, q in enumerate(quiet):
        if q:
            run += 1
        else:
            if run * 0.01 >= min_quiet:
                out.append(i * 0.01)
            run = 0
    return np.array(out)


def refine_onsets(words, x, sr=48000):
    """DTW across different voices lands a little early on average: measure that bias at clear
    speech onsets (after pauses), remove it, then snap words that start right at an onset."""
    on = onsets(x, sr)
    if not len(on):
        return words
    # line-opening words follow a real pause, so their onset is unambiguous
    first = [i for i, w in enumerate(words) if i == 0 or words[i - 1]["line"] != w["line"]]
    d = [words[i]["start"] - on[np.argmin(np.abs(on - words[i]["start"]))] for i in first]
    near = [x_ for x_ in d if abs(x_) < 0.35]
    bias = float(np.median(near)) if near else 0.0
    for i, w in enumerate(words):
        w["start"] -= bias
        w["end"] -= bias
        if i in first:
            k = on[np.argmin(np.abs(on - w["start"]))]
            if abs(k - w["start"]) < 0.15:
                w["start"] = float(k)
        w["start"], w["end"] = round(w["start"], 3), round(max(w["end"], w["start"] + 0.05), 3)
    return words


def apply_fixes(words, fixes):
    """Hand-checked word times (e.g. read off the waveform where the take ad-libs, like a laugh).
    Neighbouring words in the same line are re-spaced linearly; line boundaries stay put."""
    for line in sorted({f["line"] for f in fixes}):
        idx = [i for i, w in enumerate(words) if w["line"] == line]
        old = [(words[idx[0]]["start"], words[idx[0]]["start"]), (words[idx[-1]]["end"], words[idx[-1]]["end"])]
        for f in (f for f in fixes if f["line"] == line):
            w = next(words[i] for i in idx if words[i]["word"].strip(".,:?!…").lower() == f["word"].lower())
            old.append((w["start"], f["start"]))
            if "end" in f:
                old.append((w["end"], f["end"]))
        old.sort()
        xo, xn = np.array([o for o, _ in old]), np.array([n for _, n in old])
        for i in idx:
            words[i]["start"] = round(float(np.interp(words[i]["start"], xo, xn)), 3)
            words[i]["end"] = round(float(np.interp(words[i]["end"], xo, xn)), 3)
    return words


def lines_from_words(words, texts):
    lines = {}
    for w in words:
        L = lines.setdefault(w["line"], {"start": w["start"], "end": w["end"], "text": texts.get(w["line"], "")})
        L["start"], L["end"] = min(L["start"], w["start"]), max(L["end"], w["end"])
    return lines


if __name__ == "__main__":
    new, ref, ref_json, out_json = sys.argv[1:5]
    words = json.loads(Path(ref_json).read_text())
    res = align(new, ref, words)
    Path(out_json).write_text(json.dumps(res, indent=1))
    print(f"aligned {len(res)} words; last word ends at {res[-1]['end']:.2f}s")
