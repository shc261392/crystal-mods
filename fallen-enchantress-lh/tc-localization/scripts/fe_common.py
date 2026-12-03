"""Shared parsing helpers for the Fallen Enchantress: Legendary Heroes TC build.

The game ships 1,866 XML files under ``data/English``. 1,825 of them contain
``<Translate>Tag1,Tag2</Translate>`` blocks that name the elements the Elemental
editor marks as localisable. The translated elements are simple leaf nodes
(no attributes, no children, no entities in the shipped data), which lets us do
byte-preserving, regex-based extraction and replacement instead of re-serialising
560 MB of XML with an XML library.

Three vanilla files have mismatched tags and do not parse with ElementTree; the
regex approach also handles those.
"""

from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass
from pathlib import Path

# Element names that appear in <Translate> lists but are asset references, not
# display text. Translating them would break music playback
# (CoreLayeredMusic.xml -> FileName).
EXCLUDED_TAGS = {"FileName"}

# Display-text fields that some vanilla files do not list in <Translate>.
# CoreUnits.xml, for example, has no <Translate> block at all, so its unit
# names, backstories and lorebook intro were previously skipped. Keep this list
# to text-bearing leaf elements; never add identifiers such as Name/InternalName.
FALLBACK_TAGS = {
    "DisplayName",
    "DisplayNameShort",
    "UnitDisplayName",
    "ShortName",
    "Description",
    "ShortDescription",
    "LongDescription",
    "Backstory",
    "LorebookIntroText",
    "NPCRecruitmentText",
    "Quote",
    "Provides",
    "Title",
    "Tooltip",
    "QuestText",
    "Text",
    "SuccessText",
    "FailureText",
    "Message",
    "Prompt",
    "TerrainName",
    "BodyText",
    "ChoiceText",
    "ConversationText",
    "AnswerText",
    "FormattedDescription",
    "AcquiredDescription",
    "ConquerConditionDescription",
    "SmallHeaderText",
    "MediumHeaderText",
    "LargeHeaderText",
    "UpgradeComparisonText",
    "AdviceText",
    "LogText",
    "RewardText",
    "TutorialText",
    "CompletionText",
    "PopupText",
    "CannotCompleteText",
    "YouLoseText",
    "VictoryText",
    "ReportItemText",
    "LossText",
}

_XML_ENC_RE = re.compile(rb"""<\?xml[^>]*encoding\s*=\s*["']([^"']+)["']""", re.I)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_TRANSLATE_RE = re.compile(r"<Translate>(.*?)</Translate>", re.S)

# A section header in elemental.str, e.g. [TABLEALIAS SaveGames]
_SECTION_RE = re.compile(r"^\[TABLEALIAS\s+([^\]]+)\]\s*$")
_SECTION_END = "[TABLEEND]"
_STR_KV_RE = re.compile(r"^\[([^\]]+)\](?: (.*))?$")


def unit_id(text: str) -> str:
    """Stable id for a source string (deduplicated by exact text)."""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_xml(data: bytes) -> tuple[str, str]:
    """Return (text, encoding) using the XML declaration, with safe fallbacks.

    Many vanilla files declare ISO-8859-1 but contain Windows-1252 bytes in
    0x80-0x9F (curly quotes, dashes). Decoding those as ISO-8859-1 would turn
    them into C1 control characters, so use CP1252 when such bytes are present.
    """
    m = _XML_ENC_RE.search(data[:400])
    declared = m.group(1).decode("ascii", errors="ignore") if m else ""
    if declared.lower() in {"iso-8859-1", "latin-1", "latin1"} and any(
        0x80 <= b <= 0x9F for b in data
    ):
        try:
            return data.decode("cp1252"), "cp1252"
        except UnicodeDecodeError:
            pass
    encodings = [declared] if declared else []
    encodings += ["utf-8", "iso-8859-1"]
    for enc in encodings:
        try:
            return data.decode(enc), enc
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("iso-8859-1", errors="replace"), "iso-8859-1"


