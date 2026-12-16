#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""compare4: four method cards in a 2x2 grid.

Each card carries a coloured pill, a two-line formula, a three-tone legend,
a success rate with a growing bar, a 5x4 dot lattice, an optional student
trajectory, a mini success-rate line chart and one encoding note.  The 24 s
loop moves the highlight frame and the four footer dots; inside its own 6 s
window each card draws its trajectory edge by edge, walks a student token
along it, grows the success bar and draws the chart.  Cards outside their
window hold the base (static) state.
"""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, Tuple

from svgkit import layout, primitives, render, validate
from svgkit.layout import Box, LayoutError


TITLE = "四宫格方案对比"
CANVAS = (750, 1320)
CLICK = 0
NAME = "compare4"

W, H = CANVAS
CARD_W, CARD_H = 330.0, 510.0
CARD_X = (36.0, 384.0)
CARD_Y = (200.0, 728.0)
CARD_PAD = 18.0
INNER = 294.0
DUR = 24.0
SLOTS = 4
SLOT_SEC = DUR / SLOTS
TONES = ("ok", "fail", "flat")
LEGEND_GAP = 20.0


def _f(base: str, key: str = "") -> str:
    """Field path prefixed with the template name."""
    return "%s.%s%s" % (NAME, base, ("." + key if key else ""))


def _mapping(value: object, field: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise LayoutError("must be a JSON object", field=field)
    return value


def _series_color(theme: object, key: str, field: str) -> str:
    for name, value in theme.series:
        if name == key:
            return value
    names = ", ".join(name for name, _ in theme.series)
    raise LayoutError("unknown series colour %r; available: %s" % (key, names),
                      field=field)


def _tone_palette(theme: object) -> Dict[str, str]:
    return {
        "ok": theme.color("green"),
        "fail": theme.color("red"),
        "flat": theme.color("muted"),
    }


def _coords(value: object, *, field: str, cols: int, rows: int,
            label: str) -> List[Tuple[int, int]]:
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        raise LayoutError("%s must be a list of [col, row] pairs" % label,
                          field=field)
    out: List[Tuple[int, int]] = []
    for index, pair in enumerate(value):
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise LayoutError("%s[%d] must be [col, row]" % (label, index),
                              field=field)
        try:
            cf, rf = float(pair[0]), float(pair[1])
        except (TypeError, ValueError):
            raise LayoutError("%s[%d] must contain numbers" % (label, index),
                              field=field)
        c, r = int(cf), int(rf)
        if cf != c or rf != r:
            raise LayoutError("%s[%d] must use integer coordinates"
                              % (label, index), field=field)
        if not (0 <= c < cols and 0 <= r < rows):
            raise LayoutError("%s[%d] (%d,%d) outside %dx%d"
                              % (label, index, c, r, cols, rows),
                              field=field)
        out.append((c, r))
    if len(set(out)) != len(out):
        raise LayoutError("%s contains duplicate coordinates" % label,
                          field=field)
    return out


def _keytimes(times: List[float]) -> str:
    return ";".join("%.5f" % float(t) for t in times)


def _dash_anim(length: float, index: int, start: float, end: float) -> str:
    """Draw a stroke inside card ``index``'s window, then retract near its end."""
    dur = float(DUR)
    hold = index * SLOT_SEC + 5.58
    reset = hold + 0.12
    keys = _keytimes([0.0, start / dur, end / dur, hold / dur, reset / dur, 1.0])
    vals = ";".join(primitives.num(v) for v in
                    (length, length, 0.0, 0.0, length, length))
    return ('<animate attributeName="stroke-dashoffset" values="%s" '
            'keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
            % (vals, keys, primitives.num(dur)))


