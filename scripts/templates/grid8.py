#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""grid8 · 八格技术图解 v2.

2x4 dense technical cards: number, Chinese title, English name, tag,
mini diagram and a one-sentence takeaway.

V2 keeps the layout and turns every mini diagram into a 3-5 beat mechanism
demo that plays only inside that card's highlight window (3 s of the 24 s
loop).  Animation uses opacity / stroke-dashoffset / animateTransform only;
no x/y/width/height keyframes are emitted.

No click layer (CLICK = 0).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import List, Tuple

from svgkit import layout, primitives, render, validate

P = primitives

TITLE = "八格技术图解"
CANVAS = (750, 1575)
CLICK = 0
NAME = "grid8"

# --- absolute geometry (design pixels) -------------------------------------
CARD_W = 330.0
CARD_H = 310.0
CARD_GX = 18.0
CARD_GY = 16.0
GRID_X = 36.0
GRID_Y = 200.0
FOOTER_Y = 1508.0
FRAME_DUR = 24.0

COLUMNS = 2
ROWS = 4
CARD_COUNT = COLUMNS * ROWS
SLOT = FRAME_DUR / CARD_COUNT

PAD_X = 24.0
INNER_W = 282.0
VIS_TOP = 116.0
VIS_W = 282.0
VIS_H = 122.0
TAKEAWAY_TOP = 258.0
TAKEAWAY_STEP = 30.0

SCHEMA = {
    "kicker": "str",
    "title": "str",
    "subtitle": "str",
    "sample_data": "bool (optional)",
    "cards": [{
        "no": "two-digit string",
        "title": "str",
        "en": "str",
        "tag": "str",
        "visual": "token_bar|page_bars|matrix_tiles|verify_dots|"
                  "swimlane|precision_cols|node_fan|prefix_stack",
        "takeaway": "str or 1-2 lines",
        "visual_data": "optional object; kind picks the v2 beat renderer",
    }],
}


# --- small helpers ---------------------------------------------------------

def _field(path: str, key: str = "") -> str:
    base = "%s.%s" % (NAME, path) if path else NAME
    return "%s.%s" % (base, key) if key else base


def _as_string(value: object, field: str, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise layout.LayoutError("%s must be a non-empty string" % what,
                                 field=field)
    return str(value)


def _knob(data: Mapping, key: str, default: float, *, field: str,
          low: float = None, high: float = None) -> float:
    value = data.get(key, default) if data else default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise layout.LayoutError("%s must be a number" % key,
                                 field="%s.%s" % (field, key)) from None
    if low is not None and number < float(low) - 1e-9:
        raise layout.LayoutError("%s must be >= %s"
                                 % (key, primitives.num(low)),
                                 field="%s.%s" % (field, key))
    if high is not None and number > float(high) + 1e-9:
        raise layout.LayoutError("%s must be <= %s"
                                 % (key, primitives.num(high)),
                                 field="%s.%s" % (field, key))
    return number


def _token_color(theme, value: object, *, field: str) -> str:
    try:
        return theme.color(str(value))
    except KeyError:
        raise layout.LayoutError(
            "unknown colour %r; use a theme token or #RRGGBB" % (value,),
            field=field) from None


def _label(canvas, x: float, y: float, text: str, fill: str, field: str,
           anchor: str = "start") -> None:
    canvas.text(x, y, text, 18, fill=fill, role="annot", field=field,
                anchor=anchor)


def _in_text(x: float, y: float, text: str, fill: str, anchor: str = "middle",
             weight: object = 600) -> str:
    return P.text(x, y, text, 18, fill=fill, role="annot", anchor=anchor,
                  weight=weight)


def _cells(x: float, y: float, w: float, h: float, fills: List[str], *,
           gap: float = 3.0, rx: float = 2.0) -> str:
    n = len(fills)
    cw = (float(w) - gap * (n - 1)) / n
    return "\n".join(
        P.rect(x + i * (cw + gap), y, cw, h, rx=rx, fill=fills[i])
        for i in range(n)
    )


def _poly_len(points: List[Tuple[float, float]]) -> float:
    return sum(math.hypot(points[i + 1][0] - points[i][0],
                          points[i + 1][1] - points[i][1])
               for i in range(len(points) - 1))


# --- slot-aware animation helpers -----------------------------------------
# Every card owns the window [index*3, index*3+3] s of the 24 s loop.  Before
# and after that window each animation shows the final (readable) state, so
# non-active cards stay legible in a still frame.

_GAP = 0.004


def _schedule(index: int, phases, *, pre: str, post: str, dur: float):
    start = index * SLOT
    end = start + SLOT
    times: List[float] = []
    values: List[str] = []
    pending = list(phases)

    def fmt(v):
        if isinstance(v, tuple):
            return "%s %s" % (primitives.num(v[0]), primitives.num(v[1]))
        if isinstance(v, str):
            return v
        return primitives.num(v)

    def push(t: float, v) -> None:
        t = max(0.0, min(float(dur), float(t)))
        if times and t - times[-1] < _GAP:
            t = times[-1] + _GAP
        if t > float(dur) + 1e-9:
            return
        times.append(t)
        values.append(fmt(v))

    if start > 1e-9:
        push(0.0, pre)
        push(start - _GAP, pre)
    else:
        push(0.0, pre)
        if pending and float(pending[0][0]) <= 1e-9:
            values[0] = fmt(pending[0][1])
            pending = pending[1:]
    for local, value in pending:
        push(min(start + max(0.0, float(local)), end - _GAP), value)
    if end < float(dur) - 1e-9:
        push(end, post)
    push(float(dur), post)
    if times and times[-1] < float(dur) - 1e-9:
        times[-1] = float(dur)
    return times, values


def _keys(times: List[float], dur: float) -> str:
    return ";".join("%.5f" % (t / float(dur)) for t in times)


def _slot_animate(index: int, attr: str, phases, *, pre,
                  post=None, dur: float = FRAME_DUR,
                  discrete: bool = False) -> str:
    post = pre if post is None else post
    times, values = _schedule(index, phases, pre=pre, post=post, dur=dur)
    extra = ' calcMode="discrete"' if discrete else ""
    return ('<animate attributeName="%s" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite"%s/>'
            % (attr, ";".join(values), _keys(times, dur),
               primitives.num(dur), extra))


def _slot_transform(index: int, phases, *, kind: str = "translate",
                    pre: str = "0 0", post: str = None,
                    dur: float = FRAME_DUR) -> str:
    post = pre if post is None else post
    times, values = _schedule(index, phases, pre=pre, post=post, dur=dur)
    return ('<animateTransform attributeName="transform" type="%s" '
            'values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
            % (kind, ";".join(values), _keys(times, dur),
               primitives.num(dur)))


def _slot_dash(index: int, length: float, *, end_local: float,
               dur: float = FRAME_DUR) -> str:
    return _slot_animate(index, "stroke-dashoffset",
                         [(0.0, primitives.num(length)),
                          (end_local, "0")],
                         pre="0", post="0", dur=dur)


def _scale_bar(x: float, y: float, w: float, h: float, fill: str,
               anim: str, *, rx: float = 3.0) -> str:
    """A horizontal bar drawn full width, shrunk/grown by scale x in a group."""
    return ('<g transform="translate(%s %s)"><g>%s%s</g></g>'
            % (primitives.num(x), primitives.num(y), anim,
               P.rect(0, 0, w, h, rx=rx, fill=fill)))


def _kind(data: Mapping, table, default: str, field: str):
    name = str(data.get("kind", default)) if data else default
    builder = table.get(name)
    if builder is None:
        raise layout.LayoutError(
            "unknown kind %r; available %s"
            % (name, ", ".join(sorted(table))),
            field=field + ".kind")
    return builder


# --- 01 LLM inference beats ------------------------------------------------

def _v_kv(canvas, box, data, index, field):
    theme = canvas.theme
    total = int(_knob(data, "total", 12, field=field, low=2, high=12))
    cached = int(_knob(data, "cached", min(7, total - 1), field=field,
                       low=1, high=total - 1))
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    accent = theme.color("accent")
    bar_x, bar_w, gap = vx + 56.0, 226.0, 3.0
    cw = (bar_w - gap * (total - 1)) / total
    parts = [P.rect(bar_x, vy + 4, bar_w, 16, rx=4, fill=theme.hair)]
    parts.append(P.rect(bar_x, vy + 4, bar_w, 16, rx=4, fill=accent))
    for i in range(1, total):
        parts.append(P.rect(bar_x + i * (cw + gap) - gap, vy + 4, gap, 16,
                            fill=theme.card))
    parts.append(P.rect(bar_x, vy + 32, bar_w, 16, rx=4, fill=theme.hair))
    cached_w = cached * (cw + gap) - gap
    parts.append(P.rect(bar_x, vy + 32, cached_w, 16, rx=4,
                        fill=theme.tint("blue", 0.28)))
    steps = [(0.0, "0 1"), (0.06, "0 1")]
    for k in range(1, cached + 1):
        ratio = (k * (cw + gap) - gap) / cached_w
        steps.append((0.06 + 0.13 * k, "%s 1" % primitives.num(ratio)))
    parts.append(_scale_bar(
        bar_x, vy + 32, cached_w, 16, blue,
        _slot_transform(index, steps, kind="scale", pre="1 1")))
    for i in range(1, total):
        parts.append(P.rect(bar_x + i * (cw + gap) - gap, vy + 32, gap, 16,
                            fill=theme.card))
    tok_x = bar_x + cached * (cw + gap)
    parts.append(P.rect(tok_x, vy + 32, cw, 16, rx=2,
                        fill=theme.tint("accent", 0.28)))
    parts.append(P.rect(
        tok_x, vy + 32, cw, 16, rx=2, fill=accent,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.15, "0"), (1.4, "1")], pre="1")))
    dot_x = tok_x + cw / 2.0
    parts.append(P.circle(
        dot_x, vy + 71, 7, fill=accent,
        anim=_slot_transform(
            index, [(0.0, (-(dot_x - vx - 12), 0)),
                    (1.55, (0, 0))],
            pre="0 0")))
    parts.append(P.rect(vx + 181, vy + 105, 12, 2.5, rx=1,
                        fill=theme.color("amber")))
    _label(canvas, vx, vy + 19, "不缓存", theme.soft, field + ".r1")
    _label(canvas, vx, vy + 47, "缓存", theme.soft, field + ".r2")
    _label(canvas, vx + 150, vy + 101, "算 28 → 7", theme.ink,
           field + ".count", anchor="middle")
    canvas.add("\n".join(parts))


