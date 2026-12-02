#!/usr/bin/env python3
"""Apply hand-written translations from ``manual.jsonl`` to a project state.

Each line is ``{"id": "...", "text": "..."}``. Manual entries take precedence
over machine output and are marked ``reviewed`` (not ``final`` until in-game
review).

Usage: python3 apply_manual.py <project-dir>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bulk_translate as bulk


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir", type=Path)
    args = ap.parse_args()

    root = args.project_dir
    manual = bulk.read_jsonl(root / "manual.jsonl")
    if not manual:
        print("no manual.jsonl entries")
        return 0
    source_units = bulk.read_jsonl(root / "source.jsonl")
    units = {u["id"]: u["text"] for u in source_units}
    state = {rec["id"]: rec for rec in bulk.read_jsonl(root / "state.jsonl")}

    applied = 0
    for rec in manual:
        uid, text = rec["id"], rec["text"]
        if uid not in units:
            print(f"  skip unknown id {uid}")
            continue
        placeholder = r"(?<![0-9%])%[-+ 0#]*\d*(?:\.\d+)?[sdifuxXeEgGcC]|\{\d+\}"
        if [m.group(0) for m in re.finditer(placeholder, units[uid])] != [
            m.group(0) for m in re.finditer(placeholder, text)
        ]:
            raise SystemExit(f"placeholder mismatch in manual entry {uid}")
        state[uid]["manual"] = text
        state[uid]["status"] = "reviewed"
        applied += 1
    (root / "state.jsonl").write_text(
        "\n".join(json.dumps(state[u["id"]], ensure_ascii=False) for u in source_units) + "\n",
        encoding="utf-8",
    )
    print(f"Applied {applied} manual translation(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
