# 公众号 SVG 信息图 · 模板体系方案（第三版）

本文件是模板层的唯一规格源。七套模板：`grid8` / `compare4` / `grid6` / `mindmap` / `steps` / `timeline` / `before_after`。
本阶段只交付方案，**不实现模板**；第 7 节所有验收命令都只定义“怎么跑”，尚未对模板执行。

本版直接围绕已经落地的 `scripts/svgkit/*.py`、`scripts/generate.py`、`scripts/check_svg.py` 写契约，不另造一套引擎。
与第二版相比，本版做三件事：把契约改成代码的真实行为；把七套模板的几何、字段、预算、时间轴全部写死；逐条解决 `plan-review-findings.json` 的 13 条阻塞项（第 6 节）。

---

## 0 依据与实跑记录

### 0.1 读了什么

| 材料 | 读到的内容 | 用在哪 |
| --- | --- | --- |
| `reference/grid8-reference.jpg` | 2×4 八格：编号徽章、中文标题、英文名、右上标签、约 280×90 的迷你示意图、底部一句结论；页脚一行数据说明 | 4.1 的布局、字段、视觉枚举 |
| `reference/compare4-reference.jpg` | 2×2 对比卡：彩色名字胶囊、2 行公式、三色图例、成功率、点阵（三色描边 + 点大小）、成功率折线、底部注释 | 4.2 的布局、字段、视觉枚举 |
| `report.md:31-57` | 平台能力表：id/class/style/defs/渐变/滤镜/裁剪/marker/a/JS 均被过滤；点击只认 `begin="click"`；约 600ms 点击穿透；正文 677px；正文至少 27 设计 px | 第 1 节红线、尺寸与字号下限 |
| `report.md:70-122` | 六格认知链、330×306 卡片、字号/行数预算、五条教学规则 | `grid6` 的卡片规格 |
| `report.md:126-201` | 24 秒时间轴、白名单动效、点击翻面三段结构、思维导图变体 | 时间轴默认值、点击结构、`mindmap` |
| `report.md:255-259, 307` | 真实后台/真机未验证；“字幕时序被过滤”风险 | 2.5 的字幕降级设计 |
| `demo/make_svg.py:38-124` | 中英混排断行、标点悬挂、六格坐标 | 文字度量与 `grid6` 基线 |
| `demo/make_svg.py:213-221,260-270,295-302` | 离散字幕、点击热区在组内、单条 `animateTransform` 驱动高亮框 | 2.5/2.6 的动效与点击形态 |
| `demo/make_mindmap.py:16-21,44-52,114-137` | 导图坐标、连线 `stroke-dashoffset` 生长、分支翻面 | 4.4 的基线与连线画法 |
| `demo/check_svg.py:10-120` | 禁用表、动画白名单、keyTimes、体积/元素上限 | `svgkit/validate.py` 的规则来源 |
| `scripts/svgkit/primitives.py` | 全部图元、字体栈、配色、`check_glyphs`、`icon` 六种 | 3.4 的签名与 4.x 的视觉枚举 |
| `scripts/svgkit/layout.py` | `Box/grid/fit/fit_one`、页眉、字幕块、进度点、页脚 | 2.3/2.5 与 3.5 |
| `scripts/svgkit/render.py` | `Theme/Canvas/preview_html/grow_bar` | 3.6 与审计通路 |
| `scripts/svgkit/validate.py` | 禁用表、动画/begin/click 校验、`AuditSpec`、内容助手 | 3.7 与第 6 节 |
| `scripts/generate.py` | 懒加载、`run_one` 的 canvas 调用、`--strict` 触发点、CLI | 3.8、F2、F12 |
| `scripts/check_svg.py` | 只依赖 svgkit 的薄壳、`--strict`/`--strip-timing` | 3.9、F12 |
| `references/plan-review-findings.json` | 13 条阻塞项 | 第 6 节逐条解决 |

### 0.2 实跑了什么

命令的 cwd 以每条命令前的 `cd` 为准；未写 `cd` 的从 workspace 根 `C:/Users/FengQ/.zcode/workspace/draft-2fe72ab7-e8a3-4feb-ab4f-4163572903b7` 执行。

1. 引擎自检：

```
cd .zcode/skills/wechat-svg-infographic/scripts
python -X utf8 generate.py --selftest
```

输出 `selftest: ok`，退出码 0。自检覆盖图元、`fit`、`check_markup`、`check_audit`、grow_bar 边界、懒加载断言（`generate.py:291-709`）。

2. 懒加载列表：

```
cd .zcode/skills/wechat-svg-infographic/scripts
python -X utf8 generate.py --list --dump-modules
```

输出 `templates: 0` 和 `modules: (none)`，退出码 0。说明 `--list` 确实不 import 模板（`generate.py:85-96, 759-769`）。

3. 现有两套产物回归：

```
python -X utf8 .zcode/skills/wechat-svg-infographic/scripts/check_svg.py demo/teaching_6.svg demo/mindmap.svg
```

`teaching_6.svg`：18.9 KB / 210 元素 / 26 动画，`PASS (0 errors, 0 warnings)`；`mindmap.svg`：16.4 KB / 170 元素 / 38 动画，`PASS (0 errors, 0 warnings)`。退出码 0。

4. demo 字号分布（用于 F4）：

```
grep -o 'font-size="[0-9][0-9.]*"' demo/teaching_6.svg | sort | uniq -c
grep -o 'font-size="[0-9][0-9.]*"' demo/mindmap.svg | sort | uniq -c
```

`teaching_6.svg`：12×1、14×7、15×7、16×6、19×6、22×1、24×21、26×6、27×12、36×6、44×1、70×6、100×1；
`mindmap.svg`：11×2、13×7、14×1、16×6、19×12、20×7、22×1、24×6、28×6、34×1、40×1、100×1。
低于 18 的文本节点分别是 **21 个**和 **16 个**，不是第二版写的 8 个。

5. 七套布局的几何/审计预演（临时脚本，不随 skill 交付）：

```
cd C:/Users/FengQ/AppData/Local/Temp/svgkit-plan-probe
python -X utf8 -I probe.py
```

七套用本方案的卡片坐标、页脚坐标、`expect`、`frame`/`click`/`captions` 各建一个 Canvas，跑 `check_markup + check_audit`，结果 `probe: ok 0`：

| 布局 | 画布 | 内容底 | 页脚 | 元素 | 动画 | 字节 |
| --- | --- | --- | --- | --- | --- | --- |
| grid8 | 750×1450 | 1368 | 1390 | 154 | 9 | 14.3 KB |
| compare4 | 750×1320 | 1238 | 1262 | 124 | 9 | 11.7 KB |
| grid6 | 750×1334 | 1150 | 1186 | 187 | 26 | 15.6 KB |
| mindmap | 750×1080 | 885 | 932 | 130 | 26 | 12.6 KB |
| steps | 750×1200 | 1036 | 1052 | 122 | 23 | 11.4 KB |
| timeline | 750×1280 | 1116 | 1132 | 142 | 27 | 13.4 KB |
| before_after | 750×1100 | 988 | 1012 | 110 | 14 | 9.2 KB |

这些数字是“几何骨架 + 占位文字 + 真实动画形态”的预演，不是最终模板计数；它证明 2.1 的底/页脚关系和 `expect` 写法能过现有审计。`grid8/grid6/timeline` 的占位文字重复太多，触发了 `W053`（>350 字），最终示例内容按 4.x 的字数预算压到 350 以内。复跑还打印 slot/count/body：timeline `slots=6`、steps `slots=5`、mindmap `cards=6/captions=6/click=6` 且 `body@345=12.42`，七套 `check_audit` 均无 `A003`。

6. 对比度（`contrast.py`）：七个 series 色对白字 4.88-7.53；`accent #C8553D` 对白字 4.35（只做描边）；`accent_text #B84C33` 对白字 5.10（文字强调）；`cream` 对 `dark` 15.03。

7. 标题宽度（`calc.py` 与 `header_layout` 复核）：`grid8` 40px 为 502（盒 544）；`grid6` 44px 为 464；`mindmap` 40px 为 424；`steps` 44px 为 508（偏紧，本版用 42）；`timeline` 40px 为 502；`before_after` 44px 为 356。`compare4` 原拟标题“SFT、离线蒸馏、OPD、GRPO 对比”在 40px 下超宽并在 `fit_one` 报错，本版改成“四种后训练方法对比”（9 个汉字，44px 为 396）。用 `layout.header_layout` 逐套复跑，七个最终标题全部通过。

---

## 1 平台红线

来自 `report.md:31-57`，由 `validate.py` 硬化。模板作者只需要记住下面 8 条。

1. 禁止元素：`script` `style` `defs` `symbol` `use` `a` `foreignObject` `filter` `linearGradient` `radialGradient` `pattern` `clipPath` `mask` `marker` `textPath`（`validate.py:28-32`）。
2. 禁止属性：`id` `class` `href` `xlink:href` `filter` `clip-path` `mask` `marker-*` 以及任何 `on*`（`validate.py:34-38`）。
3. 任何属性值出现 `url(` 即 `E003`。没有 `url(#...)`，就没有渐变、滤镜、裁剪、marker、`<use>`。
4. 动画只允许 `animate` / `animateTransform` / `set`；`attributeName` 白名单见 `validate.py:39-43`；`animateTransform type` 只允许 `translate|scale|rotate|skewX|skewY`。
5. `begin` 只允许空、`0s`、`Xs`、`click`、`click+Xs`；`begin="click"` 必须同时 `fill="freeze"` 和 `restart="never"`，所在组初始 `opacity` 必须是 `0.001`，热区 `<rect>` 必须在组内且在内容之前（`validate.py:270-305, 367-386`）。
6. 无 CSS 时间轴、无 JS、无滚动触发、无暂停/复位。动画从文章加载即开始，全部无限循环；点击是一次性展开，刷新文章才复位。
7. 字体只用根节点字体栈 `PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif`（`primitives.py:22`，`render.py:511-514`）。中文手工断行，不依赖浏览器。
8. 根节点由 `Canvas.finish` 统一写 `width/height/viewBox` 和 `style="display:block;width:100%;height:auto;max-width:750px;margin:0 auto;"`（`render.py:507-520`）。模板不得自己拼根节点。

做不到、不要假装能做到：

- 点击后再点收起；点 A 控制 B；多格互斥展开。没有 id 就没有跨元素触发。
- 滚动进入才播放。动画在文章加载时启动，长序列可能在被看到前播完。
- 精确文字宽度。Python 侧是字形宽度估算，最终以 430 预览和真机为准。
- 暗色模式适配。颜色是写死 hex，暗色下靠“深字 + 浅卡”仍可读，但不跟随系统。
- 真机证据。`report.md:255-259` 已明确真实后台/真机未验证；本方案只能给结构性降级，不能替真机背书。

---

## 2 设计系统

### 2.1 画布、安全区与页脚

- 设计宽固定 750（手机 2 倍图）。
- 内容安全区：左右 36、上 30、下 30。记录的卡片、点击区、结论框必须满足 `x∈[36,714]`、`y∈[30,H-30]`（`validate.py:546-553`）。
- 顶部横线 y=30；左右竖线 x=18 / x=732（`layout.page_frame`，`layout.py:106-116`）。
- 页眉固定节拍：kicker 基线 66（18 annot，字距 3）、主标题 124、副标题 160（22 label）、右上装饰大数字基线 124（100 deco）。`Canvas.header` 负责（`render.py:300-324`）。
- 页脚两种形态：
  - **注释型**（无字幕）：页脚线 y、进度点圆心 y+16、右侧注释基线 y+20（`render.py:443-454`）。
  - **讲稿型**（有字幕）：页脚线 y、小标签基线 y+22（18 annot）、2 列 × 最多 3 行常显字幕，基线 y+44 起、步进 22（20 label）。字幕基础透明度 0.72，当前格 1.0；时序被过滤时最坏是整块暗一级，仍可读、不重叠（`layout.caption_block`，`layout.py:151-192`）。
  - 讲稿型不再画进度点，激活格即进度。
