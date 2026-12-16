# 平台约束与验收

本文件是七套模板和任何新模板的硬约束清单。规则以 `scripts/svgkit/validate.py` 的实际检查为准；平台能力部分来自工作区 `report.md` 的社区实测，微信后台规则可能变化，发布前必须真机复核。

## 0 证据边界

- `scripts/svgkit/validate.py:29-56` 定义了禁用标签、禁用属性、动画白名单、`begin` 规则和体积上限。
- `scripts/svgkit/validate.py:479-585` 定义了 `check_audit`：角色字号、`body@345`、文字量、卡片/槽位/点击/字幕计数、安全区、页脚关系、frame 与 footer 时钟一致。
- `report.md:31-57` 记录了平台能力：内联 SVG 支持；CSS 时间轴、JS、`id`/`class`、`defs`/渐变/滤镜/裁剪/marker、`<a>` 被过滤；点击只认 `begin="click"`；点击穿透约 600ms；正文栏约 677px；750 设计宽按 0.5 换算。
- `report.md:255-259` 明确：真实公众号后台的最终过滤、iOS/安卓/PC 真机、暗色模式、官方草稿 API 都未验证。本 skill 不替这些环节背书。

## 1 平台过滤

### 1.1 禁止的标签

`validate.py:29-33` 的集合，大小写不敏感：

```text
script style defs symbol use a foreignObject filter
linearGradient radialGradient pattern clipPath mask marker textPath
```

后果：

- 没有 `defs`，就没有可复用的图形定义。
- 没有渐变、滤镜、裁剪、蒙版、箭头 marker；箭头只能用 `<path>` 手画。
- 没有 `<use>`；所有图元必须展开成实际元素。
- 没有 `<a>`；不能做锚点或外链。
- 没有 `foreignObject`；不能嵌 HTML。

### 1.2 禁止的属性

`validate.py:35-39`：

```text
id class href xlink:href filter clip-path mask
marker-start marker-mid marker-end
externalResourcesRequired requiredFeatures requiredExtensions
```

任何 `on*` 事件属性也禁止（`validate.py:343-344`）。任何属性值出现 `url(` 即 `E003`（`validate.py:350-352`）。

`id` 被过滤是最关键的连锁约束：不能 `url(#id)`，不能 `begin="btn.click"`，不能跨元素控制。

### 1.3 根节点

根节点由 `Canvas.finish` 统一写（`render.py:516-531`）：

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="750" height="1450"
     viewBox="0 0 750 1450"
     font-family="PingFang SC, Hiragino Sans GB, Microsoft YaHei, sans-serif"
     style="display:block;width:100%;height:auto;max-width:750px;margin:0 auto;">
