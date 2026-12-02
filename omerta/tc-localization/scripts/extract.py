#!/usr/bin/env python3
"""Extract translatable strings from Omerta: City of Gangsters.

Reads ``Local/English.hpk`` (read-only), pulls out
``CurrentLanguage/Game.csv`` and writes a deduplicated source list plus a
layout that maps every CSV row to a unit.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from omerta_common import (
    CSV_MEMBER,
    GAME_ID,
    STEAM_APP_ID,
    extract_hpk,
    find_build_id,
    read_csv,
    sha256_bytes,
    unit_id,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-dir", required=True, type=Path)
    ap.add_argument("--hpk", default="hpk", help="hpk tool name or path")
    ap.add_argument("--out", type=Path, default=Path("translation/source.jsonl"))
    ap.add_argument("--layout", type=Path, default=Path("layout.json"))
    args = ap.parse_args()

    game_dir = args.game_dir.resolve()
    archive = game_dir / "Local" / "English.hpk"
    if not archive.is_file():
        ap.error(f"missing {archive}")

    with tempfile.TemporaryDirectory(prefix="omerta-extract-") as td:
        tree = Path(td)
        extract_hpk(args.hpk, archive, tree)
        csv_path = tree / CSV_MEMBER
        raw = csv_path.read_bytes()
        header, rows = read_csv(csv_path)

    if len(header) < 3:
        ap.error(f"unexpected CSV header: {header}")

    units: dict[str, str] = {}
    items = []
    for row_index, row in enumerate(rows):
        if len(row) < 3:
            continue
        text = row[2]
        if not text.strip():
            continue
        uid = unit_id(text)
        units.setdefault(uid, text)
        items.append({"row": row_index, "id": row[0] if row else "", "unit": uid})

    layout = {
        "version": 1,
        "game": GAME_ID,
        "steam_app_id": STEAM_APP_ID,
        "build_id": find_build_id(game_dir),
        "archive": "Local/English.hpk",
        "csv_member": CSV_MEMBER,
        "csv_sha256": sha256_bytes(raw),
        "header": header,
        "row_count": len(rows),
        "items": items,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as fh:
        for uid, text in units.items():
            fh.write(json.dumps({"id": uid, "text": text}, ensure_ascii=False) + "\n")
    args.layout.parent.mkdir(parents=True, exist_ok=True)
    args.layout.write_text(
        json.dumps(layout, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    chars = sum(len(v) for v in units.values())
    print(f"CSV rows               : {len(rows)}")
    print(f"Rows with text         : {len(items)}")
    print(f"Unique strings         : {len(units)}")
    print(f"Characters             : {chars:,}")
    print(f"Steam build id         : {layout['build_id']}")
    print(f"Wrote {args.out} and {args.layout}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