- **讲稿 20px 的定位（重要例外）**：`caption_block` 把讲稿固定为 20 label（`layout.py:168`，`render.py:427-430`）。报告里的 26px 是旧 demo 的单行字幕，这里改成 2×3 常显索引：20px 在 345 宽是 9.2px，低于报告建议的 24/26，但它的作用是“指出当前讲到哪一格”，完整结论已由 27 body 的卡片正文/公式/结论承担；每格必须 ≤10 字，且不得成为某条信息的唯一出处。若要 26px 讲稿，需要修改 `caption_block` 的字号与步进，属于引擎改动，本阶段不做。
- 字幕型画布统一取 `y = H - 148`，使 `caption_block` 自动补齐底部横线 `y+118 = H-30`。七套取值：

| 模板 | H | 类型 | 页脚 y | 内容底 | 说明 |
| --- | --- | --- | --- | --- | --- |
| grid8 | 1450 | 注释 | 1390 | 1368 | 8 点 + 右侧“示例数据” |
| compare4 | 1320 | 注释 | 1262 | 1238 | 4 点 + 右侧“示例数据” |
| grid6 | 1334 | 讲稿 6 | 1186 | 1150 | 底栏线 1304 |
| mindmap | 1080 | 讲稿 6 | 932 | 885 | 底栏线 1050 |
| steps | 1200 | 讲稿 5 | 1052 | 1036 | 底栏线 1170；第 6 格留空不建盒 |
| timeline | 1280 | 讲稿 6 | 1132 | 1116 | 底栏线 1250 |
| before_after | 1100 | 注释 | 1012 | 988 | 4 点 + 行点击提示 |

`Canvas.frame` 的高亮框按 `inset=6` 外扩（`render.py:355-372`），所以 halo 会到 x=30、y=190 一类位置。它是装饰，不进入 `AuditSpec.boxes`；仍必须留在 x≥18、y≥30、x≤732 的页面框内。

### 2.2 配色

全部实色，无渐变、无透明度叠加。token 定义在 `primitives.py:26-63`，`Theme.color(name)` 解析（`render.py:38-59`）。

| token | hex | 用途 | 对比（on card / on bg） |
| --- | --- | --- | --- |
| `bg` | `#F6F2E9` | 页面底 | — |
| `card` | `#FFFFFF` | 卡片 | — |
| `ink` | `#20241F` | 主文字 | 15.75 / 14.09 |
| `muted` | `#5F5A50` | 次文字 | 6.85 / 6.13 |
| `soft` | `#6F6555` | kicker/标签 | 5.72 / 5.12 |
| `line` | `#E7DFCF` | 卡片描边 | 1.32 / 1.19（装饰） |
| `hair` | `#EEE7D9` | 分隔线、轨道 | 1.23 / 1.10（装饰） |
| `accent` | `#C8553D` | 高亮描边、光晕、徽章底 | 4.35 / 3.90（**不做文字**） |
| `accent_text` | `#B84C33` | 文字强调 | 5.10 / 4.56 |
| `accent_soft` | `#F6E7D8` | 徽章底 | 1.21 / 1.08（底色） |
| `dark` | `#20241F` | 翻面底、结论框 | 15.75 / 14.09 |
| `cream` | `#FFF9EE` | 深底文字 | 15.03（对 dark） |

**深底只用 cream**：`dark #20241F` 上的文字一律 `theme.cream`（含翻面小标签、提示、点击面板 kicker、中心 tag、结论框小标题）；不得把 `soft` / `muted` / `accent_text` 放到 dark 上（`soft` 对 dark 约 2.7，低于 4.5）。`deco` 大数字允许 `cream` + `opacity` 0.12-0.18，但只做装饰。

图表 series（`primitives.SERIES`）：`blue #2F6FD0`、`purple #6B4BB8`、`red #C0492F`、`green #1F7A5A`、`teal #2C6E7A`、`amber #8A6410`、`slate #4A5568`。实测对白字 4.88-7.53，**规则：series 实底一律白字**；`--selftest` 遍历七色断言 ≥4.5（`generate.py:327-329`）。

模板需要浅色底时用 `theme.tint(name, ratio)`（sRGB 预混成实色，不是透明度，`render.py:65-66`）。JSON 里只写 token 名（如 `"blue"`、`"hair"`），由模板在调用图元前解析成 hex；图元本身只收 hex（见 F7）。

### 2.3 文字度量与断行

- 度量模型（`primitives.py:110-134`）：`units(s)` 东亚宽 1.0、ASCII 0.55、空格 0.5；`measure(s, size, spacing) = units*size + spacing*(len-1)`。
- 唯一允许的断行入口是 `layout.fit` / `layout.fit_one`（`layout.py:272-373`）：贪心、不拆 ASCII 单词、安全系数 0.96；行尾标点只在物理框仍装得下时悬挂，否则挪到下一行；超行/超宽抛 `LayoutError`，错误带 `field`。
- 行距必须显式传 `step`。`Canvas.lines` 的默认 `round(size*1.12)` 只用于宽松区域；本文件所有版式表给的都是步进值。
- 所有字段先过 `validate.check_lines(value, box_w, size, max_lines, template=NAME, field=...)` 或 `layout.fit_one`，再交给 `Canvas.text/lines`。`Canvas.text` 不收多行，收到 `\n` 直接报错。

### 2.4 字号角色与下限

`primitives.ROLE_MIN`（`primitives.py:65-72`）：

| role | 下限（设计 px） | 345 宽实渲染 | 430 宽实渲染 | 典型位置 |
| --- | --- | --- | --- | --- |
| `title` | 30 | 13.8px | 17.2px | 主标题、卡片标题 |
| `body` | 27 | 12.4px | 15.5px | 正文、公式、结论、字幕 |
| `label` | 20 | 9.2px | 11.5px | 胶囊、图例、行标签、讲稿 |
| `annot` | 18 | 8.3px | 10.3px | 示意图内部刻度、单位 |
| `deco` | 无 | 无 | 无 | 右上大数字、浅色编号 |

绝对下限 18（`deco` 除外）；`Canvas._record_text` 与 `check_audit` 都强制（`render.py:152-171`，`validate.py:478-490`）。`generate.py --strict` / `generate_all.py` 审计的 `body@345` 必须 ≥12.0（27 设计 px 得 12.42）。

编辑规则（不进代码检查）：`annot` 里的数字/词，尽量在同屏 `body` 或 `label` 出现一次；`deco` 只做装饰。

### 2.5 动效语言

只用四种动作：

1. **高亮框移动**：`Canvas.frame(cells, dur, hold_ratio=0.82, inset=6)`，一条 `animateTransform type="translate"` 按单元格步进（`render.py:326-374`）。
2. **淡入/离散提亮**：`anim_opacity(i, n, dur, active, idle)`，用 `calcMode="discrete"`（`primitives.py:956-970`）。
3. **生长**：`anim_dash(length, start, end, dur)` 驱动 `stroke-dashoffset`；`render.grow_bar` 专门画成功率条（`render.py:529-581`）。
4. **脉冲/呼吸**：`anim_pulse` / `anim_scale`，0.35→1→0.35，周期 3-4s（`primitives.py:989-1012`）。

禁止：对 `r` `cx` `cy` `x` `y` `width` `height` 做动画。`x/y/width/height` 虽在白名单，但报 `W012`（`validate.py:405-407`），一律用 `stroke-dashoffset` 代替“变长”。

模板自己写的循环 `dur` 用整数秒、`repeatCount="indefinite"`、不写 `begin`。唯一例外是 `icon_animated` 内部既有的本地微动效：它固定使用 2s / 2.4s / 2.6s / 3s / 6s（`primitives.py:900-928`），模板不得改这些值，也不得把这条规则套到 `Canvas.frame` / `anim_opacity` / `anim_dash` 的槽位时长上。

### 2.6 点击语言

唯一结构由 `Canvas.click(box, body_local)` 生成（`render.py:376-396`）：

```xml
<g transform="translate(box.x box.y)">
  <g opacity="0.001">
    <animate attributeName="opacity" begin="click" dur="0.3s"
             values="0.001;1" fill="freeze" restart="never"/>
    <rect ... fill="#20241F"/>                       <!-- 深色底板 -->
    <rect ... fill="#FFFFFF" fill-opacity="0.001"/>  <!-- 热区，必须在组内且先于内容 -->
    body_local                                       <!-- 0,0 起的局部坐标 -->
  </g>
</g>
```

四条硬规则（`validate.py:270-305` 与 F1）：

- 只有 `Canvas.click` 能生成点击层；模板不得手写点击组。
- `body_local` 一律用 `(0,0)` 起局部坐标；`Canvas.click` 内部加 `translate(box.x box.y)`。
- 初始透明度 0.001，不能 0；热区必须在动画组内、在内容之前。
- 一次性展开，刷新复位；不做收起、不做跨元素控制、不做多步状态机。点击之间至少留 600ms 的交互间隔，模板里一个可点项只放一个点击层。

### 2.7 预算

取自 `validate.py:50-55, 442-457` 与 `check_audit`：

| 指标 | 目标 | WARN | 硬上限 | 处理 |
| --- | --- | --- | --- | --- |
| SVG 字节 | <40KB | >50KB | 60KB | 超 60KB `E050` |
| 元素数 | <400 | >600 | 800 | 超 800 `E050` |
| 动画数 | <30 | >40 | 50 | 超 50 `E052`；点击层也计入 |
| 文字量 | 300-350 字 | >350 `W053` | 400 `E053` | 只审计，不进 `check_markup` |
| 正文实渲染 | body@345 ≥12px | — | — | `A010` |

注意：每个 `Canvas.click` 自带 1 个 `<animate>`，所以 `clickables` 直接加进动画数。`compare4` 的 20 点 + 31 边是元素大头，但仍低于 600。

### 2.8 审计账本（不过度设计）

只用现有 `AuditSpec` 与 `Canvas`，不新增字段、不让模板手写 AuditSpec。

模板必须做四件事，`Canvas.audit()` 就能填满 `expected/boxes/max_bottom/footer_y`：

1. 每张卡用 `Canvas.card(box, name=...)`；`cards` 计数 +1，box 进 `boxes`，底进 `max_bottom`（`render.py:284-291`）。
2. 非卡片外壳（mindmap 中心、before_after 结论框）用 `Canvas.add(svg, box=..., card=False)`；box 进 `boxes`，但不计 `cards`（`render.py:273-283`）。
3. 卡片内部的图元/文字用 `Canvas.add(svg)`（不传 box），文字若用绝对坐标会被 `_track_bottom` 记账；卡片本身的 box 已经覆盖底部。
4. 收尾 `Canvas.expect(cards=..., slots=..., captions=..., clickables=..., dots=...)`；`run_one` 的 `check_audit` 只比对这些键（`render.py:293-298`，`validate.py:512-518`）。

`max_bottom` 的来源：`Canvas.text/lines/badge/milestone` 的 `y + size*0.24`，以及所有记录 box 的 `bottom`（`render.py:173-189`）。页脚文案 `track=False`，不参与；卡片底通常就是内容底。

**局部坐标换算**：4.x 表里的“局部”只是卡片内布局坐标；`Canvas.text/lines/badge/milestone` 只收绝对页面坐标，调用前统一 `abs_x = box.x + local_x`、`abs_y = box.y + local_y`。不要用 `<g transform="translate(box.x box.y)">` 把整张卡的文字包起来，否则 `Canvas.add` 会按局部 y 记账，`max_bottom` 失真。唯一保持局部坐标的入口是 `Canvas.click(box, body_local)`，它内部自己加 translate。

`check_audit` 还会检查：`overlays == clickables`、`len(roles) == counts["texts"]`、`counts["captions"] == len(captions)`、字幕格两两不重叠且在安全区、`max_bottom < footer_y < H-30`（`validate.py:519-572`）。这些都不需要模板再算一遍。

---

## 3 文件结构与函数契约

### 3.1 目录树（目标结构；templates/、examples/、out/ 尚未创建）

