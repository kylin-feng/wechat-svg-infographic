#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Theme, Canvas, document skeleton and the phone-width preview page.

A template owns exactly one Canvas.  Every piece of text must go through
``Canvas.text/lines/badge/milestone`` (or be embedded in a primitive passed
to ``Canvas.add``/``Canvas.click``) so the audit in ``validate.check_audit``
sees a matching count of roles and <text> nodes.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field as dc_field
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from svgkit import layout, primitives, validate
from svgkit.layout import Box, LayoutError


@dataclass(frozen=True)
class Theme:
    bg: str = primitives.BG
    card: str = primitives.CARD
    ink: str = primitives.INK
    muted: str = primitives.MUTED
    soft: str = primitives.SOFT
    line: str = primitives.LINE
    hair: str = primitives.HAIR
    accent: str = primitives.ACCENT
    accent_text: str = primitives.ACCENT_TEXT
    accent_soft: str = primitives.ACCENT_SOFT
    dark: str = primitives.DARK
    cream: str = primitives.CREAM
    series: Tuple[Tuple[str, str], ...] = primitives.SERIES

    def color(self, name: str) -> str:
        if str(name).startswith("#"):
            return str(name)
        mapping = {
            "bg": self.bg,
            "card": self.card,
            "ink": self.ink,
            "muted": self.muted,
            "soft": self.soft,
            "line": self.line,
            "hair": self.hair,
            "accent": self.accent,
            "accent_text": self.accent_text,
            "accent_soft": self.accent_soft,
            "dark": self.dark,
            "cream": self.cream,
        }
        mapping.update(dict(self.series))
        if name not in mapping:
            raise KeyError("unknown colour %r; available %s"
                           % (name, sorted(mapping)))
        return mapping[name]

    def on(self, color: str) -> str:
        """Series solids always take white text (all seven reach >= 4.88)."""
        return "#FFFFFF"

    def tint(self, color: str, ratio: float = 0.12) -> str:
        return primitives.tint(self.color(color), ratio)


_TEXT_RE = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
_ANIM_RE = re.compile(r"<(?:animate(?:Transform)?|set)\b", re.I)
_FONT_RE = re.compile(r'font-size="([^"]+)"')
_Y_RE = re.compile(r'\by="([^"]+)"')


def _infer_role(size: float) -> str:
    if size >= 30:
        return "title"
    if size >= 27:
        return "body"
    if size >= 20:
        return "label"
    return "annot"


def _as_box(value: object) -> Box:
    if isinstance(value, Box):
        return value
    x, y, w, h = value  # type: ignore[misc]
    return Box(float(x), float(y), float(w), float(h))


