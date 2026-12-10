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
from lowpoly_kit.align import align, lines_from_words  # noqa: E402
from lowpoly_kit.narration import parse_script  # noqa: E402

AUD = HERE / "audio"
REF = AUD / "reference"


def main(src):
    REF.mkdir(exist_ok=True)
    if not (REF / "narration.wav").exists():
        shutil.copy(AUD / "narration.wav", REF / "narration.wav")
        shutil.copy(AUD / "words.json", REF / "words.json")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", "loudnorm=I=-16:TP=-1.5",
                    "-ar", "48000", "-ac", "1", str(AUD / "narration.wav")], check=True)
    ref_words = json.loads((REF / "words.json").read_text())
    words = align(AUD / "narration.wav", REF / "narration.wav", ref_words)
    (AUD / "words.json").write_text(json.dumps(words, indent=1))
    texts = {l["id"]: l["raw"] for l in parse_script(HERE / "script.txt")}
    lines = lines_from_words(words, texts)
    (AUD / "lines.json").write_text(json.dumps({str(k): v for k, v in sorted(lines.items())}, indent=1))
    print(f"aligned {len(words)} words; narration ends at {words[-1]['end']:.2f}s")
    subprocess.run([sys.executable, str(HERE / "mix.py")], check=True)


if __name__ == "__main__":
    main(sys.argv[1])