def _read_card(raw: object, index: int, theme: object) -> Dict[str, object]:
    """Validate one card and return a draw-ready model."""
    base = "cards[%d]" % index
    card = _mapping(raw, _f(base))

    label = str(validate.require(card, "label", template=NAME, path=base))
    label = layout.fit_one(label, INNER - 28.0, 20, field=_f(base, "label"))

    colour_key = str(validate.require(card, "color", template=NAME, path=base))
    colour = _series_color(theme, colour_key, _f(base, "color"))

    formula = validate.check_lines(
        validate.require(card, "formula", template=NAME, path=base),
        INNER, 27, 2, template=NAME, field=base + ".formula")

    legend_raw = validate.require_list(card, "legend", template=NAME,
                                       count=3, path=base)
    legend: List[Tuple[str, str]] = []
    used = 0.0
    for j, item in enumerate(legend_raw):
        item_base = "%s.legend[%d]" % (base, j)
        item = _mapping(item, _f(item_base))
        tone = str(validate.require(item, "k", template=NAME, path=item_base))
        if tone not in TONES:
            raise LayoutError("legend k must be one of ok/fail/flat, got %r"
                              % tone, field=_f(item_base, "k"))
        text = str(validate.require(item, "text", template=NAME, path=item_base))
        text = layout.fit_one(text, 88, 20, field=_f(item_base, "text"))
        used += 16.0 + primitives.measure(text, 20)
        if j < len(legend_raw) - 1:
            used += LEGEND_GAP
        legend.append((tone, text))
    if used > INNER + 1e-6:
        raise LayoutError("legend row is %spx wide > %spx"
                          % (primitives.num(used), primitives.num(INNER)),
                          field=_f(base, "legend"), measured=used, budget=INNER)

    raw_success = validate.require(card, "success", template=NAME, path=base)
    try:
        success_value = float(raw_success)
    except (TypeError, ValueError):
        raise LayoutError("success must be a number 0..100",
                          field=_f(base, "success"))
    if not 0 <= success_value <= 100:
        raise LayoutError("success must be within 0..100",
                          field=_f(base, "success"), measured=success_value,
                          budget=100)
    success = int(round(success_value))

    lattice = _mapping(validate.require(card, "lattice", template=NAME,
                                        path=base), _f(base, "lattice"))
    cols = int(lattice.get("cols", 5))
    rows = int(lattice.get("rows", 4))
    if (cols, rows) != (5, 4):
        raise LayoutError("lattice must be 5 x 4 (20 dots, 31 links)",
                          field=_f(base, "lattice"), measured=cols * rows,
                          budget=20)
    ok = _coords(lattice.get("ok"), field=_f(base, "lattice.ok"),
                 cols=cols, rows=rows, label="ok")
    fail = _coords(lattice.get("fail"), field=_f(base, "lattice.fail"),
                   cols=cols, rows=rows, label="fail")
    hot = _coords(lattice.get("hot"), field=_f(base, "lattice.hot"),
                  cols=cols, rows=rows, label="hot")
    conflict = set(ok) & set(fail)
    if conflict:
        c, r = sorted(conflict)[0]
        raise LayoutError("lattice point (%d,%d) is both ok and fail" % (c, r),
                          field=_f(base, "lattice"))

    tones: Dict[Tuple[int, int], str] = {}
    for pos in fail:
        tones[pos] = "fail"
    for pos in ok:
        tones[pos] = "ok"
    hot_set = set(hot)
    nodes = [
        {"c": c, "r": r, "tone": tones.get((c, r), "flat"),
         "hot": (c, r) in hot_set}
        for r in range(rows) for c in range(cols)
    ]
    links: List[Tuple[int, int, int, int, str]] = []
    for r in range(rows):
        for c in range(cols - 1):
            links.append((c, r, c + 1, r, tones.get((c, r), "flat")))
    for r in range(rows - 1):
        for c in range(cols):
            links.append((c, r, c, r + 1, tones.get((c, r), "flat")))

    trajectory = _coords(card.get("trajectory"),
                         field=_f(base, "trajectory"),
                         cols=cols, rows=rows, label="trajectory")
    if trajectory:
        if len(trajectory) < 2 or len(trajectory) > 8:
            raise LayoutError("trajectory needs 2..8 lattice points",
                              field=_f(base, "trajectory"),
                              measured=float(len(trajectory)), budget=8)
        for (c1, r1), (c2, r2) in zip(trajectory, trajectory[1:]):
            if abs(c1 - c2) + abs(r1 - r2) != 1:
                raise LayoutError(
                    "trajectory must move one lattice step per edge, got "
                    "(%d,%d)->(%d,%d)" % (c1, r1, c2, r2),
                    field=_f(base, "trajectory"))

    chart = _mapping(validate.require(card, "chart", template=NAME, path=base),
                     _f(base, "chart"))
    points_raw = validate.require_list(chart, "points", template=NAME,
                                       count=4, path=base + ".chart")
    points: List[float] = []
    for j, value in enumerate(points_raw):
        try:
            point = float(value)
        except (TypeError, ValueError):
            raise LayoutError("chart.points[%d] must be a number" % j,
                              field=_f(base, "chart.points"))
        if not 0 <= point <= 1:
            raise LayoutError("chart.points[%d] must be within 0..1" % j,
                              field=_f(base, "chart.points"),
                              measured=point, budget=1)
        points.append(point)
    try:
        xmax = float(chart.get("xmax", 60.0))
    except (TypeError, ValueError):
        raise LayoutError("chart.xmax must be a positive number",
                          field=_f(base, "chart.xmax"))
    if xmax <= 0:
        raise LayoutError("chart.xmax must be positive",
                          field=_f(base, "chart.xmax"), measured=xmax)
    try:
        ref = float(chart.get("ref", 1.0))
    except (TypeError, ValueError):
        raise LayoutError("chart.ref must be a number 0..1",
                          field=_f(base, "chart.ref"))
    if not 0 <= ref <= 1:
        raise LayoutError("chart.ref must be within 0..1",
                          field=_f(base, "chart.ref"), measured=ref, budget=1)

    note = str(validate.require(card, "note", template=NAME, path=base))
    note = layout.fit_one(note, INNER, 20, field=_f(base, "note"))

    return {
        "label": label,
        "colour": colour,
        "formula": formula,
        "legend": legend,
        "success": success,
        "nodes": nodes,
        "links": links,
        "trajectory": trajectory,
        "points": points,
        "xmax": xmax,
        "ref": ref,
        "note": note,
    }