def _v_paged(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    cols = [theme.color("blue"), theme.color("teal"),
            theme.color("amber"), theme.color("purple")]
    bx0, bw, step = vx + 44.0, 55.0, 61.0
    assign = [0, 3, 6, 1]
    used = {page: i for i, page in enumerate(assign)}

    def page_xy(p: int) -> Tuple[float, float]:
        return (bx0 + (p % 4) * step + bw / 2.0,
                vy + 53.0 + (p // 4) * 24.0)

    gap_b = bx0 + 2.0 * bw + 9.0
    gap_c = bx0 + 3.0 * bw + 15.0
    y0 = vy + 24.0

    def route_d(i: int, bx: float, page: int) -> str:
        px, py = page_xy(page)
        if i == 1:
            return ("M%s %s L%s %s L%s %s L%s %s L%s %s" % (
                primitives.num(bx), primitives.num(y0),
                primitives.num(gap_b), primitives.num(y0),
                primitives.num(gap_b), primitives.num(vy + 31.0),
                primitives.num(px), primitives.num(vy + 31.0),
                primitives.num(px), primitives.num(py)))
        if i == 2:
            return ("M%s %s L%s %s L%s %s L%s %s L%s %s" % (
                primitives.num(bx), primitives.num(y0),
                primitives.num(gap_b), primitives.num(y0),
                primitives.num(gap_b), primitives.num(vy + 65.0),
                primitives.num(px), primitives.num(vy + 65.0),
                primitives.num(px), primitives.num(py)))
        if i == 3:
            return ("M%s %s L%s %s L%s %s L%s %s L%s %s" % (
                primitives.num(bx), primitives.num(y0),
                primitives.num(gap_c), primitives.num(y0),
                primitives.num(gap_c), primitives.num(vy + 35.0),
                primitives.num(px), primitives.num(vy + 35.0),
                primitives.num(px), primitives.num(py)))
        return ("M%s %s L%s %s"
                % (primitives.num(bx), primitives.num(y0),
                   primitives.num(px), primitives.num(py)))

    parts = []
    for i, page in enumerate(assign):
        bx = bx0 + i * step + bw / 2.0
        parts.append(P.path(route_d(i, bx, page), stroke=theme.soft,
                            sw=1.2, opacity=0.28))
    for i, page in enumerate(assign):
        bx = bx0 + i * step + bw / 2.0
        parts.append(P.path(
            route_d(i, bx, page),
            stroke=cols[i], sw=1.5, opacity=0.7,
            anim=_slot_animate(
                index, "opacity",
                [(0, "0"), (0.15 + 0.3 * i, "0"),
                 (0.35 + 0.3 * i, "0.7")], pre="0.7")))
    for i in range(4):
        parts.append(P.rect(bx0 + i * step, vy + 6, bw, 18, rx=3,
                            fill=cols[i]))
    for page in range(8):
        x = bx0 + (page % 4) * step
        y = vy + 44.0 + (page // 4) * 24.0
        if page in used:
            fill = theme.tint(cols[used[page]], 0.3)
            stroke = cols[used[page]]
            parts.append(P.rect(x, y, bw, 18, rx=3, fill=fill, stroke=stroke,
                                sw=1.5))
        elif page == 2:
            parts.append(P.rect(
                x, y, bw, 18, rx=3, fill=theme.cream,
                stroke=theme.color("red"), sw=1.6,
                anim=_slot_animate(
                    index, "opacity",
                    [(0, "0.4"), (0.9, "0.4"), (1.3, "1"), (2.2, "1")],
                    pre="1")))
            parts.append(P.text(x + bw / 2.0, y + 14, "空", 18,
                                fill=theme.color("red"), role="annot",
                                anchor="middle"))
        else:
            parts.append(P.rect(x, y, bw, 18, rx=3, fill=theme.hair,
                                stroke=theme.line, sw=1))
    _label(canvas, vx, vy + 20, "逻辑", theme.soft, field + ".l1")
    _label(canvas, vx, vy + 58, "物理", theme.soft, field + ".l2")
    canvas.add("\n".join(parts))


def _v_flash(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    x0, y0, cell, step = vx, vy + 8.0, 12.0, 14.0
    blue = theme.color("blue")
    parts = []
    for r in range(4):
        for c in range(4):
            parts.append(P.rect(x0 + c * step, y0 + r * step, cell, cell,
                                rx=1.5, fill=theme.hair))
    moves = [(0.0, "0 0"), (0.25, "14 0"), (0.55, "28 0"), (0.85, "42 0"),
             (1.15, "0 14"), (1.45, "14 14"), (1.75, "28 14")]
    parts.append(P.rect(
        x0, y0, cell, cell, rx=2, fill=theme.accent_soft,
        stroke=theme.accent, sw=1.5,
        anim=_slot_transform(index, moves, pre="28 14")))
    parts.append(P.arrow(x0 + 60, vy + 34, x0 + 82, vy + 34,
                         color=theme.soft, w=1.5, head=6))
    box_x = x0 + 86.0
    parts.append(P.rect(box_x, vy + 8, 140, 62, rx=8,
                        fill=theme.cream,
                        stroke=theme.color("blue"), sw=1.2))
    parts.append(_in_text(box_x + 70, vy + 24, "SRAM", theme.color("blue")))
    slot_colors = [blue, theme.color("teal"), theme.color("green")]
    for k, color in enumerate(slot_colors):
        parts.append(P.rect(box_x + 10, vy + 30 + k * 12, 120, 9, rx=2,
                            fill=theme.tint(color, 0.25)))
    for k, color in enumerate(slot_colors):
        parts.append(P.rect(
            box_x + 10, vy + 30 + k * 12, 120, 9, rx=2, fill=color,
            anim=_slot_animate(
                index, "opacity",
                [(0, "0"), (0.65 + 0.45 * k, "0"),
                 (0.78 + 0.45 * k, "1")], pre="1")))
    _label(canvas, x0, vy + 80, "HBM", theme.soft, field + ".hbm")
    _label(canvas, box_x, vy + 92, "写回 0", theme.color("red"),
           field + ".wb")
    canvas.add("\n".join(parts))


def _v_spec(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    green = theme.color("green")
    red = theme.color("red")
    x0, step, cw, ch = vx + 14.0, 68.0, 44.0, 26.0
    chips = []
    bases = []
    for i in range(4):
        x = x0 + i * step
        bases.append(P.rect(x, vy + 4, cw, ch, rx=6,
                            fill=theme.tint("blue", 0.10),
                            stroke=theme.tint("blue", 0.45), sw=1))
        for k in range(3):
            bases.append(P.rect(x + 11, vy + 11 + k * 5, 22, 2.2, rx=1,
                                fill=theme.tint("blue", 0.4)))
        chips.append(P.rect(x, vy + 4, cw, ch, rx=6,
                            fill=theme.tint("blue", 0.22),
                            stroke=blue, sw=1.2))
        for k in range(3):
            chips.append(P.rect(x + 11, vy + 11 + k * 5, 22, 2.2, rx=1,
                                fill=blue, opacity=0.55))
    parts = bases + [P.group("\n".join(chips),
                             anim=_slot_animate(index, "opacity",
                                                [(0, "0"), (0.25, "1")],
                                                pre="1"))]
    cy = vy + 56.0
    for i in range(3):
        cx = x0 + i * step + cw / 2.0
        parts.append(P.path(
            "M%s %s L%s %s L%s %s" % (
                primitives.num(cx - 5), primitives.num(cy),
                primitives.num(cx - 1.5), primitives.num(cy + 3.5),
                primitives.num(cx + 5), primitives.num(cy - 4.5)),
            stroke=green, sw=2.5, cap="round", join="round",
            dash="16", offset="16",
            anim=_slot_dash(index, 16, end_local=0.55 + 0.3 * i)))
    cx = x0 + 3 * step + cw / 2.0
    parts.append(P.path(
        "M%s %s L%s %s M%s %s L%s %s" % (
            primitives.num(cx - 5), primitives.num(cy - 5),
            primitives.num(cx + 5), primitives.num(cy + 5),
            primitives.num(cx + 5), primitives.num(cy - 5),
            primitives.num(cx - 5), primitives.num(cy + 5)),
        stroke=red, sw=2.5, cap="round", dash="14.5", offset="14.5",
        anim=_slot_dash(index, 14.5, end_local=1.6)))
    _label(canvas, vx + 6, vy + 96, "接受 3", green, field + ".ok")
    _label(canvas, vx + 168, vy + 96, "重算 1", red, field + ".redo")
    canvas.add("\n".join(parts))


def _v_batching(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    track_x, track_w = vx + 64.0, 218.0
    parts = [P.rect(track_x, vy + 8, track_w, 22, rx=4, fill=theme.hair)]
    specs = [(0.00, 0.22, blue), (0.24, 0.20, theme.color("teal")),
             (0.46, 0.10, theme.color("purple"))]
    for start, length, color in specs:
        parts.append(P.rect(track_x + start * track_w, vy + 8,
                            length * track_w, 22, rx=3, fill=color))
    tail_x = track_x + 0.58 * track_w
    tail_w = 0.18 * track_w
    parts.append(P.rect(
        tail_x, vy + 8, tail_w, 22, rx=3, fill=theme.tint("blue", 0.45),
        anim=_slot_animate(index, "opacity",
                           [(0, "1"), (0.5, "0")], pre="0")))
    parts.append(P.rect(
        tail_x, vy + 8, tail_w, 22, rx=3,
        fill=theme.tint("amber", 0.35)))
    parts.append(P.rect(
        tail_x, vy + 8, tail_w, 22, rx=3, fill=theme.color("amber"),
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (0.7, "0"), (0.95, "1")], pre="1")))
    ux, uw, uy = track_x, track_w, vy + 74.0
    off0 = uw * (1.0 - 0.59)
    off1 = uw * (1.0 - 0.92)
    d = "M%s %s L%s %s" % (primitives.num(ux), primitives.num(uy),
                           primitives.num(ux + uw), primitives.num(uy))
    parts.append(P.path(d, stroke=theme.hair, sw=6, cap="round"))
    parts.append(P.path(
        d, stroke=theme.color("green"), sw=6, cap="round",
        dash=primitives.num(uw), offset=primitives.num(off0),
        anim=_slot_animate(
            index, "stroke-dashoffset",
            [(0, primitives.num(off0)), (0.5, primitives.num(off0)),
             (2.5, primitives.num(off1))], pre=primitives.num(off1))))
    _label(canvas, vx, vy + 22, "GPU 批", theme.soft, field + ".lane")
    _label(canvas, vx + 4, vy + 100, "利用率 59% → 92%", theme.ink,
           field + ".util")
    canvas.add("\n".join(parts))


def _v_quant(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    bar_x, full_w = vx + 38.0, 200.0
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("green"), theme.color("amber")]
    parts = [P.rect(bar_x, vy + 2, full_w, 16, rx=4, fill=colors[0])]
    targets = [(8, 0.5, colors[1], 24.0, (0.2, 0.8)),
               (4, 0.25, colors[2], 46.0, (0.9, 1.5)),
               (2, 0.125, colors[3], 68.0, (1.6, 2.2))]
    for k, (bits, ratio, color, y, hold) in enumerate(targets):
        anim = _slot_transform(
            index,
            [(0, "1 1"), (hold[0], "1 1"),
             (hold[1], "%s 1" % primitives.num(ratio))],
            kind="scale", pre="%s 1" % primitives.num(ratio))
        parts.append(_scale_bar(bar_x, vy + y, full_w, 16, color, anim))
    chip_base = vx + 218.0
    chip_dx = [0.0, -94.85, -154.75]
    parts.append('<g transform="translate(%s %s)"><g>%s%s</g></g>' % (
        primitives.num(chip_base), primitives.num(vy + 86),
        _slot_transform(index,
                        [(0.0, "0 0"), (1.2, "%s 0" % primitives.num(chip_dx[1])),
                         (2.2, "%s 0" % primitives.num(chip_dx[2]))],
                        pre="%s 0" % primitives.num(chip_dx[2])),
        P.rect(-27, 0, 54, 24, rx=11, fill=theme.accent_soft)))
    for i, bit in enumerate(("16", "8", "4", "2")):
        _label(canvas, vx, vy + 15 + 22 * i, bit, theme.soft,
               "%s.bit%d" % (field, i))
    canvas.add("\n".join(parts))
    for text, x in (("14GB", vx + 238.0), ("7GB", vx + 138.0),
                    ("3.5GB", vx + 88.0)):
        _label(canvas, x, vy + 106, text, theme.soft, field + ".mem",
               anchor="end")


def _v_gqa(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    qs = [vx + 20.0 + i * 34.8 for i in range(8)]
    qy, ky = vy + 16.0, vy + 84.0
    kvx = [(qs[0] + qs[3]) / 2.0, (qs[4] + qs[7]) / 2.0]
    colors = [theme.color("blue"), theme.color("teal")]
    parts = []
    for g in range(2):
        idx = g * 4
        pts = []
        for i in range(4):
            pts.append((qs[idx + i], qy))
            pts.append((kvx[g], ky))
        d = "M" + " L".join("%s %s" % (primitives.num(x), primitives.num(y))
                            for x, y in pts)
        length = _poly_len(pts)
        parts.append(P.path(d, stroke=theme.soft, sw=1.1, opacity=0.25))
        parts.append(P.path(
            d, stroke=colors[g], sw=1.5, opacity=0.7,
            dash=primitives.num(length), offset=primitives.num(length),
            anim=_slot_dash(index, length, end_local=1.9)))
    for i, x in enumerate(qs):
        parts.append(P.circle(x, qy, 6,
                              fill=colors[0] if i < 4 else colors[1]))
    rings = []
    for g in range(2):
        rings.append(P.rect(kvx[g] - 31, ky - 4, 62, 32, rx=7, fill="none",
                            stroke=colors[g], sw=2))
        parts.append(P.rect(kvx[g] - 27, ky, 54, 24, rx=5,
                            fill=colors[g]))
        parts.append(_in_text(kvx[g], ky + 16, "KV", "#FFFFFF"))
    parts.append(P.group("\n".join(rings), anim=_slot_animate(
        index, "opacity",
        [(0, "0.35"), (0.7, "1"), (1.3, "0.35"), (1.9, "0.9")],
        pre="0.35")))
    canvas.add("\n".join(parts))


def _v_prefix(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    bar_x, bar_w = vx + 24.0, 256.0
    prefix_w = bar_w * 0.5
    parts = [P.rect(
        bar_x, vy + 2, prefix_w, 68, rx=3, fill=theme.tint("blue", 0.2),
        anim=_slot_animate(
            index, "opacity",
            [(0, "0.25"), (0.9, "1"), (1.4, "0.6")], pre="0.55"))]
    rows = [
        [(0.5, blue), (0.5, theme.color("accent"))],
        [(0.5, blue), (0.32, theme.color("green")), (0.18, theme.hair)],
        [(0.5, blue), (0.20, theme.color("green")), (0.30, theme.hair)],
    ]
    for i, segments in enumerate(rows):
        parts.append(P.seg_bar(bar_x, vy + 2 + i * 26, bar_w, 16,
                               segments=segments, gap=2, rx=3))
    tok_w = 26.0
    parts.append(P.rect(bar_x + bar_w - tok_w - 1, vy + 2, 2, 16,
                        fill=theme.card))
    parts.append(P.rect(bar_x + bar_w - tok_w, vy + 2, tok_w, 16, rx=3,
                        fill=theme.tint("purple", 0.28)))
    parts.append(_scale_bar(
        bar_x + bar_w - tok_w, vy + 2, tok_w, 16,
        theme.color("purple"),
        _slot_transform(index, [(0, "0 1"), (1.45, "0 1"), (1.75, "1 1")],
                        kind="scale", pre="1 1"), rx=3))
    check_x = bar_x + prefix_w + 14.0
    parts.append(P.path(
        "M%s %s L%s %s L%s %s" % (
            primitives.num(check_x - 6), primitives.num(vy + 96),
            primitives.num(check_x - 1), primitives.num(vy + 101),
            primitives.num(check_x + 7), primitives.num(vy + 88)),
        stroke=theme.color("green"), sw=2.5, cap="round", join="round",
        dash="18", offset="18",
        anim=_slot_dash(index, 18, end_local=1.95)))
    parts.append(P.rect(check_x + 16, vy + 82, 64, 24, rx=7,
                        fill=theme.color("green")))
    parts.append(_in_text(check_x + 48, vy + 99, "命中", "#FFFFFF"))
    for i in range(3):
        _label(canvas, vx, vy + 15 + i * 26, str(i + 1), theme.soft,
               "%s.row%d" % (field, i))
    canvas.add("\n".join(parts))


# --- 08 Transformer beats --------------------------------------------------

def _v_embed(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    accent = theme.color("accent")
    x0, step = vx + 40.0, 60.0
    parts = []
    for i in range(4):
        x = x0 + i * step
        parts.append(P.arrow(x + 23, vy + 30, x + 23, vy + 44,
                             color=theme.soft, w=1.2, head=4))
        parts.append(P.rect(x, vy + 4, 46, 24, rx=5,
                            fill=theme.tint("accent", 0.22),
                            stroke=accent, sw=1.2))
        for k in range(3):
            parts.append(P.rect(x + 11, vy + 10 + k * 5, 24, 2.2, rx=1,
                                fill=accent, opacity=0.6))
    strips = []
    for i in range(4):
        x = x0 + i * step
        parts.append(_cells(x, vy + 46, 48, 10,
                            [theme.tint("blue", 0.18)] * 4))
        fills = [blue, theme.tint("blue", 0.45), blue,
                 theme.tint("blue", 0.45)]
        strips.append(_cells(x, vy + 46, 48, 10, fills))
    parts.append(P.group("\n".join(strips),
                         anim=_slot_animate(index, "opacity",
                                            [(0, "0"), (0.4, "1")],
                                            pre="1")))
    cell_x = x0 + 2 * step + 1
    cell_y = vy + 46
    parts.append(P.rect(
        cell_x, cell_y, 10.5, 10, rx=1, fill="none",
        stroke=accent, sw=1.5,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.5, "0"), (1.8, "1")], pre="1")))
    look_dx = [0.0, 60.0, 120.0, 180.0]
    parts.append(P.circle(
        x0 + 23, vy + 37, 5, fill=accent,
        anim=_slot_transform(
            index,
            [(0.0, (look_dx[0], 0)), (0.4, (look_dx[1], 0)),
             (0.9, (look_dx[2], 0)), (1.35, (look_dx[3], 0))],
            pre="180 0")))
    _label(canvas, vx, vy + 20, "词", theme.soft, field + ".tok")
    _label(canvas, vx, vy + 62, "向量", theme.soft, field + ".vec")
    canvas.add("\n".join(parts))


def _v_position(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    amber = theme.color("amber")
    green = theme.color("green")
    x0, step, w = vx + 44.0, 76.0, 66.0
    parts = []
    for i in range(3):
        x = x0 + i * step
        parts.append(P.rect(x, vy + 8, w, 16, rx=3, fill=theme.hair))
        parts.append(P.rect(x, vy + 40, w, 16, rx=3, fill=theme.hair))
        parts.append(P.rect(x, vy + 78, w, 16, rx=3, fill=theme.hair))
        parts.append(_cells(x, vy + 8, w, 16,
                            [blue, theme.tint("blue", 0.5), blue,
                             theme.tint("blue", 0.5)]))
    pos = []
    result = []
    for i in range(3):
        x = x0 + i * step
        pos.append(_cells(x, vy + 40, w, 16,
                          [amber, theme.tint("amber", 0.5), amber,
                           theme.tint("amber", 0.5)]))
        parts.append(_cells(x, vy + 78, w, 16,
                            [theme.tint("green", 0.22)] * 4))
        result.append(_cells(x, vy + 78, w, 16,
                             [green, theme.tint("green", 0.55), green,
                              theme.tint("green", 0.55)]))
    parts.append('<g opacity="0.75">%s%s</g>' % (
        _slot_transform(index,
                        [(0, "0 0"), (0.8, "0 -32"), (1.35, "0 0")],
                        pre="0 0"),
        "\n".join(pos)))
    parts.append(P.group("\n".join(result), anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.4, "0"), (1.7, "1")], pre="1")))
    _label(canvas, vx, vy + 20, "词", theme.soft, field + ".tok")
    _label(canvas, vx, vy + 50, "位置", theme.soft, field + ".pos")
    _label(canvas, vx, vy + 88, "和", theme.soft, field + ".sum")
    canvas.add("\n".join(parts))


def _v_heads(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("purple")]
    xs = [vx + 54.0, vx + 141.0, vx + 228.0]
    qy, ky = vy + 16.0, vy + 88.0
    lines = []
    base_lines = []
    rings = []
    parts = []
    for i, x in enumerate(xs):
        base_lines.append(P.line(x, qy + 8, x, ky - 2,
                                 stroke=theme.soft, w=1.1, opacity=0.25))
        lines.append(P.line(x, qy + 8, x, ky - 2, stroke=colors[i], w=1.8))
        rings.append(P.rect(x - 28, ky - 5, 56, 32, rx=7, fill="none",
                            stroke=colors[i], sw=2))
        parts.append(P.rect(x - 24, ky, 48, 22, rx=5, fill=colors[i]))
        parts.append(_in_text(x, ky + 15, "KV", "#FFFFFF"))
    parts.insert(0, P.group("\n".join(lines), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.45, "0.75")], pre="0.75")))
    parts.insert(0, P.group("\n".join(base_lines)))
    for i, x in enumerate(xs):
        parts.append(P.circle(x, qy, 8, fill=colors[i]))
    parts.append(P.circle(
        xs[0], qy + 8, 5, fill=theme.color("accent"),
        anim=_slot_transform(
            index,
            [(0.0, (0, 0)), (0.8, (0, 62)), (1.0, (87, 0)),
             (1.5, (87, 62)), (1.7, (174, 0)), (2.2, (174, 62))],
            pre="174 62")))
    parts.append(P.group("\n".join(rings), anim=_slot_animate(
        index, "opacity",
        [(0, "0.3"), (0.7, "1"), (1.4, "0.3"), (2.1, "0.9")],
        pre="0.3")))
    canvas.add("\n".join(parts))


