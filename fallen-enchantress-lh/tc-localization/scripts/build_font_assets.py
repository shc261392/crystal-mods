#!/usr/bin/env python3
"""Build the FE font assets and the Register/FontSwap configuration.

``--generate`` instances/subset Noto Sans TC and writes the fonts plus a
``charset.txt`` into ``assets/fonts/``. A normal build just copies those files
and verifies that every character in the current translation is covered.

The fonts are OFL-licensed Noto Sans TC, renamed to the families named in
``Fonts/Register.ini``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

FAMILY_REGULAR = "Noto Sans TC"
FAMILY_BOLD = "Noto Sans TC Bold"
FAMILY_SERIF = "Noto Serif TC"
FAMILY_SERIF_BOLD = "Noto Serif TC Bold"

REGISTER_INI = """[Settings]
Count = 4

; Slots 0/1 are the serif CJK faces (book/lore), slots 2/3 the sans UI faces.
; The original BankGothic/Trajan/Tempus/Segoe faces are no longer registered;
; FontSwap remaps every request to the four faces below.
[Font0]
FaceName = {serif}
FileName = NotoSerifTC-Regular.ttf

[Font1]
FaceName = {serif_bold}
FileName = NotoSerifTC-Bold.ttf

[Font2]
FaceName = {regular}
FileName = NotoSansTC-Regular.ttf

[Font3]
FaceName = {bold}
FileName = NotoSansTC-Bold.ttf
"""

FONTSWAP_INI = """\
; FE font replacement table — Traditional Chinese patch
; Hybrid mapping: book/lore faces use Noto Serif TC; menus, tooltips and
; buttons use Noto Sans TC. All four faces are registered in Register.ini.

[Global]
NoItalicsXP = 0

[Arial Weight 400]
Face = {regular}

[Arial Weight 700]
Face = {bold}

[Trajan Pro Weight 400]
Face = {serif}

[Trajan Pro Weight 700]
Face = {serif_bold}

[Tahoma Weight 400]
Face = {regular}
SmallHeight = 1
Height = 1
DWriteHeightDiff = -1

[Tahoma Weight 700]
Face = {bold}
Special = 1
SmallHeight = 1
Height = 1
DWriteHeightDiff = -1

[Times New Roman Weight 400]
Face = {serif}

[Times New Roman Weight 700]
Face = {serif_bold}

[BankGothic Md BT Weight 400]
Face = {serif}

[Verdana Weight 400]
Face = {regular}

[Verdana Weight 700]
Face = {bold}

[Tempus Sans ITC Weight 400]
Face = {regular}

[Segoe UI Weight 400]
Face = {regular}

[Segoe UI SemiBold Weight 400]
Face = {bold}
"""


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


def generate(
    project: Path, assets: Path, font_python: str, source_vf: Path, serif_vf: Path
) -> None:
    assets.mkdir(parents=True, exist_ok=True)
    builder = Path(__file__).resolve().parents[3] / "tools" / "python" / "font-build" / "build_tc_font.py"
    chars = project_chars(project)
    charset = assets / "charset.txt"
    charset.write_text("".join(sorted(chars)), encoding="utf-8")

    common = [
        font_python,
        str(builder),
        "--chars-from",
        str(project / "translation" / "source.jsonl"),
        "--chars-from",
        str(project / "translation" / "state.jsonl"),
    ]
    jobs = [
        (source_vf, "NotoSansTC-Regular.ttf", FAMILY_REGULAR, "Regular", FAMILY_REGULAR, "NotoSansTC-Regular", 400),
        (source_vf, "NotoSansTC-Bold.ttf", FAMILY_BOLD, "Bold", FAMILY_BOLD, "NotoSansTC-Bold", 700),
        (serif_vf, "NotoSerifTC-Regular.ttf", FAMILY_SERIF, "Regular", FAMILY_SERIF, "NotoSerifTC-Regular", 400),
        (serif_vf, "NotoSerifTC-Bold.ttf", FAMILY_SERIF_BOLD, "Bold", FAMILY_SERIF_BOLD, "NotoSerifTC-Bold", 700),
    ]
    for vf, filename, family, subfamily, fullname, postscript, weight in jobs:
        subprocess.run(
            [
                *common,
                "--source-vf",
                str(vf),
                "--out",
                str(assets / filename),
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
            ],
            check=True,
        )


def verify(project: Path, assets: Path) -> None:
    charset_path = assets / "charset.txt"
    if not charset_path.exists():
        raise SystemExit("missing assets/fonts/charset.txt; run `make fonts` first")
    covered = set(charset_path.read_text("utf-8"))
    missing = sorted(project_chars(project) - covered)
    if missing:
        raise SystemExit(
            "translation uses characters missing from the fonts: "
            + "".join(missing[:40])
            + "\nrun `make fonts` to regenerate them"
        )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, default=Path("."))
    ap.add_argument("--payload", type=Path, default=Path("payload"))
    ap.add_argument("--assets", type=Path, default=Path("assets/fonts"))
    ap.add_argument("--source-vf", type=Path, default=Path(".cache/NotoSansTC-VF.ttf"))
    ap.add_argument("--serif-vf", type=Path, default=Path(".cache/NotoSerifTC-VF.ttf"))
    ap.add_argument("--font-python", default=sys.executable)
    ap.add_argument("--generate", action="store_true")
    args = ap.parse_args()

    if args.generate:
        for path in (args.source_vf, args.serif_vf):
            if not path.exists():
                ap.error(f"missing variable font: {path}")
        generate(args.project, args.assets, args.font_python, args.source_vf, args.serif_vf)

    verify(args.project, args.assets)

    dest = args.payload / "Fonts"
    dest.mkdir(parents=True, exist_ok=True)
    for name in (
        "NotoSansTC-Regular.ttf",
        "NotoSansTC-Bold.ttf",
        "NotoSerifTC-Regular.ttf",
        "NotoSerifTC-Bold.ttf",
    ):
        src = args.assets / name
        if not src.exists():
            ap.error(f"missing {src}; run with --generate")
        shutil.copy2(src, dest / name)

    (dest / "Register.ini").write_text(
        REGISTER_INI.format(
            regular=FAMILY_REGULAR,
            bold=FAMILY_BOLD,
            serif=FAMILY_SERIF,
            serif_bold=FAMILY_SERIF_BOLD,
        ),
        encoding="utf-8",
    )
    (args.payload / "FontSwap.ini").write_text(
        FONTSWAP_INI.format(
            regular=FAMILY_REGULAR,
            bold=FAMILY_BOLD,
            serif=FAMILY_SERIF,
            serif_bold=FAMILY_SERIF_BOLD,
        ),
        encoding="utf-8",
    )

    license_src = args.assets / "OFL.txt"
    if license_src.exists():
        shutil.copy2(license_src, dest / "NotoSansTC-OFL.txt")

    print(f"Font assets written to {dest} and {args.payload / 'FontSwap.ini'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