def _lattice_xy(box: Box, cols: int, rows: int,
                c: int, r: int) -> Tuple[float, float]:
    return (box.x + (c + 0.5) * box.w / cols,
            box.y + (r + 0.5) * box.h / rows)


def _success_bar(x: float, y: float, w: float, h: float, ratio: float,
                 color: str, base_color: str, index: int,
                 track: str) -> str:
    """Static tinted base bar plus a bright overlay drawn in the card window."""
    ratio = max(0.0, min(1.0, float(ratio)))
    cy = float(y) + float(h) / 2
    track_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                  'stroke-width="%s" stroke-linecap="round"/>'
                  % (primitives.num(x), primitives.num(cy),
                     primitives.num(float(x) + float(w)), primitives.num(cy),
                     track, primitives.num(h)))
    target = float(w) * (1.0 - ratio)
    base_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                 'stroke-width="%s" stroke-linecap="round" '
                 'stroke-dasharray="%s" stroke-dashoffset="%s"/>'
                 % (primitives.num(x), primitives.num(cy),
                    primitives.num(float(x) + float(w)), primitives.num(cy),
                    base_color, primitives.num(max(2.0, h - 1.0)),
                    primitives.num(w), primitives.num(target)))
    start = index * SLOT_SEC + 0.30
    end = index * SLOT_SEC + 1.75
    hold = index * SLOT_SEC + 5.58
    reset = hold + 0.12
    keys = _keytimes([0.0, start / DUR, end / DUR, hold / DUR,
                      reset / DUR, 1.0])
    vals = ";".join(primitives.num(v) for v in
                    (w, w, target, target, w, w))
    fill_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                 'stroke-width="%s" stroke-linecap="round" '
                 'stroke-dasharray="%s" stroke-dashoffset="%s">'
                 '<animate attributeName="stroke-dashoffset" values="%s" '
                 'keyTimes="%s" dur="%ss" repeatCount="indefinite"/></line>'
                 % (primitives.num(x), primitives.num(cy),
                    primitives.num(float(x) + float(w)), primitives.num(cy),
                    color, primitives.num(h + 1.0), primitives.num(w),
                    primitives.num(w), vals, keys, primitives.num(DUR)))
    return track_line + "\n" + base_line + "\n" + fill_line


