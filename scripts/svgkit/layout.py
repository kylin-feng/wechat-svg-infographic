#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Boxes, grid geometry and the text-fitting contract.

``fit`` is the only sanctioned way to turn a string into lines.  It is
greedy, never splits ASCII words, and lets line-final punctuation hang past
the safety width only when the physical box still contains it.  Every error
carries a ``field`` path such as ``grid8.card03.takeaway`` so a template
author can find the offending value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from svgkit import primitives


class LayoutError(ValueError):
    """A measured layout violates a budget.  Carries field/measured/budget."""

    def __init__(self, message: str, *, field: str = "",
                 measured: Optional[float] = None,
                 budget: Optional[float] = None) -> None:
        self.field = field
        self.measured = measured
        self.budget = budget
        text = message
        if field and not message.startswith(field + ":"):
            text = "%s: %s" % (field, message)
        super().__init__(text)


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def inset(self, l: float = 0, t: float = 0, r: float = 0, b: float = 0) -> "Box":
        return Box(self.x + l, self.y + t, self.w - l - r, self.h - t - b)

    def shift(self, dx: float = 0, dy: float = 0) -> "Box":
        return Box(self.x + dx, self.y + dy, self.w, self.h)

    def rows(self, n: int, gap: float = 0) -> List["Box"]:
        n = int(n)
        if n <= 0:
            raise ValueError("Box.rows: n must be positive")
        rh = (self.h - float(gap) * (n - 1)) / n
        if rh <= 0:
            raise ValueError("Box.rows: gap leaves no room")
        return [Box(self.x, self.y + i * (rh + gap), self.w, rh) for i in range(n)]

    def cols(self, n: int, gap: float = 0) -> List["Box"]:
        n = int(n)
        if n <= 0:
            raise ValueError("Box.cols: n must be positive")
        cw = (self.w - float(gap) * (n - 1)) / n
        if cw <= 0:
            raise ValueError("Box.cols: gap leaves no room")
        return [Box(self.x + i * (cw + gap), self.y, cw, self.h) for i in range(n)]


def grid(x: float, y: float, cols: int, rows: int, w: float, h: float,
         gx: float = 0, gy: float = 0) -> List[Box]:
    """Row-major grid of equal cells; ``w``/``h`` are one cell's size."""
    cols, rows = int(cols), int(rows)
    if cols <= 0 or rows <= 0:
        raise ValueError("grid: cols and rows must be positive")
    out = []
    for r in range(rows):
        for c in range(cols):
            out.append(Box(x + c * (w + gx), y + r * (h + gy), w, h))
    return out


# Punctuation that may hang past the safety width, but never past the box.
LAYOUT_NOTES: List[str] = []


def canvas_shell(w: float, h: float, theme: object) -> str:
    """Full-page background rectangle."""
    return ('<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
            % (primitives.num(w), primitives.num(h), getattr(theme, "bg", primitives.BG)))


def page_frame(w: float, h: float, theme: object) -> str:
    """Top rule plus the two vertical safe-area rules."""
    return "\n".join([
        '<line x1="36" y1="30" x2="%s" y2="30" stroke="%s" stroke-width="1"/>'
        % (primitives.num(w - 36), getattr(theme, "line", primitives.LINE)),
        '<line x1="18" y1="30" x2="18" y2="%s" stroke="%s" stroke-width="1"/>'
        % (primitives.num(h - 30), getattr(theme, "hair", primitives.HAIR)),
        '<line x1="%s" y1="30" x2="%s" y2="%s" stroke="%s" stroke-width="1"/>'
        % (primitives.num(w - 18), primitives.num(w - 18),
           primitives.num(h - 30), getattr(theme, "hair", primitives.HAIR)),
    ])


def card_shell(box: Box, theme: object, *, fill: Optional[str] = None,
               stroke: Optional[str] = None, radius: float = 18,
               shadow: float = 0) -> str:
    """Card rectangle (optionally with a solid offset shadow)."""
    return primitives.card(box, theme, fill=fill, stroke=stroke,
                           radius=radius, shadow=shadow)


def header_layout(kicker: str, title: str, subtitle: str, *,
                  deco: Optional[str] = None, title_size: float = 44,
                  page_w: float = 750, name: str = "") -> dict:
    """Fit and position the fixed header rhythm (kicker 66 / title 124 / sub 160)."""
    name = name or "template"
    deco_text = None if deco is None or str(deco) == "" else str(deco)
    deco_w = primitives.measure(deco_text, 100) if deco_text is not None else 0.0
    title_w = page_w - 72 - (deco_w + 24 if deco_text is not None else 0)
    return {
        "x": 36.0,
        "right": page_w - 36,
        "kicker": fit_one(kicker, 500, 18, spacing=3,
                           field="%s.kicker" % name),
        "kicker_y": 66.0,
        "title": fit_one(title, title_w, title_size, field="%s.title" % name),
        "title_y": 124.0,
        "title_size": float(title_size),
        "subtitle": fit_one(subtitle, page_w - 72, 22, field="%s.subtitle" % name),
        "subtitle_y": 160.0,
        "deco": deco_text,
        "deco_x": page_w - 36,
        "deco_y": 124.0,
    }