```
.zcode/skills/wechat-svg-infographic/
  references/
    template-plan.md              # 本文件
    plan-review-findings.json
  scripts/
    generate.py                   # CLI，懒加载
    check_svg.py                  # 薄壳，只依赖 svgkit.validate
    svgkit/
      __init__.py                 # 只有 KIT_VERSION = "1.0.0"
      primitives.py               # 几何/文字/配色/动画助手，返回 str
      layout.py                   # Box/grid/fit + 页眉/页脚/字幕/进度点/卡片外壳
      validate.py                 # 规则表 + 审计 + 内容助手
      render.py                   # Theme/Canvas/preview_html/grow_bar
    templates/
      __init__.py                 # 空文件，禁止任何 import
      grid8.py  compare4.py  grid6.py  mindmap.py
      steps.py  timeline.py  before_after.py
  examples/
    grid8.json  compare4.json  grid6.json  mindmap.json
    steps.json  timeline.json  before_after.json
  out/                            # 生成物；.gitignore 内容为 *
```

`templates/` 目前**不存在**（`ls .zcode/skills/wechat-svg-infographic/templates` 返回 No such file or directory；`generate.py --list --dump-modules` 输出 `templates: 0` / `modules: (none)`）。`examples/` 与 `out/` 也不存在。实施第 1 步先创建 `templates/` 与空 `templates/__init__.py`，再建 `examples/`、`out/`。不需要 `fixtures/`：负样例已经在 `generate.py --selftest` 内（`generate.py:580-627`），`check_svg.py` 可以直接拿 `demo/*.svg` 做回归。

### 3.2 `templates/<name>.py` 契约

这是 F2 的解决点，以代码为准：

```python
TITLE = "八格技术图解"      # --list 用正则读，不 import
CANVAS = (750, 1450)        # (w, h)
CLICK = 0                   # 可点项数量；0 表示无点击层
NAME = "grid8"

def build(data: dict, canvas=None) -> str:
    """canvas 为 render.Canvas 或 None；None 时自建 Canvas(*CANVAS, name=NAME)。"""
    ...
    canvas = canvas or render.Canvas(*CANVAS, name=NAME)
    ...
    return canvas.finish(title=data["title"])
```

硬规则：

- 签名必须是 `build(data, canvas=None)`。`generate.py:205` 的实际调用是 `builder(data, canvas=canvas)`；只接受一个参数的 `build(data)` 会在这一行 `TypeError`。任务书里“暴露 build(data)->str”是简写，**以本契约为准**。
- 传了 canvas 就必须复用它，并返回 `canvas.finish(...)`；`generate.py:209-214` 会检查 `canvas.document` 非空且返回值与它逐字符一致（去首尾空白）。返回别的东西直接 FAIL。
- `TITLE/CANVAS/CLICK/NAME` 放在文件前 60 行；`generate.py:111-126` 的正则要求 `TITLE = "..."`、`CANVAS = (w, h)`、`CLICK = n` 各占一行。
- 模块内禁止：读写文件、`print`、`import` 其它 `templates.*`、依赖当前工作目录、自己拼 `<svg>` 根节点。
- `SCHEMA` 可选，只用于 `--schema` 打印；不参与验收。

`build` 内部顺序固定：

1. `canvas = canvas or render.Canvas(*CANVAS, name=NAME)`
2. 读字段：`validate.require` / `require_list`，数量不符直接 `LayoutError`
3. 算盒子：`layout.grid` / `layout.Box`
4. 背景层：`Canvas.frame`（有高亮框的模板先画，保证在卡片下面）
5. 卡片/外壳：`Canvas.card` / `Canvas.add(box=..., card=False)`
6. 文字与图元：全部走 `Canvas.text/lines/badge/milestone` 或带文字的 `primitives.*` + `Canvas.add`
7. 点击层：`Canvas.click`
8. 页脚：`Canvas.footer`，再 `Canvas.expect(...)`
9. `return canvas.finish(title=data["title"])`

### 3.3 文件分工（F3 的解决点）

以真实代码为准，不按旧任务书的分工：

| 文件 | 真实职责 | 依赖 |
| --- | --- | --- |
| `svgkit/primitives.py` | `esc/num/units/measure/wrap/check_glyphs`、`text/lines`、`rect/line/circle/path/group`、`card/badge/arrow`、`token_bar/seg_bar/success_bar/dot_lattice/lattice_links/node_fan/mini_line/rail/milestone/swimlane`、`icon/icon_animated`、`anim_*` | 仅 stdlib；不 import layout/render/validate |
| `svgkit/layout.py` | `Box/grid/fit/fit_one/assert_inside/boxes_overlap`、`canvas_shell/page_frame/card_shell`、`header_layout`、`caption_block`、`progress_dots`、`footer_layout` | `primitives`（`layout.py:17`） |
| `svgkit/validate.py` | 禁用表、`analyze/check_markup`、`AuditSpec/check_audit`、`require/require_list/check_lines/check_font` | `layout`、`primitives`（`validate.py:24-25`） |
| `svgkit/render.py` | `Theme`、`Canvas`、`preview_html`、`grow_bar` | `layout`、`primitives`、`validate`（`render.py:18`） |
| `scripts/generate.py` | `template_names/read_meta/load/run_one/selftest/main` | `svgkit` + `templates.<name>`（逐个懒加载） |
| `scripts/check_svg.py` | `check_markup` 的 CLI 薄壳 | 只 `svgkit.validate`（`check_svg.py:22`） |

`Canvas` 在 `render.py`，不在 `layout.py`。模板统一 `from svgkit import layout, primitives, render, validate`，用 `render.Canvas`、`layout.Box`。

### 3.4 `svgkit/primitives.py` 签名

文字：

```python
esc(s) -> str
num(v) -> str
units(s) -> float
measure(s, size, spacing=0) -> float
wrap(s, max_px, size, spacing=0) -> list[str]
check_glyphs(s, field) -> str

text(x, y, s, size, *, fill, role, weight=400, anchor="start",
     spacing=None, opacity=None, anim="") -> str
lines(x, y, rows, size, *, fill, role, step=None, weight=400,
      anchor="start", spacing=None) -> str
```

容器与箭头：

```python
card(box, theme, *, fill=None, stroke=None, radius=18, shadow=0) -> str
badge_width(label, *, size=20, pad=10) -> float
badge(x, y, label, theme, *, role="label", size=20, h=28, pad=10,
      fill=None, ink=None, anchor="left", opacity=None) -> str
arrow(x1, y1, x2, y2, *, color, w=2.5, head=10) -> str   # 线 + 三角，无 marker
```

数据图元：

```python
token_bar(x, y, w, h, *, total, filled, color, track, gap=4, rx=4) -> str
seg_bar(x, y, w, h, *, segments: list[tuple[float, str]],
        gap=3, rx=3, normalize=True) -> str
success_bar(x, y, w, h, *, ratio, color, track) -> str
dot_lattice(box, *, cols, rows, nodes, palette, r_base=4.5, r_hot=6.5,
            fill="#FFFFFF") -> str
lattice_links(box, *, cols, rows, links, palette, w=1) -> str
node_fan(box, *, heads, kv, color, head_r=7, kv_w=22, kv_h=20) -> str
mini_line(box, *, points, color, axis=True, ref=None, ref_color=None,
          w=2.5, dot=True, axis_color="#DCD3C2", fill="#FFFFFF") -> str
rail(x1, y1, x2, y2, *, color, w=3) -> str
milestone(cx, cy, label, theme, *, role="label", r=15, fill=None,
          ink=None, size=20) -> str
swimlane(box, *, rows, row_h=18, gap=4, head_w=64, head_size=18,
         radius=3, color="#2F6FD0", track="#EEE7D9") -> str
```

图标与动画：

```python
icon(kind, x, y, *, color, scale=1.0) -> str
icon_animated(kind, x, y, *, color, slot, n, dur) -> str

anim_opacity(i, n, dur, *, active=1.0, idle=0.0) -> str
anim_translate(values, key_times, dur) -> str
anim_scale(values, key_times, dur) -> str
anim_pulse(dur=4.0, *, low=0.35, high=1.0, attribute="opacity") -> str
anim_dash(length, *, start, end, dur) -> str
```

要点（都是代码事实）：

- `box` 参数是鸭子类型：只读 `.x/.y/.w/.h`（`primitives.py:510-511`），所以 `Box` 不需要被 import。传 4 元组给 `primitives.*` 不行；4 元组只被 `render.Canvas._as_box` 接受（`render.py:85-89`）。
- `text` 只画一行；`lines` 每行一个 `<text>`，不用 `<tspan>`。
- `token_bar` 超过 24 格自动退化成 `seg_bar`（`primitives.py:594-604`）。
- `seg_bar` 的 `normalize=True` 把权重归一成占比；成功率条不用它，用 `success_bar` / `grow_bar`，长度语义是 0..1 绝对比例（`primitives.py:648-659`，`render.py:529-581`）。
- `dot_lattice` 的节点形状只有两种视觉编码：`tone` 决定描边色（`palette[tone]`），`hot=True` 决定半径 `r_hot`。没有粗边、没有 ×、没有第二层圈（F10）。
- `lattice_links` 的边是直线，颜色取 `palette[tone]`，透明度 0.55 写死。
- `swimlane` 的每行可带 `color`，否则用函数参数 `color`；轨道是 `track`。
- `icon` / `icon_animated` 只认六种：`grid` `timeline` `motion` `tap` `shield` `phone`；未知 kind 直接 `ValueError`（`primitives.py:828-939`）。`icon_animated` 加一个槽位 gate（idle 0.72）加一段本地微动效。
- `check_glyphs` 允许：ASCII 0x20-0x7E、Latin-1（除上标数字）、全部希腊字母、常用标点（0x2000-0x206F，除零宽/ZWJ）、箭头与数学符号（0x2190-0x22FF）、CJK 与全角；拒绝 `ℒ`（U+2112）、Unicode 下标（如 `ₜ`）、emoji、非 BMP（`primitives.py:220-266`）。所以 `L = -Σ log πθ(y_t)`、`y ~ 老师轨迹` 合法（自检 `generate.py:318-325` 也断言了这一点），下标一律写 `_t`。

### 3.5 `svgkit/layout.py` 签名

```python
class LayoutError(ValueError): ...      # 带 field / measured / budget

@dataclass(frozen=True)
class Box:
    x: float; y: float; w: float; h: float
    right / bottom / cx / cy            # property
    inset(l=0, t=0, r=0, b=0) -> Box
    shift(dx=0, dy=0) -> Box
    rows(n, gap=0) -> list[Box]
    cols(n, gap=0) -> list[Box]

grid(x, y, cols, rows, w, h, gx=0, gy=0) -> list[Box]
fit(s, box_w, size, max_lines, *, step=None, spacing=0,
    safety=0.96, field="") -> list[str]
fit_one(s, box_w, size, *, spacing=0, safety=0.96, field="") -> str
assert_inside(box, page_w, page_h, *, margin=0, left=None, right=None,
              top=None, bottom=None, field="") -> None
boxes_overlap(a, b) -> bool

canvas_shell(w, h, theme) -> str
page_frame(w, h, theme) -> str
card_shell(box, theme, *, fill=None, stroke=None, radius=18, shadow=0) -> str
header_layout(kicker, title, subtitle, *, deco=None, title_size=44,
              page_w=750, name="") -> dict
caption_block(*, y, height, captions, dur=24.0, name="") -> dict
progress_dots(*, y, dots, dur, x0=36, gap=22, r=4,
              color=ACCENT, name="") -> dict
footer_layout(*, y, height, captions=None, dots=0, caption_dur=24.0,
              dot_dur=24.0, name="", dot_color=ACCENT) -> dict
```

`caption_block` 的事实：最多 6 条；每条先 `fit_one` 到列宽 327；`rows` 长度等于 `len(captions)`，**不会为空位建盒**；`rect` 是 `(x, baseline-14, col_w, 18)`。`footer` 把这些 rect 记进 `Canvas._captions`，并把 `counts["captions"]` 设成 `len(rows)`（`layout.py:165-179`，`render.py:419-434`）。

### 3.6 `svgkit/render.py` 签名