def _demo_trajectory(canvas: render.Canvas, box: Box, card: Mapping,
                     index: int) -> None:
    """Draw the student path edge by edge, then walk a token along it."""
    points = card["trajectory"]
    if not points:
        return
    theme = canvas.theme
    lattice_box = Box(box.x + CARD_PAD, box.y + 206, INNER, 150)
    pts = [_lattice_xy(lattice_box, 5, 4, c, r) for c, r in points]
    parts: List[str] = []
    d = "M%s %s" % (primitives.num(pts[0][0]), primitives.num(pts[0][1]))
    length = 0.0
    for k in range(len(pts) - 1):
        x1, y1 = pts[k]
        x2, y2 = pts[k + 1]
        d += " L%s %s" % (primitives.num(x2), primitives.num(y2))
        length += math.hypot(x2 - x1, y2 - y1)
    length = math.ceil(length) + 1
    edges = len(pts) - 1
    start = index * SLOT_SEC + 0.55
    end = start + (edges - 1) * 0.5 + 0.46
    parts.append(primitives.path(
        d, fill="none", stroke=card["colour"], sw=3, cap="round",
        dash=primitives.num(length), offset=primitives.num(length),
        anim=_dash_anim(length, index, start, end)))

    base_x, base_y = pts[0]
    times: List[float] = [0.0]
    values: List[Tuple[float, float]] = [(0.0, 0.0)]
    for k in range(len(pts) - 1):
        start = index * SLOT_SEC + 0.55 + k * 0.5
        end = start + 0.46
        times.extend([start / DUR, end / DUR])
        values.extend([(pts[k][0] - base_x, pts[k][1] - base_y),
                       (pts[k + 1][0] - base_x, pts[k + 1][1] - base_y)])
    last = (pts[-1][0] - base_x, pts[-1][1] - base_y)
    hold = index * SLOT_SEC + 5.58
    reset = hold + 0.12
    times.extend([hold / DUR, reset / DUR, 1.0])
    values.extend([last, (0.0, 0.0), (0.0, 0.0)])
    parts.append(primitives.group(
        primitives.group(
            primitives.circle(0, 0, 6, fill=card["colour"],
                              stroke=theme.card, sw=2),
            anim=primitives.anim_translate(values, times, DUR)),
        transform="translate(%s %s)" % (primitives.num(base_x),
                                        primitives.num(base_y))))
    canvas.add("\n".join(parts))


def _demo_chart(canvas: render.Canvas, box: Box, card: Mapping,
                index: int) -> None:
    """Faint full curve always visible; bright overlay draws in-window."""
    theme = canvas.theme
    bx, by, bw, bh = box.x, box.y, box.w, box.h
    pad = 4.0
    x0, x1 = bx + pad, bx + bw - pad
    y0, y1 = by + pad, by + bh - pad
    vals = [max(0.0, min(1.0, float(v))) for v in card["points"]]
    coords = [(x0 + (x1 - x0) * i / (len(vals) - 1),
               y1 - (y1 - y0) * v) for i, v in enumerate(vals)]
    out = [
        primitives.line(x0, y1, x1, y1, stroke=theme.line, w=1),
        primitives.line(x0, y0, x0, y1, stroke=theme.line, w=1),
    ]
    ref_y = y1 - (y1 - y0) * float(card["ref"])
    out.append(primitives.line(x0, ref_y, x1, ref_y, stroke=theme.soft,
                               w=1.5, dash="4 4"))
    d = "M%s %s" % (primitives.num(coords[0][0]), primitives.num(coords[0][1]))
    d += "".join(" L%s %s" % (primitives.num(px), primitives.num(py))
                 for px, py in coords[1:])
    base_color = theme.tint(card["colour"], 0.45)
    if card["trajectory"]:
        length = sum(math.hypot(coords[i + 1][0] - coords[i][0],
                                coords[i + 1][1] - coords[i][1])
                     for i in range(len(coords) - 1))
        length = math.ceil(length) + 1
        out.append(primitives.path(
            d, fill="none", stroke=base_color, sw=1.8,
            join="round", cap="round"))
        out.append(primitives.path(
            d, fill="none", stroke=card["colour"], sw=2.8,
            join="round", cap="round", dash=primitives.num(length),
            offset=primitives.num(length),
            anim=_dash_anim(length, index,
                            index * SLOT_SEC + 1.10,
                            index * SLOT_SEC + 3.40)))
    else:
        out.append(primitives.path(d, fill="none", stroke=card["colour"],
                                   sw=2.5, join="round", cap="round"))
    ex, ey = coords[-1]
    out.append(primitives.circle(ex, ey, 4.0, fill=theme.card,
                                 stroke=base_color, sw=2))
    canvas.add("\n".join(out))