def _v_addnorm(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue, accent = theme.color("blue"), theme.color("accent")
    purple, green = theme.color("purple"), theme.color("green")
    parts = []

    def hist(x0, base, heights, color, w=8.0, gap=3.0):
        return "\n".join(
            P.rect(x0 + i * (w + gap), base - h, w, h, rx=1.5, fill=color)
            for i, h in enumerate(heights))

    parts.append(hist(vx + 26, vy + 28, [14, 20, 12, 18, 10], blue))
    parts.append(hist(vx + 26, vy + 64, [10, 16, 8, 20, 14], accent))
    parts.append(hist(vx + 116, vy + 42, [24, 32, 20, 30, 18],
                      theme.tint("purple", 0.28)))
    sum_bars = hist(vx + 116, vy + 42, [24, 32, 20, 30, 18], purple)
    parts.append(hist(vx + 216, vy + 42, [18, 20, 16, 18, 17],
                      theme.tint("green", 0.28)))
    norm_bars = hist(vx + 216, vy + 42, [18, 20, 16, 18, 17], green)
    parts.append(P.group(sum_bars, anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.85, "0"), (1.05, "1")], pre="1")))
    parts.append(P.group(norm_bars, anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.4, "0"), (1.65, "1")], pre="1")))
    parts.append(P.arrow(vx + 82, vy + 18, vx + 112, vy + 28,
                         color=theme.soft, w=1.4, head=4))
    parts.append(P.arrow(vx + 82, vy + 52, vx + 112, vy + 36,
                         color=theme.soft, w=1.4, head=4))
    parts.append(P.arrow(vx + 176, vy + 30, vx + 212, vy + 30,
                         color=theme.soft, w=1.4, head=4))
    parts.append(P.circle(
        vx + 82, vy + 18, 4, fill=theme.color("red"),
        anim=_slot_transform(index,
                             [(0.0, (0, 0)), (1.0, (28, 10))],
                             pre="28 10")))
    parts.append(P.circle(
        vx + 82, vy + 52, 4, fill=theme.color("red"),
        anim=_slot_transform(index,
                             [(0.0, (0, 0)), (1.0, (28, -16))],
                             pre="28 -16")))
    _label(canvas, vx + 2, vy + 22, "x", theme.soft, field + ".x")
    _label(canvas, vx + 2, vy + 58, "层", theme.soft, field + ".sub")
    _label(canvas, vx + 116, vy + 60, "和", theme.soft, field + ".add")
    _label(canvas, vx + 216, vy + 60, "归一", theme.soft, field + ".norm")
    canvas.add("\n".join(parts))


