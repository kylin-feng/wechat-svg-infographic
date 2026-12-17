<p align="center">
  <img src="docs/images/cover.jpg" alt="AI 模型训练 10 张讲解图" width="100%">
</p>

# 公众号 SVG 原理动画 · WeChat SVG Infographic

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/SVG-SMIL-C8553D?style=for-the-badge" alt="SVG SMIL">
  <img src="https://img.shields.io/badge/WeChat-公众号-07C160?style=for-the-badge&logo=wechat&logoColor=white" alt="WeChat">
  <img src="https://img.shields.io/badge/Templates-7-20241F?style=for-the-badge" alt="7 templates">
  <img src="https://img.shields.io/badge/Images-10-20241F?style=for-the-badge" alt="10 images">
</p>

**把机器学习与大模型训练，做成 10 张可交互的公众号 SVG 原理动画。**
不是静态长图，也不是网页视频：每张图保留完整静态底图，卡内迷你图在高亮时按 3-5 个节拍演示机制；无 JS、无 `id/defs`、无滤镜渐变，符合微信正文的强约束。

> 一个 Skill + 生成器 + 约束检查器：JSON 内容进，公众号可粘贴的 SVG 出。

---

## 十张图

<table>
<tr><td align="center" width="20%"><a href="out/series-v2/01-llm-inference.svg"><img src="docs/images/01-llm-inference.png" width="170" alt="LLM 推理加速的 8 个技巧"></a><br><sub><b>01</b> · LLM 推理加速的 8 个技巧</sub><br><sub>grid8</sub><br><sub>KV 缓存、分页、FlashAttention、投机解码、连续批处理、量化、GQA、前缀缓存</sub></td><td align="center" width="20%"><a href="out/series-v2/02-post-training.svg"><img src="docs/images/02-post-training.png" width="170" alt="后训练四方法对比"></a><br><sub><b>02</b> · 后训练四方法对比</sub><br><sub>compare4</sub><br><sub>SFT、离线蒸馏、OPD、GRPO 的轨迹、成功率与曲线</sub></td><td align="center" width="20%"><a href="out/series-v2/03-gradient-descent.svg"><img src="docs/images/03-gradient-descent.png" width="170" alt="梯度下降的 6 个关键点"></a><br><sub><b>03</b> · 梯度下降的 6 个关键点</sub><br><sub>grid6</sub><br><sub>损失面、梯度、学习率、batch、动量、收敛</sub></td><td align="center" width="20%"><a href="out/series-v2/04-training-pipeline.svg"><img src="docs/images/04-training-pipeline.png" width="170" alt="AI 模型训练的核心结构"></a><br><sub><b>04</b> · AI 模型训练的核心结构</sub><br><sub>mindmap</sub><br><sub>数据、前向、损失、反向、更新、评估的闭环</sub></td><td align="center" width="20%"><a href="out/series-v2/05-training-loop.svg"><img src="docs/images/05-training-loop.png" width="170" alt="一次训练迭代的 5 个步骤"></a><br><sub><b>05</b> · 一次训练迭代的 5 个步骤</sub><br><sub>steps</sub><br><sub>数据包沿采样、前向、损失、反向、更新流动</sub></td></tr>
<tr><td align="center" width="20%"><a href="out/series-v2/06-llm-training.svg"><img src="docs/images/06-llm-training.png" width="170" alt="LLM 从预训练到部署的 6 个阶段"></a><br><sub><b>06</b> · LLM 从预训练到部署的 6 个阶段</sub><br><sub>timeline</sub><br><sub>预训练、SFT、奖励模型、RLHF/DPO、评估、上线</sub></td><td align="center" width="20%"><a href="out/series-v2/07-overfitting.svg"><img src="docs/images/07-overfitting.png" width="170" alt="过拟合 vs 正则化"></a><br><sub><b>07</b> · 过拟合 vs 正则化</sub><br><sub>before_after</sub><br><sub>训练/验证曲线分叉与正则化拉回</sub></td><td align="center" width="20%"><a href="out/series-v2/08-transformer.svg"><img src="docs/images/08-transformer.png" width="170" alt="Transformer 的 8 个部件"></a><br><sub><b>08</b> · Transformer 的 8 个部件</sub><br><sub>grid8</sub><br><sub>词嵌入、位置编码、多头注意力、残差/归一化、FFN、旁路、Softmax、输出头</sub></td><td align="center" width="20%"><a href="out/series-v2/09-attention.svg"><img src="docs/images/09-attention.png" width="170" alt="注意力机制的 6 个关键点"></a><br><sub><b>09</b> · 注意力机制的 6 个关键点</sub><br><sub>grid6</sub><br><sub>Q/K/V、缩放点积、多头、因果掩码、KV 缓存、n² 复杂度</sub></td><td align="center" width="20%"><a href="out/series-v2/10-distributed-training.svg"><img src="docs/images/10-distributed-training.png" width="170" alt="分布式训练的 8 种方法"></a><br><sub><b>10</b> · 分布式训练的 8 种方法</sub><br><sub>grid8</sub><br><sub>数据/张量/流水/序列并行、ZeRO、FSDP、梯度累积、通信重叠</sub></td></tr>
</table>

