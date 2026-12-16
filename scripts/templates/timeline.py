#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""timeline: six milestones unfold along one vertical progress axis.

A ring-shaped slider advances node by node and rests on the node of the
highlighted card; the accent progress path grows only while the slider moves.
Every stage leaves a small model/data chip in the card's top-right corner, so
the finished stages accumulate.  A pale dashed stream flows down the track
between nodes, and the deploy card carries a "可用模型" badge that lights up
when the slider reaches it.

Geometry is fixed for the 750x1280 canvas: a track at x=80 from y=190 to
the last node centre y=1041, six 594x150 cards at x=120 (y=196+154i), a
highlight frame over all six cards (slots=6), a discrete halo per slot, six
click panels and a 2x3 caption footer.  The clock defaults to 24 s; the
optional ``duration`` field may override it.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from svgkit import layout, primitives, render, validate

NAME = "timeline"
TITLE = "时间线"
CANVAS = (750, 1280)
CLICK = 6

COUNT = 6
DUR = 24.0
# Frame + current-slot highlight hold until the content switch; the slider and
# progress fill use the shorter MOVE_HOLD window so the track still flows.
HOLD = 0.999
MOVE_HOLD = 0.82
CHIP_IDLE = 0.26
TRACK_X = 80.0
TRACK_TOP = 190.0
SLIDER_R = 21.0
HALO_R = 24.0
CARD_X = 120.0
CARD_Y0 = 196.0
CARD_W = 594.0
CARD_H = 150.0
CARD_STEP = 154.0
CARD_PAD = 22.0
INNER_W = CARD_W - 2 * CARD_PAD  # 550
FOOTER_Y = 1132.0
CHIP_W = 68.0
CHIP_H = 32.0
READY_W = 112.0
READY_H = 30.0

PHASE_SIZE = 20
TITLE_SIZE = 30
BODY_SIZE = 27
BODY_STEP = 28
NOTE_STEP = 30


def _num(value: float) -> str:
    return primitives.num(value)


def _keys(times: Sequence[float]) -> str:
    return ";".join("%.5f" % float(t) for t in times)


def _anim_values(attr: str, values: Sequence[float], times: Sequence[float],
                 dur: float) -> str:
    if len(values) != len(times):
        raise ValueError("values/keyTimes mismatch: %d vs %d"
                         % (len(values), len(times)))
    return ('<animate attributeName="%s" values="%s" keyTimes="%s" dur="%ss" '
            'repeatCount="indefinite"/>'
            % (attr, ";".join(_num(v) for v in values), _keys(times),
               _num(dur)))


def _hold_times(n: int, hold: float = MOVE_HOLD) -> List[float]:
    """Rest / move / rest keyTimes for the slider and the progress fill."""
    times = [0.0]
    for i in range(int(n)):
        if i < n - 1:
            times.append((i + hold) / n)
            times.append((i + 1) / n)
        else:
            times.append(1.0)
    return times


def _hold_values(values: Sequence[float], n: int) -> List[float]:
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


def _appear(index: int, n: int, dur: float) -> str:
    """After stage index starts, keep the element visible until the loop end."""
    if index == 0:
        return ""
    values = ["0"] * int(index) + ["1"] * (int(n) - int(index))
    times = [k / n for k in range(int(n))]
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite" calcMode="discrete"/>'
            % (";".join(values), _keys(times), _num(dur)))


def _stage_glyph(index: int, color: str) -> str:
    """Corpus, instruction, preference pair, merge, check."""
    if index == 0:
        return "".join(primitives.rect(22, y, w, 3.5, rx=1.5, fill=color)
                       for y, w in ((9, 24), (15, 18), (21, 22)))
    if index == 1:
        return (primitives.rect(21, 7, 26, 18, rx=3, fill="none",
                                stroke=color, sw=2)
                + primitives.line(25, 13, 43, 13, stroke=color, w=2,
                                  cap="round")
                + primitives.line(25, 18, 38, 18, stroke=color, w=2,
                                  cap="round"))
    if index == 2:
        return (primitives.rect(22, 9, 9, 15, rx=2, fill=color)
                + primitives.rect(35, 9, 9, 15, rx=2, fill="none",
                                  stroke=color, sw=2))
    if index == 3:
        return (primitives.path("M22 9 L34 16 L46 9", fill="none",
                                stroke=color, sw=2.5, cap="round",
                                join="round")
                + primitives.path("M34 16 L34 25", fill="none",
                                  stroke=color, sw=2.5, cap="round"))
    return primitives.path("M23 16 L31 24 L45 8", fill="none", stroke=color,
                           sw=3, cap="round", join="round")


