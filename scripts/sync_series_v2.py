#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Collect the ten V2 series SVGs into a manifest and README.

Run after the template agents have written out/series-v2/<no>-<slug>.svg.
Exits 1 if any expected image is missing or fails check_svg.py.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out" / "series-v2"
CHECK = HERE / "check_svg.py"

SERIES = [
    ("01", "llm-inference", "LLM 推理加速的 8 个技巧", "grid8"),
    ("02", "post-training", "后训练四方法对比", "compare4"),
    ("03", "gradient-descent", "梯度下降的 6 个关键点", "grid6"),
    ("04", "training-pipeline", "AI 模型训练的核心结构", "mindmap"),
    ("05", "training-loop", "一次训练迭代的 5 个步骤", "steps"),
    ("06", "llm-training", "LLM 从预训练到部署的 6 个阶段", "timeline"),
    ("07", "overfitting", "过拟合 vs 正则化", "before_after"),
    ("08", "transformer", "Transformer 的 8 个部件", "grid8"),
    ("09", "attention", "注意力机制的 6 个关键点", "grid6"),
    ("10", "distributed-training", "分布式训练的 8 种方法", "grid8"),
]


def count(markup: str, pattern: str) -> int:
    return len(re.findall(pattern, markup))


def check(path: Path) -> str:
    proc = subprocess.run(
        [sys.executable, str(CHECK), str(path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    return "PASS" if proc.returncode == 0 else "FAIL"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    images = []
    failures = []
    for no, slug, title, template in SERIES:
        svg = OUT / ("%s-%s.svg" % (no, slug))
        html = OUT / ("%s-%s.html" % (no, slug))
        entry = {
            "no": no,
            "slug": slug,
            "title": title,
            "template": template,
            "svg": svg.relative_to(HERE.parent).as_posix(),
            "preview": html.relative_to(HERE.parent).as_posix(),
            "bytes": 0,
            "elements": 0,
            "animations": 0,
            "check": "MISSING",
        }
        if svg.is_file():
            markup = svg.read_text(encoding="utf-8")
            entry.update({
                "bytes": svg.stat().st_size,
                "elements": count(markup, r"<[A-Za-z]"),
                "animations": count(markup, r"<animate(?:Transform|Motion)?\b"),
                "check": check(svg),
            })
        if entry["check"] != "PASS":
            failures.append("%s %s" % (no, entry["check"]))
        images.append(entry)

    manifest = {
        "series": "AI 模型训练 10 张讲解图 · V2",
        "count": len(images),
        "images": images,
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    rows = "\n".join(
        "| {no} | {title} | {template} | {check} | {kb:.1f} KB | {animations} |".format(
            no=item["no"], title=item["title"], template=item["template"],
            check=item["check"], kb=item["bytes"] / 1024.0,
            animations=item["animations"],
        )
        for item in images
    )
    readme = f"""# AI 模型训练 10 张讲解图 · V2

V2 在 v1 的版式上增加了每张卡片的原理动画：KV 缓存、分页、FlashAttention、投机解码、连续批处理、量化、GQA、前缀缓存、Transformer 数据流、注意力 Q/K/V、分布式切分、后训练轨迹、梯度下降、训练循环、过拟合曲线。

| 序号 | 标题 | 模板 | 检查 | 体积 | 动画 |
| --- | --- | --- | --- | --- | --- |
{rows}

- SVG 可直接粘贴进公众号；HTML 是 750/430 本地预览。
- 截图在 `out/series-v2/review/`。
- 数值与轨迹为示例，不是实测结论。
- 真实公众号后台、iOS/安卓真机、PC 微信仍需预览号验证。
"""
    (OUT / "README.md").write_text(readme, encoding="utf-8")

    print("series-v2: %d/%d PASS" % (len(images) - len(failures), len(images)))
    for failure in failures:
        print("FAIL", failure)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())