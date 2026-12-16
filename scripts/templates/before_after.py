#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""before_after · 前后对比

Left/right columns over four rows.  Each row carries an indicator name, a
delta, the two values with their bars and one arrow pointing from the left
column to the right one.  A 24-second highlight box walks the rows, the
matching arrow brightens in the same slot, and every row has one click layer
that opens a dark panel with that row's note.  The verdict block is a dark
non-card shell; the underline grows once per loop.

V2 motion: rows 1 and 2 carry a small loss-curve panel in each column half.
Each panel first lays down a static low-opacity copy of both curves, so the
left/right difference, the fork and the pulled-back tail are readable at t=0.
The active row then draws bright curves over that guide with stroke-dashoffset
inside its own 6s slot, so nothing animates page-wide at once.  Row 1 draws the
training and validation curves falling together; row 2 lets the left validation
curve fork upward (with a pulsing fork marker) while the right one is pulled
back under a soft regularization mask and a downward arrow.

All template text uses absolute page coordinates through
``Canvas.text/lines/badge``.  Only the click panel body uses local (0,0)
coordinates, which is what ``Canvas.click`` expects.
"""

from __future__ import annotations

import math
from typing import Mapping, Sequence

from svgkit import layout, primitives, render, validate

TITLE = "前后对比"
CANVAS = (750, 1100)
CLICK = 4
NAME = "before_after"

PAGE_W = 750.0
PAGE_H = 1100.0
SAFE_X = 36.0
COL_R = 414.0
ROW_W = 678.0
ROW_H = 132.0
ROW_GAP = 16.0
ROW_Y = 226.0
VERDICT_Y = 830.0
VERDICT_H = 150.0
N_ROWS = 4
FRAME_DUR = 24.0
FOOTER_Y = 1012.0

# mini loss panels: the two "误差" rows get a 156x46 sparkline in each column
CHART_W = 156.0
CHART_H = 46.0
CHART_OFF_Y = 40.0
CHART_LX = SAFE_X + 100.0
CHART_RX = COL_R + 72.0

# Normalised curve samples: t = 0..1 across the panel, v = loss (1 high).
EARLY_TRAIN = ((0.0, 0.88), (0.18, 0.68), (0.38, 0.48), (0.60, 0.33),
               (0.80, 0.23), (1.0, 0.17))
EARLY_VAL_L = ((0.0, 0.90), (0.18, 0.69), (0.38, 0.50), (0.60, 0.36),
               (0.80, 0.28), (1.0, 0.24))
EARLY_VAL_R = ((0.0, 0.90), (0.18, 0.70), (0.38, 0.50), (0.60, 0.35),
               (0.80, 0.27), (1.0, 0.22))
LATE_TRAIN = ((0.0, 0.82), (0.18, 0.56), (0.38, 0.38), (0.60, 0.25),
              (0.80, 0.17), (1.0, 0.12))
LATE_VAL_L = ((0.0, 0.84), (0.18, 0.57), (0.38, 0.40), (0.58, 0.31),
              (0.72, 0.36), (0.86, 0.53), (1.0, 0.74))
LATE_VAL_R = ((0.0, 0.84), (0.18, 0.57), (0.38, 0.39), (0.60, 0.27),
              (0.80, 0.20), (1.0, 0.17))

# Row 2 rhythms: this slot runs 6.0 -> 12.0, the halo starts leaving at 10.9.
L_DRAW = (6.3, 9.8)
L_FORK = (8.1, 9.8)
R_TRAIN = (6.3, 8.8)
R_MASK = (8.6, 9.2)
R_ARROW = (8.8, 9.4)
R_FIX = (8.9, 10.7)
# Row 1 rhythms: slot 0.0 -> 6.0, halo starts leaving at 4.9.
E_TRAIN = (0.5, 4.1)
E_VAL = (0.7, 4.6)


# --- local helpers (no engine changes) -------------------------------------

def _field(path: str) -> str:
    path = str(path).strip(".")
    return "%s.%s" % (NAME, path) if path else NAME


def _mapping(value: object, field: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise layout.LayoutError(
            "expected a JSON object, got %s" % type(value).__name__, field=field)
    return value


def _unit(value: object, field: str) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        raise layout.LayoutError(
            "expected a number within 0..1, got %r" % (value,), field=field)
    if not math.isfinite(out) or not (0.0 <= out <= 1.0):
        raise layout.LayoutError(
            "expected a finite number within 0..1, got %r" % (value,),
            field=field, measured=out if math.isfinite(out) else None,
            budget=1.0)
    return out


def _bar(x: float, y: float, w: float, h: float, ratio: float,
         color: str, track: str) -> str:
    """Track plus a solid fill whose length is ``ratio`` of the track."""
    rx = min(4.0, float(h) / 2.0)
    parts = [primitives.rect(x, y, w, h, fill=track, rx=rx)]
    fill_w = float(w) * float(ratio)
    if fill_w > 0.5:
        parts.append(primitives.rect(x, y, fill_w, h, fill=color,
                                     rx=min(rx, fill_w / 2.0)))
    return "\n".join(parts)


def _keyframes(pairs: Sequence[tuple[float, float]]) -> tuple[str, str]:
    """Absolute-time (second, value) pairs -> values/keyTimes over the loop."""
    merged: list[tuple[float, float]] = []
    for t, v in pairs:
        t = min(FRAME_DUR, max(0.0, float(t)))
        if merged and t <= merged[-1][0] + 1e-9:
            merged[-1] = (merged[-1][0], float(v))
        else:
            merged.append((t, float(v)))
    if len(merged) < 2:
        raise ValueError("need at least two keyframes")
    if merged[0][0] > 1e-9 or merged[-1][0] < FRAME_DUR - 1e-9:
        raise ValueError("keyframes must cover the whole loop")
    values = ";".join(primitives.num(v) for _, v in merged)
    keys = ";".join("%.6f" % (t / FRAME_DUR) for t, _ in merged)
    return values, keys


def _opacity_anim(pairs: Sequence[tuple[float, float]]) -> str:
    values, keys = _keyframes(pairs)
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite"/>'
            % (values, keys, primitives.num(FRAME_DUR)))


def _scale_anim(pairs: Sequence[tuple[float, float]]) -> str:
    values, keys = _keyframes(pairs)
    return ('<animateTransform attributeName="transform" type="scale" '
            'values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
            % (values, keys, primitives.num(FRAME_DUR)))


def _bezier(p0: tuple[float, float], c1: tuple[float, float],
            c2: tuple[float, float], p1: tuple[float, float],
            t: float) -> tuple[float, float]:
    u = 1.0 - t
    x = (u ** 3 * p0[0] + 3 * u * u * t * c1[0]
         + 3 * u * t * t * c2[0] + t ** 3 * p1[0])
    y = (u ** 3 * p0[1] + 3 * u * u * t * c1[1]
         + 3 * u * t * t * c2[1] + t ** 3 * p1[1])
    return x, y


def _smooth_path(points: Sequence[tuple[float, float]]) -> tuple[str, float]:
    """Catmull-Rom path through the points plus its sampled arc length."""
    pts = [(float(x), float(y)) for x, y in points]
    if len(pts) < 2:
        raise ValueError("a curve needs at least two points")
    parts = ["M%s %s" % (primitives.num(pts[0][0]),
                         primitives.num(pts[0][1]))]
    total = 0.0
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0,
              p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0,
              p2[1] - (p3[1] - p1[1]) / 6.0)
        parts.append("C%s %s %s %s %s %s" % (
            primitives.num(c1[0]), primitives.num(c1[1]),
            primitives.num(c2[0]), primitives.num(c2[1]),
            primitives.num(p2[0]), primitives.num(p2[1])))
        prev = p1
        for step in range(1, 25):
            q = _bezier(p1, c1, c2, p2, step / 24.0)
            total += math.hypot(q[0] - prev[0], q[1] - prev[1])
            prev = q
    return " ".join(parts), total


def _plot_rect(x: float, y: float, w: float, h: float) -> tuple[float, ...]:
    return x + 6.0, y + 4.0, w - 12.0, h - 8.0


def _plot_points(x: float, y: float, w: float, h: float,
                 norm: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    px, py, pw, ph = _plot_rect(x, y, w, h)
    return [(px + float(t) * pw, py + (1.0 - float(v)) * ph) for t, v in norm]


def _chart_shell(x: float, y: float, w: float, h: float,
                 theme: render.Theme) -> str:
    px, py, pw, ph = _plot_rect(x, y, w, h)
    panel = primitives.rect(x, y, w, h, fill=primitives.tint(theme.bg, 0.35),
                            stroke=theme.line, sw=1, rx=7)
    bottom = primitives.line(px, py + ph, px + pw, py + ph,
                             stroke=theme.line, w=1.2)
    left = primitives.line(px, py, px, py + ph, stroke=theme.line, w=1.2)
    return "\n".join((panel, bottom, left))


def _chart_curve(points: Sequence[tuple[float, float]], color: str, *,
                 start: float, end: float, sw: float = 2.4) -> str:
    d, length = _smooth_path(points)
    # The dash period is longer than the path, so the parked offset can sit
    # two units inside the gap and hide the whole path (a round cap at the
    # exact dash/gap boundary would leave a stray dot).
    dash = length + 12.0
    hidden = dash + 2.0
    anim = primitives.anim_dash(hidden, start=start, end=end, dur=FRAME_DUR)
    return primitives.path(d, fill="none", stroke=color, sw=sw, cap="round",
                           join="round", dash=primitives.num(dash),
                           offset=primitives.num(hidden), anim=anim)


def _base_curve(points: Sequence[tuple[float, float]], color: str, *,
                opacity: float = 0.45, sw: float = 2.0) -> str:
    """Static low-opacity guide so the mechanism is legible before its slot."""
    d, _ = _smooth_path(points)
    return primitives.path(d, fill="none", stroke=color, sw=sw, cap="round",
                           join="round", opacity=opacity)


def _ghost_curve(points: Sequence[tuple[float, float]], color: str) -> str:
    d, _ = _smooth_path(points)
    return primitives.path(d, fill="none", stroke=color, sw=2.0, cap="round",
                           join="round", dash="4 4", opacity=0.50)


def _row_spec(raw: object, index: int) -> dict:
    """Validate one row of the JSON before any markup is emitted."""
    base = "rows[%d]" % index
    row = _mapping(raw, _field(base))

    def need(key: str) -> object:
        return validate.require(row, key, template=NAME, path=base)

    label = layout.fit_one(str(need("label")), 180, 20,
                           field=_field(base + ".label"))
    delta = layout.fit_one(str(need("delta")), 140, 20,
                           field=_field(base + ".delta"))
    left_text = layout.fit_one(str(need("left")), 240, 27,
                               field=_field(base + ".left"))
    right_text = layout.fit_one(str(need("right")), 240, 27,
                                field=_field(base + ".right"))
    note = validate.check_lines(need("note"), 630, 27, 2,
                                template=NAME, field=base + ".note")
    return {
        "label": label,
        "delta": delta,
        "left": left_text,
        "right": right_text,
        "note": note,
        "lv": _unit(need("lv"), _field(base + ".lv")),
        "rv": _unit(need("rv"), _field(base + ".rv")),
        # panel header pieces are checked against their own boxes so the
        # dark panel can never collide with the note lines below it
        "panel_kicker": layout.fit_one("结论 · " + label, 240, 18,
                                       field=_field(base + ".label")),
        "panel_compare": layout.fit_one("%s → %s" % (left_text, right_text),
                                        380, 18, field=_field(base + ".right")),
    }


# --- build ------------------------------------------------------------------

def build(data: dict, canvas=None) -> str:
    canvas = canvas or render.Canvas(int(CANVAS[0]), int(CANVAS[1]), name=NAME)
    theme = canvas.theme

    kicker = str(validate.require(data, "kicker", template=NAME))
    title = str(validate.require(data, "title", template=NAME))
    subtitle = str(validate.require(data, "subtitle", template=NAME))
    sample = data.get("sample_data") is True

    left = _mapping(validate.require(data, "left", template=NAME),
                    _field("left"))
    right = _mapping(validate.require(data, "right", template=NAME),
                     _field("right"))
    left_title = layout.fit_one(
        str(validate.require(left, "title", template=NAME, path="left")),
        200, 30, field=_field("left.title"))
    left_sub = str(validate.require(left, "sub", template=NAME, path="left"))
    right_title = layout.fit_one(
        str(validate.require(right, "title", template=NAME, path="right")),
        200, 30, field=_field("right.title"))
    right_sub = str(validate.require(right, "sub", template=NAME, path="right"))

    rows = [_row_spec(raw, i) for i, raw in enumerate(
        validate.require_list(data, "rows", template=NAME, count=N_ROWS))]

    verdict = _mapping(validate.require(data, "verdict", template=NAME),
                       _field("verdict"))
    verdict_head = layout.fit_one(
        str(validate.require(verdict, "head", template=NAME, path="verdict")),
        598, 20, spacing=2, field=_field("verdict.head"))
    verdict_body = validate.check_lines(
        validate.require(verdict, "body", template=NAME, path="verdict"),
        598, 27, 2, template=NAME, field="verdict.body")

    canvas.header(kicker, title, subtitle, deco="04")

    # -- column headers: filled pill + short caption ----------------------
    pill_y = 174.0
    left_pill = canvas.badge(SAFE_X, pill_y, left_title, role="title", size=30,
                             field="left.title", h=44, pad=18,
                             fill=theme.color("red"), ink="#FFFFFF")
    left_sub_line = layout.fit_one(
        left_sub, COL_R - 12 - (SAFE_X + left_pill + 14), 22,
        field=_field("left.sub"))
    canvas.text(SAFE_X + left_pill + 14, pill_y + 30, left_sub_line, 22,
                role="label", fill=theme.muted, weight=600, field="left.sub")

    right_pill = canvas.badge(COL_R, pill_y, right_title, role="title", size=30,
                              field="right.title", h=44, pad=18,
                              fill=theme.color("green"), ink="#FFFFFF")
    right_sub_line = layout.fit_one(
        right_sub, PAGE_W - SAFE_X - (COL_R + right_pill + 14), 22,
        field=_field("right.sub"))
    canvas.text(COL_R + right_pill + 14, pill_y + 30, right_sub_line, 22,
                role="label", fill=theme.muted, weight=600, field="right.sub")

    # -- rows --------------------------------------------------------------
    boxes = [layout.Box(SAFE_X, ROW_Y + i * (ROW_H + ROW_GAP), ROW_W, ROW_H)
             for i in range(N_ROWS)]
    for i, box in enumerate(boxes):
        layout.assert_inside(box, PAGE_W, PAGE_H, left=SAFE_X, right=SAFE_X,
                             top=30, bottom=30, field=_field("rows[%d]" % i))

    # highlight halo sits under the cards; 4 equal rows drive slots=4
    canvas.frame(boxes, dur=FRAME_DUR, hold_ratio=0.82, inset=6)

    for i, (box, row) in enumerate(zip(boxes, rows)):
        canvas.card(box, name=_field("row%02d" % (i + 1)))
        canvas.text(box.x + 16, box.y + 32, row["label"], 20,
                    role="label", fill=theme.ink, weight=700,
                    field="rows[%d].label" % i)
        canvas.text(box.x + 662, box.y + 32, row["delta"], 20,
                    role="label", fill=theme.accent_text, weight=600,
                    anchor="end", field="rows[%d].delta" % i)
        canvas.text(box.x + 16, box.y + 78, row["left"], 27,
                    role="body", fill=theme.ink, weight=700,
                    field="rows[%d].left" % i)
        canvas.text(box.x + 380, box.y + 78, row["right"], 27,
                    role="body", fill=theme.ink, weight=700,
                    field="rows[%d].right" % i)
        canvas.add(_bar(box.x + 16, box.y + 94, 240, 8, row["lv"],
                        theme.color("red"), theme.hair))
        canvas.add(_bar(box.x + 380, box.y + 94, 240, 8, row["rv"],
                        theme.color("green"), theme.hair))
        canvas.add(primitives.group(
            primitives.arrow(box.x + 300, box.y + 64, box.x + 368, box.y + 64,
                             color=theme.accent, w=2.5, head=10),
            anim=primitives.anim_opacity(i, N_ROWS, FRAME_DUR,
                                         active=1.0, idle=0.35)))

    # -- loss-curve mechanism panels (rows 1 and 2) ------------------------
    slate = theme.color("slate")
    red = theme.color("red")
    green = theme.color("green")
    ghost_red = primitives.tint(red, 0.58)
    mask_red = primitives.tint(red, 0.66)

    # Row 1: early training, both curves fall together in either column.
    y0 = boxes[0].y + CHART_OFF_Y
    for x, val, col in ((CHART_LX, EARLY_VAL_L, red),
                        (CHART_RX, EARLY_VAL_R, green)):
        train = _plot_points(x, y0, CHART_W, CHART_H, EARLY_TRAIN)
        valid = _plot_points(x, y0, CHART_W, CHART_H, val)
        canvas.add("\n".join([
            _chart_shell(x, y0, CHART_W, CHART_H, theme),
            _base_curve(train, slate, opacity=0.44),
            _base_curve(valid, col, opacity=0.48),
            _chart_curve(train, slate, start=E_TRAIN[0], end=E_TRAIN[1]),
            _chart_curve(valid, col, start=E_VAL[0], end=E_VAL[1], sw=2.1),
        ]))

    # Row 2 left: validation forks upward; a marker pulses at the bend.
    y1 = boxes[1].y + CHART_OFF_Y
    train = _plot_points(CHART_LX, y1, CHART_W, CHART_H, LATE_TRAIN)
    valid = _plot_points(CHART_LX, y1, CHART_W, CHART_H, LATE_VAL_L)
    fork = _plot_points(CHART_LX, y1, CHART_W, CHART_H,
                        ((0.58, 0.31),))[0]
    fork_pulse = primitives.group(
        primitives.group(
            primitives.circle(0, 0, 5, fill="none", stroke=red, sw=2),
            anim=_scale_anim([(0.0, 1.0), (L_FORK[0], 1.0),
                              (L_FORK[0] + 0.4, 1.8), (L_FORK[1], 2.7),
                              (L_FORK[1] + 0.2, 1.0), (FRAME_DUR, 1.0)]),
        ),
        transform="translate(%s %s)" % (primitives.num(fork[0]),
                                         primitives.num(fork[1])),
        opacity=0.0,
        anim=_opacity_anim([(0.0, 0.0), (L_FORK[0], 0.0),
                            (L_FORK[0] + 0.35, 0.8), (L_FORK[0] + 1.1, 0.3),
                            (L_FORK[1], 0.0), (FRAME_DUR, 0.0)]),
    )
    canvas.add("\n".join([
        _chart_shell(CHART_LX, y1, CHART_W, CHART_H, theme),
        _base_curve(train, slate, opacity=0.44),
        _base_curve(valid, red, opacity=0.48),
        _chart_curve(train, slate, start=L_DRAW[0], end=L_DRAW[1] - 0.5),
        _chart_curve(valid, red, start=L_DRAW[0] + 0.1, end=L_DRAW[1], sw=2.2),
        fork_pulse,
    ]))

    # Row 2 right: ghost overfit tail, soft mask, pulled-back curve + arrow.
    px, py, pw, ph = _plot_rect(CHART_RX, y1, CHART_W, CHART_H)
    train = _plot_points(CHART_RX, y1, CHART_W, CHART_H, LATE_TRAIN)
    ghost = _plot_points(CHART_RX, y1, CHART_W, CHART_H, LATE_VAL_L)
    fixed = _plot_points(CHART_RX, y1, CHART_W, CHART_H, LATE_VAL_R)
    mask_x = px + 0.56 * pw
    mask_w = px + pw - mask_x
    mask = primitives.rect(mask_x, py, mask_w, 0.58 * ph, fill=mask_red, rx=4,
                           opacity=0.0,
                           anim=_opacity_anim([(0.0, 0.0), (R_MASK[0], 0.0),
                                               (R_MASK[1], 0.62),
                                               (FRAME_DUR, 0.62)]))
    ax = px + 0.90 * pw
    ay1 = py + (1.0 - 0.78) * ph
    ay2 = py + (1.0 - 0.10) * ph
    pull = primitives.group(
        primitives.arrow(ax, ay1, ax, ay2, color=green, w=2.0, head=6),
        opacity=0.0,
        anim=_opacity_anim([(0.0, 0.0), (R_ARROW[0], 0.0),
                            (R_ARROW[1], 1.0), (FRAME_DUR, 1.0)]),
    )
    canvas.add("\n".join([
        _chart_shell(CHART_RX, y1, CHART_W, CHART_H, theme),
        _ghost_curve(ghost, ghost_red),
        _base_curve(train, slate, opacity=0.44),
        _base_curve(fixed, green, opacity=0.48),
        _chart_curve(train, slate, start=R_TRAIN[0], end=R_TRAIN[1]),
        mask,
        _chart_curve(fixed, green, start=R_FIX[0], end=R_FIX[1], sw=2.2),
        pull,
    ]))

    # -- verdict (dark shell, not a card, not clickable) -------------------
    verdict_box = layout.Box(SAFE_X, VERDICT_Y, ROW_W, VERDICT_H)
    layout.assert_inside(verdict_box, PAGE_W, PAGE_H,
                         left=SAFE_X, right=SAFE_X, top=30, bottom=30,
                         field=_field("verdict"))
    canvas.add(layout.card_shell(verdict_box, theme, fill=theme.dark,
                                 stroke=theme.dark),
               box=verdict_box, name=_field("verdict"), card=False)
    canvas.text(76, VERDICT_Y + 40, verdict_head, 20, role="label",
                fill=theme.cream, weight=700, spacing=2,
                field="verdict.head")
    canvas.lines(76, VERDICT_Y + 80, verdict_body, 27, role="body",
                 fill=theme.cream, step=30, field="verdict.body")
    # stroke-dashoffset growth: the path must carry dasharray/offset first
    canvas.add(primitives.path("M76 %s L196 %s" % (
        primitives.num(VERDICT_Y + 128), primitives.num(VERDICT_Y + 128)),
        stroke=theme.accent, sw=4, dash="120", offset=120,
        anim=primitives.anim_dash(120.0, start=FRAME_DUR - 1.0,
                                  end=FRAME_DUR - 0.2, dur=FRAME_DUR)))

    # -- one click layer per row (4 total) ---------------------------------
    for box, row in zip(boxes, rows):
        panel = "\n".join([
            primitives.text(24, 30, row["panel_kicker"], 18,
                            fill=theme.cream, role="annot", weight=700),
            primitives.text(654, 30, row["panel_compare"], 18,
                            fill=theme.cream, role="annot", weight=600,
                            anchor="end"),
            primitives.lines(24, 68, row["note"], 27,
                             fill=theme.cream, role="body", step=30),
        ])
        canvas.click(box, panel)

    # -- footer: 4 dots on the same 24s clock, note at the right ----------
    note = "点任意一行看结论" + (" · 示例数据" if sample else "")
    canvas.footer(y=FOOTER_Y, note=note, dots=N_ROWS, dot_dur=FRAME_DUR)
    canvas.expect(cards=N_ROWS, slots=N_ROWS, dots=N_ROWS, clickables=N_ROWS)
    return canvas.finish(title=title)