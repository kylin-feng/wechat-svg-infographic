---
name: wechat-svg-infographic
description: 公众号内联 SVG 动图、信息图与教学图生成：八格技术图解、四宫格对比、六格教学、动态思维导图、五步流程、时间线、前后对比；JSON 内容、SMIL 原理动画、静态底图、严格审计、粘贴与真机验收。
---

# 公众号 SVG 信息图

把一个主题写成 JSON，用七套模板之一生成 750 设计宽的纯 SVG+SMIL 动图，粘贴进微信公众号正文。生成器负责画布、几何、断行、动画、审计；人负责选题、字段内容、粘贴和真机验收。

当前仓库已实现七套模板。V1 示例 `out/manifest.json` 为 7/7 PASS；V2 原理动画系列 `out/series-v2/manifest.json` 为 10/10 PASS。单模板生成与检查命令已按文档原样实测；批量命令在临时输出目录实测通过。

## 适用场景

- 技术图解：8 个并列技术点、8 个参数、8 个坑，需要一屏扫读和收藏。
- 方案对比：4 种方法在同一组指标上对比，带公式、成功率、点阵或折线。
- 教学卡片：一条 6 步认知链，自动逐格高亮，点格翻面给结论。
- 概念发散：一个中心概念向 6 个方向展开，点分支看例子。
- 流程拆解：5 个有序步骤，每步有产出。
- 阶段复盘：6 个时间阶段，强调顺序和里程碑。
- 前后对照：4 个指标在两种条件下的差异，最后给一句结论。

不适用：长文阅读、强交互状态机、实时数据、音视频联动、复杂插画、精确字体排版、依赖暗色模式自动适配的视觉。

## 快速开始

以下命令在 skill 根目录执行。Python 需 3.10 以上，实测 3.12.6。

```bash
cd <skill-root>
python -X utf8 scripts/generate.py --list
python -X utf8 scripts/generate.py --template grid8 --content examples/grid8.json --out out/grid8.svg --preview out/grid8.html --strict
python -X utf8 scripts/check_svg.py out/grid8.svg
```

`--list` 输出：

```text
before_after	前后对比
compare4	四宫格方案对比
grid6	六格教学图
grid8	八格技术图解
mindmap	动态思维导图
steps	五步流程
timeline	时间线
```

生成与检查的实测输出：

```text
grid8: 18.7 KB | elements 218 | anims 9 | cards 8/8 | click 0 | body@345 12.4px | PASS
file: out\grid8.svg
size: 18.7 KB | elements: 218 | animations: 9
result: PASS (0 errors, 0 warnings)
```

打开 `out/grid8.html`：左栏是 750 原尺寸，右栏是 430 手机宽。复制 `examples/grid8.json` 改字符串，重跑生成命令即可。不要改 `scripts/`，也不要手改生成的 SVG。

## V2 原理动画

V2 不重做版式，给每张卡的迷你图加 3-5 个语义节拍：KV 缓存、分页映射、FlashAttention 瓦片搬进 SRAM、投机解码验证、连续批处理请求进出、量化位宽变窄、GQA 共享 KV、前缀命中、Transformer 数据流、注意力 Q/K/V、分布式切分、后训练轨迹、梯度下降、训练循环、过拟合曲线等。

示例在 `examples/v2/`，产物在 `out/series-v2/`：

```bash
python -X utf8 scripts/generate.py --template grid8 --content examples/v2/01-llm-inference.json --out out/series-v2/01-llm-inference.svg --preview out/series-v2/01-llm-inference.html
python -X utf8 scripts/sync_series_v2.py
python -X utf8 scripts/package_series_v2.py
```

规则：

- 先画完整静态底图，动画叠在高亮层；t=0 和非当前卡也要能读出这张卡在讲什么，不能只剩空框。
- 同一时间只有一个主高亮；非当前卡保持基准底，不抢注意力。
- 机制语义要正确：Transformer 多头是每头独立 K/V（配对线，不是 all-to-all）；GQA 才是多 Q 共享 KV；因果掩码上三角遮住；量化位宽与显存数值对齐。
- 动画只用 opacity、x/y/width/height、stroke-dashoffset、fill、animateTransform translate/scale/rotate。
- 目标 <40KB；checker 动画硬上限 50，V2 grid8 三张为 31-39 个，改内容时不要再堆。
- 设计说明见 `references/v2-design.md`，验收清单见 `references/v2-review-checklist.md`。

## 模板选择表

