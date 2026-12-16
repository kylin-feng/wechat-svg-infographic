# V2 验收清单

- [ ] 10 张 `out/series-v2/<no>-<slug>.svg` 都存在，`check_svg.py` 全 PASS。
- [ ] 每张图 t=0 的静态底图能读：非当前卡/非当前步骤也有完整关键形状、标签、基准曲线/条，不是空框。
- [ ] 当前卡/步骤的动画至少有 3 个语义节拍，不是单纯呼吸或换边框。
- [ ] 机制语义正确：Transformer 多头是每头独立 K/V（配对连线，不是 all-to-all）；GQA 才是多 Q 共享 KV；因果掩码上三角遮住；量化位宽与显存数值一致。
- [ ] 动画只用 opacity、x/y/width/height、stroke-dashoffset、fill、animateTransform translate/scale/rotate。
- [ ] 无 id/class/defs/script/style 元素/a/滤镜/渐变/外链。
- [ ] 750 宽和 430 宽截图无文字溢出、无卡片遮挡、无页脚压字。
- [ ] SVG <60KB，元素 <800，动画数量可控（建议 ≤100）。
- [ ] 点击翻面/展开层仍工作，热区在动画组内部。
- [ ] 非当前卡的动画不会同时抢注意力；同一时间只有一个主高亮。
- [ ] 动画循环 24s，字幕/进度点/高亮框同步。
- [ ] 真实公众号后台、iOS/安卓真机、PC 微信未验证的项在 README 里写清。