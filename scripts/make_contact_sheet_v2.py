#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build a 5x2 contact sheet from representative V2 screenshots."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
REVIEW = ROOT / "out" / "series-v2" / "review"
OUT = ROOT / "out" / "series-v2" / "contact-sheet.png"

ITEMS = [
    ("01", "LLM 推理加速", "01-llm-inference-static-750.png"),
    ("02", "后训练四方法", "02-post-training-t00-750.png"),
    ("03", "梯度下降", "03-gradient-descent-t15.png"),
    ("04", "训练核心结构", "04-750.png"),
    ("05", "训练迭代", "05-training-loop-750.png"),
    ("06", "LLM 训练阶段", "06-llm-training-750.png"),
    ("07", "过拟合 vs 正则化", "07-750.png"),
    ("08", "Transformer", "08-transformer-static-750.png"),
    ("09", "注意力机制", "09-attention-t15.png"),
    ("10", "分布式训练", "10-distributed-training-static-750.png"),
]

CELL_W, CELL_H = 320, 670
LABEL_H, PAD = 26, 12
COLS, ROWS = 5, 2
HEADER = 86
W = COLS * CELL_W
H = HEADER + ROWS * CELL_H
BG = "#F6F2E9"
INK = "#20241F"
MUTED = "#6B6458"


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> int:
    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 20), "AI 模型训练 10 张讲解图 · V2", fill=INK, font=font(28))
    draw.text((24, 56), "机制动画静态代表帧", fill=MUTED, font=font(16))

    for index, (no, title, name) in enumerate(ITEMS):
        col, row = index % COLS, index // COLS
        x0 = col * CELL_W + PAD
        y0 = HEADER + row * CELL_H + 6
        draw.text((x0, y0), "%s  %s" % (no, title), fill=INK, font=font(15))
        path = REVIEW / name
        if not path.is_file():
            draw.text((x0, y0 + 40), "missing", fill="#C0492F", font=font(15))
            continue
        img = Image.open(path).convert("RGB")
        target_w = CELL_W - 2 * PAD
        ratio = target_w / img.width
        img = img.resize((target_w, int(img.height * ratio)), Image.LANCZOS)
        if img.height > CELL_H - LABEL_H - PAD:
            img = img.resize((int(img.width * (CELL_H - LABEL_H - PAD) / img.height),
                              CELL_H - LABEL_H - PAD), Image.LANCZOS)
        canvas.paste(img, (x0, y0 + LABEL_H))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT, "PNG")
    print("wrote %s (%d x %d)" % (OUT, canvas.width, canvas.height))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())