def _v_ffn(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    bar_x, hidden_w = vx + 42.0, 212.0
    parts = [
        P.rect(bar_x, vy + 6, 56, 16, rx=4, fill=theme.color("blue")),
        P.rect(bar_x, vy + 38, hidden_w, 16, rx=4, fill=theme.hair),
        P.rect(bar_x, vy + 80, hidden_w, 16, rx=4, fill=theme.hair),
        P.rect(bar_x, vy + 80, 56, 16, rx=4,
               fill=theme.tint("green", 0.3)),
    ]
    parts.append(_scale_bar(
        bar_x, vy + 38, hidden_w, 16, theme.color("purple"),
        _slot_transform(
            index, [(0, "%s 1" % primitives.num(56.0 / hidden_w)),
                    (0.9, "1 1")], kind="scale", pre="1 1")))
    parts.append(_scale_bar(
        bar_x, vy + 80, 56, 16, theme.color("green"),
        _slot_transform(index,
                        [(0, "0 1"), (1.1, "0 1"), (1.7, "1 1")],
                        kind="scale", pre="1 1")))
    _label(canvas, vx, vy + 18, "输入", theme.soft, field + ".in")
    _label(canvas, vx, vy + 50, "隐藏", theme.soft, field + ".hid")
    _label(canvas, vx, vy + 92, "输出", theme.soft, field + ".out")
    _label(canvas, vx + 282, vy + 50, "4×", theme.color("purple"),
           field + ".x4", anchor="end")
    canvas.add("\n".join(parts))


def _v_residual(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    accent = theme.color("accent")
    parts = []
    parts.append(P.rect(
        vx + 26, vy + 4, 234, 34, rx=6, fill=theme.accent_soft,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.25, "0"), (1.55, "0.55")],
                           pre="0.55")))
    for i in range(3):
        x = vx + 34 + i * 72
        parts.append(P.rect(x, vy + 10, 48, 22, rx=4,
                            fill=theme.color("blue")))
        parts.append(_in_text(x + 24, vy + 26, "层", "#FFFFFF"))
    bypass = [(vx + 226, vy + 32), (vx + 226, vy + 74),
              (vx + 34, vy + 74), (vx + 34, vy + 32)]
    length = _poly_len(bypass)
    d = "M" + " L".join("%s %s" % (primitives.num(x), primitives.num(y))
                        for x, y in bypass)
    parts.append(P.path(d, stroke=theme.soft, sw=1.5, join="round",
                        opacity=0.28))
    parts.append(P.path(
        d, stroke=accent, sw=2, join="round",
        dash=primitives.num(length), offset=primitives.num(length),
        anim=_slot_dash(index, length, end_local=1.2)))
    parts.append(P.path("M%s %s L%s %s L%s %s Z" % (
        primitives.num(vx + 34), primitives.num(vy + 32),
        primitives.num(vx + 29), primitives.num(vy + 41),
        primitives.num(vx + 39), primitives.num(vy + 41)),
        fill=accent))
    parts.append(P.circle(
        vx + 226, vy + 32, 4.5, fill=theme.color("red"),
        anim=_slot_transform(
            index, [(0.0, (0, 0)), (0.55, (0, 42)),
                    (1.35, (-192, 42)), (1.8, (-192, 0))],
            pre="-192 0")))
    _label(canvas, vx + 120, vy + 92, "旁路", theme.soft, field + ".skip")
    canvas.add("\n".join(parts))