```python
@dataclass(frozen=True)
class Theme:
    bg/card/ink/muted/soft/line/hair/accent/accent_text/accent_soft/dark/cream
    series: tuple[tuple[str, str], ...]
    color(name) -> str
    on(color) -> str          # series 实底一律 #FFFFFF
    tint(color, ratio=0.12) -> str

class Canvas:
    __init__(w, h, *, name="", theme=None)
    theme: Theme
    text(x, y, s, size, *, fill=None, role="body", field="", weight=400,
         anchor="start", spacing=None, opacity=None) -> None
    lines(x, y, rows, size, *, fill=None, role="body", step=None, field="",
          weight=400, anchor="start", spacing=None) -> None
    badge(x, y, label, *, role="label", size=20, field="", h=28, pad=10,
          fill=None, ink=None, anchor="left", opacity=None) -> float
    milestone(cx, cy, label, *, role="label", field="", r=15,
              fill=None, ink=None, size=20) -> None
    add(svg, *, box=None, name="", card=True) -> None
    card(box, *, name="", fill=None, stroke=None, radius=18, shadow=0) -> None
    expect(**counters) -> Canvas
    header(kicker, title, subtitle, *, deco=None, title_size=44) -> None
    frame(cells, *, dur, hold_ratio=0.82, inset=6) -> None
    click(box, body_local, *, radius=18) -> None
    footer(*, y, note=None, captions=None, dots=0, caption_dur=24.0,
           dot_dur=24.0, caption_label="当前讲解") -> None
    stats() -> dict
    audit() -> AuditSpec
    finish(*, title) -> str
    document: str | None

preview_html(svg, *, name, w, h, summary) -> str
grow_bar(x, y, w, h, ratio, color, *, start, end, dur, track="#EEE7D9") -> str
```

`Canvas.add` 的 `card` 语义：给了 `box` 且 `card=True` 才计一张卡；给了 `box` 且 `card=False` 只记几何；不给 `box` 则扫描嵌入文字并按其 `y` 记 `max_bottom`（`render.py:273-283`）。

### 3.7 `svgkit/validate.py` 签名与错误码

```python
Issue(code, message) / Stats / Analysis / AuditSpec
analyze(svg) -> Analysis
check_markup(svg) -> list[Issue]
check_audit(spec, svg) -> list[Issue]
has_errors(issues) -> bool
issues_text(issues) -> str

require(data, key, *, template, path="") -> object
require_list(data, key, *, template, count=None, path="") -> list
check_lines(value, box_w, size, max_lines, *, template, field, spacing=0) -> list[str]
check_font(role, size, *, template, field) -> None
```

验收会引用的错误码：

| 码 | 含义 |
| --- | --- |
| `E001` | 禁用元素 |
| `E002` | 禁用属性 / `on*` |
| `E003` | 属性值出现 `url(` |
| `E004` | 根 style 缺 `display:block/width:100%/height:auto`，或不安全 style |
| `E010/E011` | `values` 与 `keyTimes` 数量不符 / 非严格递增 |
| `E012/W012` | 动画属性不在白名单 / 对 `x/y/width/height` 做动画 |
| `E013` | `animateTransform type` 非法 |
| `E014` | `<set>` 非 visibility |
| `E020` | `begin` 非法 |
| `E021/E022/E024` | click 缺 freeze/never、组 opacity 不是 0.001、缺热区或热区在内容后 |
| `E030/W030` | 根 `viewBox`/尺寸不匹配 / 缺 width/height |
| `E031` | `<text>` 带 textLength/lengthAdjust/transform |
| `E040` | 非 BMP/emoji |
| `E050/E052` | 超 60KB 或 800 元素 / 超 50 动画 |
| `W050/W051/W052` | 超 50KB / 600 元素 / 40 动画 |
| `A001/A002` | 角色非法 / 字号低于角色下限 |
| `A003/A004/A005` | 计数不符 / overlays≠clickables / 角色账本≠`<text>` 数 |
| `A006/A007/A008` | 字幕格重叠 / 盒越安全区 / 内容底≥页脚或页脚越界 |
| `A010` | body@345 <12px |
| `E053/W053` | 文字量 >400 / >350（只在审计） |

### 3.8 `scripts/generate.py` 的懒加载

真实行为，三条硬规则：

1. `--list`：`BASE = Path(__file__).resolve().parent`，扫 `BASE/"templates"/*.py`，排除 `__init__.py` 和 `_` 前缀；`TITLE/CANVAS/CLICK` 用正则读源码前 60 行，**不 import**（`generate.py:85-126`）。`--list --dump-modules` 输出 `modules: (none)`（已实跑）。
2. `--template X`：`NAME_RE = ^[a-z][a-z0-9_]{1,24}$`，`_template_path` 做 resolve 并确认仍在 `templates/` 下，再 `importlib.import_module("templates."+X)`，只此一次（`generate.py:99-138`）。`--dump-modules` 应只出现 `templates.X`。
3. `--selftest`：只 import `svgkit`，跑完断言 `sys.modules` 里没有 `templates.*`（`generate.py:701-703`）；已实跑 `selftest: ok`。

`--all` 逐个 import + build + validate，单个异常捕获后继续，`finally` 里 `sys.modules.pop("templates."+name)`（`generate.py:806-825`）。`--template` 的路径解析与 `--all` 都以 `BASE/SKILL_ROOT` 为准，不依赖 cwd。

CLI（与 `wechat-svg-kit.ts` 的调用一致）：

```
python -X utf8 scripts/generate.py --list
python -X utf8 scripts/generate.py --selftest
python -X utf8 scripts/generate.py --template grid8 \
  --content examples/grid8.json --out out/grid8.svg --preview out/grid8.html --strict
python -X utf8 scripts/generate.py --all --out out --strict
python -X utf8 scripts/generate.py --schema grid8
python -X utf8 scripts/generate.py --dump-modules
```

参数语义：`--content`/`--out`/`--preview` 单模板模式都是文件路径，父目录自动创建；`--all` 下 `--out` 是目录，不接受 `--content/--preview`；`--strict` 才追加 `check_audit`，任何 ERROR 退出码 2（`generate.py:216-218, 250-252`）。摘要固定一行：

```
grid8: 22.4 KB | elements 208 | anims 9 | cards 8/8 | click 0 | body@345 12.4px | PASS
```

### 3.9 `scripts/check_svg.py`

```
python -X utf8 scripts/check_svg.py out/grid8.svg [more.svg ...] [--strict] [--json] [--strip-timing DIR]
```

- 只 import `svgkit.validate`；不 import 模板、不读 JSON、不依赖 cwd（`check_svg.py:16-22`）。
- 输出 `file / size / elements / animations` + `WARN`/`FAIL` 行 + `result: PASS|FAIL (n errors, m warnings)`；退出码 0 PASS、1 FAIL、2 IO/解析错误（`check_svg.py:119-151`）。
- `--strict` 把 WARN 当错误；`--strip-timing DIR` 只写去掉 `keyTimes` 的副本，不改原文件，不参与 PASS/FAIL。
- 它可以脱离 `templates/` 与 `examples/` 单独运行，所以是七套模板的共同出口。

### 3.10 依赖方向（F13 的解决点）

真实依赖：

```
templates.*  ->  svgkit.render / layout / primitives / validate
render.py    ->  layout, primitives, validate
validate.py  ->  layout, primitives
layout.py    ->  primitives
primitives.py -> stdlib only
generate.py  ->  svgkit + 按名字 import 的单个 template
check_svg.py ->  svgkit.validate
```

`primitives` 的 box 参数不注解 `Box`，只按属性读 `x/y/w/h`，所以“primitives 不 import layout，又在签名里用 Box”这个死结不存在。`layout` 反过来 import `primitives`（`layout.py:17`）。模板里如需构造盒子，用 `layout.Box`；传给图元即可。

---

## 4 七套模板

通用约定：

- 每套的 JSON 都有信封字段 `kicker` / `title` / `subtitle`；`sample_data` 可选布尔。
- 数量写死：不符直接 `LayoutError`，错误带 `模板名.字段`。
- `sample_data: true` 且页脚是注释型时，注释必须含“示例数据”（grid8/compare4 用“示例数据 · 非实测”，before_after 用“点任意一行看结论 · 示例数据”）；讲稿型没有注释位，示例若含参考图数值，必须把“示例数据”写进 `subtitle`。
- 可点项只出现在 `grid6` / `mindmap` / `steps` / `timeline` / `before_after`；`grid8` / `compare4` 不做点击。
- 每套的 `expect` 在 4.x 里给死，模板不得多算或少算。
- 4.x 的“局部”坐标一律按 2.8 换算成绝对坐标再调 `Canvas.text/lines/badge/milestone`；只有 `Canvas.click` 的面板内容用局部坐标。
- 讲稿每格 ≤10 字（2.1 的 20px 例外）；讲稿不得是某条信息的唯一出处。

---

### 4.1 grid8 · 八格技术图解

**解决什么**：8 个并列技术点压进一屏，供扫读和收藏；信息密度最高的一套。

**示例主题**：大模型推理加速的 8 个技巧（KV 缓存、PagedAttention、FlashAttention、投机解码、连续批处理、量化、GQA/MQA、前缀缓存）。数值标注为示例。

**画布 750×1450**

```
y=30   顶线
y=66   kicker                        右上 08（100 deco）
y=124  主标题（40px）
y=160  副标题（22px）
y=200  ┌卡01 330×280┐ 18 ┌卡02┐
y=496  ┌03┐ ┌04┐        行距 16
y=792  ┌05┐ ┌06┐
y=1088 ┌07┐ ┌08┐
y=1368 内容底
y=1390 页脚线；点 cy=1406；注释基线 1410
y=1420 H-30
```

卡片 `x=(36,384)`，`y=(200,496,792,1088)`，`gx=18`，`gy=16`。`title_size=40`（44px 时标题 552 > 可用 522，`header_layout` 会报错）。

**卡片内部（局部 330×280，内宽 282）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 编号徽章 | (24,16)，高 28 | 20 label | `no` 两位，`badge_width=42`，盒宽 44 |
| 标签 | 右对齐 (306,40) | 20 label | ≤4 汉字（80px + pad） |
| 中文标题 | (24,82) | 30 title | ≤9 汉字（270px），字数预算 ≤6 |
| 英文名 | (24,106) | 20 label | 物理 ≤24 ASCII（264px）；预算 ≤14 ASCII，示例目标 10；用 PagedAttention/FlashAttention 这类 14 字名时，takeaway 压到 14 字内 |
| 迷你示意图 | (24,116) 282×84 | 内部 18 annot | 标签 ≤4 字/卡 |
| 结论 | (24,226)/(24,256)，步进 30 | 27 body | 2 行 × ≤10 汉字；整卡 ≤16 字，示例目标 14 字 |

示意图底 200，结论首行 226，间隔 26；结论末行降部 262.5 < 280。

**内容 JSON**

```json
{
  "kicker": "INFERENCE / 08",
  "title": "大模型推理加速的 8 个技巧",
  "subtitle": "vLLM 等推理框架的常见招式",
  "sample_data": true,
  "cards": [
    {"no": "01", "title": "KV 缓存", "en": "KV Cache", "tag": "显存",
     "visual": "token_bar", "visual_data": {"total": 12, "filled": 7},
     "takeaway": ["缓存 K/V，", "只算新 token"]}
  ]
}
```

字段：`cards` 恰好 8 项；每项 `no`（两位字符串）、`title`、`en`、`tag`、`visual`（枚举）、`visual_data`（对象，可省）、`takeaway`（str 或 ≤2 行 list）。

**视觉示意图枚举（8 种，一卡一种）**

