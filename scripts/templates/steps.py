#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""steps - five process steps with a visible training data flow.

A small data packet rides a lane just right of the numbered rail.  It rests
at the node of the current card (the card is highlighted by ``Canvas.frame``),
the card's output chip lights up, then the packet moves on during the frame's
short transition window.  A flowing return loop connects the last node back
to the first one: the next batch starts the cycle again.

The clock defaults to the historical 15 s; the optional ``duration`` field
lets a content file pick another loop length (24 s in examples/v2).

Layout follows references/template-plan.md section 4.5:
  750x1200 canvas, card 610x160 at x=104, y=196+170i, rail x=64 180..956.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import List, Optional, Sequence

from svgkit import layout, primitives, render, validate

TITLE = "五步流程"
CANVAS = (750, 1200)
CLICK = 5

NAME = "steps"
STEP_COUNT = 5

RAIL_X = 64.0
RAIL_TOP = 180.0
NODE_R = 17.0
RING_R = 23.0
HALO_R = 20.0
DATA_X = 92.5
PACKET = 9.0
CARD_X = 104.0
CARD_W = 610.0
CARD_H = 160.0
CARD_Y0 = 196.0
CARD_STEP = 170.0
CARD_PAD = 22.0
CARD_INNER = CARD_W - 2 * CARD_PAD
CHIP_W = 68.0
CHIP_H = 30.0
FOOTER_Y = 1052.0
DUR = 15.0
# Frame + current-card highlight hold until the content switch; the packet and
# rail fill use the shorter MOVE_HOLD window so the data flow stays visible.
HOLD = 0.999
MOVE_HOLD = 0.82
CHIP_IDLE = 0.26

HINT = "点击看产出"
OUTPUT_LABEL = "产出"


def _num(value: float) -> str:
    return primitives.num(value)


def _keys(times: Sequence[float]) -> str:
    return ";".join("%.5f" % float(t) for t in times)


def _anim_values(attr: str, values: Sequence[float], times: Sequence[float],
                 dur: float) -> str:
    """One linear animate with explicit values/keyTimes (dash or opacity)."""
    if len(values) != len(times):
        raise ValueError("values/keyTimes mismatch: %d vs %d"
                         % (len(values), len(times)))
    return ('<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" '
            'repeatCount="indefinite"/>'
            % (attr, ";".join(_num(v) for v in values), _keys(times),
               _num(dur)))


def _hold_times(n: int, hold: float = MOVE_HOLD) -> List[float]:
    """Rest / move / rest keyTimes for the packet and the rail fill."""
    times = [0.0]
    for i in range(int(n)):
        if i < n - 1:
            times.append((i + hold) / n)
            times.append((i + 1) / n)
        else:
            times.append(1.0)
    return times


def _hold_values(values: Sequence[float], n: int) -> List[float]:
    """Hold values[i] through slot i, then move to values[i+1]."""
    out = [values[0]]
    for i in range(int(n)):
        if i < n - 1:
            out.append(values[i])
            out.append(values[i + 1])
        else:
            out.append(values[i])
    return out


def _slot_opacity(index: int, n: int, dur: float, *, active: float = 1.0,
                  idle: float = 0.0, hold: float = HOLD) -> str:
    """Discrete opacity on the same rest clock as the moving packet."""
    times = [0.0]
    values = [float(active) if index == 0 else float(idle)]
    if index != 0:
        times.append(index / n)
        values.append(float(active))
    # The last slot has no outgoing transition: the frame holds to the loop end.
    end = 1.0 if index == n - 1 else (index + hold) / n
    times.append(end)
    values.append(float(idle))
    if end < 1.0 - 1e-12:
        times.append(1.0)
        values.append(float(idle))
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite" calcMode="discrete"/>'
            % (";".join(_num(v) for v in values), _keys(times), _num(dur)))


def _chip_glyph(index: int, color: str) -> str:
    """Tiny output token: batch cells, predictions, loss, grads, update check."""
    if index == 0:
        cells = []
        for gx, gy in ((23, 7), (35, 7), (23, 19), (35, 19)):
            cells.append(primitives.rect(gx, gy, 8, 8, rx=1.5, fill=color))
        return "".join(cells)
    if index == 1:
        bars = ((23, 15, 5, 9), (31, 9, 5, 15), (39, 12, 5, 12))
        return "".join(primitives.rect(x, y, w, h, rx=1.5, fill=color)
                       for x, y, w, h in bars)
    if index == 2:
        return (primitives.circle(33, 15, 8, fill="none", stroke=color, sw=2.5)
                + primitives.circle(33, 15, 3, fill=color))
    if index == 3:
        return "".join(primitives.rect(23, y, w, 3.5, rx=1.5, fill=color)
                       for y, w in ((9, 22), (14.5, 16), (20, 10)))
    return primitives.path("M23 15 L31 23 L46 7", fill="none", stroke=color,
                           sw=3, cap="round", join="round")