def caption_block(*, y: float, height: float, captions: Sequence[str],
                  dur: float = 24.0, name: str = "") -> dict:
    """2 columns x 3 rows of always-visible captions; never stacked."""
    name = name or "template"
    if isinstance(captions, str):
        raise LayoutError("captions must be a list of strings",
                          field="%s.captions" % name)
    caps = [str(c) for c in captions]
    if len(caps) > 6:
        raise LayoutError("at most 6 captions, got %d" % len(caps),
                          field="%s.captions" % name, measured=len(caps), budget=6)
    if dur <= 0:
        raise ValueError("caption duration must be positive")
    col_w = (678 - 24) / 2
    rows = []
    for i, caption in enumerate(caps):
        fld = "%s.captions[%d]" % (name, i)
        line = fit_one(caption, col_w, 20, field=fld)
        x = 36 + (i % 2) * (col_w + 24)
        baseline = float(y) + 44 + (i // 2) * 22
        rows.append({
            "text": line,
            "x": x,
            "baseline": baseline,
            "field": fld,
            "anim": primitives.anim_opacity(i, len(caps), dur, active=1.0, idle=0.72),
            "rect": (x, baseline - 14, col_w, 18),
        })
    last_bottom = rows[-1]["baseline"] + 4 if rows else 0.0
    if last_bottom > float(height) + 1e-6:
        raise LayoutError("caption block bottom %s is below canvas height %s"
                          % (primitives.num(last_bottom), primitives.num(height)),
                          field="%s.footer" % name,
                          measured=last_bottom, budget=height)
    bottom = float(y) + 118
    return {
        "label_y": float(y) + 22,
        "rows": rows,
        "bottom_line": bottom if abs(bottom - (float(height) - 30)) <= 1e-6 else None,
        "col_w": col_w,
        "last_bottom": last_bottom,
        "safe_ok": last_bottom <= float(height) - 30 + 1e-6,
    }


def progress_dots(*, y: float, dots: int, dur: float,
                  x0: float = 36, gap: float = 22, r: float = 4,
                  color: str = primitives.ACCENT, name: str = "") -> dict:
    """One circle per slot; opacity handles the active slot."""
    dots = int(dots)
    if dots < 0 or dots > 14:
        raise LayoutError("dots must be between 0 and 14",
                          field="%s.footer.dots" % (name or "template"))
    if dur <= 0:
        raise ValueError("dot duration must be positive")
    items = []
    cy = float(y) + 16
    for i in range(dots):
        cx = float(x0) + i * float(gap)
        items.append(
            '<circle cx="%s" cy="%s" r="%s" fill="%s" opacity="0.22">%s</circle>'
            % (primitives.num(cx), primitives.num(cy), primitives.num(r), color,
               primitives.anim_opacity(i, dots, dur, active=1.0, idle=0.22)))
    return {
        "items": items,
        "left": float(x0) + dots * float(gap),
        "cy": cy,
    }


def footer_layout(*, y: float, height: float, captions: Optional[Sequence[str]] = None,
                  dots: int = 0, caption_dur: float = 24.0,
                  dot_dur: float = 24.0, name: str = "",
                  dot_color: str = primitives.ACCENT) -> dict:
    """Footer line position, caption rows or note/dots slots."""
    name = name or "template"
    y = float(y)
    if y >= float(height) - 30 + 1e-6:
        raise LayoutError("footer must be above H-30 (%s >= %s)"
                          % (primitives.num(y), primitives.num(height - 30)),
                          field="%s.footer" % name, measured=y,
                          budget=height - 30)
    if captions:
        block = caption_block(y=y, height=height, captions=captions,
                              dur=caption_dur, name=name)
        if not block["safe_ok"]:
            raise LayoutError(
                "caption block bottom %s enters the H-30 safe area (limit %s)"
                % (primitives.num(block["last_bottom"]),
                   primitives.num(float(height) - 30)),
                field="%s.footer" % name,
                measured=block["last_bottom"], budget=float(height) - 30)
        return {"kind": "captions", "y": y, **block}
    info = progress_dots(y=y, dots=dots, dur=dot_dur, color=dot_color, name=name)
    left = 36 + int(dots) * 22 + (16 if dots else 0)
    return {
        "kind": "note",
        "y": y,
        "dots": info,
        "note_left": left,
        "note_width": 714 - left,
    }


def reset_notes() -> None:
    del LAYOUT_NOTES[:]


def drain_notes() -> List[str]:
    notes = list(LAYOUT_NOTES)
    del LAYOUT_NOTES[:]
    return notes


def _note(message: str) -> None:
    LAYOUT_NOTES.append(message)


def _line_starts_with_no_start(line: str) -> bool:
    """True when the line begins with a standalone hanging punctuation mark."""
    if not line or line[0] not in primitives.HANG_PUNCT:
        return False
    if ord(line[0]) > 0x7F:
        return True
    # ASCII . , ; : ... only count as punctuation when they are not part of
    # a number/URL such as .25 or https://....
    return len(line) == 1 or line[1].isspace() or line[1] in primitives.HANG_PUNCT


def fit(s: str, box_w: float, size: float, max_lines: int, *,
        step: Optional[float] = None, spacing: float = 0,
        safety: float = 0.96, field: str = "") -> List[str]:
    """Wrap ``s`` into at most ``max_lines`` lines inside ``box_w`` pixels.

    ``step`` is accepted for call-site symmetry with ``lines()``; wrapping is
    horizontal only.  Closing punctuation never starts a line and opening
    punctuation never ends one.  Raises LayoutError for too many lines or an
    unbreakable token wider than the physical box.
    """
    if not s:
        return []
    box_w = float(box_w)
    size = float(size)
    max_lines = int(max_lines)
    if box_w <= 0:
        raise LayoutError("box width must be positive", field=field,
                          measured=box_w, budget=0)
    if max_lines <= 0:
        raise LayoutError("text %r is not allowed (%d lines)" % (s, max_lines),
                          field=field, measured=1, budget=max_lines)
    safety = float(safety)
    if not 0 < safety <= 1:
        raise ValueError("fit: safety must be within (0, 1]")
    usable = box_w * safety
    lines = primitives._wrap_kinsoku(str(s), usable, box_w, size, spacing)

    # The shared wrapper already applies the prohibition rules.  This merge is
    # a last-resort repair for pathological widths; if the physical box cannot
    # hold it, leave the line and record a note instead of silently passing.
    merged: List[str] = []
    for idx, line in enumerate(lines):
        if _line_starts_with_no_start(line) and merged:
            prev = merged[-1]
            if primitives.measure(prev + line[0], size, spacing) <= box_w + 1e-6:
                merged[-1] = prev + line[0]
                line = line[1:]
                if not line:
                    continue
            else:
                raise LayoutError(
                    "line %d starts with punctuation %r after wrapping"
                    % (idx + 1, line[0]),
                    field=field or "text")
        merged.append(line)
    lines = merged

    for idx, line in enumerate(lines):
        used = primitives.measure(line, size, spacing)
        if used > box_w + 0.5:
            raise LayoutError(
                "line %d is %spx wide > %spx box (unbreakable token)"
                % (idx + 1, primitives.num(used), primitives.num(box_w)),
                field=field, measured=used, budget=box_w)

    if len(lines) > max_lines:
        raise LayoutError(
            "%d lines > %d (max %spx box)"
            % (len(lines), max_lines, primitives.num(box_w)),
            field=field, measured=float(len(lines)), budget=float(max_lines))
    return lines


def fit_one(s: str, box_w: float, size: float, *, spacing: float = 0,
            safety: float = 0.96, field: str = "") -> str:
    """Like fit(max_lines=1) but returns the single line."""
    rows = fit(s, box_w, size, 1, spacing=spacing, safety=safety, field=field)
    return rows[0] if rows else ""


def assert_inside(box: Box, page_w: float, page_h: float, *,
                  margin: float = 0, left: Optional[float] = None,
                  right: Optional[float] = None, top: Optional[float] = None,
                  bottom: Optional[float] = None, field: str = "") -> None:
    """Assert a box stays inside a safe area with independent edge margins."""
    eps = 1e-6
    l = float(margin if left is None else left)
    r = float(margin if right is None else right)
    t = float(margin if top is None else top)
    b = float(margin if bottom is None else bottom)
    if (box.x < l - eps or box.y < t - eps
            or box.right > page_w - r + eps
            or box.bottom > page_h - b + eps):
        raise LayoutError(
            "box (%s,%s,%s,%s) outside safe area %s..%s x %s..%s"
            % (primitives.num(box.x), primitives.num(box.y),
               primitives.num(box.w), primitives.num(box.h),
               primitives.num(l), primitives.num(page_w - r),
               primitives.num(t), primitives.num(page_h - b)),
            field=field, measured=box.bottom, budget=page_h - b)


def boxes_overlap(a: Box, b: Box) -> bool:
    """Strict positive-area intersection; touching edges do not count."""
    return (a.x < b.right and b.x < a.right
            and a.y < b.bottom and b.y < a.bottom)