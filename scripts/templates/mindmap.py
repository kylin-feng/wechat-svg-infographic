#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""mindmap: one dark hub, six branches that grow in turn, click one for an example.

Geometry follows references/template-plan.md section 4.4.  Every visual is
drawn through the shared Canvas / primitives so the audit ledger stays
consistent.  The 24s loop is six 4s slots: slot i grows connector i, lights
ring i and brightens caption i, so connector, highlight and caption share one
clock (the plan text says 3s growth for the connectors but the engine's
caption/ring helpers are 4s slots; the engine wins).

V2 motion: a data dot leaves the hub with connector i and rides the same
arc-length fraction over the same [0.2s, 1.5s] cue; the connector uses its
real path length for stroke-dashoffset, so the dot sits exactly on the
growing tip.  The branch ring flashes when the dot lands.
"""

from __future__ import annotations

import math
from typing import List, Mapping, Optional

from svgkit import layout, primitives, render, validate
from svgkit.layout import Box, LayoutError

TITLE = "动态思维导图"
CANVAS = (750, 1080)
CLICK = 6
NAME = "mindmap"

DUR = 24.0
N = 6
SLOT = DUR / N

NODE_W, NODE_H = 228.0, 100.0
LEFT_X, RIGHT_X = 36.0, 486.0
ROWS = (185.0, 485.0, 785.0)
CENTER = Box(300.0, 480.0, 150.0, 110.0)
CX, CY = CENTER.cx, CENTER.cy

# Connector stroke: a muted warm grey from the reference visual, not a token.
CONNECTOR = "#B9AE9B"
CENTER_PULSE_DUR = DUR
DOT_R = 4.6
MOVE_START = 0.2
MOVE_END = 1.5


# -- content helpers --------------------------------------------------------

def _required(data: Mapping[str, object], key: str, path: str = "") -> object:
    return validate.require(data, key, template=NAME, path=path)


def _one_line(value: object, box_w: float, size: float, *, field: str) -> str:
    return layout.fit_one(str(value), box_w, size, field=field)


def _example_rows(value: object, *, field: str) -> List[str]:
    rows = validate.check_lines(value, 192.0, 20, 2, template=NAME,
                                field=field)
    if not rows:
        raise LayoutError("example must not be empty", field=field)
    return rows


def _branch_pos(i: int) -> tuple:
    return (LEFT_X if i % 2 == 0 else RIGHT_X), ROWS[i // 2]


def _keyframes(pairs: List[tuple]) -> tuple:
    """Absolute-time (second, value) pairs -> values/keyTimes over one loop."""
    merged: List[tuple] = []
    for t, v in pairs:
        t = min(DUR, max(0.0, float(t)))
        if merged and t <= merged[-1][0] + 1e-9:
            merged[-1] = (merged[-1][0], float(v))
        else:
            merged.append((t, float(v)))
    if len(merged) < 2:
        raise ValueError("need at least two keyframes")
    values = ";".join(primitives.num(v) for _, v in merged)
    keys = ";".join("%.6f" % (t / DUR) for t, _ in merged)
    return values, keys


def _opacity_anim(pairs: List[tuple]) -> str:
    values, keys = _keyframes(pairs)
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite"/>'
            % (values, keys, primitives.num(DUR)))


def _cubic_point(p0: tuple, c1: tuple, c2: tuple, p1: tuple,
                 t: float) -> tuple:
    u = 1.0 - t
    return (
        u ** 3 * p0[0] + 3 * u * u * t * c1[0]
        + 3 * u * t * t * c2[0] + t ** 3 * p1[0],
        u ** 3 * p0[1] + 3 * u * u * t * c1[1]
        + 3 * u * t * t * c2[1] + t ** 3 * p1[1],
    )


def _connector_geom(i: int) -> dict:
    """Cubic connector from the hub edge to branch i, with its arclength."""
    bx, by = _branch_pos(i)
    left = i % 2 == 0
    ey = by + NODE_H / 2
    sx = CENTER.x if left else CENTER.right
    ex = bx + NODE_W if left else bx
    ctrl = 282.0 if left else 468.0
    if abs(ey - CY) < 0.1:
        d = "M%s %s L%s %s" % (primitives.num(sx), primitives.num(CY),
                               primitives.num(ex), primitives.num(ey))
        cubic = None
        pts = [(sx, CY), (ex, ey)]
    else:
        cubic = ((sx, CY), (ctrl, CY), (ctrl, ey), (ex, ey))
        d = ("M%s %s C%s %s %s %s %s %s"
             % (primitives.num(sx), primitives.num(CY),
                primitives.num(ctrl), primitives.num(CY),
                primitives.num(ctrl), primitives.num(ey),
                primitives.num(ex), primitives.num(ey)))
        pts = [_cubic_point(*cubic, t=k / 96.0) for k in range(97)]
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return {
        "d": d,
        "cubic": cubic,
        "pts": pts,
        "cum": cum,
        "length": cum[-1],
        "start": (sx, CY),
        "end": (ex, ey),
    }


def _trace_offsets(geom: dict, count: int = 13) -> List[tuple]:
    """Offsets from the start point at equal arclength fractions."""
    pts, cum, total = geom["pts"], geom["cum"], geom["length"]
    sx, sy = geom["start"]
    out: List[tuple] = []
    for k in range(count):
        target = total * k / (count - 1)
        idx = 1
        while idx < len(cum) - 1 and cum[idx] < target:
            idx += 1
        lo, hi = cum[idx - 1], cum[idx]
        span = hi - lo
        f = 0.0 if span <= 0 else (target - lo) / span
        x = pts[idx - 1][0] + (pts[idx][0] - pts[idx - 1][0]) * f
        y = pts[idx - 1][1] + (pts[idx][1] - pts[idx - 1][1]) * f
        out.append((x - sx, y - sy))
    return out


def _connector(geom: dict, i: int) -> str:
    """The connector grows in its 4s slot; exact length keeps the tip synced."""
    length = geom["length"]
    start = i * SLOT + MOVE_START
    end = i * SLOT + MOVE_END
    anim = primitives.anim_dash(length, start=start, end=end, dur=DUR)
    # A faint full-length underlay keeps the map readable at t=0 while the
    # dashed overlay above it traces the same curve over its 4s slot.
    under = primitives.path(geom["d"], fill="none", stroke=CONNECTOR, sw=2.5,
                            cap="round", opacity=0.32)
    grow = primitives.path(geom["d"], fill="none", stroke=CONNECTOR, sw=2.5,
                           cap="round", dash=primitives.num(length),
                           offset=primitives.num(length), anim=anim)
    return under + "\n" + grow


def _data_dot(geom: dict, i: int, theme: render.Theme) -> str:
    """One packet leaves the hub with the line and rests at the branch edge."""
    start = i * SLOT + MOVE_START
    end = i * SLOT + MOVE_END
    tend = (i + 1) * SLOT
    offsets = _trace_offsets(geom)
    # keyTimes must cover the whole 24s loop: hold at the hub, ride the line,
    # then hold at the branch.  The opacity gate hides both holds.
    move_offsets = [offsets[0]] + offsets + [offsets[-1]]
    move_times = [0.0] + [
        (start + (end - start) * k / (len(offsets) - 1)) / DUR
        for k in range(len(offsets))
    ] + [1.0]
    move = primitives.anim_translate(move_offsets, move_times, DUR)
    fade_in = max(0.0, start - 0.3)
    fade = _opacity_anim([
        (0.0, 0.0), (fade_in, 0.0), (start, 1.0),
        (end, 1.0), (tend - 0.5, 1.0), (tend, 0.0), (DUR, 0.0),
    ])
    return primitives.circle(geom["start"][0], geom["start"][1], DOT_R,
                             fill=theme.accent, stroke="#FFFFFF", sw=1.2,
                             anim=fade + move)


def _center_shell(theme: render.Theme) -> str:
    """Shadow + dark hub + a breathing accent ring fixed on the hub centre."""
    shell = primitives.card(CENTER, theme, fill=theme.dark, stroke=theme.dark,
                            radius=22, shadow=4)
    pulse = "\n".join([
        '<g transform="translate(%s %s)">' % (primitives.num(CX), primitives.num(CY)),
        "<g>",
        primitives.anim_scale([1.0, 1.16, 1.0], [0.0, 0.5, 1.0], CENTER_PULSE_DUR),
        primitives.anim_pulse(CENTER_PULSE_DUR, low=0.45, high=0.0),
        ('<rect x="-85" y="-65" width="170" height="130" rx="26" fill="none" '
         'stroke="%s" stroke-width="2"/>' % theme.accent),
        "</g>",
        "</g>",
    ])
    return shell + "\n" + pulse


def _ring(box: Box, i: int, theme: render.Theme) -> str:
    """Active-branch ring that flashes when the data dot reaches the card."""
    inner = box.inset(1.0, 1.0, 1.0, 1.0)
    t0 = i * SLOT
    arrive = t0 + MOVE_END
    tend = (i + 1) * SLOT
    anim = _opacity_anim([
        (0.0, 0.0), (t0, 0.0), (t0 + 0.25, 0.12),
        (arrive - 0.25, 0.12), (arrive, 0.92), (arrive + 0.3, 1.0),
        (arrive + 0.75, 0.55), (tend - 0.12, 0.55), (tend, 0.0),
        (DUR, 0.0),
    ])
    return primitives.rect(inner.x, inner.y, inner.w, inner.h, fill="none",
                           stroke=theme.accent, sw=2.5, rx=17, opacity=0.0,
                           anim=anim)


def _click_body(rows: List[str], theme: render.Theme) -> str:
    parts = [
        primitives.rect(18, 18, 32, 3, fill=theme.accent, rx=1.5),
        primitives.text(18, 42, "例子", 18, fill=theme.cream, role="annot",
                        weight=600, spacing=2),
        primitives.text(18, 70, rows[0], 20, fill=theme.cream, role="label",
                        weight=400),
    ]
    if len(rows) > 1:
        parts.append(primitives.text(18, 92, rows[1], 20, fill=theme.cream,
                                     role="label", weight=400))
    return "\n".join(parts)


# -- build ------------------------------------------------------------------

def build(data: Mapping[str, object],
          canvas: Optional[render.Canvas] = None) -> str:
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    theme = canvas.theme

    kicker = str(_required(data, "kicker"))
    title = str(_required(data, "title"))
    subtitle = str(_required(data, "subtitle"))

    center = _required(data, "center")
    if not isinstance(center, Mapping):
        raise LayoutError("center must be an object",
                          field="%s.center" % NAME)
    c_title = _one_line(_required(center, "title", path="center"), 126, 34,
                        field="%s.center.title" % NAME)
    c_sub = _one_line(_required(center, "subtitle", path="center"), 108, 27,
                      field="%s.center.subtitle" % NAME)
    c_tag = _one_line(_required(center, "tag", path="center"), 126, 18,
                      field="%s.center.tag" % NAME)

    branches = validate.require_list(data, "branches", template=NAME, count=N)
    captions = validate.require_list(data, "captions", template=NAME, count=N)

    canvas.header(kicker, title, subtitle, deco="06", title_size=40)

    # A single hairline orbit from the old demo; decorative only.
    canvas.add(primitives.circle(CX, CY, 300, fill="none",
                                 stroke=theme.hair, sw=1))

    geoms = [_connector_geom(i) for i in range(N)]
    for i, geom in enumerate(geoms):
        canvas.add(_connector(geom, i))

    canvas.add(_center_shell(theme), box=CENTER, name="center", card=False)
    canvas.text(CX, CENTER.y + 38, c_title, 34, fill=theme.cream,
                role="title", field="%s.center.title" % NAME,
                weight=700, anchor="middle")
    canvas.text(CX, CENTER.y + 72, c_sub, 27, fill=theme.cream,
                role="body", field="%s.center.subtitle" % NAME,
                weight=500, anchor="middle")
    canvas.text(CX, CENTER.y + 98, c_tag, 18, fill=theme.cream,
                role="annot", field="%s.center.tag" % NAME,
                weight=500, anchor="middle")

    prepared = []
    for i, item in enumerate(branches):
        if not isinstance(item, Mapping):
            raise LayoutError("branch must be an object",
                              field="%s.branches[%d]" % (NAME, i))
        field = "branches[%d]" % i
        b_title = _one_line(_required(item, "title", path=field), 164, 30,
                            field="%s.%s.title" % (NAME, field))
        b_detail = _one_line(_required(item, "detail", path=field), 192, 27,
                             field="%s.%s.detail" % (NAME, field))
        b_example = _example_rows(_required(item, "example", path=field),
                                  field="%s.%s.example" % (NAME, field))
        prepared.append((b_title, b_detail, b_example))

    for i, (b_title, b_detail, b_example) in enumerate(prepared):
        bx, by = _branch_pos(i)
        box = Box(bx, by, NODE_W, NODE_H)
        field = "branches[%d]" % i
        canvas.card(box, name="%s.%s" % (NAME, field), radius=17, shadow=4)
        canvas.badge(box.x + 16, box.y + 16, "%02d" % (i + 1), role="label",
                     size=20, h=34, field="%s.%s.no" % (NAME, field))
        canvas.text(box.x + 64, box.y + 44, b_title, 30, fill=theme.ink,
                    role="title", field="%s.%s.title" % (NAME, field),
                    weight=600)
        canvas.text(box.x + 18, box.y + 80, b_detail, 27, fill=theme.muted,
                    role="body", field="%s.%s.detail" % (NAME, field),
                    weight=400)
        canvas.add(_ring(box, i, theme))
        canvas.click(box, _click_body(b_example, theme), radius=17)

    # Data packets ride on top of the cards so the arrival at the branch edge
    # stays visible; they share the connector's [start, end] growth window.
    for i, geom in enumerate(geoms):
        canvas.add(_data_dot(geom, i, theme))

    canvas.footer(y=932, captions=[str(c) for c in captions],
                  caption_dur=DUR, caption_label="当前讲解")
    canvas.expect(cards=N, captions=N, clickables=N)
    return canvas.finish(title=title)