def translate_tags(text: str) -> list[str]:
    """Collect localisable tag names declared by <Translate> blocks."""
    tags: set[str] = set()
    for block in _TRANSLATE_RE.findall(_COMMENT_RE.sub("", text)):
        for tag in block.split(","):
            tag = tag.strip()
            if tag and tag not in EXCLUDED_TAGS:
                tags.add(tag)
    return sorted(tags)


def _tag_pattern(tags: list[str]) -> re.Pattern[str]:
    alternation = "|".join(re.escape(tag) for tag in sorted(tags, key=len, reverse=True))
    # Group 1 = tag name (None for comments), group 2 = inner text.
    return re.compile(rf"<!--.*?-->|<({alternation})(?:\s[^>]*)?>(.*?)</\1>", re.S)


@dataclass
class XmlMatch:
    tag: str
    inner: str
    start: int
    end: int


def iter_xml_matches(text: str, tags: list[str]) -> list[XmlMatch]:
    """All translatable element matches, in document order, comments skipped."""
    if not tags:
        return []
    out: list[XmlMatch] = []
    for m in _tag_pattern(tags).finditer(text):
        if m.group(1) is None:  # comment
            continue
        out.append(XmlMatch(tag=m.group(1), inner=m.group(2), start=m.start(2), end=m.end(2)))
    return out


def xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def xml_unescape(text: str) -> str:
    return html.unescape(text)


_XML_ENC_STR_RE = re.compile(r'(<\?xml[^>]*encoding\s*=\s*["\'])[^"\']*(["\'])', re.I)


def set_xml_encoding(text: str, encoding: str = "utf-8") -> str:
    """Set the declaration to ``encoding``; add one if the file has none."""
    text = text.lstrip("\ufeff")
    if _XML_ENC_STR_RE.search(text[:400]):
        return _XML_ENC_STR_RE.sub(rf"\g<1>{encoding}\g<2>", text, count=1)
    if text.lstrip().startswith("<?xml"):
        return re.sub(
            r"(<\?xml\b[^>]*?)(\?>)",
            rf'\1 encoding="{encoding}"\2',
            text,
            count=1,
            flags=re.I,
        )
    return text


def decode_str(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # CP1252 is the shipped encoding. A single undefined byte (0x81, 0x8D,
        # 0x8F, 0x90 or 0x9D) must not make the whole file fall back to
        # Latin-1, which would turn 0x92-0x96 into control characters.
        return data.decode("cp1252", errors="replace")


def split_str_lines(text: str) -> list[str]:
    """Split on any line ending and return lines without terminators."""
    return text.splitlines()


@dataclass
class StrEntry:
    section: str
    key: str
    occurrence: int
    value: str
    line_index: int


def scan_str(text: str) -> list[StrEntry]:
    """Parse elemental.str into translatable key/value entries.

    ``section`` is the current TABLEALIAS block name ("" outside one); duplicate
    keys are disambiguated by ``occurrence``. Empty values are returned too so
    the caller can keep ordinals stable, but extraction only emits non-empty.
    """
    entries: list[StrEntry] = []
    section = ""
    seen: dict[tuple[str, str], int] = {}
    for i, line in enumerate(split_str_lines(text)):
        sm = _SECTION_RE.match(line)
        if sm:
            section = sm.group(1).strip()
            continue
        if line.strip() == _SECTION_END:
            section = ""
            continue
        m = _STR_KV_RE.match(line)
        if not m:
            continue
        key = m.group(1)
        if key in {"TABLEALIAS", "TABLEEND"}:
            continue
        value = m.group(2) if m.group(2) is not None else ""
        slot = (section, key)
        occurrence = seen.get(slot, 0)
        seen[slot] = occurrence + 1
        entries.append(StrEntry(section, key, occurrence, value, i))
    return entries


def render_str_value(entry: StrEntry, value: str) -> str:
    """Recreate one line with a replaced value (empty value keeps ``[key]``)."""
    return f"[{entry.key}] {value}" if value else f"[{entry.key}]"


def relative_files(root: Path, pattern: str) -> list[Path]:
    return sorted(
        (p for p in root.rglob(pattern) if p.is_file()),
        key=lambda p: p.relative_to(root).as_posix().lower(),
    )
