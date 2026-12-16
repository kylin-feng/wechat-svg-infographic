#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""grid6 · 六格教学图（2×3）。

六张 330×306 教学卡：自动高亮框逐格讲解（24s，6 槽 ×4s），每格点击后
翻出深色背板，给一句话结论。正面文字全部用绝对坐标（box.x + local）；
背板交给 Canvas.click 的局部坐标，因为该方法自己加 translate。

可选 ``visual`` 字段在卡片右上 190×84 的区域画机制图；没有该字段时仍画
原来的 64×64 图标，v1 内容保持原样。机制图只在所属 4s 高亮槽内播放节拍，
其余时间保持低透明度静态底图。
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from svgkit import layout, primitives, render, validate

TITLE = "六格教学图"
NAME = "grid6"
CANVAS = (750, 1334)
CLICK = 6

DUR = 24.0
CARD_W = 330.0
CARD_H = 306.0
CARD_X = (36.0, 384.0)
CARD_Y = (196.0, 520.0, 844.0)
INNER_W = 282.0
FOOTER_Y = 1186.0
ICON_KINDS = ("grid", "timeline", "motion", "tap", "shield", "phone")

VIS_X = 120.0
VIS_Y = 12.0
VIS_W = 190.0
VIS_H = 84.0
VISUAL_KINDS = ("qkv", "dot", "heads", "mask", "cache", "complexity",
                "loss", "gradient", "lr", "batch", "momentum", "converge")

PANEL_LABEL = "一句话要点"
PANEL_HINT = "刷新复位"
DEFAULT_KICKER = "TEACHING CARD / 06"
DEFAULT_SUBTITLE = "点方格翻面 · 每 4 秒高亮下一格"

SCHEMA = {
    "name": NAME,
    "title": TITLE,
    "canvas": list(CANVAS),
    "fields": {
        "kicker": "页眉小标（可选）",
        "title": "主标题（必填）",
        "subtitle": "副标题（可选；默认提示点击翻面与 4 秒高亮）",
        "captions": "6 条讲稿（必填，2×3 常显，每格 ≤10 字）",
        "cards": "6 张卡：title / body / back / icon / visual（必填）",
    },
    "card": {
        "title": "卡片标题，1 行，≤7 汉字（36 title）",
        "body": "正面正文，str 或 ≤2 行 list（27 body）",
        "back": "背面结论，str 或 ≤4 行 list（27 body，cream）",
        "icon": list(ICON_KINDS),
        "visual": "可选机制动画，不用 icon 绘制：%s" % " / ".join(VISUAL_KINDS),
    },
}


# ---------------------------------------------------------------------------
# slot timing helpers: 6 slots × 4s on one 24s clock
# ---------------------------------------------------------------------------

def _slot_time(slot: int, frac: float) -> float:
    """Absolute fraction of the 24s loop for ``frac`` inside slot ``slot``."""
    return (int(slot) + float(frac)) / 6.0


def _keys(times: Sequence[float]) -> str:
    return ";".join("%.5f" % float(t) for t in times)


def _fade(slot: int, f0: float, f1: float, *, lo: float = 0.0,
          hi: float = 1.0) -> str:
    """Opacity beat: hold lo, rise inside [f0,f1], hold hi."""
    vals = ";".join(primitives.num(v) for v in (lo, lo, hi, hi))
    keys = _keys([0.0, _slot_time(slot, f0), _slot_time(slot, f1), 1.0])
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" '
            'dur="24s" repeatCount="indefinite"/>' % (vals, keys))


def _fill_beat(slot: int, f0: float, f1: float, lo: str, hi: str) -> str:
    vals = ";".join((lo, lo, hi, hi))
    keys = _keys([0.0, _slot_time(slot, f0), _slot_time(slot, f1), 1.0])
    return ('<animate attributeName="fill" values="%s" keyTimes="%s" '
            'dur="24s" repeatCount="indefinite"/>' % (vals, keys))