| 模板 | 结构 | 画布 | 循环 | 点击 | 适合的内容关系 |
| --- | --- | --- | --- | --- | --- |
| `grid8` | 2 列 × 4 行，8 张 330×310 卡 | 750×1575 | 24s，8 槽 | 0 | 8 个并列技术点，每点一张迷你示意图 |
| `compare4` | 2×2，4 张 330×510 卡 | 750×1320 | 24s，4×6s | 0 | 4 种方法同构对比，带公式、图例、成功率、点阵、折线 |
| `grid6` | 2×3，6 张 330×306 卡 | 750×1334 | 24s 主时间轴 / 六卡机制 2.0s 同步 | 6 | 一条 6 步认知链，逐格讲解，点格翻面 |
| `mindmap` | 中心 + 左右各 3 个 228×100 分支 | 750×1080 | 24s，6 支 | 6 | 一个中心概念向 6 个方向发散，点分支看例子 |
| `steps` | 纵向 5 张 610×160 卡，左侧进度轨 | 750×1200 | 15s 或 24s，5 槽 | 5 | 5 个有序步骤，每步有产出 |
| `timeline` | 纵向 6 张 594×150 卡，左侧时间轴 | 750×1280 | 24s，6 槽 | 6 | 6 个时间阶段或里程碑 |
| `before_after` | 4 行 678×132 对比行 + 结论框 | 750×1100 | 12s 或 24s，4 槽 | 4 | 4 个指标的前后差异，最后一句结论 |

## 七套模板的字段与文字预算

所有模板都有信封字段 `kicker`、`title`、`subtitle`；`kicker` 是 18 annot 的小标，`title` 是主标题，`subtitle` 是 22 label 的副标题。条目数量不符会直接报 `LayoutError`，错误信息带 `模板名.字段`。

下表字数按汉字估算。英文和数字按约 0.55 个汉字宽计算；引擎按实际字形宽度校验，超宽即报错。预算中的“硬”是代码校验，“建议”是排版经验。

| 模板 | 必填顶层字段 | 条目字段与数量 | 单条文字预算 |
| --- | --- | --- | --- |
| `grid8` | `kicker` `title` `subtitle` `cards`（8） | `no` `title` `en` `tag` `visual` `takeaway`，`visual_data` 可选 | 标题建议 ≤9（硬 282px@30）；英文建议 ≤14 ASCII（硬 282px@20）；标签建议 ≤4（硬 100px@20）；结论 2 行 ×建议 ≤10（硬 282px@27×2） |
| `compare4` | `kicker` `title` `subtitle` `cards`（4） | `label` `color` `formula` `legend`（3）`success` `lattice` `chart` `note` | 名字 ≤5（硬 266px@20）；公式 2 行 ×≤10（硬 294px@27）；图例每项 ≤4（硬 88px@20）；注释 ≤14（硬 294px@20） |
| `grid6` | `title` `captions`（6）`cards`（6）；`kicker`/`subtitle` 可选 | 卡 `title` `body` `back` `icon` | 卡标题 ≤7（硬 282px@36）；正面 2 行 ×≤10（硬 282px@27×2）；背面 3-4 行 ×≤10（硬 282px@27×4）；讲稿每格 ≤10 字符（硬） |
| `mindmap` | `kicker` `title` `subtitle` `center` `branches`（6）`captions`（6） | 中心 `title` `subtitle` `tag`；分支 `title` `detail` `example` | 中心标题 ≤3（硬 126px@34）；副标题 ≤4（硬 108px@27）；标签 ≤6 单位（硬 126px@18）；分支标题 ≤5（硬 164px@30）；细节 ≤6（硬 192px@27）；例子 2 行 ×≤9（硬 192px@20×2） |
| `steps` | `kicker` `title` `subtitle` `steps`（5）`captions`（5） | `title` `detail` `output` | 步骤标题 ≤6（硬 566px@30 单行）；细节 2 行 ×≤18（硬 566px@27×2）；产出 2 行 ×≤18（硬 566px@27×2） |
| `timeline` | `kicker` `title` `subtitle` `milestones`（6）`captions`（6） | `phase` `title` `detail` `note` | 阶段号 ≤10 单位（硬 550px@20）；标题 ≤5（硬 550px@30）；细节 2 行 ×≤17（硬 550px@27×2）；说明 2 行 ×≤17（硬 550px@27×2） |
| `before_after` | `kicker` `title` `subtitle` `left` `right` `rows`（4）`verdict` | 行 `label` `left` `right` `lv` `rv` `delta` `note` | 行标签 ≤5（硬 180px@20）；变化量 ≤4 单位（硬 140px@20）；左右值 ≤4-6（硬 240px@27）；说明 2 行 ×≤20（硬 630px@27×2）；结论 2 行 ×≤20（硬 598px@27×2） |

补充规则：