def _v_softmax(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    by = vy + 62.0
    blue, accent = theme.color("blue"), theme.color("accent")
    scores = [(14, 42), (42, 28), (70, 20), (98, 14)]
    probs = [(56, accent), (18, blue), (12, blue), (8, blue)]
    parts = []
    for i, (x, h) in enumerate(scores):
        parts.append(P.rect(vx + x, by - h, 20, h, rx=2,
                            fill=blue if i == 0 else theme.tint("blue", 0.55)))
    arrow_d = "M%s %s L%s %s" % (
        primitives.num(vx + 114), primitives.num(by - 20),
        primitives.num(vx + 140), primitives.num(by - 20))
    parts.append(P.path(
        arrow_d, stroke=theme.soft, sw=2,
        dash="26", offset="26",
        anim=_slot_dash(index, 26, end_local=1.1)))
    prob_bars = "\n".join(
        P.rect(i * 28, -h, 20, h, rx=2, fill=color)
        for i, (h, color) in enumerate(probs))
    faint_probs = "\n".join(
        P.rect(i * 28, -h, 20, h, rx=2, fill=theme.tint(color, 0.3))
        for i, (h, color) in enumerate(probs))
    parts.append('<g transform="translate(%s %s)">%s</g>' % (
        primitives.num(vx + 150), primitives.num(by), faint_probs))
    parts.append('<g transform="translate(%s %s)"><g>%s%s</g></g>' % (
        primitives.num(vx + 150), primitives.num(by),
        _slot_transform(index,
                        [(0, "1 0"), (0.15, "1 0"), (1.5, "1 1")],
                        kind="scale", pre="1 1"),
        prob_bars))
    parts.append(P.rect(
        vx + 148, by - 58, 24, 60, rx=3, fill="none",
        stroke=accent, sw=1.5,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.45, "0"), (1.75, "0.9")],
                           pre="0.9")))
    _label(canvas, vx + 12, vy + 110, "分数", theme.soft, field + ".score")
    _label(canvas, vx + 152, vy + 110, "概率", theme.soft, field + ".prob")
    canvas.add("\n".join(parts))


