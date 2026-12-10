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


def align(new_wav, ref_wav, ref_words):
    A, B = mfcc(_read(ref_wav)), mfcc(_read(new_wav))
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
        nw["start"], nw["end"] = round(f(w["start"]), 3), round(max(f(w["end"]), f(w["start"]) + 0.05), 3)
        out.append(nw)
    return out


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
