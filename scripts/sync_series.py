#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Assemble the ten-image series in ``out/series`` and rebuild its manifest.

Sources (never modified):
  * images 01-07: ``out/<template>.svg`` + ``out/<template>.html``
  * images 08-10: ``out/series/<slug>.svg`` + ``out/series/<slug>.html``
                  (the three extra figures already generated in series/)

Each source pair is copied byte-for-byte to ``out/series/<no>-<slug>.svg``
and ``out/series/<no>-<slug>.html``.  Every copied SVG is then run through
``scripts/check_svg.py --json`` and the result is recorded in
``out/series/manifest.json``.  Template examples and previews are read-only
inputs; this script only writes numbered copies, the manifest, and removes
stale numbered files it previously produced.

Usage (cwd = skill root, or anywhere -- paths default to the skill root):

  python -X utf8 scripts/sync_series.py
  python -X utf8 scripts/sync_series.py --dry-run
  python -X utf8 scripts/sync_series.py --out out/series

Exit codes: 0 all copies PASS, 1 any copy/check failure, 2 configuration.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
SKILL_ROOT = BASE.parent
CHECK_SVG = BASE / "check_svg.py"

NUMBERED_RE = re.compile(r"^\d{2}-.+\.(?:svg|html)$", re.IGNORECASE)

# Series contract: no / slug / title / template / brief / source SVG.
# Titles are the series-catalogue titles from the work order; a few figures
# keep a slightly different <title> inside the SVG because the template
# examples are not edited (see README note).
IMAGES: List[Dict[str, str]] = [
    {
        "no": "01",
        "slug": "llm-inference",
        "title": "LLM 推理加速的 8 个技巧",
        "template": "grid8",
        "template_title": "八格技术图解",
        "brief": "参考图一的八格技术图。",
        "source": "out/grid8.svg",
    },
    {
        "no": "02",
        "slug": "post-training",
        "title": "后训练四方法对比",
        "template": "compare4",
        "template_title": "四宫格方案对比",
        "brief": "参考图二的四宫格对比。",
        "source": "out/compare4.svg",
    },
    {
        "no": "03",
        "slug": "gradient-descent",
        "title": "梯度下降的 6 个关键点",
        "template": "grid6",
        "template_title": "六格教学图",
        "brief": "六格教学图。",
        "source": "out/grid6.svg",
    },
    {
        "no": "04",
        "slug": "training-pipeline",
        "title": "AI 模型训练的核心结构",
        "template": "mindmap",
        "template_title": "动态思维导图",
        "brief": "动态思维导图。",
        "source": "out/mindmap.svg",
    },
    {
        "no": "05",
        "slug": "training-loop",
        "title": "一次训练迭代的 5 个步骤",
        "template": "steps",
        "template_title": "五步流程",
        "brief": "五步流程图。",
        "source": "out/steps.svg",
    },
    {
        "no": "06",
        "slug": "llm-training",
        "title": "LLM 从预训练到部署的 6 个阶段",
        "template": "timeline",
        "template_title": "时间线",
        "brief": "六节点时间线。",
        "source": "out/timeline.svg",
    },
    {
        "no": "07",
        "slug": "overfitting",
        "title": "过拟合 vs 正则化",
        "template": "before_after",
        "template_title": "前后对比",
        "brief": "左右对比图。",
        "source": "out/before_after.svg",
    },
    {
        "no": "08",
        "slug": "transformer",
        "title": "Transformer 的 8 个部件",
        "template": "grid8",
        "template_title": "八格技术图解",
        "brief": "八格技术图。",
        "source": "out/series/transformer.svg",
    },
    {
        "no": "09",
        "slug": "attention",
        "title": "注意力机制的 6 个关键点",
        "template": "grid6",
        "template_title": "六格教学图",
        "brief": "六格教学图。",
        "source": "out/series/attention.svg",
    },
    {
        "no": "10",
        "slug": "distributed-training",
        "title": "分布式训练的 8 种方法",
        "template": "grid8",
        "template_title": "八格技术图解",
        "brief": "八格技术图。",
        "source": "out/series/distributed-training.svg",
    },
]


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


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_check(svg_path: Path) -> Dict[str, object]:
    """Run the real check_svg.py CLI once and normalise its JSON result."""
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(CHECK_SVG),
             "--json", str(svg_path)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace")
    except OSError as exc:
        return {
            "status": "FAIL", "errors": 1, "warnings": 0,
            "issues": [{"code": "E000", "message": "cannot run check_svg.py: %s"
                        % exc}],
            "returncode": None,
        }

    payload: Optional[object] = None
    try:
        payload = json.loads(proc.stdout)
    except (ValueError, TypeError):
        payload = None
    if not isinstance(payload, list) or not payload or not isinstance(
            payload[0], dict):
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        message = detail[-1] if detail else "no JSON result"
        return {
            "status": "FAIL", "errors": 1, "warnings": 0,
            "issues": [{"code": "E000",
                        "message": "check_svg.py produced no JSON: %s"
                                   % message}],
            "returncode": proc.returncode,
        }

    result = payload[0]
    errors = result.get("errors") or []
    warnings = result.get("warnings") or []
    status = "PASS" if (result.get("result") == "PASS"
                        and proc.returncode == 0) else "FAIL"
    return {
        "status": status,
        "errors": len(errors),
        "warnings": len(warnings),
        "issues": list(errors) + list(warnings),
        "parse_error": bool(result.get("parse_error")),
        "elements": result.get("elements"),
        "animations": result.get("animations"),
        "texts": result.get("texts"),
        "text_chars": result.get("text_chars"),
        "size_kb": result.get("size_kb"),
        "returncode": proc.returncode,
    }