def _chip(index: int, card: layout.Box, theme: render.Theme,
          dur: float) -> str:
    x = card.right - CARD_PAD - CHIP_W
    y = card.y + 24
    body = (primitives.rect(0, 0, CHIP_W, CHIP_H, rx=9,
                            fill=theme.accent_soft)
            + _chip_glyph(index, theme.accent))
    return primitives.group(
        body,
        transform="translate(%s %s)" % (_num(x), _num(y)),
        opacity=CHIP_IDLE,
        anim=_slot_opacity(index, STEP_COUNT, dur, active=1.0,
                           idle=CHIP_IDLE))


def _loop_markup(cards: Sequence[layout.Box], theme: render.Theme) -> str:
    """Return path from the last node back up to the first, plus an arrow."""
    y_last = cards[-1].cy
    y_first = cards[0].cy
    d = ("M%s %s L60 %s Q44 %s 44 %s L44 %s Q44 %s 60 %s L88 %s"
         % (_num(DATA_X), _num(y_last), _num(y_last), _num(y_last),
            _num(y_last - 16), _num(y_first + 16), _num(y_first),
            _num(y_first), _num(y_first)))
    dashed = primitives.path(
        d, fill="none", stroke=theme.accent, sw=2.2, cap="round",
        dash="4 8", offset=0,
        anim='<animate attributeName="stroke-dashoffset" values="0;-12" '
             'dur="1.5s" repeatCount="indefinite"/>')
    # Short solid stub: the dashed loop emerges from behind the numbered node
    # and visibly reaches the arrowhead just left of the card edge.
    stub = primitives.line(RAIL_X + NODE_R, y_first, 96, y_first,
                           stroke=theme.accent, w=2.2, cap="round")
    arrow = primitives.path(
        "M96 %s L103 %s L96 %s Z"
        % (_num(y_first - 6), _num(y_first), _num(y_first + 6)),
        fill=theme.accent)
    return dashed + "\n" + stub + "\n" + arrow


