#!/usr/bin/env python3
"""Export human-review tables from the translation project.

Writes two tab-separated files under ``review/``:

  glossary-review.tsv  names, titles and UI terms for terminology review
  review-all.tsv       every source/target pair with status and source file

Tabs/newlines inside fields are escaped as ``\\t`` / ``\\n`` so the files open
cleanly in Excel/LibreOffice.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

NAME_TAGS = {
    "DisplayName",
    "UnitDisplayName",
    "ShortName",
    "DisplayNameShort",
    "TerrainName",
    "Title",
}

# Only treat display names from entity/scenario files as glossary terms; stat
# and effect DisplayNames (CoreSpells, Effects, Core Improvements, ...) belong
# in review-all.tsv, not in the name list.
NAME_FILE_HINTS = (
    "CoreUnits.xml",
    "CoreMonsterUnitTypes.xml",
    "CoreAIUnits.xml",
    "HistoricalFigures.xml",
    "CoreFactions",
    "CoreLeaders",
    "CoreRaceConfigs",
    "CoreGoodieHuts.xml",
    "Wildlands.xml",
    "Scenarios/",
    "Core World/",
)


def is_name_like(text: str) -> bool:
    if not text or not any(c.isalpha() for c in text):
        return False
    if text.startswith(("%", "+", "-")):
        return False
    if "_" in text and " " not in text:  # internal tile/entity IDs
        return False
    if text.lower().endswith((".png", ".xml", ".dds", ".tga", ".jpg")):
        return False
    return True


def esc(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def load_rows(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    return {rec["id"]: rec for rec in (json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, default=Path("."))
    ap.add_argument("--layout", type=Path, default=Path("layout.json"))
    ap.add_argument("--out", type=Path, default=Path("review"))
    args = ap.parse_args()

    source = {rec["id"]: rec["text"] for rec in (json.loads(line) for line in (args.project / "translation/source.jsonl").read_text("utf-8").splitlines() if line.strip())}
    state = load_rows(args.project / "translation/state.jsonl")
    layout = json.loads(args.layout.read_text("utf-8")) if args.layout.exists() else {"files": {}, "str": {}}

    unit_file: dict[str, str] = {}
    unit_tag: dict[str, str] = {}
    occurrences: Counter[str] = Counter()
    for rel, meta in layout.get("files", {}).items():
        for item in meta.get("items", []):
            unit_file.setdefault(item["unit"], rel)
            unit_tag.setdefault(item["unit"], item["tag"])
            occurrences[item["unit"]] += 1
    for item in layout.get("str", {}).get("elemental.str", {}).get("items", []):
        unit_file.setdefault(item["unit"], "elemental.str")
        unit_tag.setdefault(item["unit"], "str")
        occurrences[item["unit"]] += 1

    glossary: dict[str, str] = {}
    gpath = args.project / "translation/glossary.tsv"
    if gpath.exists():
        for line in gpath.read_text("utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0]:
                glossary[parts[0]] = parts[1]

    args.out.mkdir(parents=True, exist_ok=True)
    all_path = args.out / "review-all.tsv"
    with all_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("id\tfile\ttag\tstatus\tenglish\tchinese\n")
        for uid, text in source.items():
            rec = state.get(uid, {})
            target = rec.get("manual") if rec.get("manual") is not None else rec.get("machine")
            fh.write(
                "\t".join(
                    [
                        uid,
                        unit_file.get(uid, ""),
                        unit_tag.get(uid, ""),
                        rec.get("status", "pending"),
                        esc(text),
                        esc(target or ""),
                    ]
                )
                + "\n"
            )

    terms: list[tuple[str, str, str, str, int]] = []
    for uid, text in source.items():
        tag = unit_tag.get(uid, "str")
        file = unit_file.get(uid, "")
        if text in glossary:
            kind = "glossary"
        elif tag in NAME_TAGS and any(hint in file for hint in NAME_FILE_HINTS) and is_name_like(text):
            kind = tag
        else:
            continue
        rec = state.get(uid, {})
        target = rec.get("manual") if rec.get("manual") is not None else rec.get("machine")
        if not target:
            target = glossary.get(text, "")
        terms.append((kind, text, target or "", file, occurrences.get(uid, 1)))
    for src, tgt in glossary.items():
        if not any(t[1] == src for t in terms):
            terms.append(("glossary", src, tgt, "", 0))

    terms.sort(key=lambda t: (t[0], t[1].lower()))
    gloss_path = args.out / "glossary-review.tsv"
    with gloss_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("kind\tenglish\tchinese\tfile\toccurrences\n")
        for kind, src, tgt, file, count in terms:
            fh.write("\t".join([kind, esc(src), esc(tgt), file, str(count)]) + "\n")

    print(f"Wrote {all_path} ({len(source)} rows)")
    print(f"Wrote {gloss_path} ({len(terms)} terms)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
