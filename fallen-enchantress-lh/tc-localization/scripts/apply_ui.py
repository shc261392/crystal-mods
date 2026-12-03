#!/usr/bin/env python3
"""Translate the SDNXL UI XML strings and copy changed files into the payload.

The game's overlay/menu layouts under ``SDNXL`` carry their own text (Yes/No,
Cancel, mod-manager labels, ...). They are separate from ``data/English`` and
are not covered by the .str/XML project.

Text is written as CP950 to match the engine's narrow-string path. The optional
``--raise-buttons`` shifts the YESBUTTON/NOBUTTON Y coordinates up in
MessageBox.xml/MessageBox2.xml.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

TEXT_RE = re.compile(r"<Text(?:\s[^>]*)?>([^<]+)</Text>")
BUTTON_RE = re.compile(
    r'(<Control\s+Type\s*=\s*"Button"\s+Name\s*=\s*"(?:YESBUTTON|NOBUTTON)">\s*<Coordinates>)(\d+),\s*(\d+),\s*(\d+),\s*(\d+)(</Coordinates>)',
    re.I,
)


def load_map(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in path.read_text("utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            mapping[parts[0]] = parts[1]
    return mapping


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-dir", required=True, type=Path)
    ap.add_argument("--map", type=Path, default=Path("ui/sdnxl.tsv"))
    ap.add_argument("--out", type=Path, default=Path("payload"))
    ap.add_argument("--raise-buttons", type=int, default=0)
    ap.add_argument("--no-backup", action="store_true", help="Ignore .vortex_backup sources")
    args = ap.parse_args()

    mapping = load_map(args.map)
    root = args.game_dir.resolve() / "SDNXL"
    if not root.is_dir():
        ap.error(f"missing {root}")

    files = 0
    replacements = 0
    for path in sorted(root.rglob("*.xml")):
        rel = path.relative_to(root.parent)
        source = path
        if not args.no_backup:
            backup = path.with_name(path.name + ".vortex_backup")
            if backup.is_file():
                source = backup
        text = source.read_bytes().decode("latin-1")
        changed = False

        def sub(m: re.Match[str]) -> str:
            nonlocal replacements, changed
            value = m.group(1)
            target = mapping.get(value)
            if target is None:
                return m.group(0)
            replacements += 1
            changed = True
            return m.group(0).replace(value, target)

        text = TEXT_RE.sub(sub, text)

        if args.raise_buttons and path.name.lower() in {"messagebox.xml", "messagebox2.xml"}:
            def shift(m: re.Match[str]) -> str:
                nonlocal changed
                y = int(m.group(3)) - args.raise_buttons
                changed = True
                return f"{m.group(1)}{m.group(2)}, {y}, {m.group(4)}, {m.group(5)}{m.group(6)}"

            text = BUTTON_RE.sub(shift, text)

        if not changed:
            continue
        try:
            data = text.encode("cp950")
        except UnicodeEncodeError as exc:
            ap.error(f"cannot encode {rel} as cp950: {exc}")
        dest = args.out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        files += 1

    print(f"SDNXL files written : {files}")
    print(f"Text replacements  : {replacements}")
    if args.raise_buttons:
        print(f"Button Y raised by : {args.raise_buttons}px")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