def build(data: dict, canvas: Optional[render.Canvas] = None) -> str:
    """Build the steps SVG; reuse the canvas supplied by generate.py."""
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    theme = canvas.theme

    kicker = str(validate.require(data, "kicker", template=NAME))
    title = str(validate.require(data, "title", template=NAME))
    subtitle = str(validate.require(data, "subtitle", template=NAME))
    steps = validate.require_list(data, "steps", template=NAME,
                                  count=STEP_COUNT)
    captions = validate.require_list(data, "captions", template=NAME,
                                     count=STEP_COUNT)
    try:
        dur = float(data.get("duration", DUR))
    except (TypeError, ValueError):
        raise layout.LayoutError("duration must be a number",
                                 field="%s.duration" % NAME)
    if dur <= 0:
        raise layout.LayoutError("duration must be positive",
                                 field="%s.duration" % NAME)

    canvas.header(kicker, title, subtitle,
                  deco="%02d" % STEP_COUNT, title_size=42)

    # Fixed vertical rhythm: five equal 610x160 cards, 170 apart.
    cards = [layout.Box(CARD_X, CARD_Y0 + i * CARD_STEP, CARD_W, CARD_H)
             for i in range(STEP_COUNT)]
    canvas.frame(cards, dur=dur, hold_ratio=HOLD, inset=6)

    rail_end = cards[-1].cy
    rail_len = rail_end - RAIL_TOP
    base_offset = rail_len - (cards[0].cy - RAIL_TOP)
    rail_values = [base_offset - i * CARD_STEP for i in range(STEP_COUNT)]
    rail_seq = _hold_values(rail_values, STEP_COUNT)
    rail_times = _hold_times(STEP_COUNT)

    # Track, then the accent progress path that advances node by node.
    canvas.add(primitives.line(RAIL_X, RAIL_TOP, RAIL_X, rail_end,
                               stroke=theme.line, w=3, cap="round"))
    rail_d = "M%s %s L%s %s" % (_num(RAIL_X), _num(RAIL_TOP),
                                _num(RAIL_X), _num(rail_end))
    canvas.add(primitives.path(
        rail_d, fill="none", stroke=theme.accent, sw=3, cap="round",
        dash=_num(rail_len), offset=_num(base_offset),
        anim=_anim_values("stroke-dashoffset", rail_seq, rail_times, dur)))

    # Narrow packet lane between the node rings and the card frame.
    canvas.add(primitives.line(DATA_X, cards[0].cy, DATA_X, cards[-1].cy,
                               stroke=theme.line, w=2, dash="3 8",
                               cap="round"))
    canvas.add(_loop_markup(cards, theme))

    # Node halos and rings share the packet's rest clock.
    for i, card in enumerate(cards):
        canvas.add(primitives.circle(
            RAIL_X, card.cy, HALO_R, fill=theme.accent_soft, opacity=0,
            anim=_slot_opacity(i, STEP_COUNT, dur, active=0.9, idle=0)))
        canvas.add(primitives.circle(
            RAIL_X, card.cy, RING_R, fill="none", stroke=theme.accent,
            sw=2.5, opacity=0.14,
            anim=_slot_opacity(i, STEP_COUNT, dur, active=1.0, idle=0.14)))
        canvas.milestone(RAIL_X, card.cy, str(i + 1),
                         field="steps.node%d" % (i + 1), r=NODE_R,
                         fill=theme.accent, ink=theme.cream, size=20)

    for i, raw in enumerate(steps):
        if not isinstance(raw, Mapping):
            raise layout.LayoutError("step must be a JSON object",
                                     field="%s.steps[%d]" % (NAME, i))
        step_title = str(validate.require(raw, "title", template=NAME,
                                          path="steps[%d]" % i))
        detail_value = validate.require(raw, "detail", template=NAME,
                                        path="steps[%d]" % i)
        output_value = validate.require(raw, "output", template=NAME,
                                        path="steps[%d]" % i)

        card = cards[i]
        canvas.card(card, name="steps.card%d" % (i + 1))
        # Left-edge bar shares the ring clock.
        canvas.add(primitives.rect(
            card.x, card.y + 60, 4, 40, rx=2, fill=theme.accent,
            opacity=0.16,
            anim=_slot_opacity(i, STEP_COUNT, dur, active=1.0, idle=0.16)))

        title_rows = validate.check_lines(
            step_title, CARD_INNER, 30, 1, template=NAME,
            field="steps[%d].title" % i)
        canvas.text(card.x + CARD_PAD, card.y + 48, title_rows[0], 30,
                    fill=theme.ink, role="title",
                    field="steps[%d].title" % i, weight=600)

        detail_rows = validate.check_lines(
            detail_value, CARD_INNER, 27, 2, template=NAME,
            field="steps[%d].detail" % i)
        canvas.lines(card.x + CARD_PAD, card.y + 88, detail_rows, 27,
                     fill=theme.muted, role="body", step=30,
                     field="steps[%d].detail" % i)

        canvas.text(card.x + CARD_PAD, card.y + 144, HINT, 18,
                    fill=theme.soft, role="annot",
                    field="steps.card%d.hint" % (i + 1), weight=500)

        # Output chip at the card's top-right corner.
        canvas.add(_chip(i, card, theme, dur))

        # Dark panel drawn by Canvas.click; local coordinates from (0, 0).
        output_rows = validate.check_lines(
            output_value, CARD_INNER, 27, 2, template=NAME,
            field="steps[%d].output" % i)
        panel = "\n".join([
            primitives.text(CARD_PAD, 40, OUTPUT_LABEL, 18,
                            fill=theme.cream, role="annot", weight=600,
                            spacing=2),
            primitives.lines(CARD_PAD, 78, output_rows, 27,
                             fill=theme.cream, role="body", step=30),
        ])
        canvas.click(card, panel)

    # Data packet: rests beside each node, moves during the frame transition.
    packet_values = [i * CARD_STEP for i in range(STEP_COUNT)]
    packet_seq = _hold_values(packet_values, STEP_COUNT)
    packet_times = _hold_times(STEP_COUNT)
    packet = primitives.group(
        primitives.group(
            primitives.circle(0, 0, 7, fill=theme.accent, opacity=0.14)
            + primitives.rect(-PACKET / 2, -PACKET / 2, PACKET, PACKET,
                              rx=1.6, fill=theme.accent,
                              stroke=theme.cream, sw=1.2)
            + primitives.circle(0, 0, 1.6, fill=theme.cream),
            anim=primitives.anim_translate([(0, v) for v in packet_seq],
                                           packet_times, dur)),
        transform="translate(%s %s)" % (_num(DATA_X), _num(cards[0].cy)))
    canvas.add(packet)

    canvas.footer(y=FOOTER_Y, captions=[str(c) for c in captions],
                  caption_dur=dur)
    canvas.expect(cards=STEP_COUNT, slots=STEP_COUNT,
                  captions=STEP_COUNT, clickables=STEP_COUNT)
    return canvas.finish(title=title)