```

检查项：

- `width`/`height` 必须是整数字面量，且与 `viewBox` 的宽高一致，否则 `E030`。
- 根 `style` 必须同时含 `display:block`、`width:100%`、`height:auto`，否则 `E004`。
- 字体栈固定，模板不得改。
- 模板不得自己拼 `<svg>` 根节点，统一 `return canvas.finish(title=...)`。

### 1.4 文本

- `<text>` 不得带 `textLength`、`lengthAdjust`、`transform`（`validate.py:354-362`，`E031`）。
- 不得含非 BMP 字符、emoji、变体选择符、零宽连接符、组合按键帽（`validate.py:216-225`，`E040`）。
- 允许 ASCII 0x20-0x7E、Latin-1（上标数字除外）、希腊字母、常用标点、箭头与数学符号、CJK 与全角（`primitives.py:220-266`）。
- 数学下标写 `y_t`、`A_i`，不要写 Unicode 下标；`L = -Σ log πθ(y_t)` 合法。
- 中文断行必须走 `layout.fit` / `layout.fit_one` / `validate.check_lines`，不要依赖浏览器自动换行。
- `Canvas.text` 只画一行；多行用 `Canvas.lines`，行距显式给 `step`。

### 1.5 图片

`<image>` 属于 `WARN_TAGS`（`validate.py:34`），会报 `W010`。微信侧需要素材库的 mmbiz 地址，外链和 base64 不稳定；本 skill 不生成图片，纯矢量是默认路线。

## 2 动画属性白名单

### 2.1 标签与属性

只允许 `animate`、`animateTransform`、`set`（`validate.py:371-373`）。`animateMotion` 会报 `W010`，不要用。

`animate` 的 `attributeName` 白名单（`validate.py:40-44`）：

| 属性 | 说明 |
| --- | --- |
| `opacity` | 淡入、离散高亮、呼吸 |
| `d` | 路径数据变化 |
| `points` | 折线点变化 |
| `stroke-width` | 描边宽度 |
| `stroke-linecap` | 线帽 |
| `stroke-dashoffset` | 描边生长，最常用 |
| `fill` | 颜色变化 |
| `visibility` | 显隐，通常配合 `<set>` |
| `x` `y` `width` `height` | 白名单内，但会报 `W012`，不要用 |

`x`/`y`/`width`/`height` 的动画被标记为不可靠（`validate.py:405-411`）。要“变长”用 `stroke-dashoffset`，要“移动”用 `animateTransform type="translate"`。不要对 `r`、`cx`、`cy` 做动画，它们不在白名单。

`animateTransform` 的 `type` 只能是 `translate`、`scale`、`rotate`、`skewX`、`skewY`（`validate.py:45`，`E013`）。大小写会转小写后判断。

`set` 只允许 `attributeName="visibility"`（`validate.py:400-404`，`E014`）。

### 2.2 时间属性

- `begin` 只允许空、`0s`、`Xs`、`click`、`click+Xs`（`validate.py:46`，`E020`）。
- `dur` 必须是 `数字s`，例如 `24s`、`0.3s`（`validate.py:47`，`E023`）。
- `repeatCount` 只能是 `indefinite` 或整数（`validate.py:48`，`E023`）。
- `keyTimes` 出现时必须有 `values`，两者数量相等，数值严格递增且在 0..1（`validate.py:409-441`，`E010`/`E011`）。
- 模板的循环动画统一 `repeatCount="indefinite"`，不写 `begin`；只有点击层写 `begin="click"`。

不要用 CSS `@keyframes`、`animation`、`transition`；不要用 JS；不要做滚动触发、暂停、复位。动画从文章加载时开始。

### 2.3 动效语言

七套模板只用四种动作：

1. 高亮框移动：`Canvas.frame(cells, dur, hold_ratio=0.82, inset=6)`，一条 `animateTransform type="translate"` 按单元格步进。
2. 离散提亮：`anim_opacity(i, n, dur, active, idle)`，`calcMode="discrete"`。
3. 描边生长：`anim_dash(length, start, end, dur)` 驱动 `stroke-dashoffset`；成功率条用 `render.grow_bar`。
4. 脉冲/呼吸：`anim_pulse` / `anim_scale`，幅度小、周期 3-4s。

`Canvas.frame` 的 `hold_ratio=0.82` 表示每槽 82% 时间停留、18% 时间移动。24s / 8 槽时，每槽停留 2.46s、移动 0.54s；24s / 6 槽时停留 3.28s、移动 0.72s；15s / 5 槽时停留 2.46s、移动 0.54s；12s / 4 槽时停留 2.46s、移动 0.54s。

## 3 点击写法

### 3.1 唯一结构

点击层只能由 `Canvas.click(box, body_local)` 生成（`render.py:380-400`）：

```xml
<g transform="translate(36 196)">
  <g opacity="0.001">
    <animate attributeName="opacity" begin="click" dur="0.3s"
             values="0.001;1" fill="freeze" restart="never"/>
    <rect x="0" y="0" width="330" height="306" rx="18" fill="#20241F"/>
    <rect x="0" y="0" width="330" height="306" rx="18"
          fill="#FFFFFF" fill-opacity="0.001"/>
    <!-- 面板内容，局部坐标，从 (0,0) 起 -->
  </g>