| `visual` | 画法 | 默认 `visual_data` | 用到的图元 |
| --- | --- | --- | --- |
| `token_bar` | 两行 12 格：上“不缓存”全填、下“缓存”填 7 | `{"total":12,"filled":7}` | `token_bar` |
| `page_bars` | 4 段分段条，最后一段是轨道色 | `{"segments":[[3,"blue"],[2,"blue"],[1,"green"],[2,"hair"]]}` | `seg_bar` |
| `matrix_tiles` | 6×4 小方块，2 块高亮 + 箭头 + SRAM 标签 | `{"cols":6,"rows":4,"hot":[[2,1],[3,2]]}` | `rect` + `arrow` |
| `verify_dots` | 一行 4 点，3 个绿边 1 个灰边 | `{"total":4,"ok":3}` | `dot_lattice` |
| `swimlane` | 两行泳道条（静态/缓存） | `{"rows":[{"label":"静态","bars":[[0,0.3],[0.35,0.2]]},{"label":"缓存","bars":[[0.1,0.6]]}]}` | `swimlane` |
| `precision_cols` | 4 根递减竖条 + 位宽标签 | `{"bars":[14,6,2,0.5]}` | `rect`（模板本地画） |
| `node_fan` | 上排 8 个 Q 头、下排 2 个 KV 块、扇形线 | `{"heads":8,"kv":2}` | `node_fan` |
| `prefix_stack` | 3 条不同长度的堆叠条 + 请求标签 | `{"bars":[0.8,0.5,0.3]}` | `seg_bar`（单段） |

未知 `visual` 报 `KeyError` 并列出可用值；`visual_data` 省略时用默认值，所以单卡也能 build。

**动画时间轴**：24s，8 槽 ×3s。`Canvas.frame` 停留 2.46s、移动 0.54s（`hold_ratio=0.82`）；页脚 8 个点用 `anim_opacity` 离散同步。示意图静态，不加循环微动效，总动画 9 个（frame 1 + dots 8）。

**点击**：无。字段里没有可展开文本，加点击层要新增字段并多约 100 个元素，收益低于密度损失。

**审计**：`expect(cards=8, slots=8, dots=8)`；`clickables=0`；内容底 1368 < 页脚 1390；`body@345=12.4`。

**预算**：骨架预演 154 元素 / 9 动画 / 14.3KB；最终上限 260 元素 / 9 动画 / 24KB / 文字 ≤350（目标 320-345）。

---

### 4.2 compare4 · 四宫格方案对比

**解决什么**：四种方法同构对比，公式、图例、成功率、点阵、折线、注释一次对齐。

**示例主题**：SFT、离线蒸馏、OPD、GRPO 四种后训练方法对比。成功率与轨迹标注为示例。

**画布 750×1320**

```
y=124 主标题（44px，四种后训练方法对比）
y=160 副标题（22px）
y=200 ┌卡A 330×510┐ 18 ┌卡B┐     x=36 / 384
y=728 ┌卡C┐          ┌卡D┐
y=1238 内容底
y=1262 页脚线；点 cy=1278；注释 1282
y=1290 H-30
```

卡片 330×510，`x=(36,384)`，`y=(200,728)`，`gx=18`，`gy=18`。两卡加间距 = 330×2+18=678，正好是 36..714 的安全区宽（F5）。

**卡片内部（局部 330×510，内宽 294）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 名字胶囊 | 居中 (cx,16)，高 30 | 20 label，白字实底 | ≤5 汉字 |
| 公式 | 居中 (cx,88)/(cx,118)，步进 30 | 27 body | 2 行，每行 ≤294px |
| 图例 | (18,152)，点 r=5 | 20 label | 3 项，每项 ≤4 字，总宽 ≤294 |
| 成功率 | 右对齐 (312,182) | 20 label | “成功率 66%” |
| 成功率条 | (18,190) 294×6 | — | 填充 = `success/100` |
| 点阵 | (18,206) 294×150 | 无文字 | 5×4=20 点 + 31 边 |
| 折线图 | (18,372) 294×86 | 刻度 18 annot | 4 点 + 100% 参考虚线 |
| 注释 | (18,490) | 20 label | 1 行 ≤14 汉字（280px） |

注：图例和成功率分成两行（152 / 182），否则 3 项图例约 226px + 成功率 123px 会超过 294。

**内容 JSON**

```json
{
  "kicker": "POST-TRAIN / 04",
  "title": "四种后训练方法对比",
  "subtitle": "SFT、离线蒸馏、OPD、GRPO · 示例数据",
  "sample_data": true,
  "cards": [
    {"label": "SFT", "color": "blue",
     "formula": ["L = -Σ log πθ(y_t)", "y ~ 老师轨迹"],
     "legend": [{"k": "ok", "text": "推高"}, {"k": "fail", "text": "压低"},
                {"k": "flat", "text": "几乎没推"}],
     "success": 66,
     "lattice": {"cols": 5, "rows": 4,
                 "ok": [[4,1],[4,2]], "fail": [[2,1]], "hot": [[3,2]]},
     "chart": {"points": [0.04, 0.10, 0.66, 0.71], "xmax": 60, "ref": 1.0},
     "note": "边色=结果 · 大点=常走"}
  ]
}
```

字段：

- `cards` 恰好 4 项；`label` 1 行；`color` 必须是 `theme.series` 的键（7 个），非法键报错并列出可用键。
- `formula` 是 str（自动断 2 行）或 ≤2 行 list；每行过 `check_glyphs` 与 `check_lines(294, 27, 2)`。
- `legend` 恰好 3 项，`k` 只能是 `ok/fail/flat`（与 `dot_lattice` 的 tone 同一套词，F10）；`text` ≤4 字。
- `success` 0-100 整数；`render.grow_bar(ratio=success/100)` 画轨道 + 填充，`stroke-dashoffset` 从 0 长到目标。
- `lattice`：`cols=5, rows=4`；`ok/fail/hot` 都是 `[c,r]` 稀疏坐标，模板展开成 20 个节点（默认 `flat`、`hot=False`），再按右邻 + 下邻自动生成 31 条边，边的 tone 取起点节点。这样 JSON 不用写 31 条边。`palette` 固定为 `ok→green`、`fail→red`、`flat→muted`；图例圆点与点阵描边用同一套。
- `chart.points` 4 个 0..1 的 y，x 均匀分布到 `xmax`；`ref=1.0` 画虚线；刻度标签由模板补 18 annot。
- `note` 只允许描述实际存在的两种编码：描边色=结果、点大小=常走。**不要写“粗边/×/绿圈”**，`dot_lattice` 没有这些能力。

**视觉示意图类型**：彩色胶囊、2 行公式、三色图例、成功率条、5×4 点阵 + 31 条三色直线、4 点迷你折线 + 100% 参考虚线、单行注释。不使用 `node_fan`（它是单向扇，不是双向网格）。

**未验证风险 R1（polyline）**：`mini_line` 输出 `<polyline>`（`primitives.py:766-768`）；`demo/teaching_6.svg` 与 `demo/mindmap.svg` 的 `<polyline>` 计数都是 0，validate 也不检查该元素，所以它在公众号的过滤行为**未被验证**。本方案保留 `mini_line`，但发布前必须真机确认；若被过滤，模板本地改用 `<path d="M... L...">` 重画同一组点（坐标不变），不改共享图元。

**动画时间轴**：16s，4 槽 ×4s。`Canvas.frame` 绕 4 卡移动；`Canvas.footer(dots=4, dot_dur=16)`，4 个页脚点离散同步；每槽内该卡的成功率条从 0 长到 `success`（`start=i*4+0.4, end=i*4+1.6`）。总动画 9 个（frame 1 + dots 4 + grow 4）。

**点击**：无。对比图的价值在同时可见，翻面会破坏横向比较。

**审计**：`expect(cards=4, slots=4, dots=4)`；`clickables=0`；点阵每卡 20 点、31 边；内容底 1238 < 页脚 1262。

**预算**：骨架预演 124 元素 / 9 动画 / 11.7KB；加上每卡 51 个点/边约 328 元素；上限 450 元素 / 9 动画 / 40KB / 文字 ≤350。

---

### 4.3 grid6 · 六格教学图

**解决什么**：一条认知链，逐格自动高亮讲解，点格翻面给一句话结论。

**示例主题**：梯度下降的 6 个关键点（损失函数、梯度、学习率、批次、动量、收敛）。

**画布 750×1334**

- 卡片 330×306，`x=(36,384)`，`y=(196,520,844)`，`gx=18`，`gy=18`；内容底 1150。
- 页眉：kicker 66、标题 124（44px）、副标题 160（22）、右上“06”。
- 页脚：线 1186、小标签 1208（18 annot）、2×3 讲稿 1230/1252/1274（20 label，步进 22）、底线 1304。

**卡片内部（局部 330×306，内宽 282）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 编号徽章 | (22,22)，高 32 | 20 label | 两位 |
| 图标 | (240,16) 64×64 | 3px 描边，纯色 | 六种之一 |
| 标题 | (24,126) | 36 title | ≤7 汉字（252px），预算 ≤5 |
| 正面正文 | (24,186)/(24,220)，步进 34 | 27 body | 2 行 × ≤10 汉字，预算 ≤16 字，示例目标 14 字 |
| 翻面提示 | 只在副标题出现一次 | 22 label | “点方格翻面 · 每 4 秒高亮下一格” |

背面板（同一 330×306 局部坐标）：

| 元素 | 位置 | 角色/字号/颜色 | 预算 |
| --- | --- | --- | --- |
| 顶部色条 | (24,26) 40×4 | — | 装饰 |
| 小标签 | (24,60) | 18 annot，cream | “一句话要点” |
| 结论 | (24,104)/(24,134)/(24,164)/(24,194)，步进 30 | 27 body，cream | 3-4 行 × ≤10 汉字，预算 ≤21 字，示例目标 18 字 |
| 大编号 | (306,296) 右对齐 | 70 deco，cream + opacity 0.14 | 两位 |
| 底部提示 | (24,282) | 18 annot，cream | “已展开 · 刷新复位” |

结论末行 194+6.5=200.5；底部提示 282 与它不冲突。

**内容 JSON**

```json
{
  "kicker": "TEACHING CARD / 06",
  "title": "梯度下降的 6 个关键点",
  "subtitle": "点方格翻面 · 每 4 秒高亮下一格",
  "captions": ["损失是方向盘", "梯度指向最陡方向", "学习率决定步长",
               "批次决定噪声", "动量看历史", "收敛看验证集"],
  "cards": [
    {"title": "损失函数", "body": ["衡量偏离多少，", "训练把它压小"],
     "back": ["损失是方向盘；", "方向错了，", "跑得越快越糟。"],
     "icon": "shield"}
  ]
}
```

- `cards` 恰好 6；`captions` **必填**且恰好 6（旧 demo 把六句硬编码在 `make_svg.py:310-317`，换内容不会换字幕；这里改成内容驱动）。
- `icon` 只能是 `grid` / `timeline` / `motion` / `tap` / `shield` / `phone`（F8）。示例映射：损失函数→`shield`、梯度→`motion`、学习率→`tap`、批次→`grid`、动量→`timeline`、收敛→`phone`。图标是语义锚点，不画细节。
- `body`/`back` 接受 str（自动 `fit`）或 list（逐行 `check_lines`）。

**动画时间轴**：24s，6 槽 ×4s。`Canvas.frame` 按默认 `hold_ratio=0.82` 停留 3.28s、移动 0.72s；`Canvas.footer(captions=6, caption_dur=24)` 让 6 个讲稿格离散变亮（0.72→1）；6 个图标用 `icon_animated(kind, x, y, color, slot=i, n=6, dur=24)`，每个带 1 个 gate + 本地微动效（tap 有 2 个动画）。总动画约 26 个（frame 1 + captions 6 + gates 6 + motions 7 + clicks 6），低于 40。

**点击**：整卡 330×306 翻面。`Canvas.click(box, panel)`；背板深色 `#20241F`，结论 3-4 行 27 body（cream），右下 70 deco 编号（cream + opacity 0.14）；一次性展开。

**审计**：`expect(cards=6, slots=6, captions=6, clickables=6)`；内容底 1150 < 页脚 1186；讲稿格 6 个互不重叠。

**预算**：骨架预演 187 元素 / 26 动画 / 15.6KB（已含动画图标）；上限 220 元素 / 26 动画 / 20KB；文字目标 ≤345（title 5 + body 16 + back 21 + badge 2）×6 + 页眉/讲稿约 90。

