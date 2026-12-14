"""Find the excerpts the page is allowed to play."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SUM_NAME = re.compile(r"^sum\.wav$", re.IGNORECASE)
NO_REF_NAME = re.compile(r"^no_ref_\d{2,}\.wav$", re.IGNORECASE)
WITH_REF_NAME = re.compile(r"^with_ref_\d{2,}\.wav$", re.IGNORECASE)


@dataclass
class Library:
    sum_file: Path | None
    no_ref: list[Path]
    with_ref: list[Path]
    ignored: list[str]
    errors: list[str]

    @property
    def ready(self) -> bool:
        return self.sum_file is not None and bool(self.no_ref) and bool(self.with_ref)


def scan(root: Path) -> Library:
    ignored: list[str] = []
    errors: list[str] = []
    sum_dir = root / "sum"
    no_ref_dir = root / "no_ref"
    with_ref_dir = root / "with_ref"
    for folder in (sum_dir, no_ref_dir, with_ref_dir):
        if not folder.is_dir():
            errors.append(f"Missing folder: audio/{folder.name}/")

    sums = _match(sum_dir, SUM_NAME, ignored)
    no_ref = _match(no_ref_dir, NO_REF_NAME, ignored)
    with_ref = _match(with_ref_dir, WITH_REF_NAME, ignored)
    if sum_dir.is_dir() and len(sums) == 0:
        errors.append("Put the unprocessed sum at audio/sum/sum.wav")
    if sum_dir.is_dir() and len(sums) > 1:
        errors.append("audio/sum/ must contain only sum.wav")
        sums = []
    if no_ref_dir.is_dir() and not no_ref:
        errors.append("Put mixes without a spectral target in audio/no_ref/, named no_ref_01.wav, no_ref_02.wav, …")
    if with_ref_dir.is_dir() and not with_ref:
        errors.append("Put mixes with a spectral target in audio/with_ref/, named with_ref_01.wav, with_ref_02.wav, …")
    return Library(
        sum_file=sums[0] if len(sums) == 1 else None,
        no_ref=no_ref,
        with_ref=with_ref,
        ignored=ignored,
        errors=errors,
    )


def _match(folder: Path, pattern: re.Pattern[str], ignored: list[str]) -> list[Path]:
    if not folder.is_dir():
        return []
    chosen = []
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() != ".wav":
            ignored.append(f"audio/{folder.name}/{path.name}")
            continue
        if pattern.match(path.name):
            chosen.append(path)
        else:
            ignored.append(f"audio/{folder.name}/{path.name}")
    return chosen
