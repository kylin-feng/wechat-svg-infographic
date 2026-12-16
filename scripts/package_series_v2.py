#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Package the V2 ten-image series into deliverables/wechat-svg-ai-series-v2.zip."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SERIES = ROOT / "out" / "series-v2"
EXAMPLES = ROOT / "examples" / "v2"
NESTED = ROOT.parent.name == "skills" and ROOT.parent.parent.name == ".zcode"
DELIV = ROOT.parents[2] if NESTED else ROOT
OUT = DELIV / "deliverables" / "wechat-svg-ai-series-v2.zip"


def main() -> int:
    if not (SERIES / "manifest.json").is_file():
        print("missing out/series-v2/manifest.json; run sync_series_v2.py first")
        return 1
    svgs = sorted(SERIES.glob("[0-9][0-9]-*.svg"))
    if len(svgs) != 10:
        print("expected 10 SVGs, found %d" % len(svgs))
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SERIES.rglob("*")):
            if not path.is_file():
                continue
            if path.name == OUT.name or "__pycache__" in path.parts:
                continue
            if path.suffix.lower() not in {".svg", ".html", ".png", ".json", ".md"}:
                continue
            zf.write(path, Path("wechat-svg-ai-series-v2") / path.relative_to(SERIES))
        for path in sorted(EXAMPLES.glob("*.json")):
            zf.write(path, Path("wechat-svg-ai-series-v2") / "examples" / path.name)
    print("wrote %s (%.1f MB)" % (OUT, OUT.stat().st_size / 1024.0 / 1024.0))
    with zipfile.ZipFile(OUT) as zf:
        names = zf.namelist()
    print("files: %d; svg: %d" % (len(names), sum(name.endswith(".svg") for name in names)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())