---

### 4.4 mindmap · 动态思维导图

**解决什么**：一个中心概念向 6 个方向发散，连线逐条生长，点分支看例子。

**示例主题**：AI 模型训练的核心结构（数据、前向传播、损失、反向传播、参数更新、评估）。

**画布 750×1080**

- 页眉：kicker 66、标题 124（40px）、副标题 160（22）、右上“06”。
- 中心 150×110 在 (300,480)，圆心 (375,535)；深色底（`theme.dark`），标题 cream。
- 6 个分支 228×100，左列 x=36、右列 x=486，行 y=(185,485,785)。
- 连线三次贝塞尔，左控制点 282、右 468；先画线、后画中心与卡片，线端被卡片盖住。
- 页脚：线 932、小标签 954、讲稿 976/998/1020、底线 1050。

**内容 JSON**

```json
{
  "kicker": "MIND MAP / 06",
  "title": "AI 模型训练的核心结构",
  "subtitle": "从中心向外生长 · 点分支看例子",
  "center": {"title": "训练", "subtitle": "闭环", "tag": "6 环节"},
  "branches": [
    {"title": "数据", "detail": "采样与清洗",
     "example": ["batch 决定噪声，", "清洗决定上限"]}
  ],
  "captions": ["数据决定上限", "前向算出预测", "损失给出方向",
               "反向传播梯度", "更新改参数", "评估决定上线"]
}
```

- `branches` 恰好 6；`captions` 恰好 6。
- `center` 三个字段都要；`subtitle` 是 27 body（cream，`body@345` 的来源），`tag` 是 18 annot（旧 demo 的 11px 不允许，F4）。
- `example` 是 str 或 2 行 list，20 label，盒宽 192（面板 228 减左右 18）。

**文字预算**

| 位置 | 字号/角色 | 行数/步进 | 每行 |
| --- | --- | --- | --- |
| 中心标题 | 34 title（cream） | 1 | ≤3 汉字（126px） |
| 中心副标题 | 27 body（cream） | 1 | ≤4 汉字（108px） |
| 中心标签 | 18 annot（cream） | 1 | ≤6 单位 |
| 分支编号 | 20 label | 1 | 两位 |
| 分支标题 | 30 title | 1 | ≤5 汉字（164px） |
| 分支细节 | 27 body | 1 | ≤6 汉字（162px） |
| 分支例子 | 20 label（cream） | 2 / 22 | ≤9 汉字（192px） |
| 讲稿格 | 20 label | 2×3 / 22 | ≤10 字（327px） |

中心副标题与分支细节都用 27 body（合计 7 个 body），这是 `body@345 ≥12.0` 的来源；不要把它们降回 22/20 label。中心与分支点击面板都是深色底，文字一律 cream（2.2）。

分支内部坐标（局部 228×100）：

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 编号徽章 | (16,16)，高 34 | 20 label | 两位，`badge_width=42`（旧 demo 的 16px 徽章不允许：构建时先抛 LayoutError，审计对应 A002） |
| 标题 | (64,44) | 30 title | ≤5 汉字 |
| 细节 | (18,80) | 27 body | ≤6 汉字（162px）；示例“采样与清洗”5 字 |

中心内部坐标（局部 150×110）：

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 标题 | (75,38) | 34 title，cream | ≤3 汉字 |
| 副标题 | (75,72) | 27 body，cream | ≤4 汉字 |
| 标签 | (75,98) | 18 annot，cream | ≤6 单位 |

分支点击面板（局部 228×100，深色）：

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 小标签 | (18,42) | 18 annot，cream | “例子” |
| 例子 | (18,70)/(18,92) | 20 label，cream | 2 行 × ≤9 汉字 |

**视觉示意图类型**：中心深色方块 + 6 条三次贝塞尔连线 + 分支卡 + 当前分支 2.5px 高亮环 + 中心脉冲环。不用 `node_fan`（它是 8 对 2 的单向扇）。

**动画时间轴**：24s = 6 支 ×3s 建图 + 6s 全图停留。

- 连线：`path` 先写 `stroke-dasharray="600" stroke-dashoffset="600"`，再挂 `anim_dash(600, start=..., end=..., dur=24)`；只挂 animate 而不写这两个属性不会生长（F4 的同类问题）。
- 分支卡不淡入（避免和点击层抢），用 6 个高亮环离散切换（`anim_opacity(i,6,24, active=1, idle=0)`）。
- `Canvas.footer(captions=6, caption_dur=24)`：6 个讲稿格离散变亮；中心环每 4s 脉冲：外层 `<g transform="translate(375 535)">` 固定中心，内层 `<g>` 挂 `anim_scale` + `anim_opacity`，不能在同一个 `<g>` 上同时写 translate 和 scale 动画。
- 点击层 6 个动画。总约 26 个。

**点击**：分支 228×100 翻面看例子；`Canvas.click(box, panel)`，面板深色、例子 2 行 20 label，文字 cream。

**审计**：`expect(cards=6, captions=6, clickables=6)`；中心用 `Canvas.add(card_shell, box=center, card=False)`，所以 `cards=6`；内容底 885 < 页脚 932；无 `slots`。

**预算**：骨架预演 130 元素 / 26 动画 / 12.6KB；最终约 170 元素 / 26 动画 / 17KB。

---

### 4.5 steps · 五步流程

**解决什么**：把一次训练迭代拆成 5 步，进度轨自上而下生长，点步骤看产出。

**示例主题**：一次训练迭代的 5 个步骤（采样 batch、前向传播、计算损失、反向传播、更新参数）。

**画布 750×1200**

- 页眉：kicker 66、标题 124（42px）、副标题 160（22）、右上“05”。

```
x=64 轨道 180 → 956
y=196 ┌ 步骤卡 610×160 @x=104 ┐   节点 (64,276) r=17
y=366 ┌ 卡 ┐                      (64,446)
y=536 ┌ 卡 ┐                      (64,616)
y=706 ┌ 卡 ┐                      (64,786)
y=876 ┌ 卡 ┐                      (64,956)
y=1036 内容底
y=1052 页脚线 / 1074 小标签 / 讲稿 1096-1140 / 1170 底线
```

卡片 610×160，`x=104`，`y=196+170i`（196/366/536/706/876），底 1036；节点圆心在 `y+80`；轨道从 180 到 956，滑块终点 956（不越过最后一个节点）。高亮框 `Canvas.frame(cards, dur=15, hold_ratio=0.82, inset=6)` 覆盖 5 张同尺寸卡，这是 `slots=5` 的唯一来源。

**卡片内部（局部 610×160，内宽 566）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 标题 | (22,48) | 30 title | ≤14 汉字（420px），预算 ≤6 |
| 细节 | (22,88)/(22,118)，步进 30 | 27 body | 2 行 × ≤18 汉字，预算 ≤18 字，示例目标 16 字 |
| 提示 | (22,144) | 18 annot | “点击看产出” |

**内容 JSON**

```json
{
  "kicker": "TRAIN STEP / 05",
  "title": "一次训练迭代的 5 个步骤",
  "subtitle": "点步骤看产出 · 15 秒走一轮",
  "steps": [
    {"title": "采样 batch", "detail": ["从数据里取一批样本，", "决定这一步看什么"],
     "output": ["一个 batch 的张量；", "形状与显存占用"]}
  ],
  "captions": ["先有数据", "前向算预测", "损失给方向", "反向出梯度", "更新完才算一步"]
}
```

- `steps` 恰好 5；`captions` 恰好 5（F11：不补第 6 条、不留空盒）。
- `detail`/`output` 接受 str 或 ≤2 行 list；`output` 只出现在点击面板，正文不重复。

**动画时间轴**：15s，5 槽 ×3s。

- 轨道用 `path`，先写 `stroke-dasharray="776" stroke-dashoffset="776"`，再挂 `anim_dash(776, start=0, end=15, dur=15)`，从 180 长到 956。
- 滑块必须分两层：外层 `<g transform="translate(64 180)">` 固定起点，内层 `<g>` 只挂 `anim_translate([(0,0),(0,776)], [0,1], 15)`。`anim_translate` 的 `attributeName="transform"` 是替换（additive=replace），同层再写静态 translate 会把起点覆盖成 (0,0)。
- 5 个节点环离散高亮（`anim_opacity(i,5,15)`），5 条卡片左缘 4×40 竖条同步；`Canvas.footer(captions=5, caption_dur=15)` 让 5 个讲稿格离散变亮。
- 5 个点击层动画。总 23 个（frame 1 + rail 1 + knob 1 + rings 5 + bars 5 + captions 5 + clicks 5）。

**点击**：卡片 610×160 任意位置；面板 610×160 深色，kicker 18（“产出”，cream）+ 产出 2 行 27（基线 78/108，cream），不放大数字，避免 60px 文字压到面板底。

**审计**：`expect(cards=5, slots=5, captions=5, clickables=5)`；内容底 1036 < 页脚 1052；讲稿块 5 个盒，第 3 行只有左列，右列空着但**不建盒**。

**预算**：约 122 元素 / 23 动画 / 11.4KB。

---

### 4.6 timeline · 时间线

**解决什么**：6 个里程碑沿一条时间轴展开，强调“顺序 + 阶段”。

**示例主题**：LLM 从预训练到部署的 6 个阶段（预训练、SFT、奖励模型、RLHF/DPO、评估、上线）。

**画布 750×1280**

- 页眉：kicker 66、标题 124（40px）、副标题 160（22）、右上“06”。

```
x=80 时间轴 190 → 1041
y=196 ┌ 里程碑卡 594×150 @x=120 ┐  节点 (80,271) r=15
y=350 ┌ 卡 ┐                      (80,425)
y=504 ┌ 卡 ┐                      (80,579)
y=658 ┌ 卡 ┐                      (80,733)
y=812 ┌ 卡 ┐                      (80,887)
y=966 ┌ 卡 ┐                      (80,1041)
y=1116 内容底
y=1132 页脚线 / 1154 小标签 / 讲稿 1176-1220 / 1250 底线
```

卡片 594×150，`x=120`，`y=196+154i`（196/350/504/658/812/966），底 1116；节点圆心在 `y+75`；时间轴从 190 到 1041，滑块终点 1041。高亮框 `Canvas.frame(cards, dur=24, hold_ratio=0.82, inset=6)` 覆盖 6 张同尺寸卡，这是 `slots=6` 的唯一来源。

**卡片内部（局部 594×150，内宽 550）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 阶段编号 | (22,40) | 20 label | “01 / 预训练”，≤10 单位 |
| 标题 | (22,74) | 30 title | ≤14 汉字，预算 ≤5 |
| 细节 | (22,108)/(22,136)，步进 28 | 27 body | 2 行 × ≤18 汉字，预算 ≤17 字 |

细节末行 136+6.5=142.5 < 150。

**内容 JSON**

```json
{
  "kicker": "LLM LIFECYCLE / 06",
  "title": "从预训练到上线的 6 个阶段",
  "subtitle": "点节点看说明 · 24 秒走一轮",
  "milestones": [
    {"phase": "01 / 预训练", "title": "预训练",
     "detail": ["海量文本上学下一个词，", "得到基础模型"],
     "note": ["这一阶段最贵；", "算力与数据决定天花板"]}
  ],
  "captions": ["先有基础模型", "SFT 对齐格式", "奖励模型学偏好",
               "RLHF 调策略", "评估卡门槛", "最后才是上线"]
}
```

- `milestones` 恰好 6；`captions` 恰好 6。
- `note` 只在点击面板出现，2 行 27 body；`phase` 20 label；`detail` 2 行 27 body。

**动画时间轴**：24s，6 槽 ×4s。

- 时间轴 `path` 长 851，先写 `stroke-dasharray="851" stroke-dashoffset="851"`，再挂 `anim_dash(851, start=0, end=24, dur=24)`。
- 滑块分两层：外层 `<g transform="translate(80 190)">` 固定起点，内层 `<g>` 只挂 `anim_translate([(0,0),(0,851)], [0,1], 24)`；不要在同一层再写静态 translate。
- 6 个节点环、6 条卡片左缘竖条；`Canvas.footer(captions=6, caption_dur=24)` 让 6 个讲稿格离散同步。
- 6 个点击层动画。总 27 个（frame 1 + rail 1 + knob 1 + rings 6 + bars 6 + captions 6 + clicks 6）。