- `grid6`、`mindmap`、`steps`、`timeline`、`before_after` 有点击层；`grid8`、`compare4` 没有。点击是一次性展开，刷新文章才复位。
- `grid6` 的 `captions` 每格超过 10 个字符会被硬拒绝（`scripts/templates/grid6.py:168-171`）。其他模板的讲稿按 327px 单行实际宽度校验，建议同样控制在 10 字左右。
- `grid8`、`compare4`、`before_after` 的 `sample_data: true` 会让页脚带“示例数据”标注；`timeline` 的 `sample_data: true` 要求 `subtitle` 含“示例”。`grid6`、`mindmap`、`steps` 不读取该字段。
- `grid8` 的 `visual` 枚举是 `token_bar`、`page_bars`、`matrix_tiles`、`verify_dots`、`swimlane`、`precision_cols`、`node_fan`、`prefix_stack`；`visual_data` 省略时用各图元的默认值。
- `compare4` 的 `color` 只能取 `blue`、`purple`、`red`、`green`、`teal`、`amber`、`slate`。`lattice` 固定 5×4，`ok`/`fail`/`hot` 写稀疏坐标；`chart.points` 恰好 4 个 0..1 的值。
- `grid6` 的 `icon` 只能取 `grid`、`timeline`、`motion`、`tap`、`shield`、`phone`。

字段细节、JSON 形状和每套的几何见 `references/templates.md`。

## 生成与检查命令

```bash
# 列出模板；只扫描源码，不 import
python -X utf8 scripts/generate.py --list

# 引擎自检；不加载任何模板
python -X utf8 scripts/generate.py --selftest

# 打印模板自带的 SCHEMA；目前只有 grid8 和 grid6 有 SCHEMA
python -X utf8 scripts/generate.py --schema grid8
python -X utf8 scripts/generate.py --schema grid6

# 单模板生成；--strict 会追加 check_audit
python -X utf8 scripts/generate.py --template grid8 \
  --content examples/grid8.json --out out/grid8.svg \
  --preview out/grid8.html --strict

# 批量生成；--out 是目录，不接受 --content 或 --preview
python -X utf8 scripts/generate.py --all --out out --strict

# 批量生成并写 out/manifest.json；内部固定 strict=True
python -X utf8 scripts/generate_all.py --out out

# 检查已生成的 SVG
python -X utf8 scripts/check_svg.py out/grid8.svg
python -X utf8 scripts/check_svg.py out/grid8.svg --strict

# 检查整个目录并打印表格
python -X utf8 scripts/check_all.py --out out
python -X utf8 scripts/check_all.py --out out --strict

# 生成去掉 keyTimes 的诊断副本；不改原文件
python -X utf8 scripts/check_svg.py out/timeline.svg --strip-timing out/strip
```

判定与退出码：

- `generate.py`：0 通过，1 有错误（未加 `--strict`），2 严格审计失败或参数/读取错误。
- `generate_all.py`：0 七套全过，1 任一失败，2 配置错误。
- `check_svg.py`：0 PASS，1 FAIL，2 IO/解析错误。`--strict` 把 WARN 当 FAIL；`--strip-timing` 只写副本，不改变 PASS/FAIL。
- `check_all.py`：0 全部 PASS，1 任一 FAIL，2 没有文件或无法运行。
- `check_svg.py --strict` 和 `check_all.py --strict` 只把 WARN 当 FAIL，不跑 `check_audit`，输出里没有 `body@345`。
- `generate.py --strict`（含 `--all --strict`）和 `generate_all.py` 的摘要行包含 `body@345`；低于 12.0 会报 `A010`。当前七套都是 12.4px（27 body）。

全量回归的实测结果：

```text
generate_all: 7/7 PASS (0 errors, 0 warnings)
check_all: 7/7 PASS
```

## 粘贴进公众号

1. 生成 SVG，先跑 `check_svg.py` 确认 PASS，再打开 `out/<name>.html` 看 750 和 430 两栏。
2. 公众号后台新建图文，正文先写两行普通文字；第一行留作间隔，第二行是占位。
3. Chrome 打开后台编辑器，DevTools 选中第二行文字，右键 `Edit as HTML`，用 `out/<name>.svg` 的全文替换整个段落元素。粘贴的是完整的 `<svg ...>...</svg>`，不要放在代码块里，不要带 `<html>`。
4. 保存草稿，发预览到 iOS 和安卓各看一遍；不要只看编辑器里的效果。
5. 在 SVG 下方补一段文字版内容。SVG 内的文字不保证能被搜索和复制，也方便看不到动画的读者。
6. 发布后换一个账号再看一遍。第三方编辑器、官方草稿 API 和后台手工粘贴的过滤规则可能不同，不能假设一处通过就处处通过。

完整流程、预览号测试和常见失败修法见 `references/publishing.md`。

## 已知限制

