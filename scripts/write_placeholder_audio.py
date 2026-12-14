"""Short tones so the listening pages can be clicked through before the real excerpts exist.

The files are named placeholder_ so they are not part of a real session.
Delete them and PLACEHOLDERS.txt before collecting study answers.
"""

from __future__ import annotations

import wave
from pathlib import Path

import math

ROOT = Path(__file__).resolve().parents[1]
RATE = 48000
SECONDS = 2


def tone(path: Path, frequency: float, pan: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for index in range(RATE * SECONDS):
        sample = 0.18 * math.sin(2 * math.pi * frequency * index / RATE)
        left = int(max(-1, min(1, sample * (1 - pan))) * 32767)
        right = int(max(-1, min(1, sample * (1 + pan))) * 32767)
        frames += int(left).to_bytes(2, "little", signed=True)
        frames += int(right).to_bytes(2, "little", signed=True)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(frames)


def main() -> None:
    tone(ROOT / "unprocessed" / "placeholder_sum.wav", 220, 0)
    for index in range(1, 6):
        tone(ROOT / "mixednoreference" / f"placeholder_no_ref_{index:02d}.wav", 280 + index * 15, -0.3)
        tone(ROOT / "mixedwithreference" / f"placeholder_with_ref_{index:02d}.wav", 360 + index * 20, 0.3)
    (ROOT / "PLACEHOLDERS.txt").write_text(
        "Generated tones for trying the pages. Delete this file and the placeholder wavs before the study.\n",
        encoding="utf-8",
    )
    print("Wrote placeholder excerpts")


if __name__ == "__main__":
    main()
