#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Hard platform rules and template audits.

``check_markup`` is the single source of truth shared by ``generate.py``,
``svgkit.render.finish`` and ``scripts/check_svg.py``.  It never imports a
template and never touches the filesystem.

Error codes are the ones listed in references/template-plan.md section 3.7.
Additive codes cover syntax the original table did not name:
  E000  XML does not parse
  E023  bad dur / repeatCount syntax
  E024  click group has no invisible hit rect before its content
  E053  audit-only text-volume hard limit (check_markup stays legacy-safe)
  A009  Canvas.frame dur differs from footer dot/caption dur
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field as dc_field
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from svgkit import layout, primitives
from svgkit.layout import LayoutError


FORBIDDEN_TAGS = {
    "script", "style", "defs", "symbol", "use", "a", "foreignobject",
    "filter", "lineargradient", "radialgradient", "pattern", "clippath",
    "mask", "marker", "textpath",
}
WARN_TAGS = {"image", "animatemotion", "polyline"}
FORBIDDEN_ATTRS = {
    "id", "class", "href", "xlink:href", "filter", "clip-path", "mask",
    "marker-start", "marker-mid", "marker-end", "externalresourcesrequired",
    "requiredfeatures", "requiredextensions",
}
ANIM_ATTRS = {
    "opacity", "d", "points", "stroke-width", "stroke-linecap",
    "stroke-dashoffset", "fill", "visibility", "x", "y", "width", "height",
}
UNSTABLE_ANIM_ATTRS = {"x", "y", "width", "height"}
TRANSFORM_TYPES = {"translate", "scale", "rotate", "skewx", "skewy"}
ALLOWED_BEGIN = re.compile(r"^(0s|\d+(\.\d+)?s|click|click\+\d+(\.\d+)?s)$")
DUR_RE = re.compile(r"^\d+(\.\d+)?s$")
REPEAT_RE = re.compile(r"^(indefinite|\d+)$")
INT_RE = re.compile(r"^\d+$")

MAX_BYTES = 60 * 1024
WARN_BYTES = 50 * 1024
MAX_ELEMENTS = 800
WARN_ELEMENTS = 600
MAX_ANIMS = 50
WARN_ANIMS = 40

SVG_NS = "http://www.w3.org/2000/svg"


@dataclass(frozen=True)
class Issue:
    code: str
    message: str

    @property
    def is_error(self) -> bool:
        return self.code[:1] in ("E", "A")


@dataclass
class Stats:
    size_bytes: int = 0
    elements: int = 0
    animations: int = 0
    texts: int = 0
    text_chars: int = 0

    @property
    def size_kb(self) -> float:
        return self.size_bytes / 1024.0


@dataclass
class Analysis:
    issues: List[Issue] = dc_field(default_factory=list)
    stats: Stats = dc_field(default_factory=Stats)
    parse_error: bool = False


@dataclass
class AuditSpec:
    name: str = ""
    width: int = 0
    height: int = 0
    roles: List[Tuple[str, float, str]] = dc_field(default_factory=list)
    boxes: List[Tuple[str, float, float, float, float]] = dc_field(default_factory=list)
    captions: List[Tuple[float, float, float, float]] = dc_field(default_factory=list)
    counts: Dict[str, int] = dc_field(default_factory=dict)
    expected: Dict[str, int] = dc_field(default_factory=dict)
    max_bottom: float = 0.0
    footer_y: float = 0.0
    text_chars: int = 0
    frame_dur: Optional[float] = None
    footer_dur: Optional[float] = None


class SvgError(ValueError):
    """Raised by Canvas.finish when markup violates a hard rule."""

    def __init__(self, issues: Sequence[Issue]) -> None:
        self.issues = list(issues)
        errs = [i for i in self.issues if i.is_error]
        super().__init__("SVG rejected:\n" + "\n".join(
            "%s %s" % (i.code, i.message) for i in errs))


