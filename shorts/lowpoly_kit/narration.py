"""Narration: parse a tagged script, synthesise a local placeholder voice, and
produce word-level timings that drive the whole animation.

Script format (one beat per line):   <id> | [tag] Text with [pause] markers…

Outputs
  narration.wav : mono 48 kHz placeholder voice (Festival HTS) or any real file
  words.json    : [{"i", "line", "word", "start", "end"}]  (seconds)
  lines.json    : {line_id: {"start", "end", "text"}}

Swapping in a real ElevenLabs recording later: run `align_audio()` (Stage 5)
to regenerate words.json for the new file; everything downstream re-times.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

PAUSES = {"[pause]": 0.45, "[short pause]": 0.24, "…": 0.26}
LINE_GAP = 0.24
NUM_WORDS = {"22": "twenty two", "40%": "forty percent"}
SPEAK_FIX = {"mo": "moe", "mo.": "moe.", "mo,": "moe,", "kev": "kev"}


def parse_script(path: str | Path) -> list[dict]:
    lines = []
    for raw in Path(path).read_text().splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        lid, text = [p.strip() for p in raw.split("|", 1)]
        # split into chunks on pause markers; drop delivery tags
        parts = re.split(r"(\[pause\]|\[short pause\]|…)", text)
        chunks, pending = [], 0.0
        for p in parts:
            if p in PAUSES:
                if chunks:
                    chunks[-1]["pause_after"] += PAUSES[p]
                continue
            clean = re.sub(r"\[[^\]]*\]", "", p).strip()
            if clean:
                chunks.append({"text": clean, "pause_after": 0.0})
        lines.append({"id": int(lid), "raw": text, "chunks": chunks})
    return lines


def display_words(text: str) -> list[str]:
    return [w for w in re.split(r"\s+", text) if w]


def speech_text(text: str) -> str:
    out = []
    for w in display_words(text):
        core = w.strip(".,:?!")
        if core in NUM_WORDS:
            w = w.replace(core, NUM_WORDS[core])
        elif core.isupper() and len(core) > 1:
            w = w.replace(core, core.lower())  # stop Festival spelling CAPS
        if w.lower() in SPEAK_FIX:
            w = SPEAK_FIX[w.lower()]
        out.append(w)
    return " ".join(out).replace('"', "")


def _read_words(p: Path) -> list[tuple[float, str]]:
    rows = []
    for ln in p.read_text().splitlines():
        bits = ln.split()
        if len(bits) == 3 and bits[0] != "#":
            rows.append((float(bits[0]), bits[2]))
    return rows


def synth_festival(lines: list[dict], out_dir: str | Path, extra_gaps: dict | None = None,
                   stretch: float = 0.76, lead_in: float = 0.35, tempo: float = 1.0) -> dict:
    """Synthesise every chunk with Festival HTS and stitch with exact pauses."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    extra_gaps = extra_gaps or {}
    tmp = Path(tempfile.mkdtemp())
    scm = ["(voice_cmu_us_slt_arctic_hts)", f"(Parameter.set 'Duration_Stretch {stretch})"]
    jobs = []
    for L in lines:
        for ci, ch in enumerate(L["chunks"]):
            name = f"l{L['id']:02d}_c{ci}"
            jobs.append((L, ci, ch, name))
            txt = speech_text(ch["text"])
            scm += [f'(set! u (Utterance Text "{txt}"))', "(utt.synth u)",
                    f'(utt.save.wave u "{tmp / name}.wav" \'riff)',
                    f'(utt.save.words u "{tmp / name}.words")']
    (tmp / "run.scm").write_text("\n".join(scm))
    subprocess.run(["festival", "-b", str(tmp / "run.scm")], check=True, capture_output=True)

    sr = 32000
    pcm = bytearray(int(lead_in * sr) * 2)
    t = lead_in
    words, line_spans, wi = [], {}, 0
    for k, (L, ci, ch, name) in enumerate(jobs):
        with wave.open(str(tmp / f"{name}.wav")) as w:
            sr = w.getframerate()
            frames = w.readframes(w.getnframes())
            dur = w.getnframes() / sr
        fest = _read_words(tmp / f"{name}.words")
        disp = display_words(ch["text"])
        if len(fest) == len(disp):
            ends = [e for e, _ in fest]
        else:  # proportional fallback by character count
            tot = sum(len(d) for d in disp)
            acc, ends = 0.0, []
            for d in disp:
                acc += len(d) / tot * dur
                ends.append(acc)
        starts = [0.05] + ends[:-1]
        for d, s, e in zip(disp, starts, ends):
            words.append({"i": wi, "line": L["id"], "word": d,
                          "start": round(t + s, 3), "end": round(t + e, 3)})
            wi += 1
        span = line_spans.setdefault(L["id"], {"start": t, "end": t, "text": L["raw"]})
        pcm += frames
        t += dur
        span["end"] = t
        last_chunk = (k + 1 == len(jobs)) or jobs[k + 1][0]["id"] != L["id"]
        gap = ch["pause_after"] + (LINE_GAP if last_chunk else 0.0)
        gap += extra_gaps.get((L["id"], ci), 0.0)
        pcm += bytearray(int(gap * sr) * 2)
        t += gap

    raw = tmp / "raw.wav"
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(pcm))
    # brighten + compress + loudness so it sits like a real VO; keep timing (no tempo change)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af",
                    f"atempo={tempo},highpass=f=90,equalizer=f=3000:t=q:w=1:g=3,acompressor=threshold=-20dB:ratio=3,"
                    "loudnorm=I=-16:TP=-1.5", "-ar", "48000", str(out_dir / "narration.wav")], check=True)
    if tempo != 1.0:  # pitch-preserving speed-up: scale every timestamp to match
        for w in words:
            w["start"], w["end"] = round(w["start"] / tempo, 3), round(w["end"] / tempo, 3)
        for v in line_spans.values():
            v["start"], v["end"] = v["start"] / tempo, v["end"] / tempo
        t /= tempo
    (out_dir / "words.json").write_text(json.dumps(words, indent=1))
    (out_dir / "lines.json").write_text(json.dumps(
        {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()}
         for k, v in line_spans.items()}, indent=1))
    return {"duration": t, "words": words, "lines": line_spans}


def load_timing(audio_dir: str | Path) -> tuple[list[dict], dict]:
    audio_dir = Path(audio_dir)
    words = json.loads((audio_dir / "words.json").read_text())
    lines = {int(k): v for k, v in json.loads((audio_dir / "lines.json").read_text()).items()}
    return words, lines


def word_time(words: list[dict], line: int, word: str, edge: str = "start", nth: int = 0) -> float:
    """Anchor lookup: time of `word` (case-insensitive, punctuation ignored) in `line`."""
    key = word.lower().strip(".,:?!…")
    hits = [w for w in words if w["line"] == line and w["word"].lower().strip(".,:?!…") == key]
    if not hits:
        raise KeyError(f"anchor '{word}' not found in line {line}")
    return hits[min(nth, len(hits) - 1)][edge]


if __name__ == "__main__":
    import sys
    script, out = sys.argv[1], sys.argv[2]
    L = parse_script(script)
    # story holds: room for Kev's sneeze after line 3, and the SLAM inside line 10
    res = synth_festival(L, out, extra_gaps={(3, 1): 0.8, (10, 3): 0.4, (12, 1): 1.0}, tempo=1.14)
    print(f"narration: {res['duration']:.2f}s, {len(res['words'])} words")
    for k, v in res["lines"].items():
        print(f"  line {k:2d}: {v['start']:6.2f} - {v['end']:6.2f}")
