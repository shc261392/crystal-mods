#!/usr/bin/env python3
"""Create a deterministic Vortex/mod zip from a payload tree.

Entries are sorted, timestamps are fixed at 1980-01-01, and the archive itself
contains no directory entries. Building twice from the same payload produces a
byte-identical zip.
"""

from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path

SKIP = {".DS_Store", "Thumbs.db", "desktop.ini"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--payload", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--root", default="", help="optional prefix inside the zip")
    args = ap.parse_args()

    if not args.payload.is_dir():
        raise SystemExit(f"payload is not a directory: {args.payload}")
    files = sorted(
        (p for p in args.payload.rglob("*") if p.is_file() and p.name not in SKIP),
        key=lambda p: p.relative_to(args.payload).as_posix(),
    )
    if not files:
        raise SystemExit(f"payload is empty: {args.payload}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            rel = path.relative_to(args.payload).as_posix()
            arcname = f"{args.root.rstrip('/')}/{rel}" if args.root else rel
            info = zipfile.ZipInfo(arcname, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            zf.writestr(info, path.read_bytes())

    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(f"Wrote {args.out} ({args.out.stat().st_size:,} bytes)")
    print(f"sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
