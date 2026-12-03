#!/usr/bin/env python3
"""Apply translated strings to copies of the FE game files.

Reads the read-only game install plus ``layout.json`` and the translation
state, and writes a mod payload tree (default ``payload/``) containing only the
files that actually changed:

  payload/data/English/**.xml      (rewritten as UTF-8)
  payload/data/English/elemental.str

The game install is never modified.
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
    render_str_value,
    scan_str,
    set_xml_encoding,
    sha256_bytes,
    translate_tags,
    xml_escape,
    xml_unescape,
)


# Book/lore controls only break lines at spaces; unspaced Chinese runs past the
# page. Hard-wrap these fields at the page width during the build.
WRAP_TAGS = {"BodyText", "Backstory", "LorebookIntroText", "LongDescription"}
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_WRAP_TOKEN_RE = re.compile(
    r"\[[A-Za-z_][A-Za-z0-9_]*\]"                     # [L_LeaderName]
    r"|<[^<>\n]{1,120}>"                             # <tag>
    r"|%[-+ 0#]*\d*(?:\.\d+)?[sdifuxXeEgGcC]|\{\d+\}"  # placeholders
    r"|[A-Za-z0-9_'’.,:;!?()\-]+"                     # ASCII word
    r"|\s+"                                          # whitespace
    r"|.",                                           # any CJK/symbol
    re.S,
)


def wrap_cjk(text: str, width: int) -> str:
    """Hard-wrap CJK paragraphs to ``width`` characters, preserving paragraphs.

    ASCII-only text is left alone. Existing newlines are paragraph breaks.
    Placeholder tokens are kept intact.
    """
    if width <= 0:
        return text
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = []
    for paragraph in text.split("\n"):
        if not paragraph.strip() or not _CJK_RE.search(paragraph):
            paragraphs.append(paragraph)
            continue
        lines: list[str] = []
        line = ""
        count = 0
        for token in _WRAP_TOKEN_RE.findall(paragraph):
            if token.isspace():
                if line and not line.endswith(" "):
                    line += " "
                continue
            if token.startswith(("[", "<", "%", "{")):
                token_width = 1
            elif _CJK_RE.match(token):
                token_width = 1
            else:
                token_width = len(token)
            if count + token_width > width and line:
                if token[0] in "。，！？；：、）】》」』":
                    line += token
                    lines.append(line.rstrip())
                    line = ""
                    count = 0
                    continue
                lines.append(line.rstrip())
                line = ""
                count = 0
            line += token
            count += token_width
        if line.strip():
            lines.append(line.rstrip())
        paragraphs.append("\r\n".join(lines))
    return "\r\n".join(paragraphs)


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
    ap.add_argument("--layout", type=Path, default=Path("layout.json"))
    ap.add_argument("--state", type=Path, default=Path("translation/state.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("payload"))
    ap.add_argument("--require-final", action="store_true")
    ap.add_argument(
        "--str-encoding",
        default="cp950",
        help="Encoding for elemental.str (the game uses the system ANSI code page; 950 on zh-TW)",
    )
    ap.add_argument(
        "--xml-encoding",
        default="cp950",
        help="Encoding for translated XML (the UI narrow-string path also uses the ANSI code page)",
    )
    ap.add_argument(
        "--wrap-width",
        type=int,
        default=24,
        help="Hard-wrap book/lore CJK text at this many characters (0 = disabled)",
    )
    ap.add_argument("--no-backup", action="store_true", help="Ignore .vortex_backup sources")
    args = ap.parse_args()

    def source_bytes(rel: str, expected: str) -> bytes:
        """Read the vanilla source, preferring Vortex's .vortex_backup copy.

        Building while the mod is deployed would otherwise read the deployed
        (already translated) file and fail the hash check.
        """
        base = data_dir / rel
        candidates = [] if args.no_backup else [base.with_name(base.name + ".vortex_backup")]
        candidates.append(base)
        for candidate in candidates:
            if candidate.is_file():
                raw = candidate.read_bytes()
                if sha256_bytes(raw) == expected:
                    return raw
        ap.error(f"source changed since extraction: {rel} (purge the mod or restore the backup)")
        raise AssertionError("unreachable")

    game_dir = args.game_dir.resolve()
    layout = json.loads(args.layout.read_text("utf-8"))
    data_dir = game_dir / layout["data_subdir"]
    state = load_state(args.state, args.require_final)

    files_written = 0
    units_applied = 0
    units_missing = 0
    changed_units = 0

    for rel, meta in sorted(layout["files"].items()):
        raw = source_bytes(rel, meta["sha256"])
        text, _ = decode_xml(raw)
        tags = sorted(set(translate_tags(text)) | FALLBACK_TAGS)
        all_matches = iter_xml_matches(text, tags)

        def usable(match) -> bool:
            value = xml_unescape(match.inner).strip()
            if not value:
                return False
            return not (match.tag in FALLBACK_TAGS and ("<" in value or ">" in value))

        matches = [m for m in all_matches if usable(m)]
        if len(matches) != len(meta["items"]):
            ap.error(f"layout mismatch for {rel}: {len(matches)} != {len(meta['items'])}")

        replacements = []
        for item, match in zip(meta["items"], matches, strict=True):
            if item["tag"] != match.tag:
                ap.error(f"tag mismatch in {rel} at ordinal {item['ordinal']}: {match.tag} != {item['tag']}")
            target = state.get(item["unit"])
            changed_units += 1
            if target is None:
                units_missing += 1
                continue
            units_applied += 1
            if match.tag in WRAP_TAGS:
                target = wrap_cjk(target, args.wrap_width)
            replacements.append((match.start, match.end, xml_escape(target)))

        if replacements:
            for start, end, value in reversed(replacements):
                text = text[:start] + value + text[end:]
            text = set_xml_encoding(text, args.xml_encoding)
            dest = args.out / layout["data_subdir"] / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = text.encode(args.xml_encoding)
            except UnicodeEncodeError as exc:
                ap.error(f"cannot encode {rel} as {args.xml_encoding}: {exc}")
                raise AssertionError("unreachable") from exc
            dest.write_bytes(data)
            # Cheap structural check: the tag sequence must be unchanged.
            check = data.decode(args.xml_encoding)
            if [m.tag for m in iter_xml_matches(check, tags)] != [m.tag for m in all_matches]:
                ap.error(f"verification failed after writing {rel}")
            if "⟦" in check or "⟧" in check:
                ap.error(f"unrestored placeholder in {rel}")
            files_written += 1

    str_meta = layout["str"]["elemental.str"]
    str_raw = source_bytes("elemental.str", str_meta["sha256"])
    str_text = decode_str(str_raw)
    entries = scan_str(str_text)
    by_slot = {(i["section"], i["key"], i["occurrence"]): i["unit"] for i in str_meta["items"]}
    lines = str_text.splitlines()
    str_changed = 0
    for entry in entries:
        uid = by_slot.get((entry.section, entry.key, entry.occurrence))
        changed_units += 1
        if uid is None:
            # Layout items only exist for non-empty values; an empty source
            # entry is not an untranslated string.
            if entry.value.strip():
                units_missing += 1
            continue
        target = state.get(uid)
        if target is None:
            units_missing += 1
            continue
        units_applied += 1
        lines[entry.line_index] = render_str_value(entry, target)
        str_changed += 1
    if str_changed:
        dest = args.out / layout["data_subdir"] / "elemental.str"
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = "\r\n".join(lines).encode(args.str_encoding)
        except UnicodeEncodeError as exc:
            ap.error(f"cannot encode elemental.str as {args.str_encoding}: {exc}")
            raise AssertionError("unreachable") from exc
        dest.write_bytes(data)
        files_written += 1

    print(f"State entries usable : {len(state)}")
    print(f"Units applied        : {units_applied} / {changed_units}")
    print(f"Units still English  : {units_missing}")
    print(f"Files written        : {files_written}")
    print(f"Payload              : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