def _v_head(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    by = vy + 68.0
    heights = [18, 10, 46, 14, 8, 6]
    parts = []
    for i, h in enumerate(heights):
        base_color = theme.color("accent") if i == 2 else theme.color("blue")
        parts.append(P.rect(vx + 16 + i * 38, by - h, 26, h, rx=2,
                            fill=theme.tint(base_color, 0.28)))
    for i, h in enumerate(heights):
        color = theme.color("accent") if i == 2 else theme.tint("blue", 0.45)
        parts.append(P.rect(
            vx + 16 + i * 38, by - h, 26, h, rx=2, fill=color,
            anim=_slot_animate(
                index, "opacity",
                [(0, "0"), (0.25 + 0.22 * i, "0"),
                 (0.4 + 0.22 * i, "1")], pre="1")))
    parts.append(P.rect(
        vx + 89, by - 49, 32, 52, rx=3, fill="none",
        stroke=theme.color("green"), sw=2,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (2.0, "0"), (2.25, "1")], pre="1")))
    parts.append(P.rect(vx + 208, vy + 92, 56, 24, rx=7,
                        fill=theme.color("green")))
    parts.append(_in_text(vx + 236, vy + 109, "采样", "#FFFFFF"))
    _label(canvas, vx + 16, vy + 108, "词表分布", theme.soft, field + ".dist")
    canvas.add("\n".join(parts))


# --- 10 distributed training beats -----------------------------------------

def _v_data(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("amber"), theme.color("purple")]
    bar_x, bar_w = vx + 40.0, 230.0
    parts = []
    segs = []
    for i in range(4):
        parts.append(P.rect(bar_x + i * (bar_w / 4.0), vy + 4,
                            bar_w / 4.0 - 3, 18, rx=3,
                            fill=theme.tint(colors[i], 0.5)))
        segs.append(P.rect(bar_x + i * (bar_w / 4.0), vy + 4,
                           bar_w / 4.0 - 3, 18, rx=3, fill=colors[i]))
    parts.append(P.group("\n".join(segs), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.35, "1")], pre="1")))
    centers = [bar_x + (i + 0.5) * (bar_w / 4.0) for i in range(4)]
    replicas = []
    for i, cx in enumerate(centers):
        parts.append(P.rect(cx - 24, vy + 44, 48, 26, rx=5,
                            fill=theme.tint("blue", 0.10),
                            stroke=theme.tint("blue", 0.5), sw=1))
        replicas.append(P.rect(cx - 24, vy + 44, 48, 26, rx=5,
                               fill=theme.tint("blue", 0.16),
                               stroke=theme.color("blue"), sw=1.2))
        replicas.append(P.line(cx, vy + 44, cx, vy + 70,
                               stroke=theme.color("blue"), w=0.8,
                               opacity=0.5))
        replicas.append(P.line(cx - 24, vy + 57, cx + 24, vy + 57,
                               stroke=theme.color("blue"), w=0.8,
                               opacity=0.5))
        parts.append(P.line(cx, vy + 24, cx, vy + 42,
                            stroke=theme.soft, w=1))
    parts.append(P.group("\n".join(replicas), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.65, "1")], pre="1")))
    rail_y = vy + 88.0
    parts.append(P.line(vx + 50, rail_y, vx + 254, rail_y,
                        stroke=theme.color("green"), w=2))
    parts.append(P.path("M%s %s L%s %s L%s %s Z" % (
        primitives.num(vx + 50), primitives.num(rail_y),
        primitives.num(vx + 58), primitives.num(rail_y - 4),
        primitives.num(vx + 58), primitives.num(rail_y + 4)),
        fill=theme.color("green")))
    parts.append(P.path("M%s %s L%s %s L%s %s Z" % (
        primitives.num(vx + 254), primitives.num(rail_y),
        primitives.num(vx + 246), primitives.num(rail_y - 4),
        primitives.num(vx + 246), primitives.num(rail_y + 4)),
        fill=theme.color("green")))
    parts.append(P.circle(
        vx + 52, rail_y, 4, fill=theme.color("red"),
        anim=_slot_transform(
            index, [(0.8, "0 0"), (1.7, (200, 0)), (2.4, "0 0")],
            pre="0 0")))
    _label(canvas, vx, vy + 18, "数据", theme.soft, field + ".data")
    _label(canvas, vx, vy + 110, "梯度同步", theme.soft, field + ".ar")
    canvas.add("\n".join(parts))


def _v_tensor(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue, teal = theme.color("blue"), theme.color("teal")
    x0, y0, cell, gap = vx + 6.0, vy + 20.0, 14.0, 2.0
    left, right = [], []
    for r in range(4):
        for c in range(4):
            x = x0 + c * (cell + gap)
            y = y0 + r * (cell + gap)
            target = left if c < 2 else right
            target.append(P.rect(x, y, cell, cell, rx=1.5,
                                 fill=blue if c < 2 else teal))
    parts = [
        '<g>%s%s</g>' % (
            _slot_transform(index, [(0.0, "0 0"), (0.7, "-5 0")],
                            pre="-5 0"),
            "\n".join(left)),
        '<g>%s%s</g>' % (
            _slot_transform(index, [(0.0, "0 0"), (0.7, "5 0")],
                            pre="5 0"),
            "\n".join(right)),
    ]
    outputs = []
    parts.append(P.rect(vx + 112, vy + 18, 58, 26, rx=4,
                        fill=theme.tint("teal", 0.15),
                        stroke=theme.tint("teal", 0.5), sw=1))
    parts.append(P.rect(vx + 112, vy + 62, 58, 26, rx=4,
                        fill=theme.tint("teal", 0.15),
                        stroke=theme.tint("teal", 0.5), sw=1))
    parts.append(P.rect(vx + 206, vy + 46, 70, 26, rx=4,
                        fill=theme.tint("green", 0.15),
                        stroke=theme.tint("green", 0.5), sw=1))
    for i, y in enumerate((vy + 18, vy + 62)):
        outputs.append(P.rect(vx + 112, y, 58, 26, rx=4,
                              fill=theme.tint("teal", 0.22),
                              stroke=teal, sw=1.2))
        outputs.append(P.rect(vx + 124, y + 7, 10, 12, rx=1, fill=teal))
        outputs.append(P.rect(vx + 138, y + 7, 10, 12, rx=1, fill=teal))
    outputs.append(P.rect(vx + 206, vy + 46, 70, 26, rx=4,
                          fill=theme.tint("green", 0.2),
                          stroke=theme.color("green"), sw=1.2))
    for i in range(4):
        outputs.append(P.rect(vx + 214 + i * 14, vy + 52, 10, 14, rx=1,
                              fill=theme.color("green")))
    parts.append(P.group("\n".join(outputs), anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.2, "0"), (1.45, "1")], pre="1")))
    parts.append(P.arrow(vx + 70, vy + 30, vx + 108, vy + 30,
                         color=theme.soft, w=1.2, head=4))
    parts.append(P.arrow(vx + 70, vy + 74, vx + 108, vy + 74,
                         color=theme.soft, w=1.2, head=4))
    parts.append(P.arrow(vx + 172, vy + 59, vx + 202, vy + 59,
                         color=theme.soft, w=1.2, head=4))
    _label(canvas, vx, vy + 14, "矩阵", theme.soft, field + ".mat")
    canvas.add("\n".join(parts))


def _v_pipeline(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("amber")]
    parts = [P.rect(
        vx + 8, vy - 1, 88, 28, rx=5, fill=theme.tint("accent", 0.2),
        stroke=theme.accent, sw=1.2,
        anim=_slot_transform(
            index, [(0.0, "0 0"), (1.2, (94, 0)), (2.0, (188, 0))],
            pre="188 0"))]
    for i in range(3):
        x = vx + 10 + i * 94
        parts.append(P.rect(x, vy + 2, 84, 24, rx=4, fill=colors[i]))
    lanes = [
        [(0.0, 0.28), (0.36, 0.28)],
        [(0.18, 0.28), (0.54, 0.28)],
        [(0.36, 0.28), (0.72, 0.24)],
    ]
    bars = []
    for i, lane in enumerate(lanes):
        y = vy + 42 + i * 22
        parts.append(P.rect(vx + 44, y, 238, 16, rx=3, fill=theme.hair))
        for start, length in lane:
            bars.append(P.rect(vx + 44 + start * 238, y, length * 238, 16,
                               rx=3, fill=colors[i]))
    parts.append("\n".join(bars))
    parts.append(P.circle(
        vx + 48, vy + 50, 5, fill=theme.color("red"),
        anim=_slot_transform(
            index, [(0.0, "0 0"), (0.9, (85, 22)), (1.8, (170, 44))],
            pre="170 44")))
    for i in range(3):
        _label(canvas, vx, vy + 56 + 22 * i, str(i + 1),
               theme.soft, "%s.card%d" % (field, i))
    canvas.add("\n".join(parts))


