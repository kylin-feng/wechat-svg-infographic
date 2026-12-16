#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Thin CLI over svgkit.validate for already-generated SVG files.

This file must run without templates/ or examples/: it imports only svgkit.
Exit codes: 0 PASS, 1 FAIL, 2 IO / XML parse error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from svgkit import validate  # noqa: E402

KEYTIMES_RE = re.compile(r'\s+keyTimes=(["\'])[^"\']*\1')


def _stdout_utf8() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _strip_timing(raw: str) -> str:
    """Remove keyTimes attributes but keep values; a degraded copy only."""
    return KEYTIMES_RE.sub("", raw)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _one(path: Path) -> Dict[str, object]:
    """Return a JSON-friendly result dict; parse_error marks exit code 2."""
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        issue = validate.Issue("E000", "cannot read file: %s" % exc)
        return {
            "file": str(path), "size_kb": 0.0, "elements": 0,
            "animations": 0, "texts": 0, "text_chars": 0,
            "errors": [{"code": issue.code, "message": issue.message}],
            "warnings": [], "result": "FAIL", "parse_error": True,
            "_raw": None, "_analysis": None,
        }

    analysis = validate.analyze(raw)
    errors = [i for i in analysis.issues if i.is_error]
    warnings = [i for i in analysis.issues if not i.is_error]
    return {
        "file": str(path),
        "size_kb": round(analysis.stats.size_kb, 1),
        "elements": analysis.stats.elements,
        "animations": analysis.stats.animations,
        "texts": analysis.stats.texts,
        "text_chars": analysis.stats.text_chars,
        "errors": [{"code": i.code, "message": i.message} for i in errors],
        "warnings": [{"code": i.code, "message": i.message} for i in warnings],
        "result": "FAIL" if errors else "PASS",
        "parse_error": analysis.parse_error,
        "_raw": raw,
        "_analysis": analysis,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = argparse.ArgumentParser(
        prog="check_svg.py",
        description="Check inline SVG files against the WeChat platform rules.")
    parser.add_argument("files", nargs="+", help="SVG file(s) to check")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as errors")
    parser.add_argument("--json", action="store_true",
                        help="emit machine-readable JSON")
    parser.add_argument("--strip-timing", metavar="DIR",
                        help="write copies with keyTimes removed (copies only)")
    args = parser.parse_args(argv)

    results: List[Dict[str, object]] = []
    max_code = 0
    strip_dir = Path(args.strip_timing) if args.strip_timing else None

    for item in args.files:
        path = Path(item)
        result = _one(path)
        results.append(result)
        raw = result.pop("_raw", None)
        result.pop("_analysis", None)

        if strip_dir is not None and raw is not None:
            out = strip_dir / path.name
            try:
                if out.resolve() == path.resolve():
                    out = strip_dir / (path.stem + ".stripped.svg")
                _write(out, _strip_timing(raw))
                if not args.json:
                    print("stripped: %s -> %s" % (path, out))
            except OSError as exc:
                print("FAIL  cannot write stripped copy %s: %s" % (out, exc),
                      file=sys.stderr)
                max_code = max(max_code, 2)

        if not args.json:
            print("file: %s" % path)
            print("size: %.1f KB | elements: %d | animations: %d"
                  % (result["size_kb"], result["elements"], result["animations"]))
            for issue in result["warnings"]:
                print("WARN  %s %s" % (issue["code"], issue["message"]))
            for issue in result["errors"]:
                print("FAIL  %s %s" % (issue["code"], issue["message"]))

        error_count = len(result["errors"])
        warn_count = len(result["warnings"])
        failed = error_count > 0 or (args.strict and warn_count > 0)
        if args.strict:
            result["result"] = "FAIL" if failed else "PASS"

        if not args.json:
            if failed:
                print("result: FAIL (%d errors, %d warnings)"
                      % (error_count, warn_count))
            else:
                print("result: PASS (%d errors, %d warnings)"
                      % (error_count, warn_count))

        if result["parse_error"]:
            max_code = max(max_code, 2)
        elif failed:
            max_code = max(max_code, 1)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))

    return 0 if max_code == 0 else max_code


if __name__ == "__main__":
    raise SystemExit(main())