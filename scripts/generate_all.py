#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate every template example and write ``out/manifest.json``.

The template list comes from ``generate.py``'s scanner (no imports); the
content file for template ``X`` is ``examples/X.json``.  Each template is
built through ``generate.run_one(..., strict=True)``, so the manifest check
covers ``check_markup`` plus ``check_audit``.  The written SVG is re-analysed
afterwards, so bytes / elements / animations describe the file on disk, i.e.
exactly what ``scripts/check_svg.py`` will see.

Usage (cwd = skill root, or anywhere -- paths default to the skill root):

  python -X utf8 scripts/generate_all.py
  python -X utf8 scripts/generate_all.py --template grid8
  python -X utf8 scripts/generate_all.py --examples examples --out out

Exit codes: 0 every template PASS, 1 any template FAIL, 2 configuration error.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
SKILL_ROOT = BASE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import generate  # noqa: E402
from svgkit import validate  # noqa: E402

MANIFEST_NAME = "manifest.json"


def _stdout_utf8() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _rel(path: Path) -> str:
    """Skill-relative POSIX path when possible, absolute otherwise."""
    try:
        return Path(path).resolve().relative_to(SKILL_ROOT).as_posix()
    except ValueError:
        return str(path)


def _issue_json(issue: validate.Issue) -> Dict[str, str]:
    return {
        "code": issue.code,
        "severity": "error" if issue.is_error else "warning",
        "message": issue.message,
    }


def _check_json(issues: Sequence[validate.Issue]) -> Dict[str, object]:
    ordered = sorted(issues, key=lambda i: (0 if i.is_error else 1, i.code))
    errors = [i for i in ordered if i.is_error]
    warnings = [i for i in ordered if not i.is_error]
    return {
        "status": "FAIL" if errors else "PASS",
        "errors": len(errors),
        "warnings": len(warnings),
        "issues": [_issue_json(i) for i in ordered],
    }


def _empty_entry(name: str, content: Path, svg: Path, html: Path) -> Dict[str, object]:
    return {
        "name": name,
        "template_title": generate.read_meta(name)["title"],
        "content": _rel(content),
        "svg": _rel(svg),
        "html": _rel(html),
        "bytes": 0,
        "size_kb": 0.0,
        "elements": 0,
        "animations": 0,
        "texts": 0,
        "text_chars": 0,
        "cards": 0,
        "expected_cards": 0,
        "clickables": 0,
        "body_345": 0.0,
        "html_bytes": 0,
        "files_ok": False,
        "check": {
            "status": "FAIL",
            "errors": 1,
            "warnings": 0,
            "issues": [],
        },
        "check_svg": {
            "status": "FAIL",
            "errors": 0,
            "warnings": 0,
            "issues": [],
        },
    }


def _analyse_output(entry: Dict[str, object], svg_path: Path,
                    html_path: Path) -> None:
    """Fill file-truth fields from the written artefacts."""
    if svg_path.is_file():
        try:
            raw = svg_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            entry["check_svg"] = _check_json(
                [validate.Issue("E903", "cannot read generated SVG: %s" % exc)])
        else:
            analysis = validate.analyze(raw)
            entry["check_svg"] = _check_json(analysis.issues)
            entry["bytes"] = int(svg_path.stat().st_size)
            entry["size_kb"] = round(entry["bytes"] / 1024.0, 1)
            entry["elements"] = int(analysis.stats.elements)
            entry["animations"] = int(analysis.stats.animations)
            entry["texts"] = int(analysis.stats.texts)
            entry["text_chars"] = int(analysis.stats.text_chars)
    if html_path.is_file():
        entry["html_bytes"] = int(html_path.stat().st_size)
    entry["files_ok"] = bool(svg_path.is_file() and html_path.is_file())
    if not entry["files_ok"] and entry["check"]["status"] == "PASS":
        missing = ", ".join(_rel(p) for p in (svg_path, html_path)
                            if not p.is_file())
        entry["check"] = _check_json(
            [validate.Issue("E902", "generated file missing: %s" % missing)])


def build_one(name: str, content_path: Path, svg_path: Path,
              html_path: Path) -> Dict[str, object]:
    """Build one template; never raise, always return a manifest entry."""
    entry = _empty_entry(name, content_path, svg_path, html_path)

    if not content_path.is_file():
        entry["check"] = _check_json(
            [validate.Issue("E901", "missing content JSON: %s"
                            % _rel(content_path))])
        return entry

    # Remove this template's previous artefacts first: if the build raises
    # before writing, the manifest must not describe a stale file.
    for stale in (svg_path, html_path):
        try:
            stale.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            entry["check"] = _check_json(
                [validate.Issue("E904", "cannot remove stale output %s: %s"
                                % (_rel(stale), exc))])
            return entry

    try:
        stats = generate.run_one(name, content_path, svg_path, html_path,
                                 strict=True)
    except Exception as exc:  # one bad template must not stop the rest
        entry["check"] = _check_json(
            [validate.Issue("E900", "%s: %s" % (type(exc).__name__, exc))])
    else:
        entry["check"] = _check_json(stats.issues)
        entry.update({
            "cards": int(stats.cards),
            "expected_cards": int(stats.expected_cards),
            "clickables": int(stats.click),
            "body_345": round(float(stats.body_345), 2),
        })
    finally:
        # Keep the lazy-loading contract: no templates.X survives its build.
        sys.modules.pop("templates." + name, None)

    _analyse_output(entry, svg_path, html_path)
    return entry