def _stage_chip(index: int, card: layout.Box, theme: render.Theme,
                dur: float) -> str:
    x = card.right - CARD_PAD - CHIP_W
    y = card.y + 24
    body = (primitives.rect(0, 0, CHIP_W, CHIP_H, rx=9,
                            fill=theme.accent_soft)
            + _stage_glyph(index, theme.accent))
    return primitives.group(body,
                            transform="translate(%s %s)"
                            % (_num(x), _num(y)),
                            opacity=CHIP_IDLE,
                            anim=_slot_opacity(index, COUNT, dur,
                                               active=1.0,
                                               idle=CHIP_IDLE))


def _ready_badge(card: layout.Box, theme: render.Theme, dur: float) -> str:
    """Static outline + static text are added by the caller; this is the glow."""
    x0 = card.right - CARD_PAD - READY_W
    y0 = card.y + 22
    cy = y0 + READY_H / 2
    outline = primitives.rect(x0, y0, READY_W, READY_H, rx=READY_H / 2,
                              fill="none", stroke=theme.hair, sw=1.5)
    glow = primitives.group(
        primitives.rect(x0, y0, READY_W, READY_H, rx=READY_H / 2,
                        fill=theme.accent_soft)
        + primitives.rect(x0, y0, READY_W, READY_H, rx=READY_H / 2,
                          fill="none", stroke=theme.accent, sw=1.5)
        + primitives.path(
            "M%s %s L%s %s L%s %s"
            % (_num(x0 + 10), _num(cy - 1), _num(x0 + 17), _num(cy + 6),
               _num(x0 + 29), _num(cy - 6)),
            fill="none", stroke=theme.accent, sw=3, cap="round",
            join="round"),
        opacity=0,
        anim=_appear(COUNT - 1, COUNT, dur))
    return outline + "\n" + glow


def _milestone(item: object, index: int) -> Dict[str, object]:
    """Validate one milestone dict; all fitting errors name its field."""
    base = "milestones[%d]" % index
    if not isinstance(item, dict):
        raise layout.LayoutError("must be a JSON object", field="%s.%s" % (NAME, base))
    phase = str(validate.require(item, "phase", template=NAME, path=base))
    title = str(validate.require(item, "title", template=NAME, path=base))
    detail = validate.check_lines(
        validate.require(item, "detail", template=NAME, path=base),
        INNER_W, BODY_SIZE, 2, template=NAME, field="%s.detail" % base)
    note = validate.check_lines(
        validate.require(item, "note", template=NAME, path=base),
        INNER_W, BODY_SIZE, 2, template=NAME, field="%s.note" % base)
    return {
        "phase": layout.fit_one(phase, INNER_W, PHASE_SIZE,
                                field="%s.%s.phase" % (NAME, base)),
        "title": layout.fit_one(title, INNER_W, TITLE_SIZE,
                                field="%s.%s.title" % (NAME, base)),
        "detail": detail,
        "note": note,
    }


def _click_panel(theme: render.Theme, note: Sequence[str]) -> str:
    """Dark panel body in card-local coordinates (0,0 is the card corner)."""
    parts = [
        primitives.text(CARD_PAD, 42, "说明", 18, fill=theme.cream,
                        role="annot", weight=600, spacing=2),
        primitives.line(CARD_PAD, 56, CARD_PAD + 54, 56,
                        stroke=theme.accent, w=3, cap="round"),
        primitives.lines(CARD_PAD, 88, list(note), BODY_SIZE,
                         fill=theme.cream, role="body", step=NOTE_STEP),
    ]
    return "\n".join(p for p in parts if p)


