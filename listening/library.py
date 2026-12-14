"""Find the excerpts the page is allowed to play."""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass
from pathlib import Path

# Any audio file dropped in these folders joins the random draw.
FOLDERS = {
    "sum": "unprocessed",
    "no_ref": "mixednoreference",
    "with_ref": "mixedwithreference",
}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".flac", ".aiff", ".aif", ".ogg"}


@dataclass
class Library:
    unprocessed: list[Path]
    no_ref: list[Path]
    with_ref: list[Path]
    ignored: list[str]
    errors: list[str]

    @property
    def ready(self) -> bool:
        return bool(self.unprocessed and self.no_ref and self.with_ref)


def scan(root: Path) -> Library:
    ignored: list[str] = []
    errors: list[str] = []
    found = {
        "sum": _audio_files(root / FOLDERS["sum"], ignored),
        "no_ref": _audio_files(root / FOLDERS["no_ref"], ignored),
        "with_ref": _audio_files(root / FOLDERS["with_ref"], ignored),
    }
    prompts = {
        "sum": "Add at least one audio file to unprocessed/ (the unprocessed sum).",
        "no_ref": "Add at least one audio file to mixednoreference/.",
        "with_ref": "Add at least one audio file to mixedwithreference/.",
    }
    for key, folder_name in FOLDERS.items():
        folder = root / folder_name
        if not folder.is_dir():
            errors.append(f"Missing folder: {folder_name}/")
        elif not found[key]:
            errors.append(prompts[key])
    return Library(
        unprocessed=found["sum"],
        no_ref=found["no_ref"],
        with_ref=found["with_ref"],
        ignored=ignored,
        errors=errors,
    )


def folder_for(kind: str) -> str:
    return FOLDERS[kind]


def file_token(kind: str, path: Path, secret: str) -> str:
    """Stable address for one exact file. Replacing the file changes the address."""
    stat = path.stat()
    message = f"{kind}\n{path.name}\n{stat.st_mtime_ns}\n{stat.st_size}".encode()
    digest = hmac.new(secret.encode(), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:18]).decode().rstrip("=")


def resolve_token(root: Path, token: str, secret: str) -> Path | None:
    for kind, folder_name in FOLDERS.items():
        folder = root / folder_name
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            candidate = file_token(kind, path, secret)
            if len(candidate) == len(token) and hmac.compare_digest(candidate, token):
                return path.resolve()
    return None


def _audio_files(folder: Path, ignored: list[str]) -> list[Path]:
    if not folder.is_dir():
        return []
    chosen = []
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() in AUDIO_EXTENSIONS:
            chosen.append(path)
        elif path.name != ".gitkeep":
            ignored.append(f"{folder.name}/{path.name}")
    return chosen