</g>
```

### 3.2 四条硬规则

1. `begin="click"` 必须同时 `fill="freeze"` 和 `restart="never"`（`validate.py:379-384`，`E021`）。
2. 动画所在的 `<g>` 初始 `opacity` 必须是 0.001，不能是 0；检查器允许大于 0 且不超过 0.01（`validate.py:281-288`，`E022`）。
3. 热区 `<rect>` 必须在动画组内，且在任何文字/面板内容之前；热区靠 `fill-opacity` 或 `opacity` 大于 0 且不超过 0.01 识别（`validate.py:290-309`，`E024`）。
4. 面板内容用 `(0,0)` 起的局部坐标；`Canvas.click` 内部会加 `translate(box.x box.y)`。不要自己再写外层 translate。

### 3.3 交互语义

- 一次性展开，点开后停在面板，刷新文章才复位。
- 不能收起、不能点 A 控制 B、不能多格互斥展开、不能多步状态机。
- 点击穿透约 600ms；一个可点项只放一个点击层，连续点击至少间隔 600ms。
- 不要依赖 `pointer-events`；热区必须真实存在。
- 真机不触发时，先把组透明度从 0.001 试到 0.01，再检查热区是否被别的元素盖住。

### 3.4 点击层计入动画数

每个 `Canvas.click` 自带 1 个 `<animate>`，所以 `clickables` 直接加进动画数（`render.py:398-400`）。`grid6` 6 个点击 + 20 个其他动画 = 26；`timeline` 6 个点击 + 21 个其他 = 27。计划新增点击前先看动画预算。

## 4 尺寸、字号与体积预算

### 4.1 画布与安全区

- 设计宽固定 750（手机 2 倍图）。
- 内容安全区：左右 36，上 30，下 30。卡片、点击区、结论框必须满足 `x ∈ [36, 714]`、`y ∈ [30, H-30]`（`validate.py:551-558`，`A007`）。
- 页面竖线在 x=18 和 x=732，顶部横线 y=30（`layout.py:106-116`）。高亮框按 `inset=6` 外扩，是装饰，不进审计盒，但仍要留在页面框内。
- 内容底必须小于页脚线，页脚线必须小于 `H-30`（`validate.py:560-573`，`A008`）。

### 4.2 字号角色

`primitives.py:65-72`：

| 角色 | 下限（设计 px） | 345 宽实渲染 | 430 宽实渲染 | 典型位置 |
| --- | --- | --- | --- | --- |
| `title` | 30 | 13.8px | 17.2px | 主标题、卡片标题 |
| `body` | 27 | 12.4px | 15.5px | 正文、公式、结论、讲稿正文 |
| `label` | 20 | 9.2px | 11.5px | 胶囊、图例、行标签、讲稿格 |
| `annot` | 18 | 8.3px | 10.3px | 示意图刻度、单位、页脚注释 |
| `deco` | 无 | 无 | 无 | 右上大数字、浅色编号 |

绝对下限 18，`deco` 除外（`validate.py:188-198`、`validate.py:483-495`）。`generate.py --strict`（含 `generate_all.py`）审计的 `body@345` 必须不小于 12.0；27 body 得 12.42。要保证摘要里有 `body@345`，每套至少有一个 27 body。

`body@345` 的算法：`min(body 字号) × 345 / 750`（`generate.py:226-227`）。`mindmap` 的中心副标题和 6 个分支细节都是 27 body，这是它 12.4px 的来源；不要把它们降成 22 或 20。

### 4.3 文字量

- 目标 300-350 字；超过 350 报 `W053`，超过 400 报 `E053`（`validate.py:504-512`）。
- 文字量只审计，不进 `check_markup`；旧 demo 630 字仍可 PASS，但模板不能拿它当基线。
- 当前示例实测：grid8 349、compare4 336、grid6 350、mindmap 239、steps 297、timeline 349、before_after 290（`out/manifest.json`）。
- 页脚文案 `track=False`，不参与文字量；卡片、标题、讲稿参与。

### 4.4 体积

| 指标 | 目标 | WARN | 硬上限 | 错误码 |
| --- | --- | --- | --- | --- |
| SVG 字节 | <40KB | >50KB | 60KB | `W050` / `E050` |
| 元素数 | <400 | >600 | 800 | `W051` / `E050` |
| 动画数 | <30 | >40 | 50 | `W052` / `E052` |
| 文字量 | 300-350 | >350 | 400 | `W053` / `E053` |

`compare4` 是元素大头：20 点 + 31 边 ×4 卡，当前 332 元素 / 34.2KB。改内容时不要继续加点阵或边；否则很容易触到 50KB 警告。

### 4.5 断行与度量

- 东亚字符宽 1.0em，ASCII 0.55em，空格 0.5em；`measure(s, size, spacing)` 还加字距（`primitives.py:110-134`）。
- `layout.fit` 是贪心断行，安全系数 0.96；不拆 ASCII 单词；行尾标点只在物理框装得下时悬挂。
- 超过行数或单行超宽抛 `LayoutError`，错误带 `field`、`measured`、`budget`。
- 不要用 `Canvas.text` 塞 `\n`；多行必须 `Canvas.lines`。

## 5 配色与对比

`primitives.py:26-63` 的 token：

| token | hex | 用途 |
| --- | --- | --- |
| `bg` | `#F6F2E9` | 页面底 |
| `card` | `#FFFFFF` | 卡片 |
| `ink` | `#20241F` | 主文字 |
| `muted` | `#5F5A50` | 次文字 |
| `soft` | `#6F6555` | kicker/标签 |
| `line` | `#E7DFCF` | 卡片描边 |
| `hair` | `#EEE7D9` | 分隔线、轨道 |
| `accent` | `#C8553D` | 高亮描边、光晕、徽章底，不做文字 |
| `accent_text` | `#B84C33` | 文字强调 |
| `accent_soft` | `#F6E7D8` | 徽章底 |
| `dark` | `#20241F` | 翻面底、结论框 |
| `cream` | `#FFF9EE` | 深底文字 |

