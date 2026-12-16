#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run ``scripts/check_svg.py`` over every SVG in ``out/series``.

Each SVG is checked by invoking the real ``check_svg.py`` CLI in a
subprocess, one process per file, so this is the same gate a reviewer would
run by hand.  The default target is every ``out/series/*.svg`` -- both the
ten numbered series files and the three unnumbered sources for images 08-10.
The table has one row per file: size, elements, animations, error count,
warning count and PASS/FAIL.

Usage (cwd = skill root, or anywhere -- defaults are skill-root anchored):

  python -X utf8 scripts/check_series.py
  python -X utf8 scripts/check_series.py --strict
  python -X utf8 scripts/check_series.py out/series/01-llm-inference.svg

Exit codes: 0 every file PASS, 1 any FAIL, 2 cannot run (no files, IO).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
SKILL_ROOT = BASE.parent
CHECK_SVG = BASE / "check_svg.py"

NUMBERED_RE = re.compile(r"^(\d{2})-")


def _stdout_utf8() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _run_check(svg_path: Path, strict: bool) -> Dict[str, object]:
    """Run check_svg.py once and return a record for the table."""
    command = [sys.executable, "-X", "utf8", str(CHECK_SVG),
               "--json", str(svg_path)]
    if strict:
        command.append("--strict")
    try:
        proc = subprocess.run(command, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except OSError as exc:
        return {
            "file": str(svg_path), "no": "-", "size_kb": None,
            "elements": None, "animations": None, "errors": None,
            "warnings": None, "status": "FAIL", "reason": str(exc),
            "issues": [],
        }

    payload: Optional[object] = None
    try:
        payload = json.loads(proc.stdout)
    except (ValueError, TypeError):
        payload = None

    match = NUMBERED_RE.match(svg_path.name)
    no = match.group(1) if match else "-"
    if not isinstance(payload, list) or not payload or not isinstance(
            payload[0], dict):
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        reason = detail[-1] if detail else "check_svg.py produced no JSON"
        return {
            "file": str(svg_path), "no": no, "size_kb": None,
            "elements": None, "animations": None, "errors": None,
            "warnings": None, "status": "FAIL",
            "reason": "exit %s: %s" % (proc.returncode, reason),
            "issues": [],
        }

    result = payload[0]
    errors = result.get("errors") or []
    warnings = result.get("warnings") or []
    status = "PASS" if (result.get("result") == "PASS"
                        and proc.returncode == 0) else "FAIL"
    reason = ""
    if status == "FAIL" and result.get("result") == "PASS":
        reason = "check_svg.py exited %s despite PASS" % proc.returncode
    return {
        "file": str(svg_path),
        "no": no,
        "size_kb": result.get("size_kb"),
        "elements": result.get("elements"),
        "animations": result.get("animations"),
        "errors": len(errors),
        "warnings": len(warnings),
        "status": status,
        "reason": reason,
        "issues": list(errors) + list(warnings),
    }


def _cell(value: object, empty: str = "-") -> str:
    return empty if value is None else str(value)


def _print_table(records: Sequence[Dict[str, object]]) -> None:
    header = ("%-4s %-36s %9s %8s %7s %7s %9s  %s" % (
        "no", "file", "size", "elements", "anims", "errors", "warnings",
        "result"))
    print(header)
    print("-" * len(header))
    for rec in records:
        size = "-" if rec["size_kb"] is None else "%.1f KB" % rec["size_kb"]
        print("%-4s %-36s %9s %8s %7s %7s %9s  %s" % (
            rec["no"], Path(str(rec["file"])).name, size,
            _cell(rec["elements"]), _cell(rec["animations"]),
            _cell(rec["errors"]), _cell(rec["warnings"]), rec["status"]))


def _print_failure(rec: Dict[str, object]) -> None:
    print("  %s: %s" % (Path(str(rec["file"])).name,
                        rec["reason"] or "FAIL"))
    for issue in rec["issues"]:
        print("    %s %s %s" % (issue.get("severity", "FAIL"),
                               issue.get("code", "?"),
                               issue.get("message", "")))


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = argparse.ArgumentParser(
        prog="check_series.py",
        description="Run check_svg.py on every out/series SVG and print "
                    "a table.")
    parser.add_argument("files", nargs="*",
                        help="SVG files (default: out/series/*.svg)")
    parser.add_argument("--out",
                        help="series directory (default: skill out/series)")
    parser.add_argument("--strict", action="store_true",
                        help="pass --strict to check_svg.py "
                             "(warnings fail)")
    args = parser.parse_args(argv)

    if not CHECK_SVG.is_file():
        print("FAIL check_svg.py not found at %s" % CHECK_SVG,
              file=sys.stderr)
        return 2

    if args.files:
        files: List[Path] = [Path(item) for item in args.files]
    else:
        out_dir = Path(args.out) if args.out else (SKILL_ROOT / "out" / "series")
        if not out_dir.is_absolute():
            out_dir = SKILL_ROOT / out_dir
        if not out_dir.is_dir():
            print("FAIL series directory not found: %s" % out_dir,
                  file=sys.stderr)
            return 2
        files = sorted(out_dir.glob("*.svg"))

    if not files:
        where = args.files if args.files else (
            args.out or (SKILL_ROOT / "out" / "series"))
        print("FAIL no SVG files to check: %s" % where, file=sys.stderr)
        return 2

    if args.strict:
        print("mode: strict (warnings count as failures)")

    records = [_run_check(svg_path, args.strict) for svg_path in files]
    _print_table(records)

    failed = [rec for rec in records if rec["status"] != "PASS"]
    for rec in failed:
        _print_failure(rec)

    passed = len(records) - len(failed)
    print("check_series: %d/%d PASS" % (passed, len(records)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())