def _v_seq(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("green"), theme.color("amber")]
    bar_x, bar_w = vx + 40.0, 240.0
    parts = []
    parts.append(P.seg_bar(bar_x, vy + 4, bar_w, 16,
                           segments=[(1, c) for c in colors], gap=2, rx=3))
    parts.append(P.rect(bar_x, vy + 30, bar_w, 16, rx=3, fill=theme.hair))
    parts.append(P.rect(bar_x, vy + 54, bar_w, 16, rx=3, fill=theme.hair))
    parts.append(_cells(bar_x, vy + 30, bar_w, 16,
                        [colors[0], colors[1], theme.hair, theme.hair]))
    parts.append(_cells(bar_x, vy + 54, bar_w, 16,
                        [theme.hair, theme.hair, colors[2], colors[3]]))
    gather = []
    for i in range(4):
        parts.append(P.rect(bar_x + i * (bar_w / 4.0), vy + 84,
                            bar_w / 4.0 - 2, 16, rx=3,
                            fill=theme.tint("green", 0.2)))
        gather.append(P.rect(bar_x + i * (bar_w / 4.0), vy + 84,
                             bar_w / 4.0 - 2, 16, rx=3,
                             fill=theme.tint("green", 0.25 + 0.1 * i)))
    arrows = []
    for i in range(4):
        x = bar_x + (i + 0.5) * (bar_w / 4.0)
        top = vy + 46 if i < 2 else vy + 70
        arrows.append(P.arrow(x, top, x, vy + 82,
                              color=theme.soft, w=1.1, head=3))
    parts.append(P.group("\n".join(arrows), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.6, "1")], pre="1")))
    parts.append(P.group("\n".join(gather), anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.45, "0"), (1.75, "1")], pre="1")))
    parts.append(P.line(bar_x + bar_w / 2.0, vy + 2,
                        bar_x + bar_w / 2.0, vy + 70,
                        stroke=theme.accent, w=1.5, dash="4 3",
                        anim=_slot_animate(
                            index, "opacity",
                            [(0, "0.3"), (0.9, "1"), (1.4, "0.5")],
                            pre="0.5")))
    _label(canvas, vx, vy + 16, "序列", theme.soft, field + ".seq")
    _label(canvas, vx, vy + 42, "1", theme.soft, field + ".c1")
    _label(canvas, vx, vy + 66, "2", theme.soft, field + ".c2")
    _label(canvas, vx, vy + 96, "聚合", theme.soft, field + ".gather")
    canvas.add("\n".join(parts))


def _v_zero(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("green"), theme.color("amber")]
    bar_x, bar_w = vx + 42.0, 230.0
    parts = []
    shards = []
    for row in range(3):
        y = vy + 4 + row * 26
        parts.append(P.rect(bar_x, y, bar_w, 18, rx=3, fill=theme.hair))
        for i in range(4):
            parts.append(P.rect(bar_x + i * (bar_w / 4.0), y,
                                bar_w / 4.0 - 3, 18, rx=3,
                                fill=theme.tint(colors[i], 0.28)))
            shards.append(P.rect(bar_x + i * (bar_w / 4.0), y,
                                 bar_w / 4.0 - 3, 18, rx=3,
                                 fill=colors[i]))
    parts.append(P.group("\n".join(shards), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.45, "1")], pre="1")))
    parts.append(P.rect(bar_x, vy + 84, bar_w, 14, rx=4,
                        fill=theme.hair))
    parts.append(_scale_bar(
        bar_x, vy + 84, bar_w, 14, theme.color("accent"),
        _slot_transform(index,
                        [(0, "1 1"), (1.8, "0.25 1")],
                        kind="scale", pre="0.25 1"), rx=4))
    for i, text in enumerate(("参数", "梯度", "优化")):
        _label(canvas, vx, vy + 16 + 26 * i, text, theme.soft,
               "%s.row%d" % (field, i))
    _label(canvas, vx, vy + 95, "显存", theme.soft, field + ".mem")
    canvas.add("\n".join(parts))


def _v_fsdp(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue = theme.color("blue")
    parts = []
    for i in range(4):
        x = vx + 14 + i * 58
        parts.append(P.rect(x, vy + 2, 44, 26, rx=4, fill=blue))
    gather = []
    for i in range(4):
        cx = vx + 36 + i * 58
        gather.append(P.arrow(cx, vy + 30, vx + 140, vy + 38,
                              color=theme.soft, w=1.2, head=4))
    parts.append(P.group("\n".join(gather), anim=_slot_animate(
        index, "opacity", [(0, "0"), (0.5, "1")], pre="1")))
    parts.append(P.rect(vx + 40, vy + 40, 200, 16, rx=4, fill=theme.hair))
    parts.append(P.rect(vx + 40, vy + 40, 200, 16, rx=4,
                        fill=theme.tint("green", 0.35)))
    parts.append(P.rect(
        vx + 40, vy + 40, 200, 16, rx=4, fill=theme.color("green"),
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (0.9, "0"), (1.1, "1")], pre="1")))
    parts.append(P.rect(vx + 248, vy + 36, 30, 24, rx=5,
                        fill=theme.tint("purple", 0.3)))
    parts.append(P.rect(
        vx + 248, vy + 36, 30, 24, rx=5, fill=theme.color("purple"),
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.2, "0"), (1.4, "1")], pre="1")))
    parts.append(_in_text(vx + 263, vy + 53, "算", "#FFFFFF"))
    release = []
    for i in range(4):
        x = vx + 14 + i * 58
        parts.append(P.rect(x, vy + 74, 44, 24, rx=4,
                            fill=theme.tint("blue", 0.15),
                            stroke=theme.tint("blue", 0.5), sw=1))
        release.append(P.arrow(vx + 140, vy + 58, x + 22, vy + 72,
                               color=theme.soft, w=1.1, head=3))
        release.append(P.rect(x, vy + 74, 44, 24, rx=4,
                              fill=theme.tint("blue", 0.2),
                              stroke=blue, sw=1))
    parts.append(P.group("\n".join(release), anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.85, "0"), (2.1, "1")], pre="1")))
    canvas.add("\n".join(parts))


def _v_gradacc(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    colors = [theme.color("blue"), theme.color("teal"),
              theme.color("green"), theme.color("amber")]
    parts = []
    for i in range(4):
        parts.append(P.rect(vx + 10, vy + 2 + 20 * i, 64, 12, rx=3,
                            fill=colors[i]))
    cells = []
    for i in range(4):
        y = vy + 2 + 20 * i
        parts.append(P.rect(vx + 160, y, 80, 12, rx=3, fill=theme.hair))
        parts.append(P.rect(vx + 160, y, 80, 12, rx=3,
                            fill=theme.tint("green", 0.35)))
        cells.append(P.rect(vx + 160, y, 80, 12, rx=3,
                            fill=theme.tint("green", 0.3 + 0.1 * i)))
    parts.append(P.group("\n".join(cells), anim=_slot_animate(
        index, "opacity", [(0, "0"), (1.4, "1")], pre="1")))
    parts.append(P.circle(
        vx + 78, vy + 8, 4, fill=theme.color("red"),
        anim=_slot_transform(
            index,
            [(0.0, (0, 0)), (0.5, (82, 0)), (0.7, (0, 20)),
             (1.0, (82, 20)), (1.2, (0, 40)), (1.5, (82, 40)),
             (1.7, (0, 60)), (2.0, (82, 60))], pre="82 60")))
    parts.append(P.rect(vx + 222, vy + 84, 56, 22, rx=6,
                        fill=theme.color("green")))
    parts.append(_in_text(vx + 250, vy + 100, "更新", "#FFFFFF"))
    parts.append(P.rect(
        vx + 218, vy + 80, 64, 30, rx=9, fill="none",
        stroke=theme.color("green"), sw=2,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.9, "0"), (2.1, "0.9")],
                           pre="0.9")))
    _label(canvas, vx, vy + 110, "累积 4 批 · 更新 1 次", theme.soft,
           field + ".note")
    canvas.add("\n".join(parts))


