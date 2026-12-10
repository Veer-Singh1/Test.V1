"""Swap in a new narration take (e.g. the ElevenLabs file) and re-time everything.

    python retime.py ~/Downloads/narration_elevenlabs.mp3

1. keeps the Festival placeholder + its exact word times as the alignment reference
2. converts the new take to 48 kHz mono, loudness-normalised -> audio/narration.wav
3. forced alignment (MFCC + DTW, lowpoly_kit/align.py) -> audio/words.json, lines.json
4. rebuilds the sound mix (mix.py). The camera, clock, acting, captions and pills read
   words.json, so the next render is re-timed with no other changes.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lowpoly_kit.align import align, apply_fixes, lines_from_words  # noqa: E402
from lowpoly_kit.narration import parse_script  # noqa: E402

AUD = HERE / "audio"
LEAD_IN = 0.35
# story holds: extra silence after these words so a beat can play between lines
# (Kev's sneeze before "Half a second"; Mo's facepalm THWAP right after "Congrats, Mo.")
HOLDS = [(3, "sneezed", 0.7), (12, "Mo", 0.6)]
REF = AUD / "reference"


def _pauses(wav):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "silencedetect=noise=-38dB:d=0.05",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    import re
    st = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", out)]
    return list(zip(st, en))


def insert_holds(wav, words):
    """Insert silence in the middle of the real pause after each HOLDS word; shift later words."""
    import numpy as np
    from lowpoly_kit import sfx
    x = sfx.read_wav(wav)
    cuts = []
    for line, word, dur in HOLDS:
        w = next(w for w in words if w["line"] == line and w["word"].strip(".,:?!…").lower() == word.lower())
        # the quietest 10 ms just after the word (never inside the next word)
        hop = int(0.01 * sfx.SR)
        i0, i1 = int((w["end"] - 0.06) * sfx.SR), int((w["end"] + 0.18) * sfx.SR)
        rms = [np.sqrt(np.mean(x[i:i + hop] ** 2)) for i in range(i0, i1, hop)]
        cuts.append((w["end"] - 0.06 + 0.01 * int(np.argmin(rms)) + 0.005, dur))
    for at, dur in sorted(cuts, reverse=True):
        i = int(at * sfx.SR)
        x = np.concatenate([x[:i], np.zeros(int(dur * sfx.SR)), x[i:]])
    for w in words:
        shift = sum(d for at, d in cuts if w["start"] >= at)
        w["start"], w["end"] = round(w["start"] + shift, 3), round(w["end"] + shift, 3)
    sfx.write_wav(wav, x)
    return words


def main(src):
    REF.mkdir(exist_ok=True)
    if not (REF / "narration.wav").exists():
        shutil.copy(AUD / "narration.wav", REF / "narration.wav")
        shutil.copy(AUD / "words.json", REF / "words.json")
    # 0.35 s lead-in: the opening bleep (Dave's "#@%!") plays before the first word
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af",
                    f"adelay={int(LEAD_IN * 1000)}:all=1,loudnorm=I=-16:TP=-1.5",
                    "-ar", "48000", "-ac", "1", str(AUD / "narration.wav")], check=True)
    ref_words = json.loads((REF / "words.json").read_text())
    words = align(AUD / "narration.wav", REF / "narration.wav", ref_words)
    fixes = AUD / "align_fixes.json"   # optional, per take: words checked against the waveform
    if fixes.exists():
        words = apply_fixes(words, json.loads(fixes.read_text()))
    words = insert_holds(AUD / "narration.wav", words)
    (AUD / "words.json").write_text(json.dumps(words, indent=1))
    texts = {l["id"]: l["raw"] for l in parse_script(HERE / "script.txt")}
    lines = lines_from_words(words, texts)
    (AUD / "lines.json").write_text(json.dumps({str(k): v for k, v in sorted(lines.items())}, indent=1))
    print(f"aligned {len(words)} words; narration ends at {words[-1]['end']:.2f}s")
    subprocess.run([sys.executable, str(HERE / "mix.py")], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
