#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Run ``scripts/check_svg.py`` over every generated SVG and print a table.

Each SVG is checked by invoking the real ``check_svg.py`` CLI in a
subprocess, one process per file, so this is the same gate a reviewer would
run by hand.  The table has one row per file: size, elements, animations,
error count, warning count and PASS/FAIL.

Usage (cwd = skill root, or anywhere -- defaults are skill-root anchored):

  python -X utf8 scripts/check_all.py
  python -X utf8 scripts/check_all.py --strict
  python -X utf8 scripts/check_all.py out/grid8.svg out/grid6.svg

Exit codes: 0 every file PASS, 1 any FAIL, 2 cannot run (no files, IO).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
SKILL_ROOT = BASE.parent
CHECK_SVG = BASE / "check_svg.py"

SIZE_RE = re.compile(
    r"^size:\s*([0-9.]+) KB \| elements:\s*(\d+) \| animations:\s*(\d+)\s*$",
    re.M)
RESULT_RE = re.compile(
    r"^result:\s*(PASS|FAIL)\s*\((\d+) errors,\s*(\d+) warnings\)\s*$", re.M)
ISSUE_RE = re.compile(r"^(FAIL|WARN)\s+(\S+)\s+(.*)$", re.M)


def _stdout_utf8() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _run_check(svg_path: Path, strict: bool) -> subprocess.CompletedProcess:
    command = [sys.executable, "-X", "utf8", str(CHECK_SVG), str(svg_path)]
    if strict:
        command.append("--strict")
    return subprocess.run(command, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _record(svg_path: Path, proc: Optional[subprocess.CompletedProcess],
            run_error: str = "") -> Dict[str, object]:
    stdout = (proc.stdout or "") if proc is not None else ""
    stderr = (proc.stderr or "") if proc is not None else ""
    returncode = proc.returncode if proc is not None else None

    size = SIZE_RE.search(stdout)
    result = RESULT_RE.search(stdout)
    issues = [{"severity": kind, "code": code, "message": message.strip()}
              for kind, code, message in ISSUE_RE.findall(stdout)]

    status = "PASS"
    reason = ""
    if proc is None:
        status, reason = "FAIL", run_error or "check_svg.py did not start"
    elif returncode != 0:
        status = "FAIL"
        if result is None:
            reason = "check_svg.py exited %s without a result line" % returncode
        else:
            reason = "check_svg.py exited %s" % returncode
    elif result is None:
        status, reason = "FAIL", "check_svg.py printed no result line"
    elif result.group(1) != "PASS":
        status, reason = "FAIL", "check_svg.py reported FAIL with exit 0"

    size_kb: Optional[float] = None
    elements = animations = None
    errors = warnings = None
    if size is not None:
        size_kb = float(size.group(1))
        elements = int(size.group(2))
        animations = int(size.group(3))
    elif svg_path.is_file():
        try:
            size_kb = round(svg_path.stat().st_size / 1024.0, 1)
        except OSError:
            size_kb = None
    if result is not None:
        errors = int(result.group(2))
        warnings = int(result.group(3))

    return {
        "file": str(svg_path),
        "name": svg_path.stem,
        "size_kb": size_kb,
        "elements": elements,
        "animations": animations,
        "errors": errors,
        "warnings": warnings,
        "status": status,
        "returncode": returncode,
        "issues": issues,
        "reason": reason,
        "stdout": stdout,
        "stderr": stderr,
    }


def _cell(value: object, empty: str = "-") -> str:
    return empty if value is None else str(value)


def _print_table(records: Sequence[Dict[str, object]]) -> None:
    header = ("%-16s %10s %9s %7s %7s %9s  %s" % (
        "template", "size", "elements", "anims", "errors", "warnings", "result"))
    print(header)
    print("-" * len(header))
    for rec in records:
        size = "-" if rec["size_kb"] is None else "%.1f KB" % rec["size_kb"]
        print("%-16s %10s %9s %7s %7s %9s  %s" % (
            rec["name"], size, _cell(rec["elements"]),
            _cell(rec["animations"]), _cell(rec["errors"]),
            _cell(rec["warnings"]), rec["status"]))


def _print_failure(rec: Dict[str, object]) -> None:
    print("  %s: %s" % (rec["name"], rec["reason"] or "FAIL"))
    for issue in rec["issues"]:
        print("    %s %s %s" % (issue["severity"], issue["code"],
                               issue["message"]))
    if not rec["issues"] and rec["stdout"]:
        for line in str(rec["stdout"]).splitlines():
            if line.strip():
                print("    %s" % line)
    if rec["stderr"]:
        for line in str(rec["stderr"]).splitlines():
            if line.strip():
                print("    stderr: %s" % line)


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = argparse.ArgumentParser(
        prog="check_all.py",
        description="Run check_svg.py on generated SVGs and print a table.")
    parser.add_argument("files", nargs="*", help="SVG files (default: out/*.svg)")
    parser.add_argument("--out", help="output directory (default: skill out)")
    parser.add_argument("--strict", action="store_true",
                        help="pass --strict to check_svg.py (warnings fail)")
    args = parser.parse_args(argv)

    if not CHECK_SVG.is_file():
        print("FAIL check_svg.py not found at %s" % CHECK_SVG,
              file=sys.stderr)
        return 2

    if args.files:
        files: List[Path] = [Path(item) for item in args.files]
    else:
        out_dir = Path(args.out) if args.out else (SKILL_ROOT / "out")
        if not out_dir.is_absolute():
            out_dir = Path.cwd() / out_dir
        if not out_dir.is_dir():
            print("FAIL output directory not found: %s" % out_dir,
                  file=sys.stderr)
            return 2
        files = sorted(out_dir.glob("*.svg"))

    if not files:
        where = args.files if args.files else (args.out or SKILL_ROOT / "out")
        print("FAIL no SVG files to check: %s" % where, file=sys.stderr)
        return 2

    if args.strict:
        print("mode: strict (warnings count as failures)")

    records: List[Dict[str, object]] = []
    for svg_path in files:
        try:
            proc = _run_check(svg_path, args.strict)
        except OSError as exc:
            record = _record(svg_path, None, run_error=str(exc))
        else:
            record = _record(svg_path, proc)
        records.append(record)

    _print_table(records)

    failed = [rec for rec in records if rec["status"] != "PASS"]
    for rec in failed:
        _print_failure(rec)

    passed = len(records) - len(failed)
    print("check_all: %d/%d PASS" % (passed, len(records)))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())