class Canvas:
    """Accumulates one SVG document and its audit ledger."""

    COUNTER_KEYS = ("cards", "slots", "dots", "overlays", "clickables",
                    "anims", "texts", "captions")

    def __init__(self, w: float, h: float, *, name: str = "",
                 theme: Optional[Theme] = None) -> None:
        self.w = float(w)
        self.h = float(h)
        self.name = name
        self.theme = theme or Theme()
        self._body: List[str] = []
        self._roles: List[Tuple[str, float, str]] = []
        self._boxes: List[Tuple[str, float, float, float, float]] = []
        self._captions: List[Tuple[float, float, float, float]] = []
        self._counts: Dict[str, int] = {k: 0 for k in self.COUNTER_KEYS}
        self._expected: Dict[str, int] = {}
        self._max_bottom = 0.0
        self._footer_y = 0.0
        self._frame_dur: Optional[float] = None
        self._footer_dur: Optional[float] = None
        self._svg: Optional[str] = None
        self._built = False
        self._append(
            layout.canvas_shell(w, h, self.theme),
            scan_texts=False,
        )

    # -- internals ---------------------------------------------------------

    def _append(self, markup: str, *, scan_texts: bool,
                scan_anims: bool = True, track_scanned: bool = True) -> None:
        if self._built:
            raise RuntimeError("Canvas already finished; cannot add more markup")
        if not markup:
            return
        self._body.append(markup)
        if scan_anims:
            self._counts["anims"] += len(_ANIM_RE.findall(markup))
        if scan_texts:
            for match in _TEXT_RE.finditer(markup):
                attrs = match.group(1)
                size = 18.0
                found = _FONT_RE.search(attrs)
                if found:
                    try:
                        size = float(found.group(1))
                    except ValueError:
                        size = 18.0
                fld = "%s.embedded_text[%d]" % (self.name or "template", len(self._roles))
                plain = html.unescape(re.sub(r"<[^>]+>", "", match.group(2)))
                primitives.check_glyphs(plain, fld)
                self._record_text(_infer_role(size), size, fld, count=False)
                self._counts["texts"] += 1
                ym = _Y_RE.search(attrs)
                if ym and track_scanned:
                    try:
                        self._track_bottom(float(ym.group(1)), size)
                    except ValueError:
                        pass

    def _record_text(self, role: str, size: float, field: str,
                     *, count: bool = True) -> str:
        field = self._field_path(field)
        if role not in primitives.ROLE_MIN:
            raise LayoutError("unknown text role %r" % role, field=field)
        size = float(size)
        if role != "deco" and size < primitives.MIN_TEXT_SIZE - 1e-6:
            raise LayoutError(
                "%s size %s < absolute minimum %s"
                % (role, primitives.num(size), primitives.num(primitives.MIN_TEXT_SIZE)),
                field=field, measured=size, budget=primitives.MIN_TEXT_SIZE)
        floor = primitives.ROLE_MIN[role]
        if floor is not None and size < floor - 1e-6:
            raise LayoutError("%s size %s < %s"
                              % (role, primitives.num(size), primitives.num(floor)),
                              field=field, measured=size, budget=floor)
        self._roles.append((role, size, field))
        if count:
            self._counts["texts"] += 1
        return field

    def _track_bottom(self, y: float, size: float) -> None:
        self._max_bottom = max(self._max_bottom, float(y) + float(size) * 0.24)

    def _field_path(self, field: str) -> str:
        name = self.name or "template"
        field = str(field or "").strip(".")
        if not field:
            field = "text[%d]" % len(self._roles)
        if not field.startswith(name + "."):
            field = "%s.%s" % (name, field)
        return field

    def _record_box(self, box: object, name: str = "") -> Box:
        b = _as_box(box)
        self._boxes.append((name or "box", b.x, b.y, b.w, b.h))
        self._max_bottom = max(self._max_bottom, b.bottom)
        return b

    def _emit_text(self, x: float, y: float, s: object, size: float, *,
                   fill: Optional[str], role: str, field: str = "",
                   weight: object = 400, anchor: str = "start",
                   spacing: Optional[float] = None,
                   opacity: Optional[float] = None, anim: str = "",
                   track: bool = True) -> str:
        size = float(size)
        text = str(s)
        field = self._field_path(field)
        if "\n" in text or "\r" in text:
            raise LayoutError("text must be one line; use lines()",
                              field=field)
        primitives.check_glyphs(text, field)
        self._record_text(role, size, field)
        markup = primitives.text(x, y, text, size,
                                 fill=fill or self.theme.ink, role=role,
                                 weight=weight, anchor=anchor, spacing=spacing,
                                 opacity=opacity, anim=anim)
        self._append(markup, scan_texts=False)
        if track:
            self._track_bottom(y, size)
        return markup

    # -- text API ----------------------------------------------------------

    def text(self, x: float, y: float, s: object, size: float, *,
             fill: Optional[str] = None, role: str = "body", field: str = "",
             weight: object = 400, anchor: str = "start",
             spacing: Optional[float] = None,
             opacity: Optional[float] = None) -> None:
        self._emit_text(x, y, s, size, fill=fill, role=role, field=field,
                        weight=weight, anchor=anchor, spacing=spacing,
                        opacity=opacity)

    def lines(self, x: float, y: float, rows: Sequence[object], size: float, *,
              fill: Optional[str] = None, role: str = "body",
              step: Optional[float] = None, field: str = "",
              weight: object = 400, anchor: str = "start",
              spacing: Optional[float] = None) -> None:
        if isinstance(rows, str):
            rows = [rows]
        if step is None:
            step = round(float(size) * 1.12)
        for i, row in enumerate(rows):
            if row is None or str(row) == "":
                continue
            self._emit_text(x, y + i * step, row, size, fill=fill, role=role,
                            field=field, weight=weight, anchor=anchor,
                            spacing=spacing)

    def badge(self, x: float, y: float, label: object, *,
              role: str = "label", size: float = 20, field: str = "",
              h: float = 28, pad: float = 10,
              fill: Optional[str] = None, ink: Optional[str] = None,
              anchor: str = "left",
              opacity: Optional[float] = None) -> float:
        label = str(label)
        fld = self._field_path(field or "badge[%d]" % len(self._roles))
        primitives.check_glyphs(label, fld)
        width = primitives.badge_width(label, size=size, pad=pad)
        self._record_text(role, size, fld)
        markup = primitives.badge(x, y, label, self.theme, role=role, size=size,
                                  h=h, pad=pad, fill=fill, ink=ink,
                                  anchor=anchor, opacity=opacity)
        self._append(markup, scan_texts=False)
        self._track_bottom(y + h, size)
        return width

    def milestone(self, cx: float, cy: float, label: object, *,
                  role: str = "label", field: str = "", r: float = 15,
                  fill: Optional[str] = None, ink: Optional[str] = None,
                  size: float = 20) -> None:
        fld = self._field_path(field or "milestone[%d]" % len(self._roles))
        primitives.check_glyphs(str(label), fld)
        self._record_text(role, size, fld)
        markup = primitives.milestone(cx, cy, label, self.theme, role=role,
                                      r=r, fill=fill, ink=ink, size=size)
        self._append(markup, scan_texts=False)
        self._track_bottom(cy + r, size)

    # -- geometry / layers -------------------------------------------------

    def add(self, svg: str, *, box: Optional[object] = None,
            name: str = "", card: bool = True) -> None:
        """Add raw markup.  A supplied box is counted as one card by default;
        pass card=False for non-card overlays.  Text coordinates inside a
        translated group are not used for max_bottom when a box is given."""
        self._append(svg, scan_texts=True, track_scanned=(box is None))
        if box is not None:
            self._record_box(box, name)
            if card:
                self._counts["cards"] += 1

    def card(self, box: object, *, name: str = "", fill: Optional[str] = None,
             stroke: Optional[str] = None, radius: float = 18,
             shadow: float = 0) -> None:
        b = self._record_box(
            box, name or "%s.card[%d]" % (self.name, self._counts["cards"]))
        self._counts["cards"] += 1
        self._append(layout.card_shell(b, self.theme, fill=fill, stroke=stroke,
                                      radius=radius, shadow=shadow),
                     scan_texts=True)

    def expect(self, **kwargs: int) -> "Canvas":
        for key, value in kwargs.items():
            if key not in self.COUNTER_KEYS:
                raise ValueError("unknown expected counter %r" % key)
            self._expected[key] = int(value)
        return self

    def header(self, kicker: object, title: object, subtitle: object, *,
               deco: Optional[object] = None, title_size: float = 44) -> None:
        name = self.name or "template"
        data = layout.header_layout(
            str(kicker), str(title), str(subtitle),
            deco=None if deco is None else str(deco),
            title_size=title_size, page_w=self.w, name=name)
        self._append(layout.page_frame(self.w, self.h, self.theme),
                     scan_texts=False)
        x = data["x"]
        self._emit_text(x, data["kicker_y"], data["kicker"], 18,
                        fill=self.theme.soft, role="annot",
                        field="%s.kicker" % name, weight=600, spacing=3,
                        track=False)
        self._emit_text(x, data["title_y"], data["title"], data["title_size"],
                        fill=self.theme.ink, role="title",
                        field="%s.title" % name, weight=700, track=False)
        self._emit_text(x, data["subtitle_y"], data["subtitle"], 22,
                        fill=self.theme.muted, role="label",
                        field="%s.subtitle" % name, track=False)
        if data["deco"] is not None:
            self._emit_text(data["deco_x"], data["deco_y"], data["deco"], 100,
                            fill=self.theme.line, role="deco",
                            field="%s.deco" % name, weight=700,
                            anchor="end", track=False)

    def frame(self, cells: Sequence[object], *, dur: float,
              hold_ratio: float = 0.82, inset: float = 6) -> None:
        boxes = [_as_box(c) for c in cells]
        if not boxes:
            raise LayoutError("frame needs at least one cell", field="%s.frame" % self.name)
        if dur <= 0:
            raise ValueError("frame dur must be positive")
        if not 0 < hold_ratio < 1:
            raise ValueError("frame hold_ratio must be within (0, 1)")
        n = len(boxes)
        first = boxes[0]
        offsets = [(box.x - first.x, box.y - first.y) for box in boxes]
        values: List[Tuple[float, float]] = [offsets[0]]
        times: List[float] = [0.0]
        for i in range(n):
            hold = (i + hold_ratio) / n
            if i < n - 1:
                if hold < (i + 1) / n:
                    values.append(offsets[i])
                    times.append(hold)
                values.append(offsets[i + 1])
                times.append((i + 1) / n)
            else:
                if hold < 1:
                    values.append(offsets[i])
                    times.append(hold)
                values.append(offsets[i])
                times.append(1.0)
        anim = primitives.anim_translate(values, times, dur)
        fx = first.x - inset
        fy = first.y - inset
        fw = first.w + 2 * inset
        fh = first.h + 2 * inset
        radius = 18 + inset
        markup = "\n".join([
            "<g>",
            anim,
            '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" '
            'stroke="%s" stroke-width="9" opacity="0.14"/>'
            % (primitives.num(fx), primitives.num(fy), primitives.num(fw),
               primitives.num(fh), primitives.num(radius), self.theme.accent),
            '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" '
            'stroke="%s" stroke-width="2.5"/>'
            % (primitives.num(fx), primitives.num(fy), primitives.num(fw),
               primitives.num(fh), primitives.num(radius), self.theme.accent),
            "</g>",
        ])
        self._append(markup, scan_texts=False)
        self._counts["slots"] = n
        self._frame_dur = float(dur)

    def click(self, box: object, body_local: str, *, radius: float = 18) -> None:
        b = _as_box(box)
        markup = "\n".join([
            '<g transform="translate(%s %s)">' % (primitives.num(b.x), primitives.num(b.y)),
            '<g opacity="0.001">',
            '<animate attributeName="opacity" begin="click" dur="0.3s" '
            'values="0.001;1" fill="freeze" restart="never"/>',
            '<rect x="0" y="0" width="%s" height="%s" rx="%s" fill="%s"/>'
            % (primitives.num(b.w), primitives.num(b.h), primitives.num(radius),
               self.theme.dark),
            '<rect x="0" y="0" width="%s" height="%s" rx="%s" fill="%s" fill-opacity="0.001"/>'
            % (primitives.num(b.w), primitives.num(b.h), primitives.num(radius),
               self.theme.card),
            body_local,
            "</g>",
            "</g>",
        ])
        self._append(markup, scan_texts=True, track_scanned=False)
        self._record_box(b, "%s.click[%d]" % (self.name, self._counts["clickables"]))
        self._counts["clickables"] += 1
        self._counts["overlays"] += 1

    # -- footer ------------------------------------------------------------

    def footer(self, *, y: float, note: Optional[object] = None,
               captions: Optional[Sequence[object]] = None, dots: int = 0,
               caption_dur: float = 24.0, dot_dur: float = 24.0,
               caption_label: object = "当前讲解") -> None:
        y = float(y)
        name = self.name or "template"
        if isinstance(captions, str):
            raise LayoutError("captions must be a list of strings",
                              field="%s.captions" % name)
        info = layout.footer_layout(
            y=y, height=self.h, captions=None if captions is None else
            [str(c) for c in captions], dots=dots,
            caption_dur=caption_dur, dot_dur=dot_dur, name=name,
            dot_color=self.theme.accent)
        self._footer_y = y
        self._footer_dur = (
            float(caption_dur) if info["kind"] == "captions"
            else (float(dot_dur) if int(dots) > 0 else None))
        self._append('<line x1="36" y1="%s" x2="714" y2="%s" stroke="%s" stroke-width="1"/>'
                     % (primitives.num(y), primitives.num(y), self.theme.line),
                     scan_texts=False)

        if info["kind"] == "captions":
            self._emit_text(36, info["label_y"], str(caption_label), 18,
                            fill=self.theme.soft, role="annot",
                            field="%s.footer.label" % name, weight=600,
                            spacing=2, track=False)
            for row in info["rows"]:
                fld = row["field"]
                primitives.check_glyphs(row["text"], fld)
                markup = primitives.text(row["x"], row["baseline"], row["text"], 20,
                                         fill=self.theme.ink, role="label",
                                         weight=500, opacity=0.72,
                                         anim=row["anim"])
                self._record_text("label", 20, fld)
                self._append(markup, scan_texts=False)
                self._captions.append(tuple(row["rect"]))
            self._counts["captions"] = len(info["rows"])
            if info["bottom_line"] is not None:
                by = float(info["bottom_line"])
                self._append(
                    '<line x1="36" y1="%s" x2="714" y2="%s" stroke="%s" stroke-width="1"/>'
                    % (primitives.num(by), primitives.num(by), self.theme.hair),
                    scan_texts=False)
            return

        dot_info = info["dots"]
        if dot_info["items"]:
            self._append("\n".join(dot_info["items"]), scan_texts=False)
            self._counts["dots"] = int(dots)

        if note is not None:
            fld = "%s.footer.note" % name
            line = layout.fit_one(str(note), info["note_width"], 20, field=fld)
            self._emit_text(714, y + 20, line, 20, fill=self.theme.muted,
                            role="label", field=fld, weight=500,
                            anchor="end", track=False)

    # -- finishing ---------------------------------------------------------

    @property
    def document(self) -> Optional[str]:
        """The finished SVG string, or None before finish()."""
        return self._svg

    def stats(self) -> Dict[str, object]:
        if self._svg:
            analysis = validate.analyze(self._svg)
            stats = analysis.stats
            out: Dict[str, object] = dict(self._counts)
            out.update({
                "bytes": stats.size_bytes,
                "size_kb": stats.size_kb,
                "elements": stats.elements,
                "anims": stats.animations,
                "texts": stats.texts,
                "text_chars": stats.text_chars,
                "roles": len(self._roles),
            })
            return out
        out = {
            "bytes": 0,
            "size_kb": 0.0,
            "elements": 0,
            "anims": self._counts["anims"],
            "texts": self._counts["texts"],
            "text_chars": 0,
            "roles": len(self._roles),
        }
        out.update(self._counts)
        return out

    def audit(self) -> validate.AuditSpec:
        text_chars = 0
        if self._svg:
            text_chars = validate.analyze(self._svg).stats.text_chars
        return validate.AuditSpec(
            name=self.name,
            width=int(round(self.w)),
            height=int(round(self.h)),
            roles=list(self._roles),
            boxes=list(self._boxes),
            captions=list(self._captions),
            counts=dict(self._counts),
            expected=dict(self._expected),
            max_bottom=float(self._max_bottom),
            footer_y=float(self._footer_y),
            text_chars=text_chars,
            frame_dur=self._frame_dur,
            footer_dur=self._footer_dur,
        )

    def finish(self, *, title: object) -> str:
        if self._built and self._svg is not None:
            return self._svg
        title = str(title)
        primitives.check_glyphs(title, self._field_path("title"))
        svg = "\n".join([
            '<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" '
            'viewBox="0 0 %s %s" font-family="%s" '
            'style="display:block;width:100%%;height:auto;max-width:750px;margin:0 auto;">'
            % (primitives.num(int(round(self.w))), primitives.num(int(round(self.h))),
               primitives.num(int(round(self.w))), primitives.num(int(round(self.h))),
               primitives.FONT_STACK),
            "<title>%s</title>" % primitives.esc(title),
            "\n".join(self._body),
            "</svg>",
        ])
        issues = validate.check_markup(svg)
        if validate.has_errors(issues):
            raise validate.SvgError(issues)
        self._svg = svg
        self._built = True
        return svg


