#!/usr/bin/env python3
"""Quality checks for a finished translation state.

Critical (nonzero exit): leftover tokens, placeholder/tag mismatch, control
characters, empty output. Warning: Simplified characters still present after
the OpenCC pass.

Usage: python3 qa.py <project-dir> [--strict]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from opencc import OpenCC
except ImportError:  # QA without OpenCC still runs the structural checks
    OpenCC = None  # type: ignore[assignment]

TOKEN_RE = re.compile(r"⟦([GP])(\d+)⟧")
PLACEHOLDER_RE = re.compile(
    r"(?<![0-9%])%(?:\d+\$)?[-+ 0#]*\d*(?:\.\d+)?[sdifuxXeEgGcC]"
    r"|\{\d+\}"
    r"|<[^<>\n]{1,120}>"
    r"|\[[A-Za-z_][A-Za-z0-9_]*\]"
    r"|\\[nrt]"
    r"|\r\n|\r|\n"
)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# OpenCC s2t maps these valid Traditional characters to older variants; they
# are not evidence of leftover Simplified text.
_VARIANT_PAIRS = {
    ("群", "羣"), ("秘", "祕"), ("峰", "峯"), ("吃", "喫"), ("床", "牀"),
    ("痴", "癡"), ("才", "纔"), ("著", "着"), ("裡", "裏"), ("里", "裏"), ("伙", "夥"), ("線", "綫"),
    ("傘", "傘"), ("污", "汙"), ("凶", "兇"), ("布", "佈"), ("占", "佔"),
}


_STRUCTURAL_TAG_RE = re.compile(r"^(?:</?color\b|<VStart>|<VEnd>|<newline>|<vcenter>)$", re.I)


def _classify(text: str) -> tuple[list[str], list[str], list[str]]:
    positional: list[str] = []
    tags: list[str] = []
    structural: list[str] = []
    for match in PLACEHOLDER_RE.finditer(text):
        value = match.group(0)
        if value.startswith("<") or (value.startswith("[") and value.endswith("]")):
            tags.append(value)
            if _STRUCTURAL_TAG_RE.match(value):
                structural.append(value)
        else:
            positional.append(value)
    return positional, tags, structural


def placeholder_error(source: str, target: str) -> str | None:
    src_pos, src_tags, src_struct = _classify(source)
    tgt_pos, tgt_tags, tgt_struct = _classify(target)
    if src_pos != tgt_pos:
        return "positional placeholders changed"
    if sorted(src_tags) != sorted(tgt_tags):
        return "tags changed"
    if src_struct != tgt_struct:
        return "structural tags reordered"
    return None


def has_simplified(text: str, cc: OpenCC) -> bool:  # type: ignore[name-defined]
    converted = cc.convert(text)
    return any(
        a != b and (a, b) not in _VARIANT_PAIRS for a, b in zip(text, converted, strict=False)
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir", type=Path)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--sample", type=int, default=20)
    args = ap.parse_args()

    root = args.project_dir
    source = {
        rec["id"]: rec["text"]
        for rec in (json.loads(line) for line in (root / "source.jsonl").read_text("utf-8").splitlines() if line.strip())
    }
    state = [json.loads(line) for line in (root / "state.jsonl").read_text("utf-8").splitlines() if line.strip()]

    counts = {"total": len(state), "translated": 0, "empty": 0, "tokens": 0, "placeholders": 0, "control": 0, "simplified": 0}
    issues: list[dict] = []
    cc = OpenCC("s2t") if OpenCC else None

    for rec in state:
        target = rec.get("manual") if rec.get("manual") is not None else rec.get("machine")
        if not target:
            counts["empty"] += 1
            continue
        counts["translated"] += 1
        src = source.get(rec["id"], "")
        errors = []
        if "⟦" in target or "⟧" in target:
            errors.append("leftover token")
        if placeholder_error(src, target):
            errors.append("placeholder/tag mismatch")
        if CONTROL_RE.search(target):
            errors.append("control character")
        if cc is not None and has_simplified(target, cc):
            errors.append("simplified character")
        if not target.strip():
            errors.append("empty")
        for error in errors:
            key = {"leftover token": "tokens", "placeholder/tag mismatch": "placeholders", "control character": "control", "simplified character": "simplified", "empty": "empty"}[error]
            counts[key] += 1
        if errors and len(issues) < args.sample:
            issues.append({"id": rec["id"], "errors": errors, "source": src[:160], "target": target[:160]})

    report = {"counts": counts, "issues": issues}
    (root / "qa-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"units          : {counts['total']}")
    print(f"translated     : {counts['translated']}")
    print(f"empty          : {counts['empty']}")
    print(f"leftover token : {counts['tokens']}")
    print(f"placeholder    : {counts['placeholders']}")
    print(f"control char   : {counts['control']}")
    print(f"simplified     : {counts['simplified']}")
    for issue in issues:
        print(f"  {issue['id']}: {', '.join(issue['errors'])}")
    print(f"report         : {root / 'qa-report.json'}")

    critical = counts["tokens"] + counts["placeholders"] + counts["control"] + counts["empty"]
    if critical:
        return 2
    if args.strict and counts["simplified"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
