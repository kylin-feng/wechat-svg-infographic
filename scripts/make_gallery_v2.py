#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build a single self-contained HTML gallery for the ten V2 SVGs."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERIES = ROOT / "out" / "series-v2"
OUT = SERIES / "gallery.html"
NESTED = ROOT.parent.name == "skills" and ROOT.parent.parent.name == ".zcode"
DELIV = ROOT.parents[2] if NESTED else ROOT
COPY = DELIV / "deliverables" / "preview-v2.html"


def main() -> int:
    manifest = json.loads((SERIES / "manifest.json").read_text(encoding="utf-8"))
    items = manifest["images"]

    nav = "".join(
        '<a href="#img-%s">%s %s</a>'
        % (item["no"], item["no"], html.escape(item["title"]))
        for item in items
    )
    cards = []
    for item in items:
        svg_path = ROOT / item["svg"]
        svg = svg_path.read_text(encoding="utf-8")
        cards.append(
            """
<section class="card" id="img-%(no)s">
  <header>
    <div class="meta"><span class="no">%(no)s</span><b>%(title)s</b><span class="tag">%(template)s</span></div>
    <button type="button" class="mini" data-replay>重播</button>
  </header>
  <div class="phone">%(svg)s</div>
</section>"""
            % {
                "no": item["no"],
                "title": html.escape(item["title"]),
                "template": html.escape(item["template"]),
                "svg": svg,
            }
        )

    doc = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 模型训练 10 张讲解图 · V2 预览</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #E8E1D4; color: #20241F; overflow-x: hidden;
         font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }
  .top { position: sticky; top: 0; z-index: 20; background: rgba(32,36,31,.96);
         color: #FFF9EE; padding: 14px 22px; display: flex; gap: 18px; align-items: center;
         flex-wrap: wrap; box-shadow: 0 6px 24px rgba(0,0,0,.16); }
  .top h1 { font-size: 18px; margin: 0; letter-spacing: .5px; }
  .top p { margin: 2px 0 0; font-size: 12px; color: #C9C1B2; }
  .actions { margin-left: auto; display: flex; gap: 8px; }
  button { border: 1px solid #6E6558; background: #2A2F27; color: #FFF9EE;
           border-radius: 999px; padding: 7px 13px; font-size: 12px; cursor: pointer; }
  button:hover { background: #3A4037; }
  nav { background: #F6F2E9; border-bottom: 1px solid #DCD3C2; padding: 10px 22px;
        display: flex; gap: 8px; overflow-x: auto; white-space: nowrap; }
  nav a { color: #5F5A50; text-decoration: none; font-size: 12px; padding: 4px 8px;
          border-radius: 6px; }
  nav a:hover { background: #EDE4D4; color: #20241F; }
  main { max-width: 980px; margin: 22px auto 60px; padding: 0 18px;
         display: grid; grid-template-columns: repeat(2, minmax(0, 430px));
         justify-content: center; gap: 22px; }
  .card { width: 100%; max-width: 430px; background: #FFFDF7; border: 1px solid #DCD3C2;
          border-radius: 20px; padding: 12px 12px 16px;
          box-shadow: 0 14px 40px rgba(45,36,22,.10); min-width: 0; }
  .card header { display: flex; align-items: center; gap: 10px; padding: 2px 4px 10px; }
  .meta { display: flex; align-items: baseline; gap: 8px; min-width: 0; }
  .no { font-size: 11px; color: #C8553D; font-weight: 700; letter-spacing: 1px; }
  .meta b { font-size: 14px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tag { font-size: 10px; color: #8A8172; border: 1px solid #DCD3C2; border-radius: 999px;
         padding: 1px 6px; flex: 0 0 auto; }
  .mini { margin-left: auto; padding: 4px 10px; font-size: 11px; }
  .phone { background: #FFFFFF; border-radius: 16px; overflow: hidden; min-width: 0; width: 100%; }
  .phone svg { display: block; width: 100% !important; max-width: 100% !important;
               height: auto !important; }
  .note { max-width: 980px; margin: 0 auto 24px; padding: 0 22px; color: #6B6458;
          font-size: 12px; line-height: 1.7; }
  .note a { color: #C8553D; }
  @media (max-width: 900px) {
    main { grid-template-columns: minmax(0, 430px); }
  }
  @media (max-width: 560px) {
    .top { padding: 12px 14px; }
    .top h1 { font-size: 15px; }
    .actions { width: 100%; margin-left: 0; }
    main { padding: 0 10px; gap: 14px; }
    nav { padding: 8px 12px; }
  }
</style>
</head>
<body>
<div class="top">
  <div><h1>AI 模型训练 10 张讲解图 · V2</h1>
  <p>750 设计宽，430 手机宽预览；24s 循环；点击图内卡片/步骤可交互</p></div>
  <div class="actions">
    <button type="button" id="toggle">全部暂停</button>
    <button type="button" id="replay">全部重播</button>
  </div>
</div>
<nav>""" + nav + """</nav>
<p class="note">本地预览，不是公众号最终渲染。微信会过滤部分标签和样式，交付的 SVG 已按约束生成；发布前仍需用预览号在 iOS/安卓真机各看一遍。静态总览见 <a href="contact-sheet.png">contact-sheet.png</a>。</p>
<main>""" + "".join(cards) + """</main>
<script>
(function () {
  const svgs = Array.from(document.querySelectorAll('.phone svg'));
  const toggle = document.getElementById('toggle');
  let paused = false;
  function each(fn) { svgs.forEach(function (svg) { try { fn(svg); } catch (e) {} }); }
  toggle.addEventListener('click', function () {
    paused = !paused;
    each(function (svg) { paused ? svg.pauseAnimations() : svg.unpauseAnimations(); });
    toggle.textContent = paused ? '全部播放' : '全部暂停';
  });
  document.getElementById('replay').addEventListener('click', function () {
    each(function (svg) { svg.setCurrentTime(0); svg.unpauseAnimations(); });
    paused = false;
    toggle.textContent = '全部暂停';
  });
  document.querySelectorAll('[data-replay]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const svg = btn.closest('.card').querySelector('svg');
      if (!svg) return;
      svg.setCurrentTime(0);
      svg.unpauseAnimations();
    });
  });
})();
</script>
</body>
</html>
"""
    OUT.write_text(doc, encoding="utf-8")
    COPY.parent.mkdir(parents=True, exist_ok=True)
    COPY.write_text(doc, encoding="utf-8")
    print("wrote %s (%.1f KB)" % (OUT, OUT.stat().st_size / 1024.0))
    print("copied %s" % COPY)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())