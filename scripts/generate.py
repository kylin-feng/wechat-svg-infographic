#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CLI for the WeChat SVG infographic engine.

Lazy-loading contract:
  --list          scans templates/*.py, reads TITLE by regex, imports nothing
  --template X    validates the name, imports only templates.X
  --selftest      imports svgkit only and asserts no templates module loaded
  --all           builds every template in isolation, one failure never stops
                  the rest

All paths are derived from ``BASE = Path(__file__).resolve().parent``; the
current working directory is never consulted.
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
import traceback
from dataclasses import dataclass, field as dc_field
from pathlib import Path
from types import ModuleType
from typing import Dict, List, Optional, Sequence

BASE = Path(__file__).resolve().parent
SKILL_ROOT = BASE.parent


def _ensure_base_on_path() -> None:
    base = str(BASE)
    while base in sys.path:
        sys.path.remove(base)
    sys.path.insert(0, base)


_ensure_base_on_path()

from svgkit import layout, primitives, render, validate  # noqa: E402

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,24}$")
TITLE_RE = re.compile(r'^TITLE\s*=\s*["\']([^"\']*)["\']', re.M)
CANVAS_RE = re.compile(r"^CANVAS\s*=\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", re.M)
CLICK_RE = re.compile(r"^CLICK\s*=\s*(\d+)\s*$", re.M)


class GenerateError(RuntimeError):
    pass


@dataclass
class Stats:
    name: str
    size_bytes: int
    elements: int
    anims: int
    cards: int
    expected_cards: int
    click: int
    body_345: float
    issues: List[validate.Issue] = dc_field(default_factory=list)
    notes: List[str] = dc_field(default_factory=list)
    code: int = 0
    out_file: Optional[str] = None
    preview_file: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.code == 0


def _stdout_utf8() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def template_names() -> List[str]:
    """Scan only; never import."""
    folder = BASE / "templates"
    if not folder.is_dir():
        return []
    names = []
    for path in sorted(folder.glob("*.py")):
        if path.name == "__init__.py" or path.name.startswith("_"):
            continue
        if NAME_RE.match(path.stem):
            names.append(path.stem)
    return names


def _template_path(name: str) -> Path:
    if not NAME_RE.match(name or ""):
        raise GenerateError("bad template name %r (must match %s)"
                            % (name, NAME_RE.pattern))
    path = (BASE / "templates" / ("%s.py" % name)).resolve()
    if path.parent != (BASE / "templates").resolve():
        raise GenerateError("template path escapes templates/: %r" % name)
    if not path.is_file():
        raise GenerateError("template %r not found at %s" % (name, path))
    return path


def read_meta(name: str) -> Dict[str, object]:
    """Read TITLE / CANVAS / CLICK from the first 60 lines without importing."""
    path = _template_path(name)
    source = "\n".join(path.read_text(encoding="utf-8").splitlines()[:60])
    title_match = TITLE_RE.search(source)
    canvas_match = CANVAS_RE.search(source)
    click_match = CLICK_RE.search(source)
    canvas = None
    if canvas_match:
        canvas = (int(canvas_match.group(1)), int(canvas_match.group(2)))
    return {
        "name": name,
        "title": title_match.group(1) if title_match else name,
        "canvas": canvas,
        "click": int(click_match.group(1)) if click_match else 0,
    }


def load(name: str) -> ModuleType:
    """Import exactly one template module."""
    path = _template_path(name)
    _ensure_base_on_path()
    module = importlib.import_module("templates." + name)
    loaded = Path(getattr(module, "__file__", "")).resolve()
    if loaded != path:
        raise GenerateError("loaded %s from %s, expected %s"
                            % (name, loaded, path))
    return module


def _write(path: Path, text: str) -> None:
    path = Path(path)
    if path.is_dir():
        raise GenerateError("output path is a directory: %s" % path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except OSError as exc:
        raise GenerateError("cannot write %s: %s" % (path, exc))


def _read_json(path: Path) -> Dict[str, object]:
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise GenerateError("cannot read content %s: %s" % (path, exc))
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise GenerateError("content %s is not valid JSON: %s" % (path, exc))
    if not isinstance(data, dict):
        raise GenerateError("content %s must be a JSON object" % path)
    return data


def _summary(stats: Stats) -> str:
    status = "PASS" if not validate.has_errors(stats.issues) else "FAIL"
    return ("%s: %.1f KB | elements %d | anims %d | cards %d/%d | click %d | "
            "body@345 %.1fpx | %s" % (
                stats.name, stats.size_bytes / 1024.0, stats.elements,
                stats.anims, stats.cards, stats.expected_cards, stats.click,
                stats.body_345, status))


def _print_issues(issues: Sequence[validate.Issue]) -> None:
    for issue in issues:
        label = "FAIL" if issue.is_error else "WARN"
        print("%s  %s %s" % (label, issue.code, issue.message))


def _print_notes(notes: Sequence[str]) -> None:
    for note in notes:
        print("INFO  %s" % note)


def run_one(name: str, content_path: Path, out_path: Path,
            preview_path: Optional[Path] = None, *,
            strict: bool = False) -> Stats:
    data = _read_json(Path(content_path))
    module = load(name)
    builder = getattr(module, "build", None)
    if not callable(builder):
        raise GenerateError("templates.%s has no build()" % name)

    canvas_size = getattr(module, "CANVAS", None)
    if (not isinstance(canvas_size, (tuple, list)) or len(canvas_size) != 2):
        raise GenerateError("templates.%s must define CANVAS = (w, h)" % name)
    width, height = int(canvas_size[0]), int(canvas_size[1])
    if width <= 0 or height <= 0:
        raise GenerateError("templates.%s has invalid CANVAS %r" % (name, canvas_size))

    canvas = render.Canvas(width, height, name=name)
    layout.reset_notes()
    svg = builder(data, canvas=canvas)
    notes = layout.drain_notes()
    if not isinstance(svg, str) or not svg.lstrip().startswith("<svg"):
        raise GenerateError("templates.%s.build() did not return an <svg> string" % name)
    if canvas.document is None:
        raise GenerateError("templates.%s.build() ignored the provided canvas; "
                            "call canvas.finish(...)" % name)
    if svg.strip() != canvas.document.strip():
        raise GenerateError("templates.%s.build() returned markup that differs "
                            "from canvas.finish(...)" % name)

    issues = validate.check_markup(svg)
    if strict:
        issues.extend(validate.check_audit(canvas.audit(), svg))

    out_path = Path(out_path)
    preview_path = Path(preview_path) if preview_path else None
    _write(out_path, svg)

    stats_info = canvas.stats()
    audit = canvas.audit()
    body_sizes = [float(size) for role, size, _ in audit.roles if role == "body"]
    body_345 = (min(body_sizes) * 345.0 / 750.0) if body_sizes else 0.0
    cards = int(audit.counts.get("cards", 0))
    expected_cards = int(audit.expected.get("cards", cards))
    stats = Stats(
        name=name,
        size_bytes=int(stats_info["bytes"]),
        elements=int(stats_info["elements"]),
        anims=int(stats_info["anims"]),
        cards=cards,
        expected_cards=expected_cards,
        click=int(audit.counts.get("clickables", 0)),
        body_345=body_345,
        issues=list(issues),
        notes=list(notes),
    )

    if preview_path is not None:
        html = render.preview_html(svg, name=name, w=width, h=height,
                                   summary=_summary(stats))
        _write(preview_path, html)
        stats.preview_file = str(preview_path)
    stats.out_file = str(out_path)

    if validate.has_errors(stats.issues):
        stats.code = 2 if strict else 1
    return stats


def _loaded_templates() -> List[str]:
    return sorted(m for m in sys.modules if m.startswith("templates."))


def _print_modules() -> None:
    mods = _loaded_templates()
    print("modules: %s" % (", ".join(mods) if mods else "(none)"))


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------

def _check(condition: object, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _wrap_svg(body: str, *, width: str = "100", height: str = "100",
              viewbox: str = "0 0 100 100",
              style: str = "display:block;width:100%;height:auto;max-width:750px;margin:0 auto;") -> str:
    attrs = []
    if width is not None:
        attrs.append('width="%s"' % width)
    if height is not None:
        attrs.append('height="%s"' % height)
    if viewbox is not None:
        attrs.append('viewBox="%s"' % viewbox)
    attrs.append('style="%s"' % style)
    return '<svg xmlns="http://www.w3.org/2000/svg" %s>%s</svg>' % (" ".join(attrs), body)


def _codes(svg: str) -> set:
    return {issue.code for issue in validate.check_markup(svg)}


def selftest() -> int:
    """Smoke-test every primitive, the fitter, the checker and a Canvas."""
    layout.reset_notes()
    try:
        # primitives -----------------------------------------------------
        _check(primitives.esc("<&>") == "&lt;&amp;&gt;", "esc")
        _check(primitives.num(1.2300) == "1.23", "num float")
        _check(primitives.num(2.0) == "2", "num int-like")
        _check(abs(primitives.units("AB") - 1.10) < 1e-9, "units ASCII")
        _check(abs(primitives.units("中") - 1.0) < 1e-9, "units CJK")
        _check(abs(primitives.width_units("A B") - 1.6) < 1e-9, "width_units")
        _check(primitives.measure("中A", 10) == 15.5, "measure")

        wrapped = primitives.wrap("KV Cache 缓存", 100, 27)
        _check(any("Cache" == token for line in wrapped for token in line.split()),
               "wrap must not split ASCII words: %r" % (wrapped,))
        _check(primitives.wrap("Supercalifragilistic", 40, 27)[0].startswith("Super"),
               "wrap keeps one over-wide word intact")
        _check("”" in primitives.NO_START and "》" in primitives.NO_START
               and "…" in primitives.NO_START, "trailing punctuation set")
        money = primitives.wrap("价格 1.25 元，涨幅 3.5%", 100, 20)
        _check(all(not line.startswith((".", ",")) for line in money),
               "wrap keeps decimals intact: %r" % (money,))
        url = primitives.wrap("https://example.com/a-b_c 链接", 100, 20)
        _check(any("https://example.com/a-b_c" in line for line in url),
               "wrap keeps URLs intact: %r" % (url,))

        primitives.check_glyphs("πθ(y_t) ≤ 2，×", "formula")
        for bad in ("ℒ", "ₜ", "₂", chr(0x1F600)):
            try:
                primitives.check_glyphs("x%s" % bad, "formula")
            except primitives.GlyphError:
                pass
            else:
                raise AssertionError("check_glyphs accepted %r" % bad)

        for key, color in primitives.SERIES:
            ratio = primitives.contrast_ratio(color, "#FFFFFF")
            _check(ratio >= 4.5, "series %s contrast %.2f < 4.5" % (key, ratio))
        _check(re.match(r"^#[0-9A-F]{6}$", primitives.tint("#2F6FD0", 0.12)),
               "tint returns solid hex")

        # layout ---------------------------------------------------------
        cells = layout.grid(10, 20, 2, 2, 100, 50, gx=10, gy=10)
        _check(len(cells) == 4 and cells[3].x == 120 and cells[3].y == 80,
               "grid geometry")
        _check([b.w for b in layout.Box(0, 0, 100, 100).cols(2, 10)] == [45, 45],
               "Box.cols")
        rows = layout.fit("一二三，四", 80, 20, 2, field="selftest.fit")
        _check(rows[0] == "一二三，", "punctuation hangs within physical box: %r" % (rows,))
        _check(all(primitives.measure(line, 20) <= 80 for line in rows),
               "fit never overflows the physical box")

        closing = layout.fit("一二三四五六七八九十，下一句", 282, 27, 4,
                             field="selftest.closing")
        _check(closing == ["一二三四五六七八九", "十，下一句"],
               "closing punctuation pulls the last character down: %r" % (closing,))
        _check(not any(line[0] in primitives.NO_START for line in closing),
               "no line may start with closing punctuation")
        opening = layout.fit("一二三四五六七八九“十", 282, 27, 3,
                             field="selftest.opening")
        _check(opening == ["一二三四五六七八九", "“十"],
               "opening punctuation moves to the next line: %r" % (opening,))
        _check(not any(line[-1] in primitives.NO_END for line in opening[:-1]),
               "no non-final line may end with opening punctuation")
        tight = primitives.wrap("一二三，四", 65, 20)
        _check(tight == ["一二", "三，四"],
               "wrap applies the same prohibition: %r" % (tight,))
        _check(not any(line[0] in primitives.NO_START for line in tight),
               "wrap keeps closing punctuation off line starts")
        try:
            layout.fit("abc def ghi", 60, 20, 2, field="selftest.takeaway")
        except layout.LayoutError as exc:
            _check("selftest.takeaway" in str(exc), "LayoutError carries field")
        else:
            raise AssertionError("fit accepted too many lines")
        try:
            layout.fit("Supercalifragilistic", 40, 27, 2, field="selftest.word")
        except layout.LayoutError as exc:
            _check("unbreakable" in str(exc), "fit rejects an over-wide token")
        else:
            raise AssertionError("fit allowed an unbreakable over-wide token")
        _check(layout.fit_one("短句", 100, 20, field="selftest.one") == "短句", "fit_one")
        _check(layout.boxes_overlap(layout.Box(0, 0, 10, 10), layout.Box(5, 5, 10, 10)),
               "boxes_overlap true")
        _check(not layout.boxes_overlap(layout.Box(0, 0, 10, 10), layout.Box(10, 0, 10, 10)),
               "touching boxes do not overlap")
        try:
            layout.assert_inside(layout.Box(0, 0, 20, 20), 100, 100, margin=10,
                                 field="selftest.box")
        except layout.LayoutError:
            pass
        else:
            raise AssertionError("assert_inside accepted an outside box")
        layout.assert_inside(layout.Box(36, 30, 678, 1140), 750, 1200,
                             left=36, right=36, top=30, bottom=30,
                             field="selftest.safe")
        try:
            layout.assert_inside(layout.Box(20, 30, 678, 1140), 750, 1200,
                                 left=36, right=36, top=30, bottom=30,
                                 field="selftest.safe")
        except layout.LayoutError:
            pass
        else:
            raise AssertionError("assert_inside accepted a 20px left edge")

        # theme ----------------------------------------------------------
        theme = render.Theme()
        _check(theme.color("blue") == "#2F6FD0", "Theme.color series")
        _check(theme.color("accent") == primitives.ACCENT, "Theme.color token")
        _check(theme.on("#2F6FD0") == "#FFFFFF", "Theme.on white")
        _check(theme.tint("blue", 0.2) != theme.color("blue"), "Theme.tint changes")

        # raw geometry + layout shells -----------------------------------
        _check('width="10"' in primitives.rect(1, 2, 10, 20, rx=3),
               "primitive rect")
        _check('stroke-dasharray="4 4"' in primitives.line(0, 0, 10, 0,
                                                           stroke="#000", dash="4 4"),
               "primitive line")
        _check('r="3"' in primitives.circle(1, 1, 3, fill="#FFF"), "primitive circle")
        _check('fill="none"' in primitives.path("M0 0 L1 1", stroke="#000"),
               "primitive path")
        _check('transform="translate(1 2)"' in primitives.group("x", transform="translate(1 2)"),
               "primitive group")
        _check('stroke-dasharray="4 4"' in primitives.group(
            primitives.path("M0 0 L1 1", stroke="#000"),
            dash="4 4", offset=2), "group dash/offset attributes")
        growing = primitives.path("M0 0 L20 0", stroke="#000", dash="20",
                                  offset=20,
                                  anim=primitives.anim_dash(20, start=1,
                                                            end=2, dur=4))
        _check(growing.endswith("</path>") and "<animate" in growing,
               "path accepts an animate child")
        _check("</rect>" in primitives.rect(0, 0, 10, 10, anim=primitives.anim_pulse()),
               "rect accepts an animate child")

        # primitive gallery: every geometry/data/animation helper ---------
        blue = theme.color("blue")
        red = theme.color("red")
        green = theme.color("green")
        palette = {"ok": green, "fail": red, "flat": theme.color("muted")}
        lattice_box = layout.Box(36, 170, 280, 100)
        gallery = [
            primitives.arrow(36, 60, 96, 60, color=theme.accent),
            primitives.token_bar(36, 90, 280, 18, total=12, filled=7,
                                 color=blue, track=theme.hair),
            primitives.seg_bar(36, 118, 280, 10,
                               segments=[(3, blue), (2, red), (1, green)]),
            primitives.success_bar(36, 138, 280, 6, ratio=0.66,
                                   color=blue, track=theme.hair),
            primitives.dot_lattice(lattice_box, cols=5, rows=4,
                                   nodes=[{"c": 0, "r": 0, "tone": "ok", "hot": True},
                                          {"c": 2, "r": 1, "tone": "fail"},
                                          {"c": 4, "r": 3, "tone": "flat"}],
                                   palette=palette),
            primitives.lattice_links(lattice_box, cols=5, rows=4,
                                     links=[(0, 0, 1, 0, "ok"), (0, 0, 0, 1, "flat")],
                                     palette=palette),
            primitives.node_fan(layout.Box(36, 290, 280, 100), heads=8, kv=2,
                                color=blue),
            primitives.mini_line(layout.Box(36, 410, 280, 80),
                                 points=[0.1, 0.4, 0.65, 0.8], color=blue,
                                 ref=1.0),
            primitives.rail(36, 510, 714, 510, color=theme.line),
            primitives.milestone(60, 540, "01", theme),
            primitives.swimlane(layout.Box(36, 580, 280, 80),
                                rows=[{"label": "静态", "bars": [[0, 0.3], [0.35, 0.2]],
                                       "color": blue},
                                      {"label": "缓存", "bars": [[0.1, 0.5]],
                                       "color": green}],
                                head_w=50),
        ]
        for i, kind in enumerate(("grid", "timeline", "motion", "tap", "shield", "phone")):
            gallery.append(primitives.icon(kind, 36 + i * 70, 700,
                                           color=theme.accent))
            gallery.append(primitives.icon_animated(kind, 36 + i * 70, 780,
                                                    color=theme.accent, slot=i,
                                                    n=6, dur=24))
        animated_icon = primitives.icon_animated("grid", 0, 0,
                                                 color=theme.accent, slot=1,
                                                 n=6, dur=24)
        _check('<g opacity="0.72"' not in animated_icon,
               "icon_animated must not pre-multiply the slot gate")
        mini = primitives.mini_line(layout.Box(36, 410, 280, 80),
                                    points=[0.1, 0.5, 0.9], color=blue)
        _check("<path" in mini and "<polyline" not in mini,
               "mini_line uses <path>, not the unverified <polyline>")
        gallery.append(primitives.path("M36 880 L180 880", stroke=blue,
                                       dash="120", offset=120,
                                       anim=primitives.anim_dash(120, start=1,
                                                                 end=2, dur=24)))
        gallery.append(primitives.group(
            primitives.rect(0, 0, 40, 20, fill=theme.accent_soft),
            transform="translate(220 860)",
            anim=primitives.anim_scale([1, 1.18, 1], [0, 0.5, 1], 4)))
        gallery.append(primitives.group(
            primitives.circle(0, 0, 8, fill=theme.accent),
            transform="translate(300 870)",
            anim=primitives.anim_pulse(4)))
        gallery.append(primitives.rect(360, 858, 24, 24, fill=blue,
                                       anim=primitives.anim_pulse(3, low=0.4)))
        gallery.append(primitives.line(400, 870, 460, 870, stroke=blue,
                                       anim=primitives.anim_pulse(2.5, low=0.5)))
        gallery.append(primitives.circle(500, 870, 8, fill=red,
                                         anim=primitives.anim_opacity(0, 6, 12)))
        gallery.append(primitives.group(
            primitives.rect(0, 0, 20, 20, fill=green),
            transform="translate(540 860)",
            anim=primitives.anim_translate([(0, 0), (10, 0), (0, 0)],
                                           [0, 0.5, 1], 3)))
        gallery_svg = _wrap_svg("\n".join(gallery), width="750", height="1000",
                                viewbox="0 0 750 1000")
        gallery_issues = validate.check_markup(gallery_svg)
        _check(not gallery_issues, "primitive gallery issues: %s"
               % validate.issues_text(gallery_issues))

        _check('fill="' + theme.bg + '"' in layout.canvas_shell(750, 100, theme),
               "canvas shell")
        _check("x2=\"732\"" in layout.page_frame(750, 400, theme), "page frame")
        head = layout.header_layout("ENGINE / 01", "引擎自检", "副标题",
                                    deco="01", name="selftest")
        _check(head["title"] == "引擎自检" and head["deco"] == "01", "header layout")
        try:
            layout.header_layout("A" * 40, "标题", "副标题", name="selftest")
        except layout.LayoutError as exc:
            _check("selftest.kicker" in str(exc),
                   "kicker fit must include header letter-spacing: %s" % exc)
        else:
            raise AssertionError("kicker fit ignored letter-spacing")
        cap_info = layout.caption_block(y=900, height=1048,
                                        captions=["一", "二", "三", "四", "五", "六"],
                                        name="selftest")
        _check(len(cap_info["rows"]) == 6, "caption block rows")
        _check(cap_info["bottom_line"] is not None, "caption block bottom rule")
        dot_info = layout.progress_dots(y=900, dots=6, dur=24)
        _check(len(dot_info["items"]) == 6 and "<animate" in dot_info["items"][0],
               "progress dots")
        foot = layout.footer_layout(y=900, height=1100, dots=4, name="selftest")
        _check(foot["kind"] == "note" and foot["dots"]["items"], "footer layout")

        # content helpers -------------------------------------------------
        _check(validate.require({"a": 1}, "a", template="selftest") == 1,
               "require field")
        try:
            validate.require({}, "missing", template="selftest")
        except layout.LayoutError as exc:
            _check("selftest.missing" in str(exc), "require names template.field")
        else:
            raise AssertionError("require accepted a missing field")
        _check(len(validate.require_list({"xs": [1, 2]}, "xs", template="selftest",
                                         count=2)) == 2, "require_list")
        validate.check_font("body", 27, template="selftest", field="card.body")
        try:
            validate.check_font("body", 26, template="selftest", field="card.body")
        except layout.LayoutError as exc:
            _check("selftest.card.body" in str(exc), "check_font names field")
        else:
            raise AssertionError("check_font accepted 26px body")
        _check(validate.check_lines("一二三，四", 80, 20, 2, template="selftest",
                                    field="takeaway")[0] == "一二三，",
               "check_lines wraps")

        # Canvas + audit --------------------------------------------------
        canvas = render.Canvas(750, 1100, name="selftest")
        canvas.header("ENGINE / 01", "引擎自检", "图元与校验的冒烟测试", deco="01")
        card_box = layout.Box(36, 196, 330, 280)
        canvas.card(card_box, name="selftest.card01")
        canvas.badge(58, 212, "01", field="selftest.card01.badge")
        canvas.text(60, 286, "卡片标题", 30, role="title",
                    field="selftest.card01.title")
        canvas.lines(60, 346, ["正文第一行", "正文第二行"], 27,
                     field="selftest.card01.body", step=30)
        click_box = layout.Box(384, 196, 330, 280)
        panel = primitives.text(24, 60, "点击面板", 27, fill=primitives.CREAM,
                                role="body", weight=600)
        canvas.click(click_box, panel)
        canvas.frame([card_box, click_box], dur=24)
        canvas.footer(y=900, captions=["第一格讲稿", "第二格讲稿", "第三格讲稿",
                                       "第四格讲稿", "第五格讲稿", "第六格讲稿"],
                      caption_dur=24)
        canvas.expect(cards=1, slots=2, captions=6, clickables=1)
        svg = canvas.finish(title="引擎自检")

        analysis = validate.analyze(svg)
        _check(not analysis.issues, "generated SVG issues: %s"
               % validate.issues_text(analysis.issues))
        _check(analysis.stats.texts == len(canvas.audit().roles),
               "every <text> must be in the role ledger")
        audit_issues = validate.check_audit(canvas.audit(), svg)
        _check(not audit_issues, "audit issues: %s" % validate.issues_text(audit_issues))
        _check(canvas.stats()["cards"] == 1, "card counter")
        _check(canvas.audit().footer_y == 900, "footer position")
        _check(all(not layout.boxes_overlap(
            layout.Box(*a), layout.Box(*b)) for i, a in enumerate(canvas.audit().captions)
            for b in canvas.audit().captions[i + 1:]), "captions overlap")

        html = render.preview_html(svg, name="selftest", w=750, h=1100,
                                   summary=_summary(Stats("selftest", 1, 1, 1, 1, 1, 0, 12.4)))
        _check("<svg" in html and "430px" in html and "<script" not in html,
               "preview page")

        grow_canvas = render.Canvas(750, 300, name="selftest.grow")
        grow_canvas.add(render.grow_bar(36, 100, 300, 8, 0.66, theme.color("blue"),
                                        start=1.0, end=4.0, dur=16.0))
        grow_svg = grow_canvas.finish(title="grow")
        _check(not validate.check_markup(grow_svg), "grow_bar markup")

        sync_canvas = render.Canvas(750, 600, name="selftest.sync")
        sync_box = layout.Box(36, 196, 330, 200)
        sync_canvas.card(sync_box, name="selftest.sync.card")
        sync_canvas.frame([sync_box], dur=24)
        sync_canvas.footer(y=500, dots=4, dot_dur=1)
        sync_canvas.expect(cards=1, slots=1, dots=4)
        sync_svg = sync_canvas.finish(title="同步")
        sync_codes = {i.code for i in validate.check_audit(
            sync_canvas.audit(), sync_svg)}
        _check("A009" in sync_codes,
               "frame and footer durations must be audited: %s" % sorted(sync_codes))

        dot_canvas = render.Canvas(750, 600, name="selftest.dots")
        dot_canvas.header("DOTS / 04", "进度点", "页脚注释型", deco="04")
        dot_box = layout.Box(36, 196, 330, 280)
        dot_canvas.card(dot_box, name="selftest.dots.card01")
        dot_canvas.text(60, 286, "注释型页脚", 27, role="body",
                        field="selftest.dots.card01.body")
        dot_canvas.footer(y=500, note="示例数据 · 非实测", dots=4)
        dot_canvas.expect(cards=1, dots=4)
        dot_svg = dot_canvas.finish(title="进度点")
        _check(not validate.check_markup(dot_svg), "dots footer markup")
        _check(not validate.check_audit(dot_canvas.audit(), dot_svg), "dots footer audit")

        # validator negative fixtures ------------------------------------
        good = _wrap_svg('<rect x="0" y="0" width="10" height="10" fill="#000"/>')
        _check(not validate.check_markup(good), "good fixture rejected")

        cases = [
            ("E002", _wrap_svg('<rect id="x" x="0" y="0" width="1" height="1"/>')),
            ("E001", _wrap_svg("<style>.x{fill:#000}</style>")),
            ("E010", _wrap_svg('<rect x="0" y="0" width="1" height="1">'
                               '<animate attributeName="opacity" values="0;1" '
                               'keyTimes="0" dur="1s" repeatCount="indefinite"/></rect>')),
            ("E011", _wrap_svg('<rect x="0" y="0" width="1" height="1">'
                               '<animate attributeName="opacity" values="0;1;0" '
                               'keyTimes="0;0.5;0.2" dur="1s" repeatCount="indefinite"/></rect>')),
            ("E013", _wrap_svg('<g><animateTransform attributeName="transform" '
                               'type="matrix" values="1 0 0 1 0 0" dur="1s" '
                               'repeatCount="indefinite"/></g>')),
            ("E003", _wrap_svg('<rect x="0" y="0" width="1" height="1" fill="url(#x)"/>')),
            ("E020", _wrap_svg('<g><animate attributeName="opacity" begin="later" '
                               'values="0;1" dur="1s" repeatCount="indefinite"/></g>')),
            ("E014", _wrap_svg('<g><set attributeName="opacity" to="0" begin="0s"/></g>')),
            ("E040", _wrap_svg('<text x="0" y="20" font-size="20">'
                               '%s</text>' % chr(0x1F600))),
            ("E031", _wrap_svg('<text x="0" y="20" font-size="20" '
                               'textLength="80">x</text>')),
            ("E031", _wrap_svg('<text x="0" y="20" font-size="20" '
                               'lengthAdjust="spacingAndGlyphs">x</text>')),
            ("E031", _wrap_svg('<text x="0" y="20" font-size="20" '
                               'transform="scale(1)">x</text>')),
        ]
        for code, fixture in cases:
            got = _codes(fixture)
            _check(code in got, "fixture expected %s, got %s" % (code, sorted(got)))

        click_bad = _wrap_svg('<g opacity="0.001">'
                              '<animate attributeName="opacity" begin="click" dur="0.3s" '
                              'values="0.001;1"/>'
                              '<rect x="0" y="0" width="1" height="1" fill-opacity="0.001"/>'
                              '</g>')
        _check("E021" in _codes(click_bad), "click fixture must raise E021")

        unstable = _wrap_svg('<g><animate attributeName="width" values="1;2" dur="1s" '
                             'repeatCount="indefinite"/></g>')
        _check("W012" in _codes(unstable), "width animation must warn W012")

        motion = _wrap_svg('<animateMotion begin="later" dur="1s"/>')
        motion_codes = _codes(motion)
        _check("E020" in motion_codes and "W010" in motion_codes,
               "animateMotion must still validate begin: %s"
               % sorted(motion_codes))
        _check("W010" in _codes(_wrap_svg('<polyline points="0,0 1,1"/>')),
               "polyline must carry the platform-support warning")

        missing_size = _wrap_svg('<rect x="0" y="0" width="1" height="1"/>',
                                 width=None)
        _check("E030" in _codes(missing_size), "missing width must be E030")
        _check(validate.has_errors(validate.check_markup(missing_size)),
               "missing width must be a hard error")
        missing_both = _wrap_svg('<rect x="0" y="0" width="1" height="1"/>',
                                 width=None, height=None)
        _check("E030" in _codes(missing_both),
               "missing width and height must be E030")

        bad_name = _wrap_svg("", width="100%")
        _check("E030" in _codes(bad_name), "percentage width must be E030")

        # grow_bar boundary times must never emit bad keyTimes ------------
        for start, end in ((16, 16), (20, 24), (-2, 100), (0, 0), (1, 1)):
            block = render.grow_bar(36, 100, 300, 8, 0.66, theme.color("blue"),
                                    start=start, end=end, dur=16)
            probe = _wrap_svg("<g>%s</g>" % block, width="750", height="300",
                              viewbox="0 0 750 300")
            issues = validate.check_markup(probe)
            _check(not issues, "grow_bar start=%s end=%s: %s"
                   % (start, end, validate.issues_text(issues)))

        # audit budgets: text volume, box/caption safe area -----------------
        volume = validate.AuditSpec(name="selftest.volume", width=750,
                                    height=600, text_chars=401)
        _check("E053" in {i.code for i in validate.check_audit(volume, "")},
               "audit enforces the 400-character hard limit")
        volume_warn = validate.AuditSpec(name="selftest.volume", width=750,
                                         height=600, text_chars=351)
        _check("W053" in {i.code for i in validate.check_audit(volume_warn, "")},
               "audit warns above 350 characters")
        volume_canvas = render.Canvas(750, 600, name="selftest.volume")
        volume_canvas.text(36, 100, "字" * 401, 27, role="body",
                           field="selftest.volume.body")
        volume_svg = volume_canvas.finish(title="volume")
        _check(volume_canvas.audit().text_chars == 401,
               "Canvas.audit reports text_chars")
        _check("E053" in {i.code for i in validate.check_audit(
            volume_canvas.audit(), volume_svg)},
            "Canvas text volume reaches the audit hard limit")
        outside_box = validate.AuditSpec(name="selftest.box", width=750,
                                         height=600,
                                         boxes=[("bad", 10, 30, 100, 100)])
        _check("A007" in {i.code for i in validate.check_audit(outside_box, "")},
               "audit rejects a box outside the 36/30 safe area")
        low_caption = validate.AuditSpec(name="selftest.cap", width=750,
                                         height=1200,
                                         captions=[(36, 1166, 300, 18)],
                                         counts={"captions": 1})
        _check("A007" in {i.code for i in validate.check_audit(low_caption, "")},
               "audit rejects a caption inside the bottom safe area")
        low_info = layout.caption_block(
            y=1090, height=1200,
            captions=["讲稿%d" % i for i in range(6)], name="selftest.caption")
        _check(not low_info["safe_ok"] and low_info["last_bottom"] > 1170,
               "caption_block must report the bottom safe-area overflow")
        edge_canvas = render.Canvas(750, 1200, name="selftest.captionedge")
        try:
            edge_canvas.footer(y=1090, captions=["讲稿%d" % i for i in range(6)])
        except layout.LayoutError as exc:
            _check("selftest.captionedge.footer" in str(exc)
                   and "safe area" in str(exc),
                   "low caption footer names template.field: %s" % exc)
        else:
            raise AssertionError("low caption footer escaped the safe-area check")

        # Canvas.add with a box counts a card and ignores local text y -----
        add_canvas = render.Canvas(750, 600, name="selftest.add")
        add_canvas.header("ADD / 01", "组合卡片", "局部坐标", deco="01")
        add_box = layout.Box(36, 196, 330, 280)
        add_group = primitives.group(
            primitives.rect(0, 0, 330, 280, fill=theme.card,
                            stroke=theme.line, rx=18)
            + primitives.text(10, 10, "局部文字", 27, fill=theme.ink,
                              role="body"),
            transform="translate(36 196)", opacity=0.001,
            anim='<animate attributeName="opacity" values="0.001;1" '
                 'dur="1s" repeatCount="indefinite"/>')
        add_canvas.add(add_group, box=add_box, name="selftest.add.card")
        add_canvas.expect(cards=1)
        add_canvas.footer(y=500, note="示例数据 · 非实测")
        add_svg = add_canvas.finish(title="组合卡片")
        add_audit = add_canvas.audit()
        _check(add_audit.counts["cards"] == 1, "Canvas.add(box=...) counts a card")
        _check(abs(add_audit.max_bottom - 476.0) < 1e-6,
               "Canvas.add(box=...) uses absolute box bottom, not local text y")
        _check(not validate.check_audit(add_audit, add_svg),
               "Canvas.add card audit: %s" % validate.issues_text(
                   validate.check_audit(add_audit, add_svg)))

        # lazy-loading invariant ------------------------------------------
        loaded = _loaded_templates()
        _check(not loaded, "selftest must not import templates: %s" % loaded)
    except Exception as exc:
        traceback.print_exc()
        print("selftest: FAIL %s: %s" % (type(exc).__name__, exc))
        return 1
    print("selftest: ok")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generate.py",
        description="Build WeChat-safe SVG infographics from JSON content.")
    parser.add_argument("--template", help="template name, e.g. grid8")
    parser.add_argument("--content", help="content JSON file path")
    parser.add_argument("--out", help="SVG file (single) or directory (--all)")
    parser.add_argument("--preview", help="preview HTML file path")
    parser.add_argument("--list", action="store_true", help="list templates without importing")
    parser.add_argument("--selftest", action="store_true", help="run engine smoke tests")
    parser.add_argument("--all", action="store_true", help="build every template")
    parser.add_argument("--strict", action="store_true", help="run the audit; errors exit 2")
    parser.add_argument("--schema", metavar="NAME", help="print a template SCHEMA")
    parser.add_argument("--dump-modules", action="store_true",
                        help="print imported templates.* modules")
    return parser


def _run_single(name: str, content: Path, out: Path,
                preview: Optional[Path], strict: bool) -> int:
    try:
        stats = run_one(name, content, out, preview, strict=strict)
    except (GenerateError, layout.LayoutError, primitives.GlyphError,
            validate.SvgError, ValueError, KeyError) as exc:
        print("%s: FAIL %s" % (name, exc))
        return 2 if strict else 1
    except Exception as exc:  # keep one bad template from killing the CLI
        print("%s: FAIL %s: %s" % (name, type(exc).__name__, exc))
        return 2 if strict else 1
    _print_notes(stats.notes)
    _print_issues(stats.issues)
    print(_summary(stats))
    return stats.code


def main(argv: Optional[Sequence[str]] = None) -> int:
    _stdout_utf8()
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.list:
        names = template_names()
        if not names:
            print("templates: 0")
        else:
            for name in names:
                meta = read_meta(name)
                print("%s\t%s" % (name, meta["title"]))
        if args.dump_modules:
            _print_modules()
        return 0

    if args.schema:
        try:
            module = load(args.schema)
        except GenerateError as exc:
            print("FAIL %s" % exc)
            return 2
        except Exception as exc:
            print("FAIL cannot import templates.%s: %s: %s"
                  % (args.schema, type(exc).__name__, exc))
            return 2
        schema = getattr(module, "SCHEMA", None)
        if schema is None:
            print("# no SCHEMA in templates.%s" % args.schema)
        else:
            print(json.dumps(schema, ensure_ascii=False, indent=2))
        if args.dump_modules:
            _print_modules()
        return 0

    if args.all:
        if args.content or args.preview:
            parser.error("--all does not accept --content or --preview")
        out_dir = Path(args.out) if args.out else SKILL_ROOT / "out"
        names = template_names()
        if not names:
            print("all: 0 templates")
            if args.dump_modules:
                _print_modules()
            return 0
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print("FAIL cannot create output directory %s: %s" % (out_dir, exc))
            return 2
        codes = []
        for name in names:
            content = SKILL_ROOT / "examples" / ("%s.json" % name)
            out = out_dir / ("%s.svg" % name)
            preview = out_dir / ("%s.html" % name)
            try:
                stats = run_one(name, content, out, preview, strict=args.strict)
            except (GenerateError, layout.LayoutError, primitives.GlyphError,
                    validate.SvgError, ValueError, KeyError) as exc:
                print("%s: FAIL %s" % (name, exc))
                codes.append(2 if args.strict else 1)
            except Exception as exc:
                print("%s: FAIL %s: %s" % (name, type(exc).__name__, exc))
                codes.append(2 if args.strict else 1)
            else:
                _print_notes(stats.notes)
                _print_issues(stats.issues)
                print(_summary(stats))
                codes.append(stats.code)
            finally:
                sys.modules.pop("templates." + name, None)
        if args.dump_modules:
            _print_modules()
        if 2 in codes:
            return 2
        return 1 if 1 in codes else 0

    if args.template:
        name = args.template
        try:
            _template_path(name)
        except GenerateError as exc:
            print("FAIL %s" % exc)
            return 2
        if args.dump_modules and not (args.content or args.out):
            try:
                load(name)
            except GenerateError as exc:
                print("FAIL %s" % exc)
                return 2
            except Exception as exc:
                print("FAIL cannot import templates.%s: %s: %s"
                      % (name, type(exc).__name__, exc))
                return 2
            _print_modules()
            return 0
        content = Path(args.content) if args.content else \
            SKILL_ROOT / "examples" / ("%s.json" % name)
        out = Path(args.out) if args.out else SKILL_ROOT / "out" / ("%s.svg" % name)
        preview = Path(args.preview) if args.preview else None
        code = _run_single(name, content, out, preview, args.strict)
        if args.dump_modules:
            _print_modules()
        return code

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())