def _draw(slot: int, f0: float, f1: float, length: float) -> str:
    """stroke-dashoffset draw from full length to zero inside the slot."""
    return primitives.anim_dash(length,
                                start=DUR * _slot_time(slot, f0),
                                end=DUR * _slot_time(slot, f1), dur=DUR)


def _vt(x: float, y: float, s: object, fill: str,
        anchor: str = "start") -> str:
    return primitives.text(x, y, s, 18.0, fill=fill, role="annot",
                           weight=600, anchor=anchor)


# ---------------------------------------------------------------------------
# 09 attention: six mechanism drawings
# ---------------------------------------------------------------------------

def _v_qkv(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    green = theme.color("green")
    amber = theme.color("amber")
    parts: List[str] = [
        primitives.path("M20 42 L104 14 M20 42 L104 42 M20 42 L104 70",
                        fill="none", stroke=theme.muted, sw=1.5, opacity=0.30,
                        anim=_fade(slot, 0.06, 0.30, lo=0.30)),
        primitives.rect(2, 37, 18, 10, fill=theme.ink, rx=2),
    ]
    blocks: List[str] = []
    labels: List[str] = []
    for color, label, y in ((blue, "Q", 4), (green, "K", 32), (amber, "V", 60)):
        blocks.append(primitives.rect(104, y, 46, 20, fill=theme.card,
                                      stroke=color, sw=2, rx=4))
        labels.append(_vt(127, y + 14, label, color, "middle"))
    parts.append(primitives.group("\n".join(blocks), opacity=0.40,
                                  anim=_fade(slot, 0.30, 0.50, lo=0.40)))
    parts.extend(labels)
    return "\n".join(parts)


def _v_dot(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    green = theme.color("green")
    amber = theme.color("amber")
    accent = theme.accent
    parts: List[str] = []

    qk: List[str] = []
    for c in range(4):
        qk.append(primitives.rect(2 + 9 * c, 40, 7, 7, fill=blue, rx=1.5))
    for r in range(4):
        for c in range(4):
            qk.append(primitives.rect(48 + 9 * c, 26 + 9 * r, 7, 7,
                                      fill=green, rx=1.5))
    parts.append(primitives.group("\n".join(qk), opacity=0.40,
                                  anim=_fade(slot, 0.08, 0.24, lo=0.40)))

    score: List[str] = []
    for c in range(4):
        score.append(primitives.rect(92 + 9 * c, 40, 7, 7, fill=amber,
                                     rx=1.5))
    parts.append(primitives.group("\n".join(score), opacity=0.35,
                                  anim=_fade(slot, 0.30, 0.44, lo=0.35)))

    parts.append(primitives.group(
        primitives.rect(126, 32, 36, 20, fill=theme.tint("accent", 0.18),
                        rx=4),
        opacity=0.08, anim=_fade(slot, 0.48, 0.60, lo=0.08, hi=0.40)))

    weights: List[str] = []
    for i, height in enumerate((26, 17, 10, 6)):
        weights.append(primitives.rect(164 + 8 * i, 60 - height, 6, height,
                                       fill=accent, rx=1.5))
    parts.append(primitives.group("\n".join(weights), opacity=0.35,
                                  anim=_fade(slot, 0.64, 0.80, lo=0.35)))
    parts.append(_vt(2, 18, "Q", blue))
    parts.append(_vt(37, 47, "×", theme.ink))
    parts.append(_vt(48, 18, "K", green))
    parts.append(_vt(92, 18, "s", amber))
    parts.append(_vt(130, 48, "÷√d", theme.accent_text))
    parts.append(_vt(164, 18, "P", accent))
    parts.append(_vt(121, 80, "softmax", theme.muted))
    return "\n".join(parts)


def _v_heads(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    green = theme.color("green")
    amber = theme.color("amber")
    purple = theme.color("purple")
    accent = theme.accent
    parts: List[str] = []

    rows: List[str] = []
    labels: List[str] = []
    for i in range(4):
        y0 = 2.0 + i * 21.0
        row: List[str] = []
        labels.append(_vt(0, y0 + 14, "H%d" % (i + 1), theme.muted))
        for j, color in enumerate((blue, green, amber)):
            x = 24.0 + j * 14.0
            row.append(primitives.rect(x, y0 + 4, 10, 10, fill=color, rx=2))
            row.append(primitives.line(x + 10, y0 + 9, 72, y0 + 9,
                                       stroke=theme.line, w=1.5))
        row.append(primitives.circle(76, y0 + 9, 4, fill=purple))
        row.append(primitives.line(80, y0 + 9, 112, y0 + 9,
                                   stroke=theme.line, w=1.5))
        rows.extend(row)
    parts.append(primitives.group("\n".join(rows), opacity=0.40,
                                  anim=_fade(slot, 0.12, 0.45, lo=0.40)))
    parts.extend(labels)
    parts.append(primitives.rect(
        112, 4, 10, 76, fill=theme.tint("accent", 0.30), rx=4,
        anim=_fill_beat(slot, 0.62, 0.78,
                        theme.tint("accent", 0.30), accent)))
    parts.append(_vt(130, 50, "拼接", accent))
    return "\n".join(parts)


def _v_mask(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    upper_fill = theme.tint("blue", 0.22)
    parts: List[str] = []
    for r in range(4):
        for c in range(4):
            fill = blue if c <= r else upper_fill
            parts.append(primitives.rect(6 + 16 * c, 8 + 16 * r, 14, 14,
                                         fill=fill, rx=2))
    masks = ((1, 0), (2, 0), (3, 0), (2, 1), (3, 1), (3, 2))
    for k, (c, r) in enumerate(masks):
        f0 = 0.12 + k * 0.08
        parts.append(primitives.rect(
            6 + 16 * c, 8 + 16 * r, 14, 14, fill=theme.ink, rx=2,
            opacity=0.0,
            anim=_fade(slot, f0, f0 + 0.10, lo=0.0, hi=0.82)))
    parts.append(_vt(82, 32, "上三角遮住", theme.muted))
    parts.append(_vt(82, 62, "下三角保留", blue))
    return "\n".join(parts)


def _v_cache(theme: render.Theme, slot: int) -> str:
    green = theme.color("green")
    amber = theme.color("amber")
    accent = theme.accent
    slate = theme.color("slate")
    parts: List[str] = []

    for i in range(3):
        parts.append(primitives.circle(10 + 18 * i, 10, 5, fill=slate))
        parts.append(primitives.line(10 + 18 * i, 15, 12, 30,
                                     stroke=theme.line, w=1.2))
    parts.append(_vt(8, 24, "K", green))
    parts.append(_vt(24, 24, "V", amber))
    rows: List[str] = []
    for r in range(3):
        y = 30 + 12 * r
        rows.append(primitives.rect(6, y, 12, 9, fill=green, rx=2))
        rows.append(primitives.rect(22, y, 12, 9, fill=amber, rx=2))
    parts.append(primitives.group("\n".join(rows), opacity=0.40,
                                  anim=_fade(slot, 0.12, 0.30, lo=0.40)))
    parts.append(primitives.rect(6, 66, 12, 9, fill=theme.hair, rx=2))
    parts.append(primitives.rect(22, 66, 12, 9, fill=theme.hair, rx=2))
    parts.append(primitives.group(
        primitives.group(
            primitives.circle(0, 0, 6, fill=accent, stroke=theme.card, sw=2),
            anim=primitives.anim_translate(
                [(0, 0), (0, 0), (-54, 0), (-54, 0)],
                [0.0, _slot_time(slot, 0.50),
                 _slot_time(slot, 0.66), 1.0], DUR)),
        transform="translate(150 10)"))
    parts.append(primitives.path(
        "M96 22 C90 36 82 46 74 54 M74 54 L76 48 M74 54 L80 52",
        fill="none", stroke=accent, sw=2, cap="round",
        dash="64", offset=64, anim=_draw(slot, 0.70, 0.84, 64.0)))
    parts.append(_vt(102, 80, "只读", accent))
    return "\n".join(parts)


def _v_complexity(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    hair = theme.hair
    green = theme.color("green")
    parts: List[str] = []

    cells: List[str] = []
    extra: List[str] = []
    for r in range(8):
        for c in range(8):
            x = 5.0 * c
            y = 5.0 * r
            if c < 4 and r < 4:
                cells.append('<rect x="%s" y="%s" width="4" height="4" rx="1"/>'
                             % (primitives.num(x), primitives.num(y)))
            else:
                extra.append('<rect x="%s" y="%s" width="4" height="4" rx="1"/>'
                             % (primitives.num(x), primitives.num(y)))
    # First 4x4 block: solid blue; the remaining cells start grey and fill
    # blue while the whole matrix scales from one cell unit to two.
    grid = "\n".join([
        '<g fill="%s">' % blue,
        "".join(cells),
        "</g>",
        '<g fill="%s">' % hair,
        "".join(extra),
        _fill_beat(slot, 0.30, 0.65, hair, blue),
        "</g>",
    ])
    parts.append(
        '<g transform="translate(6 6)"><g>%s%s</g></g>'
        % (primitives.anim_scale([1.0, 1.0, 1.2, 1.6, 1.85, 1.85],
                                 [0.0, _slot_time(slot, 0.10),
                                  _slot_time(slot, 0.34),
                                  _slot_time(slot, 0.56),
                                  _slot_time(slot, 0.80), 1.0], DUR),
           grid))

    parts.append(primitives.line(88, 76, 186, 76, stroke=theme.line, w=1))
    parts.append(primitives.line(88, 10, 88, 76, stroke=theme.line, w=1))
    parts.append(primitives.path("M88 76 L184 48", fill="none",
                                 stroke=theme.line, sw=1.5, dash="5 4"))
    curve = "M88 76 L112 72 L136 60 L160 40 L184 12"
    parts.append(primitives.path(
        curve, fill="none", stroke=green, sw=2.5, cap="round", join="round",
        opacity=0.30, anim=_fade(slot, 0.48, 0.82, lo=0.30)))
    parts.append(_vt(154, 18, "n×n", theme.muted))
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# 03 gradient descent: six mechanism drawings
# ---------------------------------------------------------------------------

def _valley(theme: render.Theme, *, opacity: float = 0.55) -> str:
    return primitives.path(
        "M6 10 C34 22 56 64 94 68 C132 72 154 24 184 10",
        fill="none", stroke=theme.muted, sw=2, cap="round",
        opacity=opacity)


def _v_loss(theme: render.Theme, slot: int) -> str:
    accent = theme.accent
    parts: List[str] = []
    parts.append(primitives.path(
        "M6 10 C34 22 56 64 94 68 C132 72 154 24 184 10",
        fill="none", stroke=theme.muted, sw=2, cap="round", opacity=0.55))
    parts.append(primitives.group(
        primitives.group(
            primitives.circle(0, 0, 6, fill=accent, stroke=theme.card, sw=2),
            anim=primitives.anim_translate(
                [(0, 0), (0, 0), (20, 20), (50, 42), (78, 50), (78, 50)],
                [0.0, _slot_time(slot, 0.08), _slot_time(slot, 0.30),
                 _slot_time(slot, 0.52), _slot_time(slot, 0.68), 1.0], DUR)),
        transform="translate(12 16)"))
    return "\n".join(parts)


def _v_gradient(theme: render.Theme, slot: int) -> str:
    green = theme.color("green")
    parts: List[str] = [_valley(theme, opacity=0.5)]
    parts.append(primitives.line(40, 58, 76, 28, stroke=theme.muted, w=1.5,
                                 dash="5 4", opacity=0.6))
    arrow = primitives.arrow(58, 48, 98, 64, color=green, w=2.5, head=9)
    parts.append(primitives.group(
        arrow,
        opacity=0.30, anim=_fade(slot, 0.28, 0.42, lo=0.30)))
    parts.append(_vt(102, 54, "−∇", green))
    parts.append(primitives.group(
        primitives.group(
            primitives.circle(0, 0, 6, fill=theme.accent, stroke=theme.card,
                              sw=2),
            anim=primitives.anim_translate(
                [(0, 0), (0, 0), (8, 5), (8, 5)],
                [0.0, _slot_time(slot, 0.55), _slot_time(slot, 0.75), 1.0],
                DUR)),
        transform="translate(56 46)"))
    return "\n".join(parts)


def _v_lr(theme: render.Theme, slot: int) -> str:
    amber = theme.color("amber")
    red = theme.color("red")
    green = theme.color("green")
    parts: List[str] = [_valley(theme, opacity=0.4)]
    parts.append(primitives.circle(18, 22, 4, fill=theme.ink))
    small = "M18 22 L24 28 L30 31 L36 34"
    large = "M18 22 L100 70 L58 22 L128 62"
    right = "M18 22 C44 44 70 62 94 66"
    parts.append(primitives.path(small, fill="none", stroke=amber, sw=2,
                                 cap="round", opacity=0.25,
                                 anim=_fade(slot, 0.10, 0.32, lo=0.25)))
    parts.append(primitives.path(large, fill="none", stroke=red, sw=2,
                                 cap="round", opacity=0.25,
                                 anim=_fade(slot, 0.28, 0.52, lo=0.25)))
    parts.append(primitives.path(right, fill="none", stroke=green, sw=2,
                                 cap="round", opacity=0.25,
                                 anim=_fade(slot, 0.48, 0.70, lo=0.25)))
    parts.append(_vt(40, 26, "小", amber))
    parts.append(_vt(118, 54, "过大", red))
    parts.append(_vt(96, 80, "合适", green))
    return "\n".join(parts)


def _v_batch(theme: render.Theme, slot: int) -> str:
    green = theme.color("green")
    slate = theme.color("slate")
    parts: List[str] = [
        primitives.group(primitives.arrow(50, 54, 104, 64, color=green,
                                          w=2.5, head=9),
                         opacity=0.30, anim=_fade(slot, 0.12, 0.26,
                                                  lo=0.30)),
    ]
    dots: List[str] = []
    for x, y in ((56, 40), (66, 58), (74, 36), (82, 68),
                 (90, 46), (98, 58), (108, 50)):
        dots.append(primitives.circle(x, y, 2.5, fill=slate))
    parts.append(primitives.group("\n".join(dots), opacity=0.25,
                                  anim=_fade(slot, 0.30, 0.55, lo=0.25,
                                             hi=0.90)))
    parts.append(_vt(6, 22, "batch", theme.muted))
    parts.append(_vt(112, 76, "噪声", theme.muted))
    return "\n".join(parts)


def _v_momentum(theme: render.Theme, slot: int) -> str:
    blue = theme.color("blue")
    purple = theme.color("purple")
    accent = theme.accent
    parts: List[str] = [_valley(theme, opacity=0.4)]
    for color, end, f0 in ((blue, (96, 46), 0.15),
                           (purple, (126, 40), 0.30),
                           (accent, (162, 34), 0.45)):
        parts.append(primitives.group(
            primitives.arrow(74, 52, end[0], end[1], color=color, w=2.5,
                             head=9),
            opacity=0.30, anim=_fade(slot, f0, f0 + 0.15, lo=0.30)))
    parts.append(primitives.group(
        primitives.group(
            primitives.circle(0, 0, 6, fill=accent, stroke=theme.card, sw=2),
            anim=primitives.anim_translate(
                [(0, 0), (0, 0), (8, -2), (16, -4), (24, -6), (24, -6)],
                [0.0, _slot_time(slot, 0.15), _slot_time(slot, 0.30),
                 _slot_time(slot, 0.45), _slot_time(slot, 0.65), 1.0], DUR)),
        transform="translate(64 50)"))
    return "\n".join(parts)


def _v_converge(theme: render.Theme, slot: int) -> str:
    green = theme.color("green")
    parts: List[str] = [
        primitives.line(8, 70, 186, 70, stroke=theme.line, w=1),
        primitives.line(8, 8, 8, 70, stroke=theme.line, w=1),
    ]
    parts.append(primitives.path(
        "M10 12 C40 30 70 54 110 62 C140 67 165 68 182 68",
        fill="none", stroke=green, sw=2.5, cap="round", opacity=0.30,
        anim=_fade(slot, 0.10, 0.44, lo=0.30)))
    dots: List[str] = []
    for x, y in ((24, 22), (52, 42), (86, 58), (126, 66), (170, 68)):
        dots.append(primitives.circle(x, y, 3, fill=green))
    parts.append(primitives.group("\n".join(dots), opacity=0.25,
                                  anim=_fade(slot, 0.46, 0.62, lo=0.25)))
    parts.append(_vt(136, 34, "收敛", green))
    return "\n".join(parts)


_VISUALS = {
    "qkv": _v_qkv,
    "dot": _v_dot,
    "heads": _v_heads,
    "mask": _v_mask,
    "cache": _v_cache,
    "complexity": _v_complexity,
    "loss": _v_loss,
    "gradient": _v_gradient,
    "lr": _v_lr,
    "batch": _v_batch,
    "momentum": _v_momentum,
    "converge": _v_converge,
}


def _visual(kind: str, x: float, y: float, slot: int,
            theme: render.Theme) -> str:
    builder = _VISUALS.get(kind)
    if builder is None:
        raise layout.LayoutError("unknown visual %r" % (kind,),
                                 field="%s.visual" % NAME)
    gate = primitives.anim_opacity(slot, 6, DUR, active=1.0, idle=0.55)
    return ('<g transform="translate(%s %s)"><g opacity="0.55">%s%s</g></g>'
            % (primitives.num(x), primitives.num(y), gate, builder(theme, slot)))


# ---------------------------------------------------------------------------
# card content
# ---------------------------------------------------------------------------

def _card_field(index: int) -> str:
    return "%s.cards[%d]" % (NAME, index)


def _fld(index: int, key: str) -> str:
    return "%s.%s" % (_card_field(index), key)


def _plan(cards: List[object]) -> List[Dict[str, object]]:
    """Validate every field and wrap all text before anything is drawn."""
    out: List[Dict[str, object]] = []
    for i, item in enumerate(cards):
        if not isinstance(item, dict):
            raise layout.LayoutError("card must be a JSON object",
                                     field=_card_field(i))
        path = "cards[%d]" % i
        title = str(validate.require(item, "title", template=NAME, path=path))
        body = validate.require(item, "body", template=NAME, path=path)
        back = validate.require(item, "back", template=NAME, path=path)
        icon = str(item.get("icon") or "grid")
        if icon not in ICON_KINDS:
            raise layout.LayoutError(
                "icon %r is not one of %s" % (icon, ", ".join(ICON_KINDS)),
                field=_fld(i, "icon"))
        raw_visual = item.get("visual")
        visual: Optional[str] = None
        if raw_visual not in (None, ""):
            visual = str(raw_visual)
            if visual not in VISUAL_KINDS:
                raise layout.LayoutError(
                    "visual %r is not one of %s"
                    % (visual, ", ".join(VISUAL_KINDS)),
                    field=_fld(i, "visual"))

        title_line = layout.fit_one(title, INNER_W, 36.0,
                                    field=_fld(i, "title"))
        if not title_line:
            raise layout.LayoutError("title is empty", field=_fld(i, "title"))
        body_rows = validate.check_lines(body, INNER_W, 27.0, 2,
                                         template=NAME,
                                         field="cards[%d].body" % i)
        if not body_rows:
            raise layout.LayoutError("body is empty", field=_fld(i, "body"))
        back_rows = validate.check_lines(back, INNER_W, 27.0, 4,
                                         template=NAME,
                                         field="cards[%d].back" % i)
        if not back_rows:
            raise layout.LayoutError("back is empty", field=_fld(i, "back"))

        primitives.check_glyphs(title_line, _fld(i, "title"))
        for row in body_rows:
            primitives.check_glyphs(row, _fld(i, "body"))
        for row in back_rows:
            primitives.check_glyphs(row, _fld(i, "back"))
        out.append({
            "title": title_line,
            "body": body_rows,
            "back": back_rows,
            "icon": icon,
            "visual": visual,
        })
    return out


def _panel(theme: render.Theme, index: int, back_rows: List[str]) -> str:
    """Local-coordinate flip panel; Canvas.click adds the translate."""
    parts = [
        primitives.rect(24.0, 26.0, 40.0, 4.0, fill=theme.accent, rx=2.0),
        primitives.text(24.0, 60.0, PANEL_LABEL, 18.0, fill=theme.cream,
                        role="annot", weight=600),
    ]
    for row, line in enumerate(back_rows):
        parts.append(primitives.text(24.0, 104.0 + row * 30.0, line, 27.0,
                                     fill=theme.cream, role="body",
                                     weight=500))
    parts.append(primitives.text(24.0, 282.0, PANEL_HINT, 18.0,
                                 fill=theme.cream, role="annot"))
    parts.append(primitives.text(306.0, 296.0, "%02d" % (index + 1), 70.0,
                                 fill=theme.cream, role="deco", weight=700,
                                 anchor="end", opacity=0.14))
    return "\n".join(parts)


def _draw_front(canvas: render.Canvas, box: layout.Box, index: int,
                card: Dict[str, object]) -> None:
    theme = canvas.theme
    canvas.card(box, name="%s.card%02d" % (NAME, index + 1))
    canvas.badge(box.x + 22.0, box.y + 22.0, "%02d" % (index + 1),
                 size=20.0, h=32.0, field=_fld(index, "badge"))
    visual = card.get("visual")
    if visual:
        canvas.add(_visual(str(visual), box.x + VIS_X, box.y + VIS_Y,
                           index, theme))
    else:
        canvas.add(primitives.icon_animated(
            str(card["icon"]), box.x + 240.0, box.y + 16.0,
            color=theme.accent, slot=index, n=6, dur=DUR))
    canvas.text(box.x + 24.0, box.y + 126.0, str(card["title"]), 36.0,
                fill=theme.ink, role="title", weight=700,
                field=_fld(index, "title"))
    canvas.lines(box.x + 24.0, box.y + 186.0, list(card["body"]), 27.0,
                 fill=theme.ink, role="body", step=34.0,
                 field=_fld(index, "body"))


def _draw_click(canvas: render.Canvas, box: layout.Box, index: int,
                card: Dict[str, object]) -> None:
    canvas.click(box, _panel(canvas.theme, index, list(card["back"])))


def build(data: dict, canvas: Optional[render.Canvas] = None) -> str:
    """Build the six-card teaching page and return canvas.finish(...)."""
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    if not isinstance(data, dict):
        raise layout.LayoutError("content must be a JSON object", field=NAME)

    title = str(validate.require(data, "title", template=NAME))
    if not title:
        raise layout.LayoutError("title is empty", field="%s.title" % NAME)
    kicker = str(data.get("kicker") or DEFAULT_KICKER)
    subtitle = str(data.get("subtitle") or DEFAULT_SUBTITLE)
    caption_values = validate.require_list(data, "captions", template=NAME,
                                           count=6)
    captions = [str(value) for value in caption_values]
    for index, caption in enumerate(captions):
        fld = "%s.captions[%d]" % (NAME, index)
        if not caption:
            raise layout.LayoutError("caption is empty", field=fld)
        if len(caption) > 10:
            raise layout.LayoutError(
                "%d characters > 10 (caption budget)" % len(caption),
                field=fld, measured=float(len(caption)), budget=10.0)
        primitives.check_glyphs(caption, fld)
    cards = _plan(validate.require_list(data, "cards", template=NAME, count=6))

    cells = [layout.Box(x, y, CARD_W, CARD_H)
             for y in CARD_Y for x in CARD_X]

    canvas.header(kicker, title, subtitle, deco="06", title_size=44.0)
    canvas.frame(cells, dur=DUR)
    for index, cell in enumerate(cells):
        _draw_front(canvas, cell, index, cards[index])
    for index, cell in enumerate(cells):
        _draw_click(canvas, cell, index, cards[index])
    canvas.footer(y=FOOTER_Y, captions=captions, caption_dur=DUR)
    canvas.expect(cards=6, slots=6, captions=6, clickables=6)
    return canvas.finish(title=title)