- 平台会过滤 `<script>`、`<style>` 元素、`<defs>`、`<symbol>`、`<use>`、`<a>`、`<foreignObject>`、`<filter>`、渐变、`<pattern>`、`<clipPath>`、`<mask>`、`<marker>`、`<textPath>`；任何 `url(` 都会被拒绝。所以没有渐变、滤镜、裁剪、箭头 marker、`<use>` 复用。
- 没有 `id` 和 `class`，因此不能做“点 A 控制 B”、多格互斥展开、再点收起或多步状态机。点击只作用于动画所在的组。
- 没有 CSS 时间轴和 JavaScript；动画从文章加载时开始，不是滚动到图才播放。长序列可能在读者看到前已经播完，所以模板都用无限循环。
- 点击穿透约 600ms，连续交互要留间隔。每个可点项只放一个点击层，点开后刷新文章才复位。
- 字体只用系统字体栈 `PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif`；中文断行是生成器按字形宽度估算的，最终以 430 预览和真机为准。
- 颜色是写死的 hex，不跟随系统暗色模式；深底上的文字统一用 cream。
- 不能用外链图片或 base64 图片；`<image>` 会报 `W010`，需要走微信素材库 mmbiz 地址，本 skill 不生成图片。
- `polyline` 会报 `W010`。当前七套模板的 `mini_line` 已用 `path` 实现，实测 `out/compare4.svg` 中 `polyline` 数量为 0；如果自定义模板出现 `polyline`，改成 `path`。
- 文字宽度是估算，不是浏览器实测；如果真机溢出，优先删字或换短词，不要把字号降到角色下限以下。
- 真实公众号后台、iOS/安卓微信、PC 微信、暗色模式和官方草稿 API 的过滤结果，本仓库未验证。发布前必须按 `references/constraints.md` 的真机清单逐项验收。
- 文件预算：目标 <40KB，>50KB 警告，>60KB 硬失败；元素目标 <400，>600 警告，>800 硬失败；动画目标 <30，>40 警告，>50 硬失败；文字目标 300-350 字，>350 警告，>400 硬失败。`compare4` 当前 39.6KB / 368 元素 / 21 动画，是七套里最接近上限的，改内容时不要继续加元素。V2 grid8 三张为 29-31KB / 323-373 元素 / 31-39 动画。

## 参考文件索引

| 路径 | 内容 | 什么时候读 |
| --- | --- | --- |
| `references/templates.md` | 七套模板的 JSON schema、字段校验、几何、文字预算、示例命令、实测基线 | 填 JSON 前、查字段上限时 |
| `references/constraints.md` | 平台过滤、动画白名单、点击写法、尺寸/字号/体积预算、真机验收清单 | 改模板、排查过滤、发布前 |
| `references/content-recipes.md` | 七类内容的选题判据、结构模板、写作模板、检查清单 | 定选题和写文案时 |
| `references/publishing.md` | 公众号后台粘贴、预览号测试、常见失败与修法 | 生成完成后、发布时 |
| `references/v2-design.md` | V2 原理动画的设计目标、每张图的机制节拍、文件边界 | 做复杂技术图解时 |
| `references/v2-review-checklist.md` | V2 静态底图、机制语义、约束和 750/430 验收清单 | 生成后、发布前 |
| `references/template-plan.md` | 模板体系设计规格，含每套的几何和审计账本 | 需要理解设计来源时。第 7-10 节“模板未实现”的状态已过时，以 `scripts/templates/` 和 `out/manifest.json` 为准 |
| `references/plan-review-findings.json` | 13 条评审阻塞项、证据和严重级别（历史） | 追溯设计决策时 |
| `examples/*.json` | 七套可直接运行的内容样例 | 复制改字时 |
| `examples/v2/*.json` | 十张 AI 模型训练 V2 图的内容源 | 做系列图或改机制图时 |
| `out/manifest.json` | 七套实测的字节、元素、动画、卡片、点击、文字量、检查结果 | 对齐预期输出时 |
| `out/series-v2/manifest.json`、`README.md` | 十张 V2 图的检查结果、体积、动画数、系列说明 | 交付和验收时 |
| `out/series-v2/review/` | 750/430 静态、t=0 和中间态截图 | 目视验收动画节拍时 |
| `scripts/sync_series_v2.py`、`package_series_v2.py` | 十张图的清单/README 生成与打包 | 交付 V2 系列时 |
| `scripts/generate.py`、`check_svg.py`、`generate_all.py`、`check_all.py` | CLI 入口 | 跑命令时 |
| `scripts/svgkit/*.py` | 图元、版式、校验、渲染引擎 | 改引擎或排查错误码时 |
| `scripts/templates/*.py` | 七套模板实现 | 查某个字段的真实校验时 |
| 工作区 `reference/grid8-reference.jpg`、`reference/compare4-reference.jpg` | 视觉参考图：2×4 技术卡、2×2 对比卡 | 理解版式来源时。若 skill 被单独复制，这两张图不在 skill 目录内 |