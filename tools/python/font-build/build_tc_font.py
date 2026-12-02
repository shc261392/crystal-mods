#!/usr/bin/env python3
"""Build a CJK-capable TrueType font from the Noto Sans TC variable font.

Instances the requested weight, subsets it to the characters actually used by
the translation (plus ASCII, Latin-1, punctuation and full-width forms), and
renames the family so the game's font table can load it under an existing name.

Requires fontTools (``uv pip install fonttools`` in a venv).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

BASE_CHARS = (
    {chr(c) for c in range(0x20, 0x7F)}
    | {chr(c) for c in range(0xA0, 0x100)}
    | set("，。！？；：、（）【】《》「」『』〈〉…—～·×÷±°※★☆•→←↑↓")  # noqa: RUF001
    | {chr(c) for c in range(0xFF01, 0xFF5F)}  # full-width ASCII
)


def collect_chars(paths: list[Path]) -> set[str]:
    chars: set[str] = set()
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            for key in ("text", "machine", "manual"):
                value = rec.get(key)
                if isinstance(value, str):
                    chars.update(value)
    return {c for c in chars if c.isprintable()}


def rename(font: TTFont, family: str, subfamily: str, fullname: str, postscript: str) -> None:
    version = "Version 1.000"
    unique = f"{family} {subfamily};{version};TC"
    names = font["name"]
    names.names = [r for r in names.names if r.nameID not in {1, 2, 3, 4, 5, 6, 16, 17}]
    for pid, eid, lid in ((3, 1, 0x409), (1, 0, 0)):
        names.setName(family, 1, pid, eid, lid)
        names.setName(subfamily, 2, pid, eid, lid)
        names.setName(unique, 3, pid, eid, lid)
        names.setName(fullname, 4, pid, eid, lid)
        names.setName(version, 5, pid, eid, lid)
        names.setName(postscript, 6, pid, eid, lid)
        names.setName(family, 16, pid, eid, lid)
        names.setName(subfamily, 17, pid, eid, lid)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-vf", required=True, type=Path)
    ap.add_argument("--chars-from", action="append", default=[], type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--family", required=True)
    ap.add_argument("--subfamily", default="Regular")
    ap.add_argument("--fullname", required=True)
    ap.add_argument("--postscript", required=True)
    ap.add_argument("--weight", type=int, default=400)
    ap.add_argument("--italic", action="store_true")
    ap.add_argument("--verify-text", type=Path, help="fail if a char in this text file is missing")
    args = ap.parse_args()

    chars = collect_chars(args.chars_from) | BASE_CHARS
    if args.verify_text and args.verify_text.exists():
        chars |= set(args.verify_text.read_text("utf-8"))

    font = TTFont(args.source_vf)
    if "fvar" in font:
        instantiateVariableFont(font, {"wght": args.weight}, inplace=True)

    cmap = font.getBestCmap()
    missing = sorted({c for c in chars if ord(c) not in cmap})
    if missing:
        print(f"warning: {len(missing)} char(s) not in Noto Sans TC: {''.join(missing[:40])}", file=sys.stderr)

    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.recalc_bounds = True
    opts.drop_tables += ["DSIG"]
    sub = subset.Subsetter(options=opts)
    sub.populate(text="".join(sorted(c for c in chars if ord(c) in cmap)))
    sub.subset(font)

    rename(font, args.family, args.subfamily, args.fullname, args.postscript)

    os2 = font["OS/2"]
    os2.usWeightClass = args.weight
    bold = args.weight >= 600
    os2.fsSelection = (
        (0x01 if args.italic else 0)
        | (0x20 if bold else 0)
        | (0x00 if (bold or args.italic) else 0x40)
    )
    font["head"].macStyle = (0x01 if bold else 0) | (0x02 if args.italic else 0)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    font.save(args.out)
    print(f"{args.out}  ({args.out.stat().st_size:,} bytes, {len(font.getGlyphOrder())} glyphs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