**点击**：整张卡 594×150；面板深色，kicker 18（cream）+ note 2 行 27（cream）。

**审计**：`expect(cards=6, slots=6, captions=6, clickables=6)`；内容底 1116 < 页脚 1132。

**预算**：约 142 元素 / 27 动画 / 13.4KB。

---

### 4.7 before_after · 前后对比

**解决什么**：左右两栏逐行对比，中间箭头，逐行高亮，点行看结论。

**示例主题**：过拟合 vs 正则化：4 个差异（训练误差、验证误差、参数范数、数据与正则）。

**画布 750×1100**

```
y=124 主标题（44px）/ 160 副标题
y=192 左栏标题(36)        右栏标题(414)
y=216 ┌──── 行 678×138 @x=36 ────┐   行距 14
y=368 ┌────────────────────────────┐
y=520 ┌────────────────────────────┐
y=672 ┌────────────────────────────┐
y=810 行底
y=838 ┌──── 结论框 678×150 ────────┐
y=988
y=1012 页脚线；点 cy=1028；注释 1032
y=1070 H-30
```

左栏 x=36 w=300，右栏 x=414 w=300，中缝 336-414（78px）。栏标题 36 title 基线 192；栏副标题 22 label 基线 208；行从 216 起。4 行每行先 `Canvas.card(row, name="before_after.rowNN")`，这是 `cards=4` 的唯一来源；结论框才用 `card=False`。

**行内部（局部 678×138）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 指标名 | (16,28) | 20 label | ≤12 汉字，预算 ≤5 |
| 变化量 | 右对齐 (662,28) | 20 label | ≤4 单位（如“↑1.6pt”） |
| 左值 | (16,70) | 27 body | ≤9 汉字（240px），预算 ≤4 |
| 右值 | (394,70) | 27 body | 同上 |
| 左条 | (16,82) 240×8 | — | `lv` 0..1 |
| 右条 | (394,82) 240×8 | — | `rv` 0..1 |
| 箭头 | (310,56)→(368,56) | 2.5px + 10px 头 | 装饰 |

**结论框内部（678×150）**

| 元素 | 位置 | 角色/字号 | 预算 |
| --- | --- | --- | --- |
| 小标题 | (40,40) | 20 label，cream | ≤8 汉字 |
| 结论 | (40,80)/(40,110)，步进 30 | 27 body，cream | 2 行 × ≤20 汉字（598px） |
| 下划线 | (40,128) 120×4，path | — | `dash=120, offset=120` + `anim_dash`（不是 rect） |

结论末行 110+6.5=116.5；下划线 128 不碰字。

**内容 JSON**

```json
{
  "kicker": "OVERFIT VS REG / 04",
  "title": "过拟合 vs 正则化",
  "subtitle": "点任意一行看结论",
  "sample_data": true,
  "left": {"title": "过拟合", "sub": "训练集"},
  "right": {"title": "正则化", "sub": "验证集"},
  "rows": [
    {"label": "训练误差", "left": "1.2%", "right": "2.8%",
     "lv": 0.08, "rv": 0.26, "delta": "↑1.6pt",
     "note": ["训练误差略升是代价；", "换来验证集上的泛化"]}
  ],
  "verdict": {"head": "一句话", "body": ["正则化不是让模型变差，", "是让它别背答案"]}
}
```

- `rows` 恰好 4；`lv`/`rv` 0..1；`note` 2 行，只在点击面板。
- 左右两栏标题 36 title；`sub` 22 label。
- `verdict` 必填；结论框用 `Canvas.add(card_shell(verdict, theme, fill=theme.dark, stroke=theme.dark), box=verdict, card=False)`，深色底、cream 字，不计卡。

**动画时间轴**：12s，4 槽 ×3s。`Canvas.frame` 在 4 行间移动；当前行箭头脉冲一次（4 个 `anim_opacity` 叠层）；结论框下划线用 `path d="M76 966 L196 966"`（结论框原点 36,838 + 局部 40,128），先写 `stroke-dasharray="120" stroke-dashoffset="120"` 再挂 `anim_dash(120, start=11.0, end=11.8, dur=12)`，不是 rect；4 个点击层；`Canvas.footer(note=..., dots=4, dot_dur=12)`。总 14 个（frame 1 + dots 4 + arrow 4 + underline 1 + clicks 4）。

**点击**：每行 1 个 678×138 热区（共 4 个），点行内任意位置显示该行 `note`；面板深色、kicker 18（cream）+ 2 行 27 body（cream）。结论框不可点。

**审计**：`expect(cards=4, slots=4, dots=4, clickables=4)`；结论框 `card=False`；内容底 988 < 页脚 1012。

**预算**：约 110 元素 / 14 动画 / 9.2KB。

---

## 5 示例主题与“示例数据”标注

七个示例主题互不重复：

| 模板 | 示例主题 | `sample_data` | 数值来源 |
| --- | --- | --- | --- |
| grid8 | 大模型推理加速的 8 个技巧 | true | 参考图一，数值为示例 |
| compare4 | SFT、离线蒸馏、OPD、GRPO 对比 | true | 参考图二，成功率/轨迹为示例 |
| grid6 | 梯度下降的 6 个关键点 | false | 无数值结论 |
| mindmap | AI 模型训练的核心结构 | false | 无 |
| steps | 一次训练迭代的 5 个步骤 | false | 无 |
| timeline | LLM 从预训练到部署的 6 个阶段 | false | 无 |
| before_after | 过拟合 vs 正则化 | true | 4 组数值为示例 |

规则：

- `sample_data` 为 true 且页脚为注释型时，注释必须含“示例数据”：grid8/compare4 为“示例数据 · 非实测”，before_after 为“点任意一行看结论 · 示例数据”。
- 讲稿型页脚没有注释位；若该模板示例含参考图数值，把“示例数据”写进 `subtitle`，否则不得写具体数值。
- 示例 JSON 必须完整（8/4/6/6/5/6/4 条），不能照抄本文件的单条节选；节选只展示字段形状。

---

## 6 13 条评审阻塞问题的逐条解决

| # | 评审问题 | 本方案解决 | 代码/实测依据 |
| --- | --- | --- | --- |
| F1 | `Canvas.audit()` 没有 `expected/boxes/max_bottom` 的入口，`--strict` 的 counts 与 `max_bottom < footer_y` 无法判定 | 用现有 `Canvas.expect(**counters)`、`Canvas.card(box)`、`Canvas.add(box=..., card=False)`、`Canvas.footer` 填账本；每套 4.x 给死 `expect`；`max_bottom` 由 `Canvas.text/lines/badge/milestone` 的 `y+size*0.24` 和记录 box 的底自动累计。模板不手写 AuditSpec，不新增审计字段。 | `render.py:173-189, 273-298, 489-505`；`validate.py:512-518, 555-568`；临时预演七套均 `probe: ok 0`，例如 grid8 max_bottom=1368 < footer=1390。 |
| F2 | `build(data, canvas=None)` 与任务书 `build(data)->str` 冲突 | 以 `generate.py:205` 的真实调用为准：签名统一 `def build(data, canvas=None) -> str`；只接受一个参数的函数会在该行 TypeError。传 canvas 必须复用并返回 `canvas.finish(...)`，且与 `canvas.document` 一致。任务书里的单参写法作废。 | `generate.py:203-214`；`render.py:507-526`。 |
| F3 | 引擎文件分工冲突：旧文说 Canvas 在 render，任务书说 layout 有画布/页眉/页脚 | 按真实代码写 3.3：`layout.py` 有 `Box/fit/header_layout/caption_block/progress_dots/footer_layout/card_shell`；`render.py` 有 `Theme/Canvas/preview_html/grow_bar`。模板从 `render` 取 Canvas，从 `layout` 取 Box。 | `layout.py:35-244`；`render.py:22-526`。 |
| F4 | 旧迁移清单称 demo 只有 8 处低于 18px，实际还有 16/19/24/28，按清单迁移仍会失败 | 取消逐行迁移清单。实跑 grep 得到 teaching 21 个、mindmap 16 个低于 18 的文本节点；grid6 改为按 examples 重建，不逐像素迁移 demo。字号必须匹配角色下限：19 只能 `annot`，20-26 只能 `annot`/`label`，27+ 才能 `body`，30+ 才能 `title`；任何非 deco 文本不低于 18。旧 demo 文字量 630，过 `E053` 400 上限，本身就不能当模板基线。 | 0.2 节第 4 条 grep 输出；`primitives.py:65-72`；`validate.py:184-195, 501-507`。 |
| F5 | compare4 卡 x=34/384、宽 332，右边缘 716 越界；两卡加间距 682 > 678 | 卡宽改 330，x=36/384；36+330=366，384+330=714，间距 18，总宽 678，正好等于安全区。 | 算术；`validate.py:546-553` 的 A007。临时预演 compare4 通过。 |
| F6 | `check_glyphs` 的允许集未含 ASCII 字母/数字/`=`/`-`/`~`/`_`/括号，示例公式会被自己拒绝 | 按真实实现写规则：ASCII 0x20-0x7E 全允许，Latin-1、希腊、常用标点、箭头/数学、CJK 允许；拒绝 `ℒ`、Unicode 下标、emoji。公式 `L = -Σ log πθ(y_t)` 与 `y ~ 老师轨迹` 合法。 | `primitives.py:220-266`；`generate.py:318-325` 自检；compare4 预演用这两行通过。 |
| F7 | `seg_bar` 没有 theme/palette；`page_bars` 默认值用 a/track 非 hex；`swimlane` 的 bars 没有颜色入口 | 图元只收 hex；JSON 只写 token 名，模板在调用前用 `theme.color(name)` / `theme.hair` 解析。`page_bars` 默认写成 `[[3,"blue"],[2,"blue"],[1,"green"],[2,"hair"]]`，由模板解析；`swimlane` 传 `color=theme.color("blue"), track=theme.hair`，每行可覆盖 `color`。 | `primitives.py:619-646, 795-823`；`render.py:38-59`。 |
| F8 | `icon_animated` 只定义 6 个 demo 图标，grid6 却用 target/slope/rate/batch/momentum/converge，无 helper | grid6 的 `icon` 改为闭集六种：`grid/timeline/motion/tap/shield/phone`，与 `_icon_shape/_icon_motion` 完全一致；4.3 给出示例映射。若将来确实要新图标，必须在 `_icon_shape` 和 `_icon_motion` 同时加分支并进 `--selftest`，本阶段不做。 | `primitives.py:828-939`；`generate.py:445-450` 自检遍历六种。 |
| F9 | `grow()/slide_knob/pulse/caption_block/frame_track/click_panel` 被模板要求使用，但引擎只定义 `anim_*`、`Canvas.frame/click/footer` | 统一名字映射，禁止模板自造同名 helper：`grow`→`anim_dash` 或 `render.grow_bar`（path 必须先写 dasharray/offset）；`slide_knob`→外层静态 `<g transform="translate(...)">` + 内层 `<g>` 的 `anim_translate`；`pulse`→`anim_pulse/anim_scale`；`caption_block`→`Canvas.footer(captions=...)`；`frame_track`→`Canvas.frame`；`click_panel`→`Canvas.click`。4.x 只用这套名字。 | `primitives.py:956-1038`；`render.py:326-396, 400-454, 529-581`。 |
| F10 | `dot_lattice` 只有 tone 描边 + hot 半径，表达不了“粗边/×/绿圈”；legend 的 push/pull/flat 与 tone 的 ok/fail/flat 对不上 | 统一词汇为 `ok/fail/flat`（legend 的 `k` 与节点 `tone` 同一套）；视觉只承诺“描边色=结果、点大小=常走”；4.2 的 `note` 固定写“边色=结果 · 大点=常走”，不写粗边/×/绿圈。 | `primitives.py:667-703`；4.2 的示例。 |
| F11 | `Canvas.footer` 记录 2×3 每格矩形，steps 只有 5 条 captions，第 6 格留空会被记成 6 格对 5 条 | `caption_block` 只为实际 captions 建盒，`counts["captions"]=len(rows)`；steps 的 `expect(captions=5)`，第 3 行右列空着但不建盒、不计数。 | `layout.py:165-192`；`render.py:424-434`；临时预演 steps 5 captions 通过。 |
| F12 | 6.2.1/6.2.2 的验收命令没有 `--strict`，但 6.2.3/6.2.4 要求 `--strict` 审计行；`run_one` 又无条件调用 `check_audit`，触发条件不可判定 | 事实上 `run_one` 只在 `--strict` 时追加 `check_audit`（`generate.py:216-218`）。本文件所有“生成 + 审计”验收命令一律带 `--strict`；`check_svg.py` 的 `--strict` 是另一件事（把 WARN 当 ERROR），在 3.9 单独说明。第 7 节不再混用。 | `generate.py:216-218, 250-252`；`check_svg.py:128-141`。 |
| F13 | primitives 不能 import layout，但 `card/dot_lattice/lattice_links/node_fan/mini_line/swimlane` 的签名用 `Box`，会在定义时 NameError | 真实代码用鸭子类型：`primitives._box_xywh` 只读 `.x/.y/.w/.h`（`primitives.py:510-511`），不 import `Box`；`layout` 反向 import `primitives`。模板传 `layout.Box` 即可；`Canvas._as_box` 另接受 4 元组。 | `primitives.py:510-511`；`layout.py:17`；`render.py:85-89`。 |