def build(data: Dict[str, object], canvas: Optional[render.Canvas] = None) -> str:
    if canvas is None:
        canvas = render.Canvas(*CANVAS, name=NAME)
    theme = canvas.theme

    kicker = str(validate.require(data, "kicker", template=NAME))
    title = str(validate.require(data, "title", template=NAME))
    subtitle = str(validate.require(data, "subtitle", template=NAME))
    milestones = validate.require_list(
        data, "milestones", template=NAME, count=COUNT)
    captions = validate.require_list(
        data, "captions", template=NAME, count=COUNT)
    if data.get("sample_data") is True and "示例" not in subtitle:
        raise layout.LayoutError(
            "sample_data: subtitle must carry 示例",
            field="%s.subtitle" % NAME)
    try:
        dur = float(data.get("duration", DUR))
    except (TypeError, ValueError):
        raise layout.LayoutError("duration must be a number",
                                 field="%s.duration" % NAME)
    if dur <= 0:
        raise layout.LayoutError("duration must be positive",
                                 field="%s.duration" % NAME)

    items = [_milestone(item, i) for i, item in enumerate(milestones)]

    canvas.header(kicker, title, subtitle,
                  deco=str(data.get("deco", "06")), title_size=40)

    cards = [layout.Box(CARD_X, CARD_Y0 + CARD_STEP * i, CARD_W, CARD_H)
             for i in range(COUNT)]
    last_cy = cards[-1].y + CARD_H / 2
    track_len = last_cy - TRACK_TOP
    positions = [card.y + CARD_H / 2 - TRACK_TOP for card in cards]
    fill_values = [track_len - p for p in positions]
    times = _hold_times(COUNT)
    fill_seq = _hold_values(fill_values, COUNT)

    # 1. progress axis: hair rail, then the accent fill that advances node by node.
    canvas.add(primitives.line(TRACK_X, TRACK_TOP, TRACK_X, last_cy,
                               stroke=theme.line, w=3, cap="round"))
    canvas.add(primitives.path(
        "M%s %s L%s %s" % (primitives.num(TRACK_X), primitives.num(TRACK_TOP),
                           primitives.num(TRACK_X), primitives.num(last_cy)),
        stroke=theme.accent, sw=3, cap="round",
        dash=primitives.num(track_len), offset=_num(fill_values[0]),
        anim=_anim_values("stroke-dashoffset", fill_seq, times, dur)))

    # 2. pale dashed stream: dashes flow inside the filled part of the track.
    canvas.add(primitives.line(
        TRACK_X, TRACK_TOP, TRACK_X, last_cy,
        stroke=theme.cream, w=1.8, dash="2 13", cap="round", opacity=0.75,
        anim='<animate attributeName="stroke-dashoffset" values="0;-15" '
             'dur="1.5s" repeatCount="indefinite"/>'))

    # 3. small static arrowheads make the downward direction readable when paused.
    for a, b in zip(cards, cards[1:]):
        y = (a.cy + b.cy) / 2
        canvas.add(primitives.path(
            "M%s %s L%s %s L%s %s Z"
            % (_num(TRACK_X - 5), _num(y - 4), _num(TRACK_X + 5),
               _num(y - 4), _num(TRACK_X), _num(y + 3)),
            fill=theme.line))

    # 4. node halos (one per slot) under the numbered nodes.
    for i, card in enumerate(cards):
        cy = card.y + CARD_H / 2
        canvas.add(primitives.circle(
            TRACK_X, cy, HALO_R, fill=theme.accent_soft, opacity=0,
            anim=_slot_opacity(i, COUNT, dur, active=0.9, idle=0)))
        canvas.milestone(TRACK_X, cy, "%02d" % (i + 1), r=15,
                         fill=theme.accent, ink=theme.cream, size=20,
                         field="milestones[%d].node" % i)

    # 5. ring-shaped slider: rests on the active node, moves during the frame gap.
    slider_seq = _hold_values(positions, COUNT)
    slider = primitives.group(
        primitives.circle(0, 0, SLIDER_R, fill="none", stroke=theme.accent,
                          sw=3.2),
        anim=primitives.anim_translate([(0, p) for p in slider_seq],
                                       times, dur))
    canvas.add(primitives.group(
        slider, transform="translate(%s %s)"
        % (primitives.num(TRACK_X), primitives.num(TRACK_TOP))))

    # 6. cards, their stage chips / ready badge, bars, and click panels.
    for i, (card, item) in enumerate(zip(cards, items)):
        canvas.card(card, name="%s.card%d" % (NAME, i + 1))
        if i == COUNT - 1:
            badge = _ready_badge(card, theme, dur)
            x0 = card.right - CARD_PAD - READY_W
            y0 = card.y + 22
            canvas.add(badge)
            canvas.text(x0 + 32, y0 + READY_H / 2 + 6.5, "可用模型", 18,
                        fill=theme.ink, role="annot",
                        field="milestones[%d].ready" % i, weight=600)
        else:
            canvas.add(_stage_chip(i, card, theme, dur))
        canvas.text(card.x + CARD_PAD, card.y + 40, item["phase"], PHASE_SIZE,
                    fill=theme.accent_text, role="label", weight=600,
                    field="milestones[%d].phase" % i)
        canvas.text(card.x + CARD_PAD, card.y + 74, item["title"], TITLE_SIZE,
                    fill=theme.ink, role="title", weight=700,
                    field="milestones[%d].title" % i)
        canvas.lines(card.x + CARD_PAD, card.y + 108, item["detail"], BODY_SIZE,
                     fill=theme.muted, role="body", step=BODY_STEP,
                     field="milestones[%d].detail" % i)
        bar = primitives.rect(card.x + 1, card.y + 55, 4, 40, rx=2,
                              fill=theme.accent, opacity=0.18,
                              anim=_slot_opacity(
                                  i, COUNT, dur, active=1.0, idle=0.18))
        canvas.add(bar)
        canvas.click(card, _click_panel(theme, item["note"]))

    # 7. one highlight frame over all six cards, then the caption footer.
    canvas.frame(cards, dur=dur, hold_ratio=HOLD, inset=6)
    canvas.footer(y=FOOTER_Y, captions=captions, caption_dur=dur,
                  caption_label="讲稿")
    canvas.expect(cards=COUNT, slots=COUNT, captions=COUNT,
                  clickables=COUNT)

    return canvas.finish(title=title)