def _v_comm(canvas, box, data, index, field):
    theme = canvas.theme
    vx, vy = box.x + PAD_X, box.y + VIS_TOP
    blue, teal = theme.color("blue"), theme.color("teal")
    bar_x, bar_w = vx + 44.0, 238.0
    over_x = bar_x + 0.12 * bar_w
    parts = [P.rect(
        over_x, vy + 4, 202, 54, rx=4,
        fill=theme.tint("blue", 0.9),
        stroke=theme.color("blue"), sw=1,
        anim=_slot_animate(index, "opacity",
                           [(0, "0"), (1.0, "0.45"), (1.6, "0.2")],
                           pre="0.2")),
        P.rect(bar_x, vy + 6, bar_w, 18, rx=4, fill=theme.hair),
        P.rect(bar_x, vy + 34, bar_w, 18, rx=4, fill=theme.hair),
    ]
    for i in range(3):
        parts.append(P.rect(bar_x + i * 72, vy + 6, 66, 18, rx=3, fill=blue))
        start = 0.12 * bar_w + i * 68
        parts.append(P.rect(bar_x + start, vy + 34,
                            min(66, bar_w - start), 18, rx=3, fill=teal))
    dots = (
        P.circle(bar_x + 2, vy + 15, 4, fill=theme.color("red")) + "\n" +
        P.circle(bar_x + 2 + 0.12 * bar_w, vy + 43, 4,
                 fill=theme.color("red"))
    )
    parts.append(P.group(dots, anim=_slot_transform(
        index, [(0.0, "0 0"), (1.9, (180, 0))], pre="180 0")))
    _label(canvas, vx, vy + 22, "计算", theme.soft, field + ".calc")
    _label(canvas, vx, vy + 52, "通信", theme.soft, field + ".comm")
    canvas.add("\n".join(parts))


# --- dispatch tables -------------------------------------------------------

KV_KINDS = {"kv": _v_kv}
PAGE_KINDS = {"paged": _v_paged, "data": _v_data, "tensor": _v_tensor,
              "zero": _v_zero, "fsdp": _v_fsdp}
SWIM_KINDS = {"batching": _v_batching, "embed": _v_embed,
              "position": _v_position, "addnorm": _v_addnorm,
              "ffn": _v_ffn, "residual": _v_residual,
              "pipeline": _v_pipeline, "seq": _v_seq,
              "gradacc": _v_gradacc, "comm": _v_comm}
PREC_KINDS = {"quant": _v_quant, "softmax": _v_softmax, "head": _v_head}
NODE_KINDS = {"gqa": _v_gqa, "heads": _v_heads}
PREFIX_KINDS = {"prefix": _v_prefix}
MATRIX_KINDS = {"flash": _v_flash}
VERIFY_KINDS = {"spec": _v_spec}


def _vis_token_bar(canvas, box, data, index, field):
    _kind(data, KV_KINDS, "kv", field)(canvas, box, data, index, field)


def _vis_page_bars(canvas, box, data, index, field):
    _kind(data, PAGE_KINDS, "paged", field)(canvas, box, data, index, field)


def _vis_matrix_tiles(canvas, box, data, index, field):
    _kind(data, MATRIX_KINDS, "flash", field)(canvas, box, data, index, field)


def _vis_verify_dots(canvas, box, data, index, field):
    _kind(data, VERIFY_KINDS, "spec", field)(canvas, box, data, index, field)


def _vis_swimlane(canvas, box, data, index, field):
    _kind(data, SWIM_KINDS, "batching", field)(canvas, box, data, index, field)


def _vis_precision_cols(canvas, box, data, index, field):
    _kind(data, PREC_KINDS, "quant", field)(canvas, box, data, index, field)


def _vis_node_fan(canvas, box, data, index, field):
    _kind(data, NODE_KINDS, "gqa", field)(canvas, box, data, index, field)


def _vis_prefix_stack(canvas, box, data, index, field):
    _kind(data, PREFIX_KINDS, "prefix", field)(canvas, box, data, index, field)


VISUALS = {
    "token_bar": _vis_token_bar,
    "page_bars": _vis_page_bars,
    "matrix_tiles": _vis_matrix_tiles,
    "verify_dots": _vis_verify_dots,
    "swimlane": _vis_swimlane,
    "precision_cols": _vis_precision_cols,
    "node_fan": _vis_node_fan,
    "prefix_stack": _vis_prefix_stack,
}


# --- cards and document ----------------------------------------------------

def _draw_card(canvas, box, card: Mapping, index: int) -> None:
    theme = canvas.theme
    path = "cards[%d]" % index

    no = _as_string(validate.require(card, "no", template=NAME, path=path),
                    _field(path, "no"), "no")
    if not re.fullmatch(r"\d{2}", no):
        raise layout.LayoutError("no must be a two-digit string",
                                 field=_field(path, "no"))
    title = _as_string(
        validate.require(card, "title", template=NAME, path=path),
        _field(path, "title"), "title")
    en = _as_string(validate.require(card, "en", template=NAME, path=path),
                    _field(path, "en"), "en")
    tag = _as_string(validate.require(card, "tag", template=NAME, path=path),
                     _field(path, "tag"), "tag")
    visual = _as_string(
        validate.require(card, "visual", template=NAME, path=path),
        _field(path, "visual"), "visual")

    canvas.badge(box.x + PAD_X, box.y + 16, no, role="label", size=20, h=28,
                 field=_field(path, "no"))

    tag_line = layout.fit_one(tag, 100, 20, field=_field(path, "tag"))
    canvas.text(box.x + 306, box.y + 40, tag_line, 20, fill=theme.soft,
                role="label", anchor="end", field=_field(path, "tag"))

    title_line = layout.fit_one(title, INNER_W, 30,
                                field=_field(path, "title"))
    canvas.text(box.x + PAD_X, box.y + 82, title_line, 30, fill=theme.ink,
                role="title", field=_field(path, "title"))

    en_line = layout.fit_one(en, INNER_W, 20, field=_field(path, "en"))
    canvas.text(box.x + PAD_X, box.y + 106, en_line, 20, fill=theme.soft,
                role="label", field=_field(path, "en"))

    builder = VISUALS.get(visual)
    if builder is None:
        raise layout.LayoutError(
            "unknown visual %r; available %s"
            % (visual, ", ".join(sorted(VISUALS))),
            field=_field(path, "visual"))
    vdata = card.get("visual_data")
    if vdata is None:
        vdata = {}
    elif not isinstance(vdata, Mapping):
        raise layout.LayoutError("visual_data must be an object",
                                 field=_field(path, "visual_data"))
    builder(canvas, box, vdata, index, _field(path, "visual"))

    rows = validate.check_lines(
        validate.require(card, "takeaway", template=NAME, path=path),
        INNER_W, 27, 2, template=NAME, field="%s.takeaway" % path)
    canvas.lines(box.x + PAD_X, box.y + TAKEAWAY_TOP, rows, 27,
                 fill=theme.ink, role="body", step=TAKEAWAY_STEP,
                 field=_field(path, "takeaway"))


def build(data, canvas=None):
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    if not isinstance(data, Mapping):
        raise layout.LayoutError("content must be a JSON object", field=NAME)

    kicker = _as_string(
        validate.require(data, "kicker", template=NAME), _field("kicker"),
        "kicker")
    title = _as_string(
        validate.require(data, "title", template=NAME), _field("title"),
        "title")
    subtitle = _as_string(
        validate.require(data, "subtitle", template=NAME), _field("subtitle"),
        "subtitle")
    cards = validate.require_list(data, "cards", template=NAME,
                                  count=CARD_COUNT)
    note = ("示例数据 · 非实测" if bool(data.get("sample_data", False))
            else "循环高亮 · 每格 3 秒")

    canvas.header(kicker, title, subtitle, deco="%02d" % CARD_COUNT,
                  title_size=40)
    boxes = layout.grid(GRID_X, GRID_Y, COLUMNS, ROWS, CARD_W, CARD_H,
                        gx=CARD_GX, gy=CARD_GY)
    canvas.frame(boxes, dur=FRAME_DUR)
    for index, card in enumerate(cards):
        if not isinstance(card, Mapping):
            raise layout.LayoutError("card must be an object",
                                     field=_field("cards[%d]" % index))
        canvas.card(boxes[index], name=_field("cards[%d].card" % index))
        _draw_card(canvas, boxes[index], card, index)

    canvas.footer(y=FOOTER_Y, note=note, dots=CARD_COUNT, dot_dur=FRAME_DUR)
    canvas.expect(cards=CARD_COUNT, slots=CARD_COUNT, dots=CARD_COUNT)
    return canvas.finish(title=title)