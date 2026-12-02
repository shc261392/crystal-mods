#!/usr/bin/env python3
"""Convert a translation-tool project's output to Traditional Chinese.

Google's zh-TW endpoint occasionally returns Simplified characters. OpenCC's
``s2twp`` profile converts them to Taiwan Traditional, including common phrase
and vocabulary conversions (软件 → 軟體). Latin text, markup and placeholders
are untouched.

Requires ``opencc-python-reimplemented`` (or the ``opencc`` package).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from opencc import OpenCC
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "missing OpenCC: install `opencc-python-reimplemented` "
        "(e.g. uv pip install opencc-python-reimplemented)"
    ) from exc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project_dir", type=Path)
    ap.add_argument("--config", default="s2twp")
    args = ap.parse_args()

    state_path = args.project_dir / "state.jsonl"
    if not state_path.exists():
        raise SystemExit(f"missing {state_path}")
    cc = OpenCC(args.config)

    rows = [json.loads(line) for line in state_path.read_text("utf-8").splitlines() if line.strip()]
    changed = 0
    for rec in rows:
        for key in ("machine", "manual"):
            value = rec.get(key)
            if isinstance(value, str):
                converted = cc.convert(value)
                if converted != value:
                    rec[key] = converted
                    changed += 1
    state_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )
    print(f"Converted {changed} field(s) with OpenCC {args.config}: {state_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
