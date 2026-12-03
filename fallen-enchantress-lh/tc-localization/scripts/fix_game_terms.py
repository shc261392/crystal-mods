#!/usr/bin/env python3
"""Context-aware corrections for common wrong-sense game terms.

Google Translate regularly picks the everyday sense of an English word:
train → 火車, spell → 拼字, tile → 瓷磚, champion → 冠軍, etc. This pass only
changes a target when the *source context* matches a game sense, so narrative
uses such as "save Kitty" (拯救) or "healthy" (健康) are left alone.

Usage:
    python3 fix_game_terms.py --project . [--write]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def rule(
    name: str,
    source: str,
    target: str,
    replacement: str,
    *,
    require: str | None = None,
    exclude: str | None = None,
):
    return {
        "name": name,
        "source": re.compile(source, re.I),
        "target": re.compile(target),
        "replacement": replacement,
        "require": re.compile(require, re.I) if require else None,
        "exclude": re.compile(exclude, re.I) if exclude else None,
    }


RULES = [
    rule("train", r"\btrain", r"火車", "訓練"),
    rule("save-button", r"^Save$|save (game|progress)|quick save|autosave|save and", r"節省|節約", "儲存"),
    rule("spell", r"\bspell", r"拼字", "法術"),
    rule("tile", r"\btile", r"瓷磚", "地塊"),
    rule("champion", r"\bchampion", r"冠軍", "勇士"),
    rule("unit", r"\bunit", r"單元", "單位"),
    rule("quest", r"\bquest", r"追求", "任務"),
    rule("quest-mastery", r"Quest of Mastery", r"任務精通", "精通任務"),
    rule("level", r"\blevel", r"水平", "等級", exclude=r"horizontal|average|above|below"),
    rule("damage", r"\bdamage", r"損害", "傷害"),
    rule("production", r"\bproduction", r"製作生產", "生產"),
    rule("equipment", r"\bequipment", r"裝置", "裝備"),
    rule("item", r"\bitem", r"項目", "物品"),
    rule("inventory", r"\binventory", r"庫存", "物品欄"),
    rule("fame", r"\bfame", r"聲望", "名聲"),
    rule("enchantment", r"\benchantment", r"結界", "附魔"),
    rule("perk", r"\bperk", r"津貼|福利", "特長"),
    rule("trait", r"\btrait", r"特徵", "特質"),
    rule("research", r"\bresearch", r"調查", "研究", exclude=r"investigate"),
    rule("essence", r"\bessence", r"本質", "精華"),
    rule("prestige", r"\bprestige", r"聲望", "威望"),
    rule("cast-spell", r"\bcast", r"鑄造", "施放", require=r"spell|ability|coal|hurl", exclude=r"world"),
    rule("cast-button", r"^CAST$", r"投擲|鑄造", "施放"),
    rule(
        "turn",
        r"\b(?:per|each|next|this|one|two|three|\d+)\s+turns?\b|turn-based|end turn|start of.*turn|turns? remaining",
        r"轉身|轉動|旋轉|轉彎",
        "回合",
    ),
    rule(
        "health-stat",
        r"\bhealth",
        r"健康",
        "生命值",
        require=r"bonus|points?|regeneration|max|maximum|\+\d|hit point|wearer|equipment|unit",
        exclude=r"healthy|people|well-being|citizen|populace",
    ),
    rule("influence", r"\binfluence", r"影響(?!力|範圍)", "影響力"),
    rule(
        "growth-stat",
        r"\bgrowth",
        r"生長",
        "成長",
        require=r"city|population|growth bonus|growth rate|growth of",
        exclude=r"plants?|plant|regrow|wildflowers",
    ),
    rule("sovereign-country", r"\bsovereign", r"主權國家", "君主", exclude=r"territory|nation"),
    rule("sovereign-person", r"\bsovereign", r"主權", "君主", exclude=r"territory|nation"),
]


def gold_rule(source: str, target: str) -> tuple[str, bool]:
    if not re.search(r"\bgold\b", source, re.I) or "黃金" not in target:
        return target, False
    if re.search(r"deposit|mine", source, re.I):
        return re.sub(r"黃金(存款|礦)", "金礦", target), True
    return target.replace("黃金", "金幣"), True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, default=Path("."))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--sample", type=int, default=3)
    args = ap.parse_args()

    root = args.project
    units = [json.loads(line) for line in (root / "translation/source.jsonl").read_text("utf-8").splitlines() if line.strip()]
    state = {rec["id"]: rec for rec in (json.loads(line) for line in (root / "translation/state.jsonl").read_text("utf-8").splitlines() if line.strip())}

    changed = 0
    per_rule: dict[str, int] = {}
    samples: dict[str, list[tuple[str, str, str]]] = {}
    for unit in units:
        rec = state.get(unit["id"])
        if not rec or rec.get("manual") is not None or not rec.get("machine"):
            continue
        source = unit["text"]
        target = rec["machine"]
        original = target
        for item in RULES:
            if not item["source"].search(source):
                continue
            if item["require"] and not item["require"].search(source):
                continue
            if item["exclude"] and item["exclude"].search(source):
                continue
            if not item["target"].search(target):
                continue
            target = item["target"].sub(item["replacement"], target)
            per_rule[item["name"]] = per_rule.get(item["name"], 0) + 1
            if len(samples.setdefault(item["name"], [])) < args.sample:
                samples[item["name"]].append((source[:110], original[:110], target[:110]))
        target, ok = gold_rule(source, target)
        if ok:
            per_rule["gold"] = per_rule.get("gold", 0) + 1
            if len(samples.setdefault("gold", [])) < args.sample:
                samples["gold"].append((source[:110], original[:110], target[:110]))
        if target != original:
            changed += 1
            rec["machine"] = target

    for name, count in sorted(per_rule.items(), key=lambda kv: -kv[1]):
        print(f"{name:16} {count}")
        for src, old, new in samples.get(name, []):
            print(f"   {src!r}\n     {old!r}\n  -> {new!r}")
    print(f"units changed: {changed}")
    if args.write and changed:
        (root / "translation/state.jsonl").write_text(
            "\n".join(json.dumps(state[u["id"]], ensure_ascii=False) for u in units) + "\n",
            encoding="utf-8",
        )
        print("state written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
