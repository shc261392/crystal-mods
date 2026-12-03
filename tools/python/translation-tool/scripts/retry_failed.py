#!/usr/bin/env python3
"""Retry units that failed placeholder validation, using smaller segments.

Long quest strings contain many real newlines. Sending the whole string in one
request makes the model drop or duplicate the protected newline tokens. This
script retries those units paragraph by paragraph (and long paragraphs sentence
by sentence), validates each segment, and writes the joined result back to
``state.jsonl``.

Usage: python3 retry_failed.py <project-dir> [--delay 0.2]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bulk_translate as bulk

_NL_RE = re.compile(r"(\r\n|\r|\n)")
_SENT_RE = re.compile(r"(?<=[.!?])\s+")
_TOKENS = re.compile(
    r"(?<![0-9%])%(?:\d+\$)?[-+ 0#]*\d*(?:\.\d+)?[sdifuxXeEgGcC]"
    r"|\{\d+\}"
    r"|<[^<>\n]{1,120}>"
    r"|\[[A-Za-z_][A-Za-z0-9_]*\]"
    r"|\\[nrt]"
    r"|\r\n|\r|\n"
)


def translate_piece(piece: str, rules: list[bulk.Rule], src: str, tgt: str) -> str:
    protected, mapping, lead, trail = bulk.protect(piece, rules)
    raw = bulk.google_batch([protected], src, tgt, retries=3)[0]
    error = bulk.validate(protected, raw, mapping)
    if error:
        raise ValueError(error)
    return lead + bulk.tidy_cjk(bulk.restore(raw, mapping)) + trail


def translate_paragraphs(text: str, rules: list[bulk.Rule], src: str, tgt: str) -> str:
    parts = _NL_RE.split(text)
    out: list[str] = []
    for index, part in enumerate(parts):
        if index % 2 == 1 or not part.strip():  # separator
            out.append(part)
        else:
            try:
                out.append(translate_piece(part, rules, src, tgt))
            except Exception:
                # Keep the paragraph boundary: never sentence-split the whole
                # document, only this paragraph.
                out.append(translate_sentences(part, rules, src, tgt))
    result = "".join(out)
    if _NL_RE.findall(text) != _NL_RE.findall(result):
        raise ValueError("paragraph structure changed")
    return result


def translate_sentences(text: str, rules: list[bulk.Rule], src: str, tgt: str) -> str:
    pieces = _SENT_RE.split(text)
    return " ".join(translate_piece(piece, rules, src, tgt) for piece in pieces if piece)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir", type=Path)
    ap.add_argument("--delay", type=float, default=0.2)
    ap.add_argument("--reset-bad", action="store_true", help="Re-queue units whose tokens no longer match the source")
    args = ap.parse_args()

    root = args.project_dir
    cfg = json.loads((root / "project.json").read_text("utf-8"))
    src_lang, tgt_lang = cfg.get("src_lang", "en"), cfg.get("tgt_lang", "zh-TW")
    units = bulk.read_jsonl(root / "source.jsonl")
    state = {rec["id"]: rec for rec in bulk.read_jsonl(root / "state.jsonl")}
    rules = bulk.load_glossary(root / "glossary.tsv")

    if args.reset_bad:
        reset = 0
        for unit in units:
            rec = state.get(unit["id"])
            if not rec or rec.get("manual") is not None or not rec.get("machine"):
                continue
            if _TOKENS.findall(unit["text"]) != _TOKENS.findall(rec["machine"]):
                rec["machine"] = None
                rec["status"] = "pending"
                reset += 1
        print(f"Reset {reset} unit(s) with damaged placeholders/newlines")

    todo = [u for u in units if not state.get(u["id"], {}).get("machine")]
    print(f"Retrying {len(todo)} unit(s)")

    fixed = 0
    failed = 0
    for n, unit in enumerate(todo, 1):
        text = unit["text"]
        if "\n" in text or "\r" in text:
            try:
                result = translate_paragraphs(text, rules, src_lang, tgt_lang)
            except Exception as exc:
                failed += 1
                print(f"  {n}/{len(todo)} failed {unit['id']}: {exc}")
                continue
        else:
            try:
                result = translate_piece(text, rules, src_lang, tgt_lang)
            except Exception:
                try:
                    result = translate_sentences(text, rules, src_lang, tgt_lang)
                except Exception as exc:
                    failed += 1
                    print(f"  {n}/{len(todo)} failed {unit['id']}: {exc}")
                    continue
        state[unit["id"]]["machine"] = result
        state[unit["id"]]["status"] = "translated"
        fixed += 1
        if n % 5 == 0 or n == len(todo):
            (root / "state.jsonl").write_text(
                "\n".join(json.dumps(state[u["id"]], ensure_ascii=False) for u in units) + "\n",
                encoding="utf-8",
            )
            print(f"  {n}/{len(todo)} processed, {fixed} fixed, {failed} failed")
        if args.delay:
            time.sleep(args.delay)

    (root / "state.jsonl").write_text(
        "\n".join(json.dumps(state[u["id"]], ensure_ascii=False) for u in units) + "\n",
        encoding="utf-8",
    )
    print(f"Done: {fixed} fixed, {failed} still failing")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