# --- content helpers used by templates ------------------------------------
# These keep the "missing field / line width / line count / font budget"
# checks in one place; every error names the template and the field path.

def _content_field(template: str, field: str) -> str:
    template = template or "template"
    field = str(field).strip(".")
    if not field:
        return template
    if field.startswith(template + "."):
        return field
    return "%s.%s" % (template, field)


def require(data: Mapping[str, object], key: str, *, template: str,
            path: str = "") -> object:
    """Return data[key] or raise LayoutError naming template.path.key."""
    field = _content_field(template, "%s.%s" % (path, key) if path else key)
    if not isinstance(data, Mapping):
        raise LayoutError("content must be a JSON object", field=field)
    if key not in data:
        raise LayoutError("required field is missing", field=field)
    return data[key]


def require_list(data: Mapping[str, object], key: str, *, template: str,
                 count: Optional[int] = None, path: str = "") -> list:
    value = require(data, key, template=template, path=path)
    field = _content_field(template, "%s.%s" % (path, key) if path else key)
    if not isinstance(value, list):
        raise LayoutError("must be a list, got %s" % type(value).__name__,
                          field=field)
    if count is not None and len(value) != int(count):
        raise LayoutError("%d items != required %d" % (len(value), int(count)),
                          field=field, measured=len(value), budget=int(count))
    return value


def check_lines(value: object, box_w: float, size: float, max_lines: int, *,
                template: str, field: str, spacing: float = 0) -> List[str]:
    """Wrap a string or validate an explicit line list against the box budget."""
    fld = _content_field(template, field)
    if isinstance(value, str):
        return layout.fit(value, box_w, size, max_lines, spacing=spacing,
                          field=fld)
    if not isinstance(value, (list, tuple)):
        raise LayoutError("expected a string or list of lines, got %s"
                          % type(value).__name__, field=fld)
    rows = [str(row) for row in value if str(row) != ""]
    if len(rows) > max_lines:
        raise LayoutError("%d lines > %d (max %spx box)"
                          % (len(rows), max_lines, primitives.num(box_w)),
                          field=fld, measured=float(len(rows)),
                          budget=float(max_lines))
    for idx, row in enumerate(rows):
        used = primitives.measure(row, size, spacing)
        if used > float(box_w) + 0.5:
            raise LayoutError("line %d is %spx wide > %spx box"
                              % (idx + 1, primitives.num(used),
                                 primitives.num(box_w)),
                              field=fld, measured=used, budget=box_w)
    return rows