def grow_bar(x: float, y: float, w: float, h: float, ratio: float, color: str, *,
             start: float, end: float, dur: float,
             track: str = primitives.HAIR) -> str:
    """A success-rate bar that grows from 0 to ratio inside [start, end]."""
    ratio = max(0.0, min(1.0, float(ratio)))
    dur = float(dur)
    if dur <= 0:
        raise ValueError("grow_bar: dur must be positive")
    start = min(dur, max(0.0, float(start)))
    end = min(dur, max(0.0, float(end)))
    if start >= dur:
        # A growth scheduled at/after the loop end still needs a legal,
        # strictly increasing keyTimes list; squeeze it into the last ms.
        start = max(0.0, dur - 0.001)
        end = dur
    elif end <= start:
        end = min(dur, start + max(0.001, dur * 0.01))
    target = float(w) * (1.0 - ratio)
    initial = float(w)

    def at(seconds: float) -> str:
        return "%.6f" % min(0.999999, max(0.0, seconds / dur))

    if start <= 0:
        if end >= dur:
            values, keys = "%s;%s" % (primitives.num(initial), primitives.num(target)), "0;1"
        else:
            values = "%s;%s;%s" % (primitives.num(initial), primitives.num(target),
                                   primitives.num(target))
            keys = "0;%s;1" % at(end)
    elif end >= dur:
        values = "%s;%s;%s" % (primitives.num(initial), primitives.num(initial),
                               primitives.num(target))
        keys = "0;%s;1" % at(start)
    else:
        values = "%s;%s;%s;%s" % (primitives.num(initial), primitives.num(initial),
                                  primitives.num(target), primitives.num(target))
        keys = "0;%s;%s;1" % (at(start), at(end))
    cy = float(y) + float(h) / 2
    track_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                  'stroke-width="%s" stroke-linecap="round"/>'
                  % (primitives.num(x), primitives.num(cy),
                     primitives.num(float(x) + float(w)), primitives.num(cy),
                     track, primitives.num(h)))
    fill_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                 'stroke-width="%s" stroke-linecap="round" stroke-dasharray="%s" '
                 'stroke-dashoffset="%s"><animate attributeName="stroke-dashoffset" '
                 'values="%s" keyTimes="%s" dur="%ss" repeatCount="indefinite"/></line>'
                 % (primitives.num(x), primitives.num(cy),
                    primitives.num(float(x) + float(w)), primitives.num(cy),
                    color, primitives.num(h), primitives.num(w),
                    primitives.num(initial), values, keys, primitives.num(dur)))
    return track_line + "\n" + fill_line


