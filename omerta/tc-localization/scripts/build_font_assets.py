#!/usr/bin/env python3
"""Build CJK font replacements and rebuild Omerta's font HPKs.

``--generate`` creates seven Noto Sans TC instances renamed to the families the
game asks for (GnuolaneRg, Gnuolane Free Cyrillic, Droid Sans) and stores them
in ``assets/fonts/``. A normal build copies them into extracted copies of
``Packs/Fonts.hpk`` and ``Packs/CommonAssets.hpk`` and repacks those archives
into the payload. The game install is never modified.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from omerta_common import create_hpk, extract_hpk

# asset file, HPK member, family, subfamily, fullname, postscript, weight, italic
SPECS = [
    ("gnuolane-rg.ttf", "gnuolane rg.ttf", "GnuolaneRg", "Regular", "GnuolaneRg-Regular", "GnuolaneRg-Regular", 400, False),
    ("gnuolane-bd.ttf", "gnuolane bd.ttf", "GnuolaneRg", "Bold", "GnuolaneRg-Bold", "GnuolaneRg-Bold", 700, False),
    ("gnuolane-rg-it.ttf", "gnuolane rg it.ttf", "GnuolaneRg", "Italic", "GnuolaneRg-Italic", "GnuolaneRg-Italic", 400, True),
    ("gnuolane-bd-it.ttf", "gnuolane bd it.ttf", "GnuolaneRg", "Bold Italic", "GnuolaneRg-BoldItalic", "GnuolaneRg-BoldItalic", 700, True),
    ("gnuolane-cyrillic.ttf", "gnuolane_free_cyrillic.ttf", "Gnuolane Free Cyrillic", "Regular", "GnuolaneFreeCyrillic", "GnuolaneFreeCyrillic", 400, False),
    ("droid-regular.ttf", "Fonts/DroidSans.ttf", "Droid Sans", "Regular", "Droid Sans", "DroidSans", 400, False),
    ("droid-bold.ttf", "Fonts/DroidSans-Bold.ttf", "Droid Sans", "Bold", "Droid Sans Bold", "DroidSans-Bold", 700, False),
]


def project_chars(project: Path) -> set[str]:
    chars: set[str] = set()
    for name in ("source.jsonl", "state.jsonl"):
        path = project / "translation" / name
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


def generate(project: Path, assets: Path, font_python: str, source_vf: Path) -> None:
    assets.mkdir(parents=True, exist_ok=True)
    builder = Path(__file__).resolve().parents[3] / "tools" / "python" / "font-build" / "build_tc_font.py"
    charset = assets / "charset.txt"
    charset.write_text("".join(sorted(project_chars(project))), encoding="utf-8")
    for asset, _member, family, subfamily, fullname, postscript, weight, italic in SPECS:
        cmd = [
            font_python,
            str(builder),
            "--source-vf",
            str(source_vf),
            "--chars-from",
            str(project / "translation" / "source.jsonl"),
            "--chars-from",
            str(project / "translation" / "state.jsonl"),
            "--out",
            str(assets / asset),
            "--family",
            family,
            "--subfamily",
            subfamily,
            "--fullname",
            fullname,
            "--postscript",
            postscript,
            "--weight",
            str(weight),
        ]
        if italic:
            cmd.append("--italic")
        subprocess.run(cmd, check=True)


def verify(project: Path, assets: Path) -> None:
    charset_path = assets / "charset.txt"
    if not charset_path.exists():
        raise SystemExit("missing assets/fonts/charset.txt; run `make fonts` first")
    missing = sorted(project_chars(project) - set(charset_path.read_text("utf-8")))
    if missing:
        raise SystemExit(
            "translation uses characters missing from the fonts: "
            + "".join(missing[:40])
            + "\nrun `make fonts` to regenerate them"
        )


def build_archives(game_dir: Path, payload: Path, hpk: str, assets: Path) -> None:
    fonts_archive = game_dir / "Packs" / "Fonts.hpk"
    common_archive = game_dir / "Packs" / "CommonAssets.hpk"

    with tempfile.TemporaryDirectory(prefix="omerta-fonts-") as td:
        tree = Path(td)
        extract_hpk(hpk, fonts_archive, tree)
        for asset, member, *_ in SPECS:
            if "/" in member:
                continue
            shutil.copy2(assets / asset, tree / member)
        create_hpk(hpk, tree, payload / "Packs" / "Fonts.hpk")

    with tempfile.TemporaryDirectory(prefix="omerta-common-") as td:
        tree = Path(td)
        extract_hpk(hpk, common_archive, tree)
        for asset, member, *_ in SPECS:
            if not member.startswith("Fonts/"):
                continue
            dest = tree / member
            if not dest.exists():
                raise SystemExit(f"member missing from CommonAssets.hpk: {member}")
            shutil.copy2(assets / asset, dest)
        create_hpk(hpk, tree, payload / "Packs" / "CommonAssets.hpk")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-dir", type=Path, required=True)
    ap.add_argument("--hpk", default="hpk")
    ap.add_argument("--project", type=Path, default=Path("."))
    ap.add_argument("--payload", type=Path, default=Path("payload"))
    ap.add_argument("--assets", type=Path, default=Path("assets/fonts"))
    ap.add_argument("--source-vf", type=Path, default=Path(".cache/NotoSansTC-VF.ttf"))
    ap.add_argument("--font-python", default=sys.executable)
    ap.add_argument("--generate", action="store_true")
    args = ap.parse_args()

    if args.generate:
        if not args.source_vf.exists():
            ap.error(f"missing variable font: {args.source_vf}")
        generate(args.project, args.assets, args.font_python, args.source_vf)

    verify(args.project, args.assets)
    build_archives(args.game_dir.resolve(), args.payload, args.hpk, args.assets)

    license_src = args.assets / "OFL.txt"
    if license_src.exists():
        dest = args.payload / "Packs" / "NotoSansTC-OFL.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(license_src, dest)

    print(f"Font HPKs written under {args.payload / 'Packs'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