def check_font(role: str, size: float, *, template: str, field: str) -> None:
    """Enforce role floors (title 30 / body 27 / label 20 / annot 18)."""
    fld = _content_field(template, field)
    if role not in primitives.ROLE_MIN:
        raise LayoutError("unknown text role %r" % role, field=fld)
    size = float(size)
    if role != "deco" and size < primitives.MIN_TEXT_SIZE - 1e-6:
        raise LayoutError("%s size %s < absolute minimum %s"
                          % (role, primitives.num(size),
                             primitives.num(primitives.MIN_TEXT_SIZE)),
                          field=fld, measured=size,
                          budget=primitives.MIN_TEXT_SIZE)
    floor = primitives.ROLE_MIN[role]
    if floor is not None and size < floor - 1e-6:
        raise LayoutError("%s size %s < %s"
                          % (role, primitives.num(size), primitives.num(floor)),
                          field=fld, measured=size, budget=floor)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def attr_name(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


def _float(value: str) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_bad_text_glyph(s: str) -> Optional[str]:
    for ch in s:
        cp = ord(ch)
        if cp > 0xFFFF:
            return ch
        if cp in (0xFE0F, 0x200D, 0x20E3):
            return ch
        if 0x2600 <= cp <= 0x27BF:
            return ch
    return None


def _check_root(root: ET.Element, issues: List[Issue]) -> None:
    if local(root.tag) != "svg":
        issues.append(Issue("E001", "root is <%s>, not <svg>" % root.tag))
        return
    width = root.get("width")
    height = root.get("height")
    missing = [name for name, value in (("width", width), ("height", height))
               if not value]
    if missing:
        # demo/check_svg.py treated missing root dimensions as a hard error;
        # viewBox-only output is not a safe common exit for the seven templates.
        issues.append(Issue("E030", "root missing %s" % " / ".join(missing)))

    viewbox = root.get("viewBox")
    vb_w = vb_h = None
    if not viewbox:
        issues.append(Issue("E030", "root missing viewBox"))
    else:
        parts = [p for p in re.split(r"[,\s]+", viewbox.strip()) if p]
        nums = [_float(p) for p in parts]
        if len(parts) != 4 or any(v is None for v in nums):
            issues.append(Issue("E030", "viewBox must contain four numbers: %r" % viewbox))
        else:
            vb_w, vb_h = nums[2], nums[3]
            if vb_w is None or vb_h is None or vb_w <= 0 or vb_h <= 0:
                issues.append(Issue("E030", "viewBox width/height must be positive: %r" % viewbox))

    for name, value, vb in (("width", width, vb_w), ("height", height, vb_h)):
        if not value:
            continue
        if not INT_RE.match(value.strip()):
            issues.append(Issue("E030", "root %s must be integer pixels, got %r"
                                % (name, value)))
            continue
        if vb is not None and abs(float(value) - float(vb)) > 1e-6:
            issues.append(Issue("E030", "root %s=%s does not match viewBox (%s)"
                                % (name, value, primitives.num(vb))))

    style = root.get("style") or ""
    norm = re.sub(r"\s+", "", style).lower()
    if ("display:block" not in norm or "width:100%" not in norm
            or "height:auto" not in norm):
        issues.append(Issue("E004", "root style must contain display:block, "
                                    "width:100% and height:auto"))


def _check_click_group(group: ET.Element, issues: List[Issue],
                       seen: set) -> None:
    key = id(group)
    if key in seen:
        return
    seen.add(key)

    opacity = group.get("opacity")
    if opacity is None:
        issues.append(Issue("E022", "click group has no opacity (must start at 0.001)"))
    else:
        value = _float(opacity)
        if value is None or value <= 0 or value > 0.01:
            issues.append(Issue("E022", "click group opacity is %r, expected 0.001"
                                % opacity))

    descendants = list(group.iter())
    hot_index = None
    first_text = None
    for idx, el in enumerate(descendants):
        tag = local(el.tag)
        if tag == "text" and first_text is None:
            first_text = idx
        if tag == "rect":
            for attr in ("fill-opacity", "opacity"):
                value = _float(el.get(attr) or "")
                if value is not None and 0 < value <= 0.01:
                    hot_index = idx
                    break
            if hot_index is not None:
                break
    if hot_index is None:
        issues.append(Issue("E024", "click group has no invisible hit rect "
                                     "(fill-opacity/opacity <= 0.01)"))
    elif first_text is not None and hot_index > first_text:
        issues.append(Issue("E024", "click hit rect must precede panel content"))


def analyze(svg: str) -> Analysis:
    raw = svg.encode("utf-8")
    stats = Stats(size_bytes=len(raw))
    issues: List[Issue] = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        issues.append(Issue("E000", "XML parse error: %s" % exc))
        return Analysis(issues=issues, stats=stats, parse_error=True)

    _check_root(root, issues)

    elements = list(root.iter())
    stats.elements = len(elements)
    anims = 0
    texts = 0
    text_chars = 0
    parents = {child: parent for parent in elements for child in parent}
    click_seen: set = set()

    for el in elements:
        tag = local(el.tag)
        if tag in FORBIDDEN_TAGS:
            issues.append(Issue("E001", "forbidden tag <%s>" % tag))
        if tag in WARN_TAGS:
            issues.append(Issue("W010", "check platform support for <%s>" % tag))

        for name, value in el.attrib.items():
            an = attr_name(name)
            if an in FORBIDDEN_ATTRS:
                issues.append(Issue("E002", "forbidden attribute %s on <%s>" % (an, tag)))
            if an.startswith("on"):
                issues.append(Issue("E002", "event handler attribute %s on <%s>" % (an, tag)))
            if an == "style":
                low = value.lower()
                if ("url(" in low or "position:" in low or "@keyframes" in low
                        or "animation" in low or "transition" in low):
                    issues.append(Issue("E004", "unsafe style on <%s>: %s" % (tag, value)))
            if "url(" in value.lower():
                issues.append(Issue("E003", "url() reference in %s on <%s>: %s"
                                    % (an, tag, value)))

        if tag == "text":
            forbidden = {"textlength": "textLength",
                         "lengthadjust": "lengthAdjust",
                         "transform": "transform"}
            for attr in el.attrib:
                an = attr_name(attr)
                if an in forbidden:
                    issues.append(Issue("E031", "<text> must not carry %s"
                                        % forbidden[an]))
            content = "".join(el.itertext())
            bad = _first_bad_text_glyph(content)
            if bad is not None:
                issues.append(Issue("E040", "text contains non-BMP/emoji U+%04X %r"
                                    % (ord(bad), bad)))
            texts += 1
            text_chars += len("".join(content.split()))

        if tag in ("animate", "set", "animatetransform", "animatemotion"):
            if tag != "animatemotion":
                anims += 1
            begin = el.get("begin")
            if begin is not None and begin.strip():
                if not ALLOWED_BEGIN.match(begin.strip()):
                    issues.append(Issue("E020", "begin %r is not 0s/Xs/click/click+Xs"
                                        % begin))
                elif begin.strip().lower().startswith("click"):
                    fill = (el.get("fill") or "").lower()
                    restart = (el.get("restart") or "").lower()
                    if fill != "freeze" or restart != "never":
                        issues.append(Issue("E021", "click animation needs fill=\"freeze\" "
                                                    "and restart=\"never\""))
                    parent = parents.get(el)
                    while parent is not None and local(parent.tag) != "g":
                        parent = parents.get(parent)
                    if parent is None:
                        issues.append(Issue("E022", "click animation must live inside a <g>"))
                    else:
                        _check_click_group(parent, issues, click_seen)

            dur = el.get("dur")
            if dur is not None and not DUR_RE.match(dur.strip()):
                issues.append(Issue("E023", "bad dur %r on <%s>" % (dur, tag)))
            repeat = el.get("repeatCount")
            if repeat is not None and not REPEAT_RE.match(repeat.strip()):
                issues.append(Issue("E023", "bad repeatCount %r on <%s>"
                                    % (repeat, tag)))

        if tag == "set":
            if (el.get("attributeName") or "").lower() != "visibility":
                issues.append(Issue("E014", "<set> only allows visibility, got %r"
                                    % el.get("attributeName")))
        elif tag == "animate":
            attr = el.get("attributeName") or ""
            if attr.lower() not in ANIM_ATTRS:
                issues.append(Issue("E012", "animation attributeName not whitelisted: %r"
                                    % attr))
            elif attr.lower() in UNSTABLE_ANIM_ATTRS:
                issues.append(Issue("W012", "animating %s is unreliable; use "
                                            "stroke-dashoffset" % attr))
        elif tag == "animatetransform":
            kind = (el.get("type") or "").lower()
            if kind not in TRANSFORM_TYPES:
                issues.append(Issue("E013", "animateTransform type not whitelisted: %r"
                                    % (el.get("type") or "")))

        if tag in ("animate", "set", "animatetransform"):
            values = el.get("values")
            keytimes = el.get("keyTimes")
            if keytimes is not None:
                if values is None:
                    issues.append(Issue("E010", "keyTimes without values"))
                else:
                    vs = [v for v in values.split(";") if v.strip() != ""]
                    ks = [k for k in keytimes.split(";") if k.strip() != ""]
                    if len(vs) != len(ks):
                        issues.append(Issue("E010", "values/keyTimes mismatch: %d vs %d"
                                            % (len(vs), len(ks))))
                    nums = [_float(k) for k in ks]
                    if any(v is None for v in nums):
                        issues.append(Issue("E011", "keyTimes has non-numeric values: %r"
                                            % keytimes))
                    else:
                        vals = [v for v in nums if v is not None]
                        if any(b <= a for a, b in zip(vals, vals[1:])):
                            issues.append(Issue("E011", "keyTimes not strictly increasing: %r"
                                                % keytimes))
                        if vals and (vals[0] < 0 or vals[-1] > 1):
                            issues.append(Issue("E011", "keyTimes outside 0..1: %r" % keytimes))

    stats.animations = anims
    stats.texts = texts
    stats.text_chars = text_chars

    if stats.size_bytes > MAX_BYTES:
        issues.append(Issue("E050", "file is %.1f KB, above the 60 KB hard limit"
                            % stats.size_kb))
    elif stats.size_bytes > WARN_BYTES:
        issues.append(Issue("W050", "file is %.1f KB, above the 50 KB warning line"
                            % stats.size_kb))
    if stats.elements > MAX_ELEMENTS:
        issues.append(Issue("E050", "%d elements, above the 800 hard limit" % stats.elements))
    elif stats.elements > WARN_ELEMENTS:
        issues.append(Issue("W051", "%d elements, above the 600 warning line" % stats.elements))
    if stats.animations > MAX_ANIMS:
        issues.append(Issue("E052", "%d animations, above the 50 hard limit"
                            % stats.animations))
    elif stats.animations > WARN_ANIMS:
        issues.append(Issue("W052", "%d animations, above the 40 warning line"
                            % stats.animations))

    return Analysis(issues=issues, stats=stats, parse_error=False)


def check_markup(svg: str) -> List[Issue]:
    return analyze(svg).issues


def _field(spec: AuditSpec, field: str) -> str:
    if not field:
        return spec.name or "template"
    if spec.name and not field.startswith(spec.name + "."):
        return "%s.%s" % (spec.name, field)
    return field


def check_audit(spec: AuditSpec, svg: str) -> List[Issue]:
    issues: List[Issue] = []
    name = spec.name or "template"

    for role, size, field in spec.roles:
        fld = _field(spec, field)
        if role not in primitives.ROLE_MIN:
            issues.append(Issue("A001", "%s: unknown text role %r" % (fld, role)))
            continue
        floor = primitives.ROLE_MIN[role]
        if role != "deco" and float(size) < primitives.MIN_TEXT_SIZE - 1e-6:
            issues.append(Issue("A002", "%s: %s size %s < absolute minimum %s"
                                % (fld, role, primitives.num(size),
                                   primitives.num(primitives.MIN_TEXT_SIZE))))
        elif floor is not None and float(size) < floor - 1e-6:
            issues.append(Issue("A002", "%s: %s size %s < %s"
                                % (fld, role, primitives.num(size), primitives.num(floor))))

    body_sizes = [float(size) for role, size, _ in spec.roles if role == "body"]
    if body_sizes:
        at_345 = min(body_sizes) * 345.0 / 750.0
        if at_345 < 12.0:
            issues.append(Issue("A010", "%s: body renders at %.2fpx at 345 wide < 12px"
                                % (name, at_345)))

    # Text volume is a template production budget.  It deliberately lives in
    # the audit (used by generate --strict), not in check_markup, because the
    # legacy demo/teaching_6.svg has 630 characters and must stay PASS.
    if spec.text_chars > 400:
        issues.append(Issue("E053", "%s: %d text characters > 400 hard limit"
                            % (name, spec.text_chars)))
    elif spec.text_chars > 350:
        issues.append(Issue("W053", "%s: %d text characters > 350 warning line"
                            % (name, spec.text_chars)))

    def count(key: str) -> int:
        return int(spec.counts.get(key, 0))

    for key in sorted(spec.expected):
        want = int(spec.expected[key])
        got = count(key)
        if got != want:
            issues.append(Issue("A003", "%s: %s %d != expected %d"
                                % (name, key, got, want)))

    if count("overlays") != count("clickables"):
        issues.append(Issue("A004", "%s: overlays %d != clickables %d"
                            % (name, count("overlays"), count("clickables"))))

    if len(spec.roles) != count("texts"):
        issues.append(Issue("A005", "%s: %d recorded text roles != %d <text> nodes"
                            % (name, len(spec.roles), count("texts"))))

    if count("captions") != len(spec.captions):
        issues.append(Issue("A003", "%s: captions %d != caption boxes %d"
                            % (name, count("captions"), len(spec.captions))))

    cap_boxes = [layout.Box(float(x), float(y), float(w), float(h))
                 for x, y, w, h in spec.captions]
    for i in range(len(cap_boxes)):
        for j in range(i + 1, len(cap_boxes)):
            if layout.boxes_overlap(cap_boxes[i], cap_boxes[j]):
                issues.append(Issue("A006", "%s: caption boxes %d and %d overlap"
                                    % (name, i + 1, j + 1)))
    for i, box in enumerate(cap_boxes):
        if (box.x < 36 - 1e-6 or box.y < 30 - 1e-6
                or box.right > spec.width - 36 + 1e-6
                or box.bottom > spec.height - 30 + 1e-6):
            issues.append(Issue("A007", "%s: caption box %d outside 36/30 safe area "
                                        "(%.0f,%.0f,%.0f,%.0f)"
                                % (name, i + 1, box.x, box.y, box.w, box.h)))

    for box_name, bx, by, bw, bh in spec.boxes:
        box = layout.Box(float(bx), float(by), float(bw), float(bh))
        if (box.x < 36 - 1e-6 or box.y < 30 - 1e-6
                or box.right > spec.width - 36 + 1e-6
                or box.bottom > spec.height - 30 + 1e-6):
            issues.append(Issue("A007", "%s: box %s outside 36/30 safe area "
                                        "(%.0f,%.0f,%.0f,%.0f)"
                                % (name, box_name, box.x, box.y, box.w, box.h)))

    if spec.max_bottom > spec.height - 30 + 1e-6:
        issues.append(Issue("A007", "%s: content bottom %s > H-30 (%s)"
                            % (name, primitives.num(spec.max_bottom),
                               primitives.num(spec.height - 30))))

    if spec.footer_y > 0:
        if spec.max_bottom >= spec.footer_y - 1e-6:
            issues.append(Issue("A008", "%s: content bottom %s >= footer %s"
                                % (name, primitives.num(spec.max_bottom),
                                   primitives.num(spec.footer_y))))
        if spec.footer_y >= spec.height - 30 + 1e-6:
            issues.append(Issue("A008", "%s: footer %s must be above H-30 (%s)"
                                % (name, primitives.num(spec.footer_y),
                                   primitives.num(spec.height - 30))))
    elif spec.expected.get("captions"):
        issues.append(Issue("A008", "%s: captions were expected but no footer was drawn"
                            % name))

    if (spec.frame_dur is not None and spec.footer_dur is not None
            and abs(float(spec.frame_dur) - float(spec.footer_dur)) > 1e-6):
        issues.append(Issue("A009", "%s: frame dur %ss != footer dur %ss; "
                                    "highlight and dots/captions must share one clock"
                            % (name, primitives.num(spec.frame_dur),
                               primitives.num(spec.footer_dur))))

    return issues


def has_errors(issues: Iterable[Issue]) -> bool:
    return any(i.is_error for i in issues)


def issues_text(issues: Iterable[Issue]) -> str:
    return "\n".join("%s %s" % (i.code, i.message) for i in issues)