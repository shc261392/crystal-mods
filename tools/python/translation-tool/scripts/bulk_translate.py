#!/usr/bin/env python3
"""Bulk Google Translate pass for a translation-tool project (stdlib only).

The shared ``tl`` CLI translates one request per string. This script batches
strings (the ``clients5.google.com`` endpoint accepts repeated ``q`` params),
protects glossary terms and game markup/placeholders, validates that every
placeholder survived in order, and checkpoints ``state.jsonl`` after every
batch.

It is deliberately separate from the ``tl`` package so it can run with any
Python 3.11+ interpreter (no httpx/typer required).

Usage:
    python3 bulk_translate.py <project-dir> [--limit N] [--batch-size 20]
        [--delay 0.5] [--redo] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ENDPOINT = "https://clients5.google.com/translate_a/t"

# Glossary terms use ⟦G<n>⟧, placeholders ⟦P<n>⟧.
_TOKEN_RE = re.compile(r"⟦([GP])(\d+)⟧")
_PLACEHOLDER_RE = re.compile(
    r"(?<![0-9%])%(?:\d+\$)?[-+ 0#]*\d*(?:\.\d+)?[sdifuxXeEgGcC]"  # printf-style
    r"|\{\d+\}"                                           # {0}
    r"|<[^<>\n]{1,120}>"                                  # <name>, <color 1 0 0>
    r"|\[[A-Za-z_][A-Za-z0-9_]*\]"                        # [L_LeaderName], [GenderHisHer]
    r"|\\[nrt]"                                           # literal \n \r \t
    r"|\r\n|\r|\n"                                        # real line breaks
)


@dataclass
class Rule:
    src: str
    tgt: str


def load_glossary(path: Path) -> list[Rule]:
    rules: list[Rule] = []
    if not path.exists():
        return rules
    for line in path.read_text("utf-8").splitlines():
        line = line.rstrip("\n")
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0]:
            rules.append(Rule(parts[0], parts[1]))
    rules.sort(key=lambda r: len(r.src), reverse=True)
    return rules


def protect_glossary(text: str, rules: list[Rule]) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    for i, rule in enumerate(rules):
        if not rule.src:
            continue
        # Whole-word match, including a possessive/plural suffix, so
        # "Champion" also covers "Champions" / "Champion's" without matching
        # "Championship". Never match inside an existing ⟦…⟧ token.
        pattern = re.compile(
            r"(?<![A-Za-z])" + re.escape(rule.src) + r"(?:['\u2019]s|s)?(?![A-Za-z])"
        )
        spans = [m.span() for m in _TOKEN_RE.finditer(text)]
        if not pattern.search(text):
            continue
        token = f"⟦G{i}⟧"

        def repl(m: re.Match[str], spans=spans, token=token) -> str:
            if any(start <= m.start() < end for start, end in spans):
                return m.group(0)
            return token

        text = pattern.sub(repl, text)
        mapping[token] = rule.tgt
    return text, mapping


def protect_placeholders(text: str) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}

    def repl(m: re.Match[str]) -> str:
        token = f"⟦P{len(mapping)}⟧"
        mapping[token] = m.group(0)
        return token

    return _PLACEHOLDER_RE.sub(repl, text), mapping


def protect(text: str, rules: list[Rule]) -> tuple[str, dict[str, str], str, str]:
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()) :]
    body = text.strip()
    body, gm = protect_glossary(body, rules)
    body, pm = protect_placeholders(body)
    return body, {**gm, **pm}, lead, trail


def restore(text: str, mapping: dict[str, str]) -> str:
    for token, value in mapping.items():
        text = text.replace(token, value)
    return text


def tidy_cjk(text: str) -> str:
    """Remove spaces Google inserts around CJK text and protected tokens."""
    text = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", text)
    text = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[，。！？；：、）】》」』])", "", text)  # noqa: RUF001
    text = re.sub(r"(?<=[，。！？；：、（【《「『])\s+", "", text)  # noqa: RUF001
    text = re.sub(r"[ \t]+(?=\\n|\\r|\n|\r)", "", text)
    return text


# Tags whose position changes the layout; named value tags (<amount>, <name>)
# may move with the sentence. Positional format specifiers and newlines are
# always order-strict.
_STRUCTURAL_TAG_RE = re.compile(r"^(?:</?color\b|<VStart>|<VEnd>|<newline>|<vcenter>)$", re.I)


def _split_tokens(text: str) -> tuple[list[str], list[str]]:
    glossary: list[str] = []
    placeholders: list[str] = []
    for match in _TOKEN_RE.finditer(text):
        (glossary if match.group(1) == "G" else placeholders).append(match.group(0))
    return glossary, placeholders


def _classify_placeholders(
    tokens: list[str], mapping: dict[str, str]
) -> tuple[list[str], list[str], list[str]]:
    positional: list[str] = []
    tags: list[str] = []
    structural: list[str] = []
    for token in tokens:
        original = mapping.get(token, "")
        if original.startswith("<") or (original.startswith("[") and original.endswith("]")):
            tags.append(original)
            if _STRUCTURAL_TAG_RE.match(original):
                structural.append(original)
        else:
            positional.append(original)
    return positional, tags, structural


def validate(source: str, translated: str, mapping: dict[str, str]) -> str | None:
    """Return an error string when placeholders/glossary tokens were damaged.

    Glossary terms may legitimately move in Chinese word order, so only their
    multiset is checked. Placeholders, tags and newlines must keep their exact
    order: a dropped ``<VStart>`` or newline breaks the layout.
    """
    src_g, src_p = _split_tokens(source)
    tgt_g, tgt_p = _split_tokens(translated)
    if sorted(src_g) != sorted(tgt_g):
        return f"glossary tokens changed: {src_g} -> {tgt_g}"

    src_pos, src_tags, src_struct = _classify_placeholders(src_p, mapping)
    tgt_pos, tgt_tags, tgt_struct = _classify_placeholders(tgt_p, mapping)
    if src_pos != tgt_pos:
        return f"positional placeholders changed: {src_pos} -> {tgt_pos}"
    if sorted(src_tags) != sorted(tgt_tags):
        return f"tags changed: {src_tags} -> {tgt_tags}"
    if src_struct != tgt_struct:
        return f"structural tags reordered: {src_struct} -> {tgt_struct}"

    restored = restore(translated, mapping)
    if "⟦" in restored or "⟧" in restored:
        return "leftover token after restore"
    return None


def google_batch(
    texts: list[str], src: str, tgt: str, timeout: float = 30.0, retries: int = 5
) -> list[str]:
    params = [("client", "dict-chrome-ex"), ("sl", src), ("tl", tgt)]
    params += [("q", text) for text in texts]
    url = ENDPOINT + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if isinstance(payload, str):
                payload = [payload]
            if not isinstance(payload, list) or len(payload) != len(texts):
                raise ValueError(f"unexpected response shape: {payload!r}")
            return [str(x) for x in payload]
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt < retries:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            raise
    raise RuntimeError("unreachable")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir", type=Path)
    ap.add_argument("--limit", type=int, default=0, help="Translate at most N units (0 = all)")
    ap.add_argument("--batch-size", type=int, default=20)
    ap.add_argument("--max-chars", type=int, default=6000, help="Max source chars per request")
    ap.add_argument("--delay", type=float, default=0.5, help="Seconds between requests")
    ap.add_argument("--redo", action="store_true", help="Re-translate units that already have output")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = args.project_dir
    cfg = json.loads((root / "project.json").read_text("utf-8"))
    src_lang, tgt_lang = cfg.get("src_lang", "en"), cfg.get("tgt_lang", "zh-TW")
    units = read_jsonl(root / "source.jsonl")
    state = {rec["id"]: rec for rec in read_jsonl(root / "state.jsonl")}
    rules = load_glossary(root / "glossary.tsv")

    todo = []
    for unit in units:
        rec = state.setdefault(
            unit["id"], {"id": unit["id"], "machine": None, "manual": None, "status": "pending"}
        )
        if rec.get("manual") is not None or rec.get("status") == "final":
            continue
        if rec.get("machine") and not args.redo:
            continue
        if unit["text"].strip():
            todo.append(unit)
    if args.limit:
        todo = todo[: args.limit]

    print(f"Project       : {root}")
    print(f"Direction     : {src_lang} -> {tgt_lang}")
    print(f"Glossary rules: {len(rules)}")
    print(f"Units to do   : {len(todo)} / {len(units)}")
    if args.dry_run:
        for unit in todo[:10]:
            protected, mapping, lead, trail = protect(unit["text"], rules)
            print(f"  {unit['id']}  {lead!r}{protected!r}{trail!r}  ({len(mapping)} protected)")
        return 0

    failures: list[dict] = []
    done = 0
    batches = 0
    i = 0
    while i < len(todo):
        chunk: list[dict] = []
        chars = 0
        while i < len(todo) and len(chunk) < args.batch_size:
            text = todo[i]["text"]
            if chunk and chars + len(text) > args.max_chars:
                break
            chunk.append(todo[i])
            chars += len(text)
            i += 1

        protected = [protect(unit["text"], rules) for unit in chunk]
        try:
            results = google_batch([p[0] for p in protected], src_lang, tgt_lang)
        except Exception as exc:
            # A large batch can be rejected while single requests still work.
            # Retry item by item before giving up on the batch.
            print(f"  batch failed at unit {done + 1}: {exc}; retrying individually", file=sys.stderr)
            results = []
            for unit in chunk:
                body, _mapping, _lead, _trail = protect(unit["text"], rules)
                try:
                    results.append(google_batch([body], src_lang, tgt_lang, retries=2)[0])
                except Exception:
                    results.append("")

        for unit, (body, mapping, lead, trail), raw in zip(chunk, protected, results, strict=True):
            rec = state[unit["id"]]
            error = validate(body, raw, mapping)
            if error is None:
                rec["machine"] = lead + tidy_cjk(restore(raw, mapping)) + trail
                rec["status"] = "translated"
            else:
                failures.append({"id": unit["id"], "error": error, "source": unit["text"], "raw": raw})
            done += 1

        batches += 1
        (root / "state.jsonl").write_text(
            "\n".join(json.dumps(state[u["id"]], ensure_ascii=False) for u in units) + "\n",
            encoding="utf-8",
        )
        print(f"  {done}/{len(todo)} units, {batches} batches, {len(failures)} failures")
        if args.delay:
            time.sleep(args.delay)

    if failures:
        (root / "failures.jsonl").write_text(
            "\n".join(json.dumps(f, ensure_ascii=False) for f in failures) + "\n", encoding="utf-8"
        )
    print(f"Done: {done} processed, {done - len(failures)} translated, {len(failures)} failures")
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
