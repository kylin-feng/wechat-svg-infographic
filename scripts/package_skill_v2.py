#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Package the V2 skill (templates + docs + v1/v2 examples and screenshots)."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NESTED = ROOT.parent.name == "skills" and ROOT.parent.parent.name == ".zcode"
DELIV = ROOT.parents[2] if NESTED else ROOT
OUT = DELIV / "deliverables" / "wechat-svg-infographic-v2.zip"


def main() -> int:
    if not (ROOT / "SKILL.md").is_file():
        print("missing SKILL.md")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix.lower() in {".pyc", ".zip"}:
                continue
            zf.write(path, Path("wechat-svg-infographic") / path.relative_to(ROOT))
    print("wrote %s (%.1f MB)" % (OUT, OUT.stat().st_size / 1024.0 / 1024.0))
    with zipfile.ZipFile(OUT) as zf:
        names = zf.namelist()
    print("files: %d; svg: %d; png: %d" % (
        len(names),
        sum(name.endswith(".svg") for name in names),
        sum(name.endswith(".png") for name in names),
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())