图表 series：`blue #2F6FD0`、`purple #6B4BB8`、`red #C0492F`、`green #1F7A5A`、`teal #2C6E7A`、`amber #8A6410`、`slate #4A5568`。series 实底一律白字，实测对比 4.88-7.53。

规则：

- `accent #C8553D` 对白字只有 4.35，只做描边/底色，不做正文。
- `accent_text #B84C33` 对白字 5.10，可用于文字强调。
- `dark #20241F` 上的文字一律 `cream`；不要把 `soft`、`muted`、`accent_text` 放到 dark 上（`soft` 对 dark 约 2.7）。
- `deco` 大数字可以用 cream + opacity 0.12-0.18，只做装饰。
- `theme.tint(name, ratio)` 是预混实色，不是透明度；不要用半透明叠色模拟。

## 6 检查命令与错误码

### 6.1 两个检查层

- `check_markup`：XML 结构、禁用标签/属性、根节点、动画属性、点击结构、keyTimes、体积/元素/动画上限、文字字形。`check_svg.py` 只调用这一层。
- `check_audit`：角色字号、`body@345`、文字量、卡片/槽位/点击/字幕计数、安全区、页脚关系、frame/footer 时钟。只有 `generate.py --strict`（含 `--all --strict`）或 `generate_all.py` 会跑。

`check_svg.py --strict` 是把 WARN 当 FAIL，不跑 `check_audit`；这两件事不要混。

### 6.2 常见错误码

| 码 | 含义 | 修法 |
| --- | --- | --- |
| `E001` | 禁用元素 | 删 `style`/`defs`/`use`/`a`/`filter` 等 |
| `E002` | 禁用属性或 `on*` | 删 `id`/`class`/`href`/事件属性 |
| `E003` | 属性值出现 `url(` | 不用渐变/滤镜/裁剪/marker/`<use>` |
| `E004` | 根 style 缺关键项，或不安全 style | 用 `Canvas.finish` 的根节点 |
| `E010`/`E011` | `values` 与 `keyTimes` 数量不符 / 非递增 | 用 `anim_*` 助手生成 |
| `E012`/`W012` | 动画属性不在白名单 / 对 x,y,width,height 做动画 | 改用 `stroke-dashoffset` 或 `animateTransform` |
| `E013` | `animateTransform type` 非法 | 只用 translate/scale/rotate/skewX/skewY |
| `E014` | `<set>` 非 visibility | 改用 `animate` 或只做显隐 |
| `E020` | `begin` 非法 | 只用空、0s、Xs、click、click+Xs |
| `E021`/`E022`/`E024` | 点击层缺 freeze/never、组透明度不是 0.001、缺热区或热区在内容后 | 用 `Canvas.click` 生成 |
| `E030` | 根 viewBox/尺寸不匹配或缺 width/height | 用 `Canvas.finish` 的根节点 |
| `E031` | `<text>` 带 textLength/lengthAdjust/transform | 删这些属性 |
| `E040` | 非 BMP/emoji | 删 emoji、Unicode 下标；下标写 `_t` |
| `E050`/`E052` | 超 60KB 或 800 元素 / 超 50 动画 | 减内容、减点阵/边、减点击层 |
| `E053` | 文字量 >400 | 删字，回到 300-350 |
| `A003`/`A004`/`A005` | 计数不符 / overlays 不等于 clickables / 角色账本不等于 `<text>` 数 | 检查 `Canvas.expect` 与卡片数 |
| `A006`/`A007`/`A008` | 字幕格重叠 / 盒越安全区 / 内容底不小于页脚或页脚越界 | 调几何，缩短内容 |
| `A009` | frame 时长与 footer 时长不一致 | 用同一 `dur` |
| `A010` | body@345 小于 12px | 至少一个 27 body，不要降字号 |