def preview_html(svg: str, *, name: str, w: int, h: int, summary: str) -> str:
    """Self-contained, JS-free 750/430 two-column preview page."""
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(name)s · 750/430 预览</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #E8E1D4; color: #20241F;
         font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }
  .stage { display: flex; gap: 28px; align-items: flex-start; justify-content: center;
           padding: 24px; }
  .col { flex: 0 0 auto; min-width: 0; max-width: 100%%; }
  .cap { font-size: 13px; line-height: 1.6; color: #6B6458; margin: 0 0 8px 4px;
         letter-spacing: .5px; }
  .full-scroll { width: 750px; overflow-x: auto; background: #FFFFFF;
                 border-radius: 18px; box-shadow: 0 18px 50px rgba(45,36,22,.16); }
  .full-scroll svg { display: block; border-radius: 18px; overflow: hidden; }
  .phone { width: 430px; background: #FFFFFF; border-radius: 30px; padding: 12px;
           box-shadow: 0 18px 50px rgba(45,36,22,.22); }
  .phone svg { display: block; border-radius: 20px; overflow: hidden; }
  .summary { margin: 28px auto 40px; max-width: 1210px; background: #FFFDF7;
             border: 1px solid #DDD3C0; border-radius: 14px; padding: 14px 18px;
             font-size: 13px; line-height: 1.7; color: #5F5A50; }
  .summary code { font-family: ui-monospace, Menlo, Consolas, monospace;
                  font-size: 12px; color: #20241F; }
  @media (max-width: 1250px) {
    .stage { flex-direction: column; align-items: center; }
    .col { max-width: 100%%; overflow-x: auto; }
    .phone { max-width: 100%%; }
  }
</style>
</head>
<body>
<div class="stage">
  <section class="col">
    <p class="cap">750 设计宽 · 原尺寸 · 可横向滚动</p>
    <div class="full-scroll">%(svg)s</div>
  </section>
  <section class="col">
    <p class="cap">430 手机宽 · width:100%% 自动缩放</p>
    <div class="phone">%(svg)s</div>
  </section>
</div>
<div class="summary">
  <strong>%(name)s</strong> · %(w)s×%(h)s · <code>%(summary)s</code>
</div>
</body>
</html>
""" % {
        "name": primitives.esc(name),
        "w": primitives.num(w),
        "h": primitives.num(h),
        "summary": primitives.esc(summary),
        "svg": svg,
    }