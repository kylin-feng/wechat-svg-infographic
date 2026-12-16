#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Pure SVG primitives for the WeChat infographic engine.

Every function returns a string.  Nothing here reads files, keeps global
state or performs I/O.  The module depends on the standard library only.

Hard constraints (see references/template-plan.md section 1):
  * no id / class / style element / defs / a / filter / gradient / marker
  * no url(...) references
  * animation attribute names are limited to the WeChat whitelist
  * text is wrapped manually; no textLength / lengthAdjust
"""

from __future__ import annotations

import html
import math
import unicodedata
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

FONT_STACK = "PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif"

# --- colour tokens ---------------------------------------------------------

BG = "#F6F2E9"
CARD = "#FFFFFF"
INK = "#20241F"
MUTED = "#5F5A50"
SOFT = "#6F6555"
LINE = "#E7DFCF"
HAIR = "#EEE7D9"
ACCENT = "#C8553D"
ACCENT_TEXT = "#B84C33"
ACCENT_SOFT = "#F6E7D8"
DARK = "#20241F"
CREAM = "#FFF9EE"

SERIES: Tuple[Tuple[str, str], ...] = (
    ("blue", "#2F6FD0"),
    ("purple", "#6B4BB8"),
    ("red", "#C0492F"),
    ("green", "#1F7A5A"),
    ("teal", "#2C6E7A"),
    ("amber", "#8A6410"),
    ("slate", "#4A5568"),
)

PALETTE: Dict[str, str] = {
    "bg": BG,
    "card": CARD,
    "ink": INK,
    "muted": MUTED,
    "soft": SOFT,
    "line": LINE,
    "hair": HAIR,
    "accent": ACCENT,
    "accent_text": ACCENT_TEXT,
    "accent_soft": ACCENT_SOFT,
    "dark": DARK,
    "cream": CREAM,
}
PALETTE.update(dict(SERIES))

ROLE_MIN: Dict[str, Optional[float]] = {
    "title": 30.0,
    "body": 27.0,
    "label": 20.0,
    "annot": 18.0,
    "deco": None,
}
MIN_TEXT_SIZE = 18.0

NO_START = set("，。；：、）】」』！？·%,.;:)]}>”’》〉〕…—］｝")
# Opening punctuation must not be left at a line end.
NO_END = set("（【〔［｛〈《「『〖〘〚“‘")
# Punctuation that may hang at a line end.  Tokenization keeps ASCII
# punctuation inside ASCII words (1.25, 3.5%, https://...) so decimals and
# URLs are never split; these single marks can still hang when they arrive
# as standalone tokens.
HANG_PUNCT = set(NO_START)
# Typographic/CJK marks that always form their own token.
_BREAK_PUNCT = set("，。；：、）】」』！？·”’》〉〕…—］｝") | NO_END
_CLOSE_PUNCT = set("，。；：、）】」』！？·”’》〉〕…—］｝")
_OPEN_PUNCT = set(NO_END)

# Greek letters and maths operators explicitly allowed by the contract.
_EXTRA_GLYPHS = set("Σπθαβγμσλ∇≈→×≤≥↑↓")


def esc(s: object) -> str:
    """XML-escape text without touching quotes."""
    return html.escape(str(s), quote=False)


def num(v: object) -> str:
    """Format a number for an SVG attribute: 1.2300 -> 1.23, 2.0 -> 2."""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if not math.isfinite(v):
            raise ValueError("non-finite number: %r" % (v,))
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        s = ("%.4f" % v).rstrip("0").rstrip(".")
        return "0" if s in ("", "-0") else s
    return str(v)


# --- text metrics ----------------------------------------------------------

def units(s: str) -> float:
    """Width in em units: CJK 1.0, ASCII 0.55, space 0.5."""
    total = 0.0
    for ch in str(s):
        if unicodedata.combining(ch):
            continue
        if ch.isspace():
            total += 0.5
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 1.0
        else:
            total += 0.55
    return total


def width_units(s: str) -> float:
    """Alias kept for the old demo code and for readability."""
    return units(s)


def measure(s: str, size: float, spacing: float = 0) -> float:
    """Estimated pixel width of one line."""
    s = str(s)
    return units(s) * float(size) + float(spacing) * max(0, len(s) - 1)


def _tokens(s: str) -> List[str]:
    """Split into atomic tokens: CJK characters, ASCII words, spaces."""
    tokens: List[str] = []
    buf: List[str] = []

    def flush() -> None:
        if buf:
            tokens.append("".join(buf))
            del buf[:]

    for ch in str(s):
        if unicodedata.combining(ch):
            if buf:
                buf.append(ch)
            else:
                tokens.append(ch)
            continue
        if ch.isspace():
            flush()
            tokens.append(" ")
        elif (unicodedata.east_asian_width(ch) in ("W", "F")
              or ch in _BREAK_PUNCT):
            flush()
            tokens.append(ch)
        else:
            buf.append(ch)
    flush()
    return tokens


def _is_close_token(tok: str) -> bool:
    return tok in _CLOSE_PUNCT


def _is_open_token(tok: str) -> bool:
    return tok in _OPEN_PUNCT


def _wrap_kinsoku(s: str, max_px: float, hard_px: float, size: float,
                  spacing: float = 0) -> List[str]:
    """Greedy pixel wrap with CJK line-edge prohibition rules.

    ``max_px`` is the preferred width.  Closing punctuation may hang up to
    ``hard_px``; when it cannot, a whole suffix (trailing closing marks, one
    base token and any opening marks before it) moves to the next line, so
    punctuation never starts a line or ends one.  ASCII words are atomic.
    """
    if not s:
        return []
    max_px = float(max_px)
    hard_px = float(hard_px)
    if max_px <= 0 or hard_px <= 0:
        raise ValueError("wrap width must be positive")
    if hard_px < max_px - 1e-9:
        raise ValueError("wrap hard width must be >= preferred width")
    size = float(size)
    space_w = measure(" ", size, spacing)
    lines: List[str] = []
    cur: List[str] = []
    cur_w = 0.0

    def flush() -> None:
        nonlocal cur, cur_w
        line = "".join(cur).strip()
        if line:
            lines.append(line)
        cur = []
        cur_w = 0.0

    for tok in _tokens(str(s)):
        if tok == " ":
            if cur and cur_w + space_w <= max_px:
                cur.append(" ")
                cur_w += space_w
            continue
        tu = measure(tok, size, spacing)
        if not cur:
            cur = [tok]
            cur_w = tu
            continue
        if cur_w + tu <= max_px + 1e-9:
            cur.append(tok)
            cur_w += tu
            continue

        # Trailing spaces do not belong to the next line.
        while cur and cur[-1] == " ":
            cur.pop()
        if not cur:
            cur = [tok]
            cur_w = tu
            continue
        cur_w = measure("".join(cur), size, spacing)

        # 1. Never leave an opening mark at the end of a line.
        if _is_open_token(cur[-1]):
            opening: List[str] = []
            while cur and _is_open_token(cur[-1]):
                opening.insert(0, cur.pop())
            cur_w = measure("".join(cur), size, spacing) if cur else 0.0
            if cur:
                flush()
            cur = opening + [tok]
            cur_w = measure("".join(cur), size, spacing)
            continue

        # 2. Closing punctuation may hang only up to the physical width.
        if _is_close_token(tok):
            trial = measure("".join(cur) + tok, size, spacing)
            if trial <= hard_px + 1e-9:
                # Hang, but do not force a break: a following closing mark
                # must be able to pull the suffix down instead of starting
                # the next line with punctuation.
                cur.append(tok)
                continue
            # Move a whole suffix down: trailing closing marks, one base
            # token, then any opening marks directly before that base.  The
            # new line therefore cannot start with closing punctuation and
            # the old line cannot end with an opening mark.
            tail: List[str] = [tok]
            while cur and _is_close_token(cur[-1]):
                tail.insert(0, cur.pop())
            if cur:
                tail.insert(0, cur.pop())
            while cur and _is_open_token(cur[-1]):
                tail.insert(0, cur.pop())
            cur_w = measure("".join(cur), size, spacing) if cur else 0.0
            flush()
            cur = tail
            cur_w = measure("".join(cur), size, spacing)
            continue

        flush()
        cur = [tok]
        cur_w = tu
    flush()
    return lines


def wrap(s: str, max_px: float, size: float, spacing: float = 0) -> List[str]:
    """Greedy wrap in pixels; ASCII words are never split.

    Line-final closing punctuation may hang up to the requested width.
    Closing punctuation never starts a line and opening punctuation never
    ends one.  ``layout.fit`` adds the safety factor and line-count budget.
    """
    return _wrap_kinsoku(str(s), max_px, max_px, size, spacing)


def _glyph_allowed(ch: str) -> bool:
    cp = ord(ch)
    if cp > 0xFFFF:
        return False
    if ch in _EXTRA_GLYPHS:
        return True
    if cp < 0x20:
        return False
    if 0x20 <= cp <= 0x7E:
        return True
    if 0xA0 <= cp <= 0xFF:
        # Latin-1: allow middle dot, multiplication sign, accents;
        # reject superscript digits.
        return cp not in (0xB2, 0xB3, 0xB9)
    if 0x0370 <= cp <= 0x03FF:          # Greek
        return True
    if 0x2000 <= cp <= 0x206F:
        # General punctuation, but no ZWJ / word joiner / invisible marks.
        return cp not in (0x200B, 0x200C, 0x200D, 0x2060)
    if 0x2190 <= cp <= 0x22FF:          # arrows + maths operators
        return True
    if 0x3000 <= cp <= 0x303F:          # CJK punctuation
        return True
    if 0x3400 <= cp <= 0x4DBF:          # CJK ext A
        return True
    if 0x4E00 <= cp <= 0x9FFF:          # CJK unified
        return True
    if 0xFE30 <= cp <= 0xFE4F:          # CJK compatibility forms
        return True
    if 0xFF00 <= cp <= 0xFFEF:          # fullwidth forms
        return True
    return False


class GlyphError(ValueError):
    """Raised when text contains a glyph the platform cannot be trusted with."""


def check_glyphs(s: str, field: str) -> str:
    """Validate formula/text glyphs; return s unchanged or raise."""
    for ch in str(s):
        if not _glyph_allowed(ch):
            raise GlyphError(
                "%s: glyph U+%04X %r is not allowed (use _t instead of a "
                "subscript, no emoji or non-BMP characters)" % (field, ord(ch), ch)
            )
    return str(s)


# --- colour helpers --------------------------------------------------------

def _rgb(color: str) -> Tuple[int, int, int]:
    c = str(color).strip()
    if c.startswith("#"):
        c = c[1:]
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        raise ValueError("bad hex colour: %r" % (color,))
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        raise ValueError("bad hex colour: %r" % (color,))


def to_hex(rgb: Sequence[int]) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(a: str, b: str, ratio: float = 0.5) -> str:
    """Opaque sRGB mix; ratio 0 -> a, 1 -> b."""
    t = max(0.0, min(1.0, float(ratio)))
    ra, rb = _rgb(a), _rgb(b)
    return to_hex([ra[i] * (1 - t) + rb[i] * t for i in range(3)])


def tint(color: str, ratio: float = 0.12) -> str:
    """Premix with white to a solid hex (no alpha)."""
    return mix(color, "#FFFFFF", ratio)


def relative_luminance(color: str) -> float:
    def channel(v: int) -> float:
        c = v / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _rgb(color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --- text ------------------------------------------------------------------

def _check_role(role: str) -> None:
    if role not in ROLE_MIN:
        raise ValueError("unknown text role %r; use one of %s" % (role, sorted(ROLE_MIN)))


def _text_attrs(
    x: float,
    y: float,
    size: float,
    *,
    fill: str,
    weight: object = 400,
    anchor: str = "start",
    spacing: Optional[float] = None,
    opacity: Optional[float] = None,
) -> List[str]:
    attrs = [
        'x="%s"' % num(x),
        'y="%s"' % num(y),
        'font-size="%s"' % num(size),
        'fill="%s"' % fill,
    ]
    if weight not in (400, "400", None):
        attrs.append('font-weight="%s"' % num(weight))
    if anchor and anchor != "start":
        attrs.append('text-anchor="%s"' % anchor)
    if spacing:
        attrs.append('letter-spacing="%s"' % num(spacing))
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    return attrs


def text(
    x: float,
    y: float,
    s: object,
    size: float,
    *,
    fill: str,
    role: str,
    weight: object = 400,
    anchor: str = "start",
    spacing: Optional[float] = None,
    opacity: Optional[float] = None,
    anim: str = "",
) -> str:
    """One text line.  ``role`` is mandatory and kw-only by contract."""
    _check_role(role)
    size = float(size)
    value = str(s)
    if "\n" in value or "\r" in value:
        raise ValueError("text() draws one line; use lines() or wrap()")
    if role != "deco" and size < MIN_TEXT_SIZE:
        raise ValueError("%s text size %s is below the absolute minimum %s"
                         % (role, num(size), num(MIN_TEXT_SIZE)))
    attrs = _text_attrs(x, y, size, fill=fill, weight=weight, anchor=anchor,
                        spacing=spacing, opacity=opacity)
    return '<text %s>%s%s</text>' % (" ".join(attrs), anim, esc(value))


def lines(
    x: float,
    y: float,
    rows: Sequence[object],
    size: float,
    *,
    fill: str,
    role: str,
    step: Optional[float] = None,
    weight: object = 400,
    anchor: str = "start",
    spacing: Optional[float] = None,
) -> str:
    """Emit one <text> per row (no <tspan>, whose baseline is unreliable)."""
    if isinstance(rows, str):
        rows = [rows]
    rows = list(rows)
    if step is None:
        step = round(float(size) * 1.12)
    out = []
    for i, row in enumerate(rows):
        out.append(text(x, y + i * step, row, size, fill=fill, role=role,
                        weight=weight, anchor=anchor, spacing=spacing))
    return "\n".join(out)


# --- raw geometry ----------------------------------------------------------

def rect(x: float, y: float, w: float, h: float, *, fill: str = "none",
         stroke: Optional[str] = None, sw: float = 1,
         rx: float = 0, opacity: Optional[float] = None,
         anim: str = "") -> str:
    attrs = ['x="%s"' % num(x), 'y="%s"' % num(y),
             'width="%s"' % num(w), 'height="%s"' % num(h),
             'fill="%s"' % fill]
    if rx:
        attrs.append('rx="%s"' % num(rx))
    if stroke:
        attrs.append('stroke="%s"' % stroke)
        attrs.append('stroke-width="%s"' % num(sw))
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    body = " ".join(attrs)
    return ("<rect %s>%s</rect>" % (body, anim)) if anim else ("<rect %s/>" % body)


def line(x1: float, y1: float, x2: float, y2: float, *, stroke: str,
         w: float = 1, opacity: Optional[float] = None,
         dash: Optional[str] = None, cap: Optional[str] = None,
         anim: str = "") -> str:
    attrs = ['x1="%s"' % num(x1), 'y1="%s"' % num(y1),
             'x2="%s"' % num(x2), 'y2="%s"' % num(y2),
             'stroke="%s"' % stroke, 'stroke-width="%s"' % num(w)]
    if dash:
        attrs.append('stroke-dasharray="%s"' % dash)
    if cap:
        attrs.append('stroke-linecap="%s"' % cap)
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    body = " ".join(attrs)
    return ("<line %s>%s</line>" % (body, anim)) if anim else ("<line %s/>" % body)


def circle(cx: float, cy: float, r: float, *, fill: str,
           stroke: Optional[str] = None, sw: float = 1,
           opacity: Optional[float] = None, anim: str = "") -> str:
    attrs = ['cx="%s"' % num(cx), 'cy="%s"' % num(cy), 'r="%s"' % num(r),
             'fill="%s"' % fill]
    if stroke:
        attrs.append('stroke="%s"' % stroke)
        attrs.append('stroke-width="%s"' % num(sw))
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    body = " ".join(attrs)
    return ("<circle %s>%s</circle>" % (body, anim)) if anim else ("<circle %s/>" % body)


def path(d: str, *, fill: str = "none", stroke: Optional[str] = None,
         sw: float = 2, opacity: Optional[float] = None,
         cap: Optional[str] = None, join: Optional[str] = None,
         dash: Optional[str] = None,
         offset: Optional[float] = None, anim: str = "") -> str:
    attrs = ['d="%s"' % d, 'fill="%s"' % fill]
    if stroke:
        attrs.append('stroke="%s"' % stroke)
        attrs.append('stroke-width="%s"' % num(sw))
    if cap:
        attrs.append('stroke-linecap="%s"' % cap)
    if join:
        attrs.append('stroke-linejoin="%s"' % join)
    if dash:
        attrs.append('stroke-dasharray="%s"' % dash)
    if offset is not None:
        attrs.append('stroke-dashoffset="%s"' % num(offset))
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    body = " ".join(attrs)
    return ("<path %s>%s</path>" % (body, anim)) if anim else ("<path %s/>" % body)


def group(content: str, *, transform: Optional[str] = None,
          opacity: Optional[float] = None, fill: Optional[str] = None,
          stroke: Optional[str] = None, sw: Optional[float] = None,
          dash: Optional[str] = None, offset: Optional[float] = None,
          cap: Optional[str] = None, join: Optional[str] = None,
          anim: str = "") -> str:
    attrs = []
    if transform:
        attrs.append('transform="%s"' % transform)
    if opacity is not None:
        attrs.append('opacity="%s"' % num(opacity))
    if fill:
        attrs.append('fill="%s"' % fill)
    if stroke:
        attrs.append('stroke="%s"' % stroke)
    if sw is not None:
        attrs.append('stroke-width="%s"' % num(sw))
    if dash:
        attrs.append('stroke-dasharray="%s"' % dash)
    if offset is not None:
        attrs.append('stroke-dashoffset="%s"' % num(offset))
    if cap:
        attrs.append('stroke-linecap="%s"' % cap)
    if join:
        attrs.append('stroke-linejoin="%s"' % join)
    head = ("<g %s>" % " ".join(attrs)) if attrs else "<g>"
    return "%s%s%s</g>" % (head, anim, content)


# --- containers ------------------------------------------------------------

def _box_xywh(box: object) -> Tuple[float, float, float, float]:
    return float(getattr(box, "x")), float(getattr(box, "y")), float(getattr(box, "w")), float(getattr(box, "h"))


def card(box: object, theme: object, *, fill: Optional[str] = None,
         stroke: Optional[str] = None, radius: float = 18,
         shadow: float = 0) -> str:
    x, y, w, h = _box_xywh(box)
    fill = fill or getattr(theme, "card", CARD)
    stroke = stroke or getattr(theme, "line", LINE)
    parts: List[str] = []
    if shadow:
        parts.append(
            '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" opacity="0.55"/>'
            % (num(x), num(y + shadow), num(w), num(h), num(radius),
               getattr(theme, "hair", HAIR))
        )
    parts.append(
        '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="1.5"/>'
        % (num(x), num(y), num(w), num(h), num(radius), fill, stroke)
    )
    return "\n".join(parts)


def badge_width(label: object, *, size: float = 20, pad: float = 10) -> float:
    return measure(str(label), size) + 2 * float(pad)


def badge(
    x: float,
    y: float,
    label: object,
    theme: object,
    *,
    role: str = "label",
    size: float = 20,
    h: float = 28,
    pad: float = 10,
    fill: Optional[str] = None,
    ink: Optional[str] = None,
    anchor: str = "left",
    opacity: Optional[float] = None,
) -> str:
    """A rounded label chip.  ``anchor`` is left / middle / right."""
    label = str(label)
    w = badge_width(label, size=size, pad=pad)
    if anchor in ("middle", "center"):
        x0 = x - w / 2
    elif anchor == "right":
        x0 = x - w
    else:
        x0 = x
    y0 = y
    fill = fill or getattr(theme, "accent_soft", ACCENT_SOFT)
    ink = ink or getattr(theme, "accent_text", ACCENT_TEXT)
    rx = min(8.0, float(h) / 2)
    rect = ('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>'
            % (num(x0), num(y0), num(w), num(h), num(rx), fill))
    baseline = float(y0) + float(h) / 2 + float(size) * 0.36
    label_text = text(x0 + w / 2, baseline, label, size, fill=ink, role=role,
                      weight=600, anchor="middle", opacity=opacity)
    return rect + "\n" + label_text


def arrow(x1: float, y1: float, x2: float, y2: float, *, color: str,
          w: float = 2.5, head: float = 10) -> str:
    """Line plus a filled triangle; never a <marker>."""
    dx, dy = float(x2) - float(x1), float(y2) - float(y1)
    length = math.hypot(dx, dy)
    if length < 0.5:
        return ""
    ux, uy = dx / length, dy / length
    head = min(float(head), length)
    bx, by = float(x2) - ux * head, float(y2) - uy * head
    px, py = -uy * head * 0.5, ux * head * 0.5
    line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>'
            % (num(x1), num(y1), num(x2), num(y2), color, num(w)))
    tri = ('<path d="M%s %s L%s %s L%s %s Z" fill="%s"/>'
           % (num(x2), num(y2), num(bx + px), num(by + py), num(bx - px), num(by - py), color))
    return line + "\n" + tri


# --- data graphics ---------------------------------------------------------

def token_bar(x: float, y: float, w: float, h: float, *, total: int,
              filled: int, color: str, track: str, gap: float = 4,
              rx: float = 4) -> str:
    """A row of cells.  Above 24 cells it degrades to a two-segment bar."""
    total = int(total)
    filled = max(0, min(total, int(filled)))
    if total <= 0:
        return ""
    if total > 24:
        return seg_bar(x, y, w, h, segments=[(filled, color), (total - filled, track)],
                       gap=gap, rx=rx, normalize=True)
    gap = float(gap)
    cw = (float(w) - gap * (total - 1)) / total
    if cw <= 0:
        raise ValueError("token_bar: width too small for %d cells" % total)
    rx = min(float(rx), cw / 2, float(h) / 2)
    out = []
    for i in range(total):
        cx = float(x) + i * (cw + gap)
        fill = color if i < filled else track
        out.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>'
                   % (num(cx), num(y), num(cw), num(h), num(rx), fill))
    return "\n".join(out)


def seg_bar(x: float, y: float, w: float, h: float, *, segments: Sequence[Tuple[float, str]],
            gap: float = 3, rx: float = 3, normalize: bool = True) -> str:
    """Multi-segment bar.  normalize=True -> weights become proportions."""
    segs = [(max(0.0, float(weight)), str(color)) for weight, color in segments]
    segs = [(weight, color) for weight, color in segs if weight > 0]
    if not segs:
        return ""
    total = sum(weight for weight, _ in segs) if normalize else 1.0
    if total <= 0:
        return ""
    gap = float(gap)
    avail = float(w) - gap * (len(segs) - 1)
    if avail <= 0:
        raise ValueError("seg_bar: width too small for %d segments" % len(segs))
    out = []
    cursor = float(x)
    right = float(x) + float(w)
    for i, (weight, color) in enumerate(segs):
        seg_w = avail * weight / total
        if normalize and i == len(segs) - 1:
            seg_w = max(0.0, right - cursor)
        seg_w = min(seg_w, max(0.0, right - cursor))
        if seg_w > 0:
            out.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>'
                       % (num(cursor), num(y), num(seg_w), num(h), num(min(rx, seg_w / 2, float(h) / 2)), color))
        cursor += seg_w + gap
    return "\n".join(out)


def success_bar(x: float, y: float, w: float, h: float, *, ratio: float,
                color: str, track: str) -> str:
    """Track line plus a fill line whose dash length encodes 0..1."""
    ratio = max(0.0, min(1.0, float(ratio)))
    cy = float(y) + float(h) / 2
    track_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>'
                  % (num(x), num(cy), num(float(x) + float(w)), num(cy), track, num(h)))
    fill_line = ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" '
                 'stroke-linecap="round" stroke-dasharray="%s" stroke-dashoffset="%s"/>'
                 % (num(x), num(cy), num(float(x) + float(w)), num(cy), color, num(h),
                    num(w), num(float(w) * (1.0 - ratio))))
    return track_line + "\n" + fill_line


def _lattice_center(box: object, cols: int, rows: int, c: int, r: int) -> Tuple[float, float]:
    bx, by, bw, bh = _box_xywh(box)
    return (bx + (c + 0.5) * bw / cols, by + (r + 0.5) * bh / rows)


def dot_lattice(box: object, *, cols: int, rows: int, nodes: Sequence[Mapping[str, object]],
                palette: Mapping[str, str], r_base: float = 4.5, r_hot: float = 6.5,
                fill: str = CARD) -> str:
    if cols <= 0 or rows <= 0:
        raise ValueError("dot_lattice: cols and rows must be positive")
    out = []
    for node in nodes:
        c, r = int(node["c"]), int(node["r"])
        if not (0 <= c < cols and 0 <= r < rows):
            raise ValueError("dot_lattice: node (%d,%d) outside %dx%d" % (c, r, cols, rows))
        tone = str(node.get("tone", "flat"))
        if tone not in palette:
            raise ValueError("dot_lattice: unknown tone %r; available %s"
                             % (tone, sorted(palette)))
        cx, cy = _lattice_center(box, cols, rows, c, r)
        radius = float(r_hot) if node.get("hot") else float(r_base)
        out.append('<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="2"/>'
                   % (num(cx), num(cy), num(radius), fill, palette[tone]))
    return "\n".join(out)


def lattice_links(box: object, *, cols: int, rows: int,
                  links: Sequence[Tuple[int, int, int, int, str]],
                  palette: Mapping[str, str], w: float = 1) -> str:
    if cols <= 0 or rows <= 0:
        raise ValueError("lattice_links: cols and rows must be positive")
    out = []
    for c1, r1, c2, r2, tone in links:
        if tone not in palette:
            raise ValueError("lattice_links: unknown tone %r; available %s"
                             % (tone, sorted(palette)))
        x1, y1 = _lattice_center(box, cols, rows, c1, r1)
        x2, y2 = _lattice_center(box, cols, rows, c2, r2)
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" '
                   'stroke-linecap="round" opacity="0.55"/>'
                   % (num(x1), num(y1), num(x2), num(y2), palette[tone], num(w)))
    return "\n".join(out)


def node_fan(box: object, *, heads: int, kv: int, color: str,
             head_r: float = 7, kv_w: float = 22, kv_h: float = 20) -> str:
    """heads query dots on top, kv blocks below, fan lines in between."""
    if heads <= 0 or kv <= 0:
        raise ValueError("node_fan: heads and kv must be positive")
    bx, by, bw, bh = _box_xywh(box)
    head_y = by + float(head_r) + 2
    kv_y = by + bh - float(kv_h) - 2
    hs = [(bx + (i + 0.5) * bw / heads, head_y) for i in range(heads)]
    if kv == 1:
        ks = [(bx + bw / 2, kv_y + kv_h / 2)]
    else:
        ks = [(bx + bw / 2 + (i - (kv - 1) / 2) * float(kv_w) * 1.8,
               kv_y + kv_h / 2) for i in range(kv)]
    lines = []
    for hx, hy in hs:
        for kx, ky in ks:
            lines.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                         'stroke-width="1.5" opacity="0.35"/>'
                         % (num(hx), num(hy), num(kx), num(ky), color))
    dots = ['<circle cx="%s" cy="%s" r="%s" fill="%s"/>'
            % (num(hx), num(hy), num(head_r), color) for hx, hy in hs]
    blocks = []
    for kx, ky in ks:
        blocks.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>'
                      % (num(kx - kv_w / 2), num(ky - kv_h / 2), num(kv_w), num(kv_h),
                         num(min(5, kv_h / 2)), color))
    return "\n".join(lines + dots + blocks)


def mini_line(box: object, *, points: Sequence[float], color: str,
              axis: bool = True, ref: Optional[float] = None,
              ref_color: Optional[str] = None, w: float = 2.5,
              dot: bool = True, axis_color: str = "#DCD3C2",
              fill: str = CARD) -> str:
    vals = [max(0.0, min(1.0, float(v))) for v in points]
    if len(vals) < 2:
        return ""
    bx, by, bw, bh = _box_xywh(box)
    pad = 4.0 if axis else 2.0
    x0, x1 = bx + pad, bx + bw - pad
    y0, y1 = by + pad, by + bh - pad
    if x1 <= x0 or y1 <= y0:
        raise ValueError("mini_line: box too small")

    def xy(i: int, v: float) -> Tuple[float, float]:
        return (x0 + (x1 - x0) * i / (len(vals) - 1), y1 - (y1 - y0) * v)

    out = []
    if axis:
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1"/>'
                   % (num(x0), num(y1), num(x1), num(y1), axis_color))
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1"/>'
                   % (num(x0), num(y0), num(x0), num(y1), axis_color))
    if ref is not None:
        ry = y1 - (y1 - y0) * max(0.0, min(1.0, float(ref)))
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5" '
                   'stroke-dasharray="4 4"/>'
                   % (num(x0), num(ry), num(x1), num(ry), ref_color or "#B9AE9B"))
    coords = [xy(i, v) for i, v in enumerate(vals)]
    d = " ".join(["M%s %s" % (num(coords[0][0]), num(coords[0][1]))] +
                 ["L%s %s" % (num(px), num(py)) for px, py in coords[1:]])
    out.append(path(d, fill="none", stroke=color, sw=w,
                    join="round", cap="round"))
    if dot:
        ex, ey = xy(len(vals) - 1, vals[-1])
        out.append('<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="2"/>'
                   % (num(ex), num(ey), num(w + 1.5), color, fill))
    return "\n".join(out)


def rail(x1: float, y1: float, x2: float, y2: float, *, color: str, w: float = 3) -> str:
    return ('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" '
            'stroke-linecap="round"/>'
            % (num(x1), num(y1), num(x2), num(y2), color, num(w)))


def milestone(cx: float, cy: float, label: object, theme: object, *,
              role: str = "label", r: float = 15, fill: Optional[str] = None,
              ink: Optional[str] = None, size: float = 20) -> str:
    fill = fill or getattr(theme, "accent", ACCENT)
    ink = ink or getattr(theme, "cream", CREAM)
    circle = ('<circle cx="%s" cy="%s" r="%s" fill="%s"/>'
              % (num(cx), num(cy), num(r), fill))
    baseline = float(cy) + float(size) * 0.36
    label_text = text(cx, baseline, label, size, fill=ink, role=role,
                      weight=600, anchor="middle")
    return circle + "\n" + label_text


def swimlane(box: object, *, rows: Sequence[Mapping[str, object]], row_h: float = 18,
             gap: float = 4, head_w: float = 64, head_size: float = 18,
             radius: float = 3, color: str = "#2F6FD0", track: str = HAIR) -> str:
    bx, by, bw, bh = _box_xywh(box)
    bar_x = bx + float(head_w)
    bar_w = bw - float(head_w)
    if bar_w <= 0:
        raise ValueError("swimlane: head_w leaves no room for bars")
    out = []
    for i, row in enumerate(rows):
        ry = by + i * (float(row_h) + float(gap))
        label = str(row.get("label", ""))
        out.append(text(bx, ry + float(row_h) * 0.78, label, head_size,
                        fill=SOFT, role="annot", weight=500))
        out.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" opacity="0.6"/>'
                   % (num(bar_x), num(ry), num(bar_w), num(row_h), num(radius), track))
        row_color = str(row.get("color", color))
        for bar in row.get("bars", []) or []:
            start, length = float(bar[0]), float(bar[1])
            if length <= 0:
                continue
            sx = bar_x + max(0.0, min(1.0, start)) * bar_w
            sw = max(0.0, min(1.0 - start, length)) * bar_w
            if sw <= 0:
                continue
            out.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"/>'
                       % (num(sx), num(ry), num(sw), num(row_h),
                          num(min(radius, sw / 2, float(row_h) / 2)), row_color))
    return "\n".join(out)


# --- icons -----------------------------------------------------------------

def _icon_shape(kind: str, color: str) -> str:
    if kind == "grid":
        return (
            '<g fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round">'
            '<rect x="4" y="4" width="24" height="24" rx="6"/>'
            '<rect x="36" y="4" width="24" height="24" rx="6"/>'
            '<rect x="4" y="36" width="24" height="24" rx="6"/>'
            '<rect x="36" y="36" width="24" height="24" rx="6" fill="%s" stroke="%s"/>'
            '</g>' % (INK, color, color)
        )
    if kind == "timeline":
        dots = "".join(
            '<circle cx="%s" cy="34" r="3.5" fill="%s" stroke="%s" stroke-width="2"/>'
            % (num(6 + i * 10), CARD, INK) for i in range(6)
        )
        return (
            '<g><line x1="4" y1="34" x2="60" y2="34" stroke="%s" stroke-width="3" stroke-linecap="round"/>'
            '%s<circle cx="6" cy="16" r="5" fill="%s"/></g>' % (INK, dots, color)
        )
    if kind == "motion":
        return (
            '<g><circle cx="16" cy="32" r="9" fill="%s" opacity="0.18"/>'
            '<circle cx="16" cy="32" r="9" fill="%s"/>'
            '<g stroke="%s" stroke-width="3" stroke-linecap="round">'
            '<line x1="32" y1="20" x2="58" y2="20"/>'
            '<line x1="32" y1="32" x2="60" y2="32"/>'
            '<line x1="32" y1="44" x2="52" y2="44"/></g></g>' % (color, color, INK)
        )
    if kind == "tap":
        return (
            '<g><rect x="6" y="6" width="40" height="52" rx="8" fill="none" stroke="%s" stroke-width="3"/>'
            '<circle cx="26" cy="32" r="7" fill="%s"/>'
            '<circle cx="26" cy="32" r="12" fill="none" stroke="%s" stroke-width="2" opacity="0.35"/>'
            '<path d="M42 42 L58 49 L51 51 L55 59 L51 61 L47 53 L43 57 Z" fill="%s"/></g>'
            % (INK, color, color, INK)
        )
    if kind == "shield":
        return (
            '<g><path d="M32 4 L56 12 V30 C56 44 45 54 32 60 C19 54 8 44 8 30 V12 Z" '
            'fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round"/>'
            '<path d="M20 32 L29 41 L45 23" fill="none" stroke="%s" stroke-width="4" '
            'stroke-linecap="round" stroke-linejoin="round"/></g>' % (INK, color)
        )
    if kind == "phone":
        return (
            '<g><rect x="14" y="4" width="36" height="56" rx="8" fill="none" stroke="%s" stroke-width="3"/>'
            '<line x1="28" y1="10" x2="36" y2="10" stroke="%s" stroke-width="2" stroke-linecap="round"/>'
            '<circle cx="32" cy="34" r="10" fill="none" stroke="%s" stroke-width="3"/>'
            '<path d="M27 34 L31 38 L38 29" fill="none" stroke="%s" stroke-width="3" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle cx="32" cy="34" r="13" fill="none" stroke="%s" stroke-width="1.5" opacity="0.25"/></g>'
            % (INK, INK, color, color, color)
        )
    raise ValueError("unknown icon %r; available %s"
                     % (kind, ["grid", "timeline", "motion", "tap", "shield", "phone"]))


def icon(kind: str, x: float, y: float, *, color: str, scale: float = 1.0) -> str:
    """Static 64x64 semantic icon."""
    inner = _icon_shape(kind, color)
    if scale == 1.0:
        return '<g transform="translate(%s %s)">%s</g>' % (num(x), num(y), inner)
    return '<g transform="translate(%s %s) scale(%s)">%s</g>' % (num(x), num(y), num(scale), inner)


def _icon_motion(kind: str, color: str) -> str:
    """The six demo-micro-animations, copied as local overlays."""
    if kind == "grid":
        return ('<rect x="36" y="36" width="24" height="24" rx="6" fill="%s" '
                'stroke="%s"><animate attributeName="opacity" values="0.35;1;0.35" '
                'dur="3s" repeatCount="indefinite"/></rect>' % (color, color))
    if kind == "timeline":
        return ('<circle cx="6" cy="16" r="5" fill="%s">'
                '<animateTransform attributeName="transform" type="translate" '
                'values="0 0;48 0;48 0;0 0" keyTimes="0;0.45;0.55;1" dur="6s" '
                'repeatCount="indefinite"/></circle>' % color)
    if kind == "motion":
        return ('<circle cx="16" cy="32" r="9" fill="%s">'
                '<animateTransform attributeName="transform" type="translate" '
                'values="0 0;8 0;0 0" dur="2.4s" repeatCount="indefinite"/>'
                '</circle>' % color)
    if kind == "tap":
        return ('<g transform="translate(26 32)"><g>'
                '<animateTransform attributeName="transform" type="scale" '
                'values="1;2.4" dur="2s" repeatCount="indefinite"/>'
                '<animate attributeName="opacity" values="0.55;0" dur="2s" '
                'repeatCount="indefinite"/>'
                '<circle cx="0" cy="0" r="7" fill="none" stroke="%s" '
                'stroke-width="2"/></g></g>' % color)
    if kind == "shield":
        return ('<path d="M20 32 L29 41 L45 23" fill="none" stroke="%s" '
                'stroke-width="4" stroke-linecap="round" stroke-linejoin="round" '
                'stroke-dasharray="40" stroke-dashoffset="40">'
                '<animate attributeName="stroke-dashoffset" '
                'values="0;0;0;40;0" keyTimes="0;0.6;0.8;0.85;1" dur="3s" '
                'repeatCount="indefinite"/></path>' % color)
    if kind == "phone":
        return ('<circle cx="32" cy="34" r="13" fill="none" stroke="%s" '
                'stroke-width="1.5" opacity="0.25">'
                '<animate attributeName="opacity" values="0.15;0.5;0.15" '
                'dur="2.6s" repeatCount="indefinite"/></circle>' % color)
    raise ValueError("unknown icon %r" % kind)


def icon_animated(kind: str, x: float, y: float, *, color: str, slot: int,
                  n: int, dur: float) -> str:
    """Animated icon; the slot gate alone sets 1.0 active / 0.72 idle."""
    inner = _icon_shape(kind, color)
    motion = _icon_motion(kind, color)
    gate = anim_opacity(slot, n, dur, active=1.0, idle=0.72)
    return ('<g transform="translate(%s %s)"><g>%s%s%s</g></g>'
            % (num(x), num(y), inner, motion, gate))


# --- animation helpers (return only the animation fragment) ----------------

def _keytimes(times: Iterable[float]) -> str:
    vals = [float(t) for t in times]
    if not vals:
        raise ValueError("empty keyTimes")
    for a, b in zip(vals, vals[1:]):
        if b <= a:
            raise ValueError("keyTimes must be strictly increasing: %r" % (vals,))
    if vals[0] < 0 or vals[-1] > 1:
        raise ValueError("keyTimes must be within 0..1: %r" % (vals,))
    return ";".join("%.5f" % v for v in vals)


def anim_opacity(i: int, n: int, dur: float, *, active: float = 1.0,
                 idle: float = 0.0) -> str:
    """Discrete slot highlight: only slot i is active."""
    n = int(n)
    if n <= 0:
        raise ValueError("anim_opacity: n must be positive")
    if not 0 <= int(i) < n:
        raise ValueError("anim_opacity: slot %d outside 0..%d" % (i, n - 1))
    vals = [float(idle)] * n
    vals[int(i)] = float(active)
    keys = _keytimes(k / n for k in range(n))
    return ('<animate attributeName="opacity" values="%s" keyTimes="%s" dur="%ss" '
            'repeatCount="indefinite" calcMode="discrete"/>'
            % (";".join(num(v) for v in vals), keys, num(dur)))


def anim_translate(values: Sequence[object], key_times: Sequence[float], dur: float) -> str:
    """One animateTransform driving a group by relative offsets."""
    offsets = []
    for value in values:
        if isinstance(value, str):
            offsets.append(value)
        else:
            dx, dy = value
            offsets.append("%s %s" % (num(dx), num(dy)))
    if len(offsets) != len(key_times):
        raise ValueError("anim_translate: %d values but %d keyTimes"
                         % (len(offsets), len(key_times)))
    return ('<animateTransform attributeName="transform" type="translate" values="%s" '
            'keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
            % (";".join(offsets), _keytimes(key_times), num(dur)))


def anim_scale(values: Sequence[float], key_times: Sequence[float], dur: float) -> str:
    """One animateTransform type=scale; values are unitless scale factors."""
    vals = [float(v) for v in values]
    if len(vals) != len(key_times):
        raise ValueError("anim_scale: %d values but %d keyTimes"
                         % (len(vals), len(key_times)))
    return ('<animateTransform attributeName="transform" type="scale" values="%s" '
            'keyTimes="%s" dur="%ss" repeatCount="indefinite"/>'
            % (";".join(num(v) for v in vals), _keytimes(key_times), num(dur)))


def anim_pulse(dur: float = 4.0, *, low: float = 0.35, high: float = 1.0,
               attribute: str = "opacity") -> str:
    """Three-keyframe breathing loop (low -> high -> low)."""
    dur = float(dur)
    if dur <= 0:
        raise ValueError("anim_pulse: dur must be positive")
    if attribute not in ("opacity", "scale"):
        raise ValueError("anim_pulse: attribute must be opacity or scale")
    if attribute == "scale":
        return anim_scale([low, high, low], [0, 0.5, 1], dur)
    return ('<animate attributeName="opacity" values="%s;%s;%s" keyTimes="0;0.5;1" '
            'dur="%ss" repeatCount="indefinite"/>'
            % (num(low), num(high), num(low), num(dur)))


def anim_dash(length: float, *, start: float, end: float, dur: float) -> str:
    """Grow a dashed/offset stroke from full length to zero during [start,end]."""
    length = float(length)
    dur = float(dur)
    if length <= 0 or dur <= 0:
        raise ValueError("anim_dash: length and dur must be positive")
    if end <= start:
        raise ValueError("anim_dash: end must be greater than start")
    if start <= 0:
        if end >= dur:
            values = "%s;0" % num(length)
            keys = "0;1"
        else:
            values = "%s;0;0" % num(length)
            keys = _keytimes([0, end / dur, 1])
    elif end >= dur:
        values = "%s;%s;0" % (num(length), num(length))
        keys = _keytimes([0, start / dur, 1])
    else:
        values = "%s;%s;0;0" % (num(length), num(length))
        keys = _keytimes([0, start / dur, end / dur, 1])
    return ('<animate attributeName="stroke-dashoffset" values="%s" keyTimes="%s" '
            'dur="%ss" repeatCount="indefinite"/>' % (values, keys, num(dur)))