### 6.3 命令

```bash
python -X utf8 scripts/generate.py --template grid8 \
  --content examples/grid8.json --out out/grid8.svg --preview out/grid8.html --strict
python -X utf8 scripts/check_svg.py out/grid8.svg
python -X utf8 scripts/check_svg.py out/grid8.svg --strict
python -X utf8 scripts/check_all.py --out out --strict
```

`--strip-timing DIR` 只写去掉 `keyTimes` 的副本，用来诊断“时序属性被过滤”；它不是正式修复，不能拿副本当交付。

## 7 真机验收清单

本节必须由人执行。本仓库目前只做了本地生成、`check_svg`、`--strict` 审计；`out/<name>.html` 的 750/430 预览页由 `render.preview_html` 生成，但本次没有在浏览器里做视觉验收，也没有在真实公众号后台或真机上运行。

### 7.1 发布前

- [ ] `generate.py --strict` 摘要为 PASS，`check_svg.py` 为 `PASS (0 errors, 0 warnings)`，`check_svg.py --strict` 也为 PASS。
- [ ] 打开 `out/<name>.html`：750 栏内容不越过 x=18/732，卡片、文字、页脚不重叠；430 栏无横向滚动，文字不出卡。
- [ ] 文字量在 350 以内；`body@345` 不小于 12.0。
- [ ] 所有 `sample_data` 为 true 的数值都有“示例数据”标注，或副标题已注明。
- [ ] 文末准备了文字版内容。

### 7.2 真机逐项

| 设备/入口 | 检查 | 通过标准 | 失败处理 |
| --- | --- | --- | --- |
| iOS 微信 | 打开文章，等满一个循环 | 动画自动播放，高亮框、字幕/进度点同步；无横向滚动；文字不裁切；页脚可见 | 记录机型/微信版本；先排查根节点和禁用元素，再退回静态图 |
| iOS 微信 | 逐个点击可点卡 | 每张卡翻开自己的面板，面板文字是该卡的结论；等待 600ms 后再点下一张 | 检查热区是否在动画组内、是否在内容之前；把组透明度试到 0.01 |
| 安卓微信 | 同 iOS | 同上；低端机不明显掉帧 | 减少动画/元素，或换 `grid8`/`compare4`（9 个动画） |
| 安卓微信 | 连续点击两张卡 | 第一次点击生效，第二次在 600ms 后也生效 | 拉开交互间隔；不要叠多个点击层 |
| PC 微信 | 打开文章 | 宽度不崩，`max-width:750px` 生效；无横向滚动 | 检查是否被后台额外包了一层容器 |
| 暗色模式 | 切系统深色 | 深字 + 浅卡仍可读；深底文字为 cream | 不跟随系统是已知限制；不要用 soft/muted 放深底 |
| 预览号 | 发给同事/小号 | 点击热区、字号、循环节奏与本地 430 预览/预期一致 | 预览和正式发布可能不同，正式发布后换账号再看 |
| 文末文字版 | 搜索/复制 | 关键结论可搜索、可复制 | SVG 内文字不保证被搜索；文字版是兜底 |

### 7.3 常见现象归类

- 整块消失：禁用标签/属性或 `url(`；跑 `check_svg.py`。
- 动画不动：SMIL 被过滤、`begin`/`keyTimes` 不合法、CSS 动画被删；跑检查器并用 `--strip-timing` 诊断。
- 点击无反应：热区不在组内、热区在内容后、组透明度为 0、被其他元素盖住、600ms 内连点。
- 文字裁切/溢出：字数超预算、字号被改小、后台容器宽度异常；先删字，不要降字号。
- 字幕不同步：frame 与 footer 的 `dur` 不一致（`A009`）；不要手改 SVG，改模板参数后重新生成。
- 低端安卓卡顿：动画数接近 30 或元素接近 400；换轻模板或做静态版。

验收记录至少写：模板名、生成命令、`check_svg` 结果、设备型号、微信版本、iOS/安卓/PC 结果、点击项是否逐个通过、遗留问题。没有记录就不算验收完成。