<sub>数值与轨迹来自参考图或演示数据，不是实测结论。点击任意图打开 SVG；全部动图预览见 [在线预览](https://aigcbox.com.cn/works/wechat-svg-infographic/preview.html)。</sub>

## 为什么这次不一样

- **机制动画，不是装饰动画。** 旧 token 入 KV 缓存、PagedAttention 逻辑块映射物理页、FlashAttention 瓦片搬进 SRAM、投机解码逐个验证、张量按列切分、梯度沿旁路回传。
- **静态底图始终可读。** t=0 和非当前卡保留浅色基准曲线/形状；暂停、截图或文章加载慢时仍是一张完整知识海报，不会只剩空框。
- **微信约束内生成。** 无 JS、无 `id/class/defs/script/style` 元素、无 `<a>`、无滤镜/渐变/外链字体；动画只用 SMIL 白名单属性。生成后由 `check_svg.py` 逐条校验。
- **七套模板可复用。** `grid8` 八格技术图、`compare4` 四宫格对比、`grid6` 六格教学、`mindmap` 动态导图、`steps` 五步流程、`timeline` 时间线、`before_after` 前后对比。

## 快速开始

```bash
git clone https://github.com/kylin-feng/wechat-svg-infographic.git
cd wechat-svg-infographic

python -X utf8 scripts/generate.py --list
python -X utf8 scripts/generate.py --template grid8   --content examples/v2/01-llm-inference.json   --out out/series-v2/01-llm-inference.svg   --preview out/series-v2/01-llm-inference.html
python -X utf8 scripts/check_svg.py out/series-v2/01-llm-inference.svg
```

批量检查十张图：

```bash
python -X utf8 scripts/sync_series_v2.py
python -X utf8 scripts/package_series_v2.py
```

生成器负责画布、几何、断行、动画、审计；人负责选题、JSON 内容、粘贴和真机验收。不要手改生成的 SVG。

## 模板

| 模板 | 结构 | 适合 |
| --- | --- | --- |
| `grid8` | 2×4，8 张技术卡 | 8 个并列技术点、原理图解 |
| `compare4` | 2×2，4 张对比卡 | 4 种方法/方案同构对比 |
| `grid6` | 2×3，6 张教学卡 | 6 步认知链、逐格讲解、点击翻面 |
| `mindmap` | 中心 + 6 分支 | 一个中心概念发散 |
| `steps` | 5 步纵向流程 | 有序流程、每步产出 |
| `timeline` | 6 节点时间线 | 阶段、里程碑 |
| `before_after` | 4 行前后对比 | 指标差异、结论 |

## 工作原理

```text
content.json
   │
   ▼
generate.py ──► templates/<name>.py ──► canvas + primitives
   │                                      │
   │                                      ├─ 静态底图
   │                                      └─ SMIL 机制节拍
   ▼
out/*.svg ──► check_svg.py ──► 公众号正文
```

- 设计宽 750，手机按 430/375 等比缩放；正文不小于 27（约 13.5px）。
- 只使用行内属性与 SMIL；没有 `id`，所以点击热区必须放在动画组内部，不能“点 A 控制 B”。
- 无滚动触发、无暂停/状态机；动画从文章加载时开始，模板用无限循环。
- 真实公众号后台、iOS/安卓真机、PC 微信和暗色模式仍需预览号验收。

## 目录

```text
SKILL.md                 # 可直接安装的 ZCode/Hermes skill 说明
scripts/                 # 引擎、7 套模板、生成器、检查器、打包
references/              # 平台约束、模板 schema、内容配方、V2 设计
examples/                # v1 / v2 内容 JSON
out/                     # 模板示例与十张 V2 SVG
docs/images/             # README 与作品页截图
```

## 验收

- 十张 V2 图 `check_svg.py` 全部 PASS。
- 单张 16-40KB，元素 174-380，动画 21-39（硬上限 50）。
- 独立验收覆盖静态底图、机制语义、750/430 截图；因果掩码、通信重叠、PagedAttention 线/对比度等问题已修复。
- 真实微信客户端未验证；发布前用预览号在 iOS/安卓各看一遍。

## 链接

- 作品广场：https://aigcbox.com.cn/#works
- 交互预览：https://aigcbox.com.cn/works/wechat-svg-infographic/preview.html
- reveal.js 六卡同步演示：https://aigcbox.com.cn/works/wechat-svg-infographic/reveal-demo.html
- 作者：https://aigcbox.com.cn/

## License

MIT © 2026 Feng Qiming