def _draw_card(canvas: render.Canvas, box: Box, card: Mapping,
               index: int) -> None:
    theme = canvas.theme
    base = "cards[%d]" % index
    canvas.card(box, name="%s.%s" % (NAME, base))
    cx = box.x + CARD_W / 2.0

    # Coloured name pill.
    canvas.badge(cx, box.y + 16, card["label"], role="label", size=20,
                 field=base + ".label", h=30, pad=14,
                 fill=card["colour"], ink=theme.on(card["colour"]),
                 anchor="middle")

    # Two-line formula, centred.
    canvas.lines(cx, box.y + 88, card["formula"], 27, fill=theme.ink,
                 role="body", step=30, anchor="middle",
                 field=base + ".formula")

    # Three-tone legend: 推高 / 压低 / 几乎没推.
    palette = _tone_palette(theme)
    x = box.x + CARD_PAD
    dot_y = box.y + 154
    text_y = box.y + 160
    for j, (tone, text) in enumerate(card["legend"]):
        canvas.add(primitives.circle(x + 5, dot_y, 5, fill=theme.card,
                                     stroke=palette[tone], sw=2))
        canvas.text(x + 16, text_y, text, 20, fill=theme.ink, role="label",
                    field="%s.legend[%d].text" % (base, j))
        x += 16.0 + primitives.measure(text, 20) + LEGEND_GAP

    # Success rate label + tinted base bar + in-window bright overlay.
    canvas.text(box.x + 312, box.y + 184, "成功率 %d%%" % card["success"], 20,
                fill=theme.ink, role="label", anchor="end",
                field=base + ".success")
    canvas.add(_success_bar(box.x + CARD_PAD, box.y + 194, INNER, 6,
                            card["success"] / 100.0, card["colour"],
                            theme.tint(card["colour"], 0.55),
                            index, theme.hair))

    # 5x4 dot lattice, 31 links coloured by their source node.
    lattice_box = Box(box.x + CARD_PAD, box.y + 206, INNER, 150)
    canvas.add(primitives.lattice_links(lattice_box, cols=5, rows=4,
                                        links=card["links"], palette=palette,
                                        w=1))
    canvas.add(primitives.dot_lattice(lattice_box, cols=5, rows=4,
                                      nodes=card["nodes"], palette=palette,
                                      r_base=4.5, r_hot=6.5, fill=theme.card))
    _demo_trajectory(canvas, box, card, index)

    # Mini line chart: four points, dashed 100% teacher reference.
    chart_box = Box(box.x + CARD_PAD, box.y + 372, INNER, 86)
    _demo_chart(canvas, chart_box, card, index)
    canvas.text(box.x + CARD_PAD, box.y + 364, "成功率", 18,
                fill=theme.muted, role="annot", field=base + ".chart")
    canvas.text(box.x + 312, box.y + 364, "虚线=老师 100%", 18,
                fill=theme.muted, role="annot", anchor="end",
                field=base + ".chart")
    canvas.text(box.x + CARD_PAD + 4, box.y + 468, "0", 18,
                fill=theme.soft, role="annot", field=base + ".chart")
    canvas.text(box.x + CARD_PAD + INNER / 2.0, box.y + 468,
                primitives.num(card["xmax"] / 2.0), 18,
                fill=theme.soft, role="annot", anchor="middle",
                field=base + ".chart")
    canvas.text(box.x + CARD_PAD + INNER - 4, box.y + 468,
                "%s 步" % primitives.num(card["xmax"]), 18,
                fill=theme.soft, role="annot", anchor="end",
                field=base + ".chart")

    # One-line encoding note.
    canvas.text(box.x + CARD_PAD, box.y + 490, card["note"], 20,
                fill=theme.muted, role="label", field=base + ".note")


def build(data: dict, canvas: render.Canvas | None = None) -> str:
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    theme = canvas.theme
    if not isinstance(data, Mapping):
        raise LayoutError("content must be a JSON object", field=NAME)

    kicker = str(validate.require(data, "kicker", template=NAME))
    title = str(validate.require(data, "title", template=NAME))
    subtitle = str(validate.require(data, "subtitle", template=NAME))
    cards_raw = validate.require_list(data, "cards", template=NAME, count=4)
    cards = [_read_card(raw, i, theme) for i, raw in enumerate(cards_raw)]

    boxes = [Box(x, y, CARD_W, CARD_H) for y in CARD_Y for x in CARD_X]

    canvas.header(kicker, title, subtitle, deco="04", title_size=44)
    canvas.frame(boxes, dur=DUR, hold_ratio=0.82, inset=6)
    for i, (box, card) in enumerate(zip(boxes, cards)):
        _draw_card(canvas, box, card, i)

    footer_note = ("示例数据 · 非实测" if bool(data.get("sample_data"))
                   else "四种方案 · 同构对比")
    canvas.footer(y=1262, note=footer_note, dots=SLOTS, dot_dur=DUR)
    canvas.expect(cards=4, slots=SLOTS, dots=SLOTS)
    return canvas.finish(title=title)