#!/usr/bin/env python3
"""Extract translatable strings from Fallen Enchantress: Legendary Heroes.

Reads the installed game (read-only) and writes:

  translation/source.jsonl   one unique string per line: {"id", "text"}
  layout.json                where every unit occurs (file/ordinal or str key)

The layout is what ``apply.py`` uses to write the translation back into copies of
the original files without touching the game installation.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fe_common import (
    FALLBACK_TAGS,
    decode_str,
    decode_xml,
    iter_xml_matches,
    relative_files,
    scan_str,
    sha256_bytes,
    translate_tags,
    unit_id,
    xml_unescape,
)

GAME_ID = "fallen-enchantress-legendary-heroes"
STEAM_APP_ID = "228260"


def find_build_id(game_dir: Path) -> str | None:
    for parent in [game_dir, *game_dir.parents]:
        manifest = parent / f"appmanifest_{STEAM_APP_ID}.acf"
        if manifest.is_file():
            m = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text("utf-8", errors="replace"))
            return m.group(1) if m else None
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-dir", required=True, type=Path, help="FE Legendary Heroes install folder")
    ap.add_argument("--out", type=Path, default=Path("translation/source.jsonl"))
    ap.add_argument("--layout", type=Path, default=Path("layout.json"))
    ap.add_argument("--data-subdir", default="data/English")
    ap.add_argument("--no-backup", action="store_true", help="Ignore .vortex_backup sources")
    args = ap.parse_args()

    game_dir = args.game_dir.resolve()
    data_dir = game_dir / args.data_subdir
    if not data_dir.is_dir():
        ap.error(f"not a game data folder: {data_dir}")
    str_path = data_dir / "elemental.str"
    if not str_path.is_file():
        ap.error(f"missing {str_path}")

    def source_path(path: Path) -> Path:
        """Prefer the vanilla Vortex backup when the mod is deployed."""
        if args.no_backup:
            return path
        backup = path.with_name(path.name + ".vortex_backup")
        return backup if backup.is_file() else path

    units: dict[str, str] = {}
    layout: dict = {
        "version": 1,
        "game": GAME_ID,
        "steam_app_id": STEAM_APP_ID,
        "build_id": find_build_id(game_dir),
        "data_subdir": args.data_subdir,
        "files": {},
        "str": {},
    }

    xml_files = relative_files(data_dir, "*.xml")
    occurrences = 0
    for path in xml_files:
        rel = path.relative_to(data_dir).as_posix()
        raw = source_path(path).read_bytes()
        text, encoding = decode_xml(raw)
        tags = sorted(set(translate_tags(text)) | FALLBACK_TAGS)
        if not tags:
            continue
        items = []
        for match in iter_xml_matches(text, tags):
            value = xml_unescape(match.inner).strip()
            if not value:
                continue
            # Fallback fields are leaf text; a value containing markup means the
            # tag wraps a structure (e.g. old FlavorText/Objective) and must not
            # be translated as a single string.
            if match.tag in FALLBACK_TAGS and ("<" in value or ">" in value):
                continue
            uid = unit_id(value)
            units.setdefault(uid, value)
            items.append({"ordinal": len(items), "tag": match.tag, "unit": uid})
            occurrences += 1
        if items:
            layout["files"][rel] = {
                "sha256": sha256_bytes(raw),
                "encoding": encoding,
                "items": items,
            }

    str_raw = source_path(str_path).read_bytes()
    str_text = decode_str(str_raw)
    str_items = []
    for entry in scan_str(str_text):
        value = entry.value.strip()
        if not value:
            continue
        uid = unit_id(value)
        units.setdefault(uid, value)
        str_items.append(
            {
                "section": entry.section,
                "key": entry.key,
                "occurrence": entry.occurrence,
                "unit": uid,
            }
        )
        occurrences += 1
    layout["str"]["elemental.str"] = {
        "sha256": sha256_bytes(str_raw),
        "items": str_items,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as fh:
        for uid, value in units.items():
            fh.write(json.dumps({"id": uid, "text": value}, ensure_ascii=False) + "\n")

    args.layout.parent.mkdir(parents=True, exist_ok=True)
    args.layout.write_text(
        json.dumps(layout, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    chars = sum(len(v) for v in units.values())
    print(f"XML files scanned      : {len(xml_files)}")
    print(f"XML files with units   : {len(layout['files'])}")
    print(f"STR entries with units : {len(str_items)}")
    print(f"Occurrences            : {occurrences}")
    print(f"Unique strings         : {len(units)}")
    print(f"Characters             : {chars:,}")
    print(f"Steam build id         : {layout['build_id']}")
    print(f"Wrote {args.out} and {args.layout}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
