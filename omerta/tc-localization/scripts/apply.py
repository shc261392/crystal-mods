#!/usr/bin/env python3
"""Apply translated strings to Omerta's Game.csv and rebuild English.hpk.

The game install is never modified. The rebuilt archive is written to the
payload tree:

  payload/Local/English.hpk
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
    create_hpk,
    extract_hpk,
    read_csv,
    sha256_bytes,
    write_csv,
)


def load_state(path: Path, require_final: bool) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        text = rec.get("manual") if rec.get("manual") is not None else rec.get("machine")
        if not text:
            continue
        if require_final and rec.get("status") != "final":
            continue
        out[rec["id"]] = text
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-dir", required=True, type=Path)
    ap.add_argument("--hpk", default="hpk", help="hpk tool name or path")
    ap.add_argument("--layout", type=Path, default=Path("layout.json"))
    ap.add_argument("--state", type=Path, default=Path("translation/state.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("payload"))
    ap.add_argument("--require-final", action="store_true")
    args = ap.parse_args()

    game_dir = args.game_dir.resolve()
    layout = json.loads(args.layout.read_text("utf-8"))
    archive = game_dir / layout["archive"]
    state = load_state(args.state, args.require_final)

    with tempfile.TemporaryDirectory(prefix="omerta-apply-") as td:
        tree = Path(td)
        extract_hpk(args.hpk, archive, tree)
        csv_path = tree / CSV_MEMBER
        raw = csv_path.read_bytes()
        if sha256_bytes(raw) != layout["csv_sha256"]:
            ap.error("Game.csv changed since extraction (re-run extract.py)")
        header, rows = read_csv(csv_path)

        applied = 0
        missing = 0
        for item in layout["items"]:
            row = rows[item["row"]]
            target = state.get(item["unit"])
            if target is None:
                missing += 1
                continue
            row[2] = target
            applied += 1

        write_csv(csv_path, header, rows)

        out_archive = args.out / layout["archive"]
        create_hpk(args.hpk, tree, out_archive)

    # Round-trip check: the new archive must return the translations we wrote.
    with tempfile.TemporaryDirectory(prefix="omerta-verify-") as td:
        verify_tree = Path(td)
        extract_hpk(args.hpk, out_archive, verify_tree)
        vheader, vrows = read_csv(verify_tree / CSV_MEMBER)
    if vheader != header or len(vrows) != len(rows):
        raise SystemExit("verification failed: header/row count changed")
    for item in layout["items"]:
        target = state.get(item["unit"])
        if target is not None and vrows[item["row"]][2] != target:
            raise SystemExit(f"verification failed at row {item['row']}")

    print(f"State entries usable : {len(state)}")
    print(f"Rows translated      : {applied} / {len(layout['items'])}")
    print(f"Rows still English   : {missing}")
    print(f"Wrote                : {out_archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