def _summary(entries: Sequence[Dict[str, object]],
             skipped: Sequence[str]) -> Dict[str, object]:
    passed = sum(1 for e in entries
                 if e["check"]["status"] == "PASS" and e["files_ok"])
    failed = len(entries) - passed
    return {
        "templates": len(entries),
        "passed": passed,
        "failed": failed,
        "errors": sum(int(e["check"]["errors"]) for e in entries),
        "warnings": sum(int(e["check"]["warnings"]) for e in entries),
        "bytes": sum(int(e["bytes"]) for e in entries),
        "elements": sum(int(e["elements"]) for e in entries),
        "animations": sum(int(e["animations"]) for e in entries),
        "skipped_examples": len(skipped),
    }


def write_manifest(path: Path, entries: Sequence[Dict[str, object]],
                   skipped: Sequence[str]) -> Dict[str, object]:
    summary = _summary(entries, skipped)
    manifest = {
        "skill": "wechat-svg-infographic",
        "manifest_version": 1,
        "generated_at": datetime.now(timezone.utc).replace(
            microsecond=0).isoformat(),
        "python": sys.version.split()[0],
        "strict": True,
        "check_contract": (
            "check: generate.run_one strict=True "
            "(check_markup + check_audit); "
            "check_svg: validate.analyze(written file), the same function "
            "scripts/check_svg.py calls"),
        "templates": list(entries),
        "skipped_examples": list(skipped),
        "summary": summary,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, ensure_ascii=False, indent=2))
        handle.write("\n")
    return manifest


def _print_entry(entry: Dict[str, object]) -> None:
    status = "PASS" if (entry["check"]["status"] == "PASS"
                        and entry["files_ok"]) else "FAIL"
    print("%s: %.1f KB | elements %d | anims %d | cards %d/%d | click %d | "
          "body@345 %.1fpx | %s" % (
              entry["name"], float(entry["bytes"]) / 1024.0,
              entry["elements"], entry["animations"], entry["cards"],
              entry["expected_cards"], entry["clickables"],
              entry["body_345"], status))
    for issue in entry["check"]["issues"]:
        label = "FAIL" if issue["severity"] == "error" else "WARN"
        print("%s  %s %s" % (label, issue["code"], issue["message"]))


def _resolve(value: Optional[str], default: Path) -> Path:
    if not value:
        return default
    path = Path(value)
    return path if path.is_absolute() else (Path.cwd() / path)


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = argparse.ArgumentParser(
        prog="generate_all.py",
        description="Build every template example and write out/manifest.json.")
    parser.add_argument("--examples", help="examples directory (default: skill examples)")
    parser.add_argument("--out", help="output directory (default: skill out)")
    parser.add_argument("--template", action="append", default=[],
                        metavar="NAME", help="build only this template (repeatable)")
    args = parser.parse_args(argv)

    examples_dir = _resolve(args.examples, SKILL_ROOT / "examples")
    out_dir = _resolve(args.out, SKILL_ROOT / "out")

    names = generate.template_names()
    if not names:
        print("FAIL no templates found under %s" % (BASE / "templates"),
              file=sys.stderr)
        return 2
    available = list(names)
    if args.template:
        wanted = []
        for name in args.template:
            if name not in names:
                print("FAIL unknown template %r; available: %s"
                      % (name, ", ".join(names)), file=sys.stderr)
                return 2
            if name not in wanted:
                wanted.append(name)
        names = wanted

    if not examples_dir.is_dir():
        print("FAIL examples directory not found: %s" % examples_dir,
              file=sys.stderr)
        return 2
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print("FAIL cannot create output directory %s: %s" % (out_dir, exc),
              file=sys.stderr)
        return 2

    example_stems = sorted(p.stem for p in examples_dir.glob("*.json"))
    # Only JSON whose stem matches no template at all is "skipped"; examples
    # excluded by --template were deliberately not selected, not skipped.
    skipped = [stem for stem in example_stems if stem not in available]

    entries: List[Dict[str, object]] = []
    for name in names:
        entry = build_one(
            name,
            examples_dir / ("%s.json" % name),
            out_dir / ("%s.svg" % name),
            out_dir / ("%s.html" % name),
        )
        entries.append(entry)
        _print_entry(entry)

    manifest_path = out_dir / MANIFEST_NAME
    try:
        manifest = write_manifest(manifest_path, entries, skipped)
    except OSError as exc:
        print("FAIL cannot write manifest %s: %s" % (manifest_path, exc),
              file=sys.stderr)
        return 2

    if skipped:
        print("INFO  skipped JSON without a template: %s" % ", ".join(skipped))
    summary = manifest["summary"]
    print("manifest: %s" % _rel(manifest_path))
    print("generate_all: %d/%d PASS (%d errors, %d warnings)"
          % (summary["passed"], summary["templates"], summary["errors"],
             summary["warnings"]))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())