"""Shared helpers for the Omerta: City of Gangsters TC build.

The game stores all interface text in ``Local/English.hpk`` as
``CurrentLanguage/Game.csv`` (12 columns, UTF-8) plus a Cyrillic font. HPK
archives are read/written with the external ``hpk`` Rust tool
(https://github.com/nickelc/hpk).
"""

from __future__ import annotations

import csv
import hashlib
import shutil
import subprocess
from pathlib import Path

GAME_ID = "omerta-city-of-gangsters"
STEAM_APP_ID = "208520"
CSV_MEMBER = "CurrentLanguage/Game.csv"


def unit_id(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_hpk(hpk: str, *args: str) -> None:
    exe = shutil.which(hpk) or hpk
    result = subprocess.run([exe, *args], text=True, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"hpk {' '.join(args)} failed ({result.returncode}):\n"
            f"{result.stdout}\n{result.stderr}"
        )


def extract_hpk(hpk: str, archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    run_hpk(hpk, "extract", str(archive), str(dest))


def create_hpk(hpk: str, tree: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    run_hpk(hpk, "create", str(tree), str(out))


def read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise ValueError(f"empty CSV: {path}")
    return rows[0], rows[1:]


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(header)
        writer.writerows(rows)


def find_build_id(game_dir: Path) -> str | None:
    import re

    for parent in [game_dir, *game_dir.parents]:
        manifest = parent / f"appmanifest_{STEAM_APP_ID}.acf"
        if manifest.is_file():
            m = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text("utf-8", errors="replace"))
            return m.group(1) if m else None
    return None