def _copy_pair(source_svg: Path, dest_svg: Path, dest_html: Path) -> None:
    source_html = source_svg.with_suffix(".html")
    if not source_svg.is_file():
        raise FileNotFoundError("missing source SVG: %s" % source_svg)
    if not source_html.is_file():
        raise FileNotFoundError("missing source preview: %s" % source_html)
    dest_svg.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_svg, dest_svg)
    shutil.copyfile(source_html, dest_html)


def _remove_stale(out_dir: Path) -> List[Path]:
    expected = {"%s-%s%s" % (item["no"], item["slug"], suffix)
                for item in IMAGES for suffix in (".svg", ".html")}
    removed: List[Path] = []
    for path in sorted(out_dir.iterdir()):
        if path.is_file() and NUMBERED_RE.match(path.name) \
                and path.name not in expected:
            try:
                path.unlink()
                removed.append(path)
            except OSError as exc:
                print("WARN  cannot remove stale %s: %s" % (path, exc),
                      file=sys.stderr)
    return removed


def _entry(item: Dict[str, str], out_dir: Path) -> Dict[str, object]:
    source_svg = SKILL_ROOT / item["source"]
    dest_svg = out_dir / ("%s-%s.svg" % (item["no"], item["slug"]))
    dest_html = out_dir / ("%s-%s.html" % (item["no"], item["slug"]))
    source_html = source_svg.with_suffix(".html")

    _copy_pair(source_svg, dest_svg, dest_html)
    source_sha = _sha256(source_svg)
    dest_sha = _sha256(dest_svg)
    check = _run_check(dest_svg)

    return {
        "no": item["no"],
        "slug": item["slug"],
        "title": item["title"],
        "template": item["template"],
        "template_title": item["template_title"],
        "brief": item["brief"],
        "source": _rel(source_svg),
        "source_preview": _rel(source_html),
        "svg": _rel(dest_svg),
        "preview": _rel(dest_html),
        "bytes": dest_svg.stat().st_size,
        "size_kb": round(dest_svg.stat().st_size / 1024.0, 1),
        "preview_bytes": dest_html.stat().st_size,
        "source_bytes": source_svg.stat().st_size,
        "source_sha256": source_sha,
        "sha256": dest_sha,
        "identical": source_sha == dest_sha,
        "check": check,
    }


def _write_manifest(out_dir: Path, images: Sequence[Dict[str, object]]) -> Path:
    passed = [img for img in images if img["check"]["status"] == "PASS"]
    manifest = {
        "skill": "wechat-svg-infographic",
        "kind": "series",
        "manifest_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S+00:00"),
        "python": sys.version.split()[0],
        "check_contract": (
            "each copied out/series/<no>-<slug>.svg is run through "
            "scripts/check_svg.py --json (svgkit.validate.analyze)"),
        "source_policy": (
            "numbered files are byte-for-byte copies; template examples, "
            "previews and the three series sources are not modified"),
        "images": list(images),
        "summary": {
            "images": len(images),
            "passed": len(passed),
            "failed": len(images) - len(passed),
            "bytes": sum(int(img["bytes"]) for img in images),
            "preview_bytes": sum(int(img["preview_bytes"]) for img in images),
            "check_errors": sum(int(img["check"]["errors"]) for img in images),
            "check_warnings": sum(int(img["check"]["warnings"])
                                  for img in images),
        },
    }
    target = out_dir / "manifest.json"
    fd, tmp_name = tempfile.mkstemp(prefix=".manifest-", suffix=".json",
                                    dir=str(out_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = argparse.ArgumentParser(
        prog="sync_series.py",
        description="Copy the ten series sources to numbered files and "
                    "rebuild out/series/manifest.json.")
    parser.add_argument("--out", default="out/series",
                        help="series output directory (default: out/series)")
    parser.add_argument("--dry-run", action="store_true",
                        help="report the plan without writing anything")
    args = parser.parse_args(argv)

    if not CHECK_SVG.is_file():
        print("FAIL check_svg.py not found at %s" % CHECK_SVG,
              file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = SKILL_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        for item in IMAGES:
            print("%s  %s  %s -> %s-%s.svg" % (
                item["no"], item["template"], item["source"],
                item["no"], item["slug"]))
        return 0

    removed = _remove_stale(out_dir)
    for path in removed:
        print("removed stale: %s" % _rel(path))

    entries: List[Dict[str, object]] = []
    failures = 0
    for item in IMAGES:
        try:
            entry = _entry(item, out_dir)
        except (OSError, UnicodeError) as exc:
            failures += 1
            print("%s  FAIL  %s" % (item["no"], exc))
            continue
        entries.append(entry)
        check = entry["check"]
        print("%s  %-6s %-34s %6.1f KB  %s" % (
            entry["no"], entry["template"], entry["svg"],
            float(entry["size_kb"]), check["status"]))
        if check["status"] != "PASS":
            failures += 1
            for issue in check["issues"]:
                print("    %s %s" % (issue.get("code", "?"),
                                     issue.get("message", "")))

    if len(entries) != len(IMAGES):
        print("FAIL only %d/%d images copied" % (len(entries), len(IMAGES)),
              file=sys.stderr)
        return 1

    manifest_path = _write_manifest(out_dir, entries)
    passed = sum(1 for entry in entries if entry["check"]["status"] == "PASS")
    print("manifest: %s" % _rel(manifest_path))
    print("sync_series: %d/%d PASS" % (passed, len(entries)))
    return 0 if failures == 0 and passed == len(entries) else 1


if __name__ == "__main__":
    raise SystemExit(main())