---

## 7 验收标准

模板尚未实现，以下只定义命令与通过条件；**本阶段一项都没对模板跑过**。第 0.2 节跑过的是引擎自检、demo 回归、几何预演。

### 7.1 引擎基线（已跑）

| 编号 | 命令（cwd = skill 根） | 通过条件 | 状态 |
| --- | --- | --- | --- |
| E1 | `python -X utf8 scripts/generate.py --selftest` | 退出 0，输出 `selftest: ok`，`templates` 未 import | 已跑，通过 |
| E2 | `python -X utf8 scripts/generate.py --list` | 输出 7 个名字 | 模板未建，当前 `templates: 0` |
| E3 | `python -X utf8 scripts/generate.py --template grid8 --dump-modules` | 只出现 `templates.grid8` | 模板未建，未跑 |
| E4 | `python -X utf8 scripts/check_svg.py demo/teaching_6.svg demo/mindmap.svg` | 两个 `result: PASS (0 errors, 0 warnings)` | 已跑，通过 |
| E5 | 负样例（`id`、`style` 元素、keyTimes、click freeze、`url(`、`begin`） | 对应错误码 `E002/E001/E010/E021/E003/E020` 均出现 | 不建 fixtures；负样例已在 `--selftest` 内（`generate.py:580-627`），随 E1 跑过 |

### 7.2 每套模板的通用验收

以 `X` 为模板名，cwd = `.zcode/skills/wechat-svg-infographic`。

1. **能生成 + 审计**
   ```
   python -X utf8 scripts/generate.py --template X \
     --content examples/X.json --out out/X.svg --preview out/X.html --strict
   ```
   退出 0；`out/X.svg`、`out/X.html` 存在；stdout 一行摘要含 `PASS`；无 `FAIL` 行。`WARN` 只允许 `W053`（文字 >350）且最终 ≤400；出现时在交付说明登记，其他 WARN 一律不接受。
2. **check_svg PASS**
   ```
   python -X utf8 scripts/check_svg.py out/X.svg
   ```
   输出 `result: PASS (0 errors, 0 warnings)`；再跑一次加 `--strict` 仍 PASS（确认没有 W 级问题）。
3. **750 / 430 预览无溢出**
   打开 `out/X.html`（`preview_html` 双栏：左 750 原尺寸、右 430 手机宽）。750 栏内容不越出画布、文字不压叠；430 栏无横向滚动、文字不出卡、不压页脚。摘要 `body@345` 必须 ≥12.0px；每套至少有一个 27 body（mindmap 用中心副标题与分支细节），否则摘要会是 0.0。
4. **结构与内容对得上**
   `--strict` 的审计不得有 `A003/A004/A005/A006/A007/A008`：
   - `cards` = JSON 条数；before_after 的 4 行必须逐个 `Canvas.card`；
   - `slots` = 卡片数，且只由一次 `Canvas.frame` 写入；没有 frame 的 mindmap 不得 expect slots；
   - `clickables` = 可点项数，`overlays == clickables`；
   - `captions` = `captions` 长度；
   - `len(roles)` = XML `<text>` 数；
   - `max_bottom < footer_y < H-30`；
   - 字幕格两两不重叠；讲稿每格 ≤10 字，且讲稿不是任何结论的唯一出处；页脚 `dot_dur`/`caption_dur` 与 frame 的 dur 相同；
   - 卡内文字用绝对坐标（box.x+local），没有把整卡文字包进 translate 组。
   再点开每个可点项，面板里必须是该卡片自己的文本。

### 7.3 逐模板附加验收

| 模板 | 附加验收 |
| --- | --- |
| grid8 | 8 个 `visual` 全部命中枚举；`visual_data` 省略时用默认值；每卡结论 ≤2 行；页脚出现“示例数据”；`click=0`；摘要 `cards 8/8`、`anims 9`。 |
| compare4 | 4 个 `color` 命中 series；公式无白名单外字符（无 Unicode 下标/`ℒ`）；成功率条长度与 `success` 一致；每卡点阵 20 点、31 边，ok/fail/hot 数与 JSON 一致；`click=0`；`anims 9`；`Canvas.footer(dots=4, dot_dur=16)` 与 16s frame 同步；真机确认 `<polyline>` 未被过滤，失败则按 R1 改 path。 |
| grid6 | `captions` 恰好 6 条且来自 JSON；标题 ≤7 汉字、正文 2 行、背面 3-4 行；6 格各自翻面；6 个 icon 全部是六种之一；讲稿格与高亮框在 0/4/8/12/16/20s 边界同步；`anims` ≤30；深色背板文字全为 cream。 |
| mindmap | 6 条连线不穿卡；第 18 秒 6 支全开；中心副标题与 6 个分支细节均为 27 body，`body@345` 为 12.4px；点击分支出现该支例子（20 label、2 行、cream）；中心 tag 为 18 annot；`cards 6`、`captions 6`、`click 6`。 |
| steps | `Canvas.frame` 覆盖 5 张卡（`slots=5`）；轨道与滑块在第 15 秒同时到达 956（第 5 个节点圆心）；5 个输出面板各自内容正确；`captions 5` 且第 6 格不建盒；`Canvas.footer(captions=5, caption_dur=15)` 与 15s 同步；`cards 5`、`click 5`。 |
| timeline | `Canvas.frame` 覆盖 6 张卡（`slots=6`）；24 秒进度到 100% 并回到第 1 槽；6 个节点环与 6 格讲稿同步；轨道终点 = 第 6 个节点圆心 1041；`Canvas.footer(captions=6, caption_dur=24)`；`cards 6`、`captions 6`、`click 6`。 |
| before_after | 4 行每行 `Canvas.card`（`cards=4`），4 个行热区（不是 8 个）；左右条长度与 `lv`/`rv` 一致；结论框内部文字不越过 116.5；结论框不可点；`Canvas.footer(dots=4, dot_dur=12)` 与 12s frame 同步；`click 4`、`anims 14`。 |

### 7.4 全模板回归

```
python -X utf8 scripts/generate.py --all --out out --strict
python -X utf8 scripts/check_svg.py out/*.svg
```

通过条件：第一条退出 0，七个摘要全 `PASS`；第二条七个文件全 `result: PASS (0 errors, 0 warnings)`。再把 `demo/teaching_6.svg`、`demo/mindmap.svg` 加进 `check_svg.py` 复跑，确认规则表没有放宽到让旧产物新增 FAIL。

### 7.5 750 / 430 截图

`out/X.html` 是唯一截图入口（`render.preview_html`，`render.py:584-639`）：左栏固定 750，右栏固定 430，页面无 JS。验收时用 Chrome 打开，分别截两张：

- 750 栏：内容不越过 18/732 的页面竖线，卡片、文字、页脚不重叠。
- 430 栏：无横向滚动条，文字不出卡，点击热区覆盖整卡。

截图只作视觉验收，不替代 `check_svg` 与 `--strict`。

---

## 8 实施顺序

1. **第 0 阶段（已完成）**：`svgkit/*` + `generate.py` + `check_svg.py` 已落地；本阶段只写方案。
2. **第 1 阶段（串行）**：先建 `templates/` 与空 `templates/__init__.py`，再建 `examples/`、`out/`；先写 `examples/grid6.json` 与 `templates/grid6.py`，因为它覆盖 frame/caption/click/icon 四种能力，是把引擎跑通的最小闭环。用 7.2 的通用验收卡住。
3. **第 2 阶段（并行 ×6）**：其余六套各占一个 `templates/<name>.py` + `examples/<name>.json`。先做静态/半静态的 `grid8`、`compare4`、`before_after`，再做动画较多的 `mindmap`、`steps`、`timeline`。
4. **共享文件冻结**：第 2 阶段开始后 `svgkit/*` 只允许“加函数”，不改已有签名；改签名必须重跑 E1、demo 回归，并通知全部模板作者。
5. **懒加载的纪律**：任何半成品模板都不能被别人的 `--template` 带进来。并行期只跑 `--template X`，不要跑 `--all`；`--all` 留到第 3 阶段。
6. **第 3 阶段（汇总）**：`--all --strict` + `check_svg.py out/*.svg` + 七组 750/430 截图；然后才允许发布。

---

## 9 模板作者检查清单

- [ ] `build(data, canvas=None)` 单参可用；传了 canvas 就复用它并 `return canvas.finish(...)`，返回值与 `canvas.document` 一致。
- [ ] `TITLE/CANVAS/CLICK/NAME` 在前 60 行，格式能被 `read_meta` 正则读到。
- [ ] 所有文字走 `Canvas.text/lines/badge/milestone`，或带文字的 `primitives.*` + `Canvas.add`；没有裸 `<text>` 绕过账本。
- [ ] 每个文字带正确 `role`；title ≥30、body ≥27、label ≥20、annot ≥18、deco 不限。
- [ ] 所有断行经 `layout.fit` / `validate.check_lines`；行距显式 `step`，不依赖 `1.35`。
- [ ] 没有 `id` `class` `style` 元素 `defs` `url(` `marker` `filter`。
- [ ] 没有 `r/cx/cy/x/y/width/height` 动画。
- [ ] 每个点击层都由 `Canvas.click` 生成；`body_local` 从 `(0,0)` 起；没有手写点击组。
- [ ] 卡片数 = JSON 条数；`expect` 的 `cards/slots/captions/clickables/dots` 与内容一致。
- [ ] 内容底 < 页脚 y < H-30；讲稿格两两不重叠。
- [ ] `sample_data` 为 true 时页脚有“示例数据”，或副标题已注明。
- [ ] 跑过 `generate.py --strict`、`check_svg.py`，并在 430 预览里看过一遍。

---

## 10 明确不做的事

- 不新增 `AuditSpec` 字段、不做第二套审计、不让模板手写 `AuditSpec`。
- 不新增图元种类（包括 grid6 的 target/slope 等局部图标）；如必须加，走“加函数不改签名”的冻结规则，并同步 `--selftest`。
- 不做 CSS 时间轴、JS、滚动触发、暂停、收起、A 控 B、多步状态机。
- 不做渐变、滤镜、裁剪、marker、外链字体、`<image>`。
- `<polyline>`（`mini_line`）的公众号支持未验证：两个 demo 里 0 处、validate 不检查。按 4.2 的 R1 在真机确认；失败就模板本地改 `path`，不改共享图元。
- 讲稿保持 `caption_block` 固定的 20px；它只是索引，不等于正文。要 26px 得改引擎，本阶段不做。
- 不在本阶段实现任何模板；第 7 节的模板验收全部待跑。