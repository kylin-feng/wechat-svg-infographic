# 七套模板：JSON schema、字段与预算

本文件以 `scripts/templates/*.py` 的实际校验为准。`references/template-plan.md` 第 4 节是设计规格；第 7-10 节“模板尚未实现”的状态已过时。当前 `out/manifest.json` 记录七套 7/7 PASS。

## 0 通用约定

### 0.1 信封字段

每套 JSON 都有：

```json
{
  "kicker": "SECTION / 0N",
  "title": "主标题",
  "subtitle": "副标题",
  "sample_data": true
}
```

| 字段 | 角色 | 约束 |
| --- | --- | --- |
| `kicker` | 18 annot | 单行，500px 宽，字距 3；写栏目名或编号 |
| `title` | 30-44 title | 单行，宽度按画布减 72 和右上装饰数字计算；建议 ≤12 汉字 |
| `subtitle` | 22 label | 单行，678px 宽；建议 ≤20 汉字，写交互提示或数据口径 |
| `sample_data` | bool | 可选；各模板行为不同，见每节 |

`grid6` 的 `kicker`/`subtitle` 可选，省略时用默认值；其余模板这三个字段都必填。

### 0.2 字符串与列表

- 标量文字字段接受非空字符串。
- `body`、`back`、`detail`、`output`、`note`、`example`、`takeaway`、`formula` 等接受字符串或字符串列表。
- 传字符串时走 `check_lines`，自动按盒宽断行；传列表时逐行校验，行数和单行宽度都必须满足预算。
- 不要在字符串里写 `\n`；`Canvas.text` 只画一行，多行交给列表或 `check_lines`。
- 列表行数超限、单行超宽、字段为空都会抛 `LayoutError`，错误带 `模板名.字段` 和实测宽度。

### 0.3 数量是硬的

| 模板 | 条目字段 | 数量 |
| --- | --- | --- |
| `grid8` | `cards` | 8 |
| `compare4` | `cards` | 4 |
| `grid6` | `cards` / `captions` | 6 / 6 |
| `mindmap` | `branches` / `captions` | 6 / 6 |
| `steps` | `steps` / `captions` | 5 / 5 |
| `timeline` | `milestones` / `captions` | 6 / 6 |
| `before_after` | `rows` | 4 |

数量不符直接 `LayoutError`，不会补齐或截断。完整可运行内容在 `examples/<name>.json`。

### 0.4 文字预算的读法

下表用“汉字数”做排版建议。实际校验按 `primitives.measure` 的字形宽度：东亚字符 1.0em、ASCII 0.55em、空格 0.5em，安全系数 0.96。英文单词、数字、标点会改变实际占用，所以预算给的是保守值；超宽时以报错信息里的 `measured` 为准，删字而不是降字号。

### 0.5 命令模板

以下每套都可用同一组命令，把 `X` 换成模板名：

```bash
# cwd = skill 根目录
python -X utf8 scripts/generate.py --template X \
  --content examples/X.json --out out/X.svg --preview out/X.html --strict
python -X utf8 scripts/check_svg.py out/X.svg
```

---

## 1 grid8 · 八格技术图解

**解决什么**：8 个并列技术点压进一屏，供扫读和收藏。信息密度最高，不做点击。

**元数据**：`TITLE = "八格技术图解"`，`CANVAS = (750, 1450)`，`CLICK = 0`，24s，8 槽，9 个动画，8 张卡。

### 1.1 几何

- 页眉：kicker 基线 66，主标题 124（40px），副标题 160（22px），右上装饰 `08`（100 deco）。
- 卡片 330×280，`x = 36 / 384`，`y = 200 / 496 / 792 / 1088`，`gx = 18`，`gy = 16`。
- 内容底 1368；页脚线 1390；进度点圆心 1406；页脚注释基线 1410。
- 卡片内宽 282；徽章 (24,16)，标签右对齐 (306,40)，标题 (24,82)，英文名 (24,106)，示意图 (24,116) 282×84，结论 (24,226)/(24,256)，步进 30。

### 1.2 JSON 形状

```json
{
  "kicker": "INFER / 08",
  "title": "大模型推理加速的 8 个技巧",
  "subtitle": "vLLM 等框架的常见招式",
  "sample_data": true,
  "cards": [
    {
      "no": "01",
      "title": "KV 缓存",
      "en": "KV Cache",
      "tag": "显存",
      "visual": "token_bar",
      "visual_data": {"total": 12, "filled": 7},
      "takeaway": ["缓存 K/V，", "只算新 token"]
    }
  ]
}
```

这是字段形状，不是可直接运行的文件；`cards` 必须有 8 项。完整样例见 `examples/grid8.json`。

### 1.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `no` | str | 是 | 必须是两位数字字符串（`01` 到 `08`）；徽章 20 label |
| `title` | str | 是 | 非空；单行 282px@30；约 9 汉字，建议 ≤6 |
| `en` | str | 是 | 非空；单行 282px@20；建议 ≤14 ASCII，物理上限约 24 ASCII |
| `tag` | str | 是 | 非空；单行 100px@20，右对齐；建议 ≤4 汉字 |
| `visual` | str | 是 | 8 种枚举之一；未知值报错并列出可用值 |
| `visual_data` | object | 否 | 省略时用该图元的默认值；未知键被忽略 |
| `takeaway` | str 或 list | 是 | 2 行 ×282px@27；建议每行 ≤10 汉字，整卡 ≤16 字 |

### 1.4 visual 与 visual_data

| `visual` | 画法 | 默认 `visual_data` | 可用键与范围 |
| --- | --- | --- | --- |
| `token_bar` | 两行 12 格 token 条：上行全填，下行填 `filled` | `{"total":12,"filled":7}` | `total` 1-24；`filled` 0-total |
| `page_bars` | 一条 4 段分段条 | `{"segments":[[3,"blue"],[2,"blue"],[1,"green"],[2,"hair"]]}` | `segments` 是 `[权重, token]` 列表；token 可用主题名或 `#RRGGBB` |
| `matrix_tiles` | 6×4 小方块，高亮块 + 箭头 + SRAM 标签 | `{"cols":6,"rows":4,"hot":[[2,1],[3,2]]}` | `cols` 2-10；`rows` 2-6；`hot` 是 `[col,row]` 列表，必须在网格内 |
| `verify_dots` | 一行点，前 `ok` 个绿边 | `{"total":4,"ok":3}` | `total` 2-6；`ok` 0-total |
| `swimlane` | 最多 2 条泳道 | `{"rows":[{"label":"静态","bars":[[0,0.34],[0.36,0.18]]},{"label":"连续","bars":[[0.02,0.36],[0.4,0.28],[0.72,0.18]]}]}` | `rows` 最多 2 项；每项 `label`、`bars` 是 `[start,length]`、`color` 可选 token |
| `precision_cols` | 最多 5 根递减竖条 + 数值标签 | `{"bars":[16,8,4,2]}` | `bars` 非空，最多 5 个正数；按最大值归一 |
| `node_fan` | 上排 Q 头、下排 KV 块、扇形连线 | `{"heads":8,"kv":2}` | `heads` 2-10；`kv` 1-3 |
| `prefix_stack` | 3 条不同前缀占比的堆叠条 | `{"bars":[0,0.45,0.3]}` | `bars` 恰好 3 个 0..0.9 的占比 |

配色：JSON 里写 token 名（如 `"blue"`、`"green"`、`"hair"`），模板在画之前解析成 hex。

### 1.5 页脚与审计

- `sample_data: true` 时页脚注释为 `示例数据 · 非实测`；否则为 `循环高亮 · 每格 3 秒`。
- `expect(cards=8, slots=8, dots=8)`；`clickables=0`。
- 动画：`Canvas.frame` 1 条 + 8 个进度点 = 9。
- 当前实测：18.7KB / 218 元素 / 9 动画 / 349 字 / `body@345 12.4px`。

---

## 2 compare4 · 四宫格方案对比

**解决什么**：四种方法同构对比，公式、图例、成功率、点阵、折线、注释一次对齐。不做点击，价值在同时可见。

**元数据**：`TITLE = "四宫格方案对比"`，`CANVAS = (750, 1320)`，`CLICK = 0`，16s，4 槽，9 个动画，4 张卡。

### 2.1 几何

- 页眉：主标题 124（44px），副标题 160（22px），右上装饰 `04`。
- 卡片 330×510，`x = 36 / 384`，`y = 200 / 728`，`gx = 18`，`gy = 18`。
- 内容底 1238；页脚线 1262；进度点圆心 1278；注释基线 1282。
- 卡片内宽 294；名字胶囊居中 (cx,16)，高 30；公式 88/118，步进 30；图例 (18,152/160)；成功率 (312,184)；成功率条 (18,194) 294×6；点阵 (18,206) 294×150；折线 (18,372) 294×86；注释 (18,490)。

### 2.2 JSON 形状

```json
{
  "kicker": "POST-TRAIN / 04",
  "title": "四种后训练方法对比",
  "subtitle": "SFT、离线蒸馏、OPD、GRPO · 示例数据",
  "sample_data": true,
  "cards": [
    {
      "label": "SFT",
      "color": "blue",
      "formula": ["L = -Σ log πθ(y_t)", "y ~ 人工示范"],
      "legend": [
        {"k": "ok", "text": "推高"},
        {"k": "fail", "text": "压低"},
        {"k": "flat", "text": "几乎没推"}
      ],
      "success": 66,
      "lattice": {
        "cols": 5,
        "rows": 4,
        "ok": [[4, 1], [4, 2]],
        "fail": [[2, 1]],
        "hot": [[3, 2]]
      },
      "chart": {"points": [0.04, 0.1, 0.66, 0.71], "xmax": 60, "ref": 1.0},
      "note": "边色=结果 · 大点=常走"
    }
  ]
}
```

`cards` 必须有 4 项。完整样例见 `examples/compare4.json`。

### 2.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `label` | str | 是 | 单行 266px@20；建议 ≤5 汉字；显示在彩色胶囊里，白字 |
| `color` | str | 是 | 7 个 series 键之一：`blue` `purple` `red` `green` `teal` `amber` `slate`；非法键报错并列出可用键 |
| `formula` | str 或 list | 是 | 2 行 ×294px@27；建议每行 ≤10 汉字；公式字符必须过字形检查 |
| `legend` | list | 是 | 恰好 3 项；每项 `k` 只能是 `ok`/`fail`/`flat`，`text` 单行 88px@20（建议 ≤4 汉字）；三项总宽 ≤294 |
| `success` | number | 是 | 0-100；可为小数，绘制时四舍五入；成功率条按 `success/100` 生长 |
| `lattice.cols` | int | 否 | 默认 5；若提供必须等于 5 |
| `lattice.rows` | int | 否 | 默认 4；若提供必须等于 4 |
| `lattice.ok` | list | 否 | `[col,row]` 稀疏坐标；默认空 |
| `lattice.fail` | list | 否 | 同上；与 `ok` 不能有交集，否则报错 |
| `lattice.hot` | list | 否 | 同上；表示“常走”的大点 |
| `chart.points` | list | 是 | 恰好 4 个 0..1 的数；x 均匀分布到 `xmax` |
| `chart.xmax` | number | 否 | 正数，默认 60 |
| `chart.ref` | number | 否 | 0..1，默认 1.0；画一条虚线参考线 |
| `note` | str | 是 | 单行 294px@20；建议 ≤14 汉字 |

### 2.4 点阵语义

- 节点只有两种视觉编码：`tone` 决定描边色（`ok` 绿、`fail` 红、`flat` muted），`hot=True` 决定半径（`r_hot`）。
- 边是直线，颜色取起点节点的 tone，透明度 0.55 写死。
- 31 条边由模板按右邻 + 下邻自动生成，JSON 不写边。
- `note` 只能写“边色=结果、大点=常走”。不要写“粗边/×/绿圈”，`dot_lattice` 没有这些能力。
- 图例三项必须与点阵用同一套 `ok/fail/flat` 词汇。

### 2.5 页脚与审计

- `sample_data: true` 时页脚注释为 `示例数据 · 非实测`；否则为 `四种方案 · 同构对比`。
- `expect(cards=4, slots=4, dots=4)`；`clickables=0`。
- 动画：frame 1 + dots 4 + 每条成功率条 4 = 9。
- 当前实测：34.2KB / 332 元素 / 9 动画 / 336 字。这是七套里元素和体积最接近上限的，改内容时不要加点阵/边。

---

## 3 grid6 · 六格教学图

**解决什么**：一条 6 步认知链，24s 自动逐格高亮，点格翻面给一句话结论。

**元数据**：`TITLE = "六格教学图"`，`CANVAS = (750, 1334)`，`CLICK = 6`，24s，6 槽，26 个动画，6 张卡。

### 3.1 几何

- 页眉：kicker 66，主标题 124（44px），副标题 160（22px），右上 `06`。
- 卡片 330×306，`x = 36 / 384`，`y = 196 / 520 / 844`，`gx = 18`，`gy = 18`。
- 内容底 1150；页脚线 1186；小标签 1208（18 annot）；2×3 讲稿 1230/1252/1274（20 label，步进 22）；底线 1304。
- 正面：徽章 (22,22) 高 32；图标 (240,16) 64×64；标题 (24,126) 36；正文 (24,186)/(24,220) 步进 34。
- 背面：顶部色条 (24,26) 40×4；小标签 (24,60) 18 annot cream；结论 (24,104)/(24,134)/(24,164)/(24,194) 步进 30，最多 4 行；大编号 (306,296) 70 deco cream + opacity 0.14；底部提示 (24,282) 18 annot cream。

### 3.2 JSON 形状

```json
{
  "kicker": "TEACHING CARD / 06",
  "title": "梯度下降的 6 个关键点",
  "subtitle": "点方格翻面 · 每 4 秒高亮下一格",
  "captions": ["损失是方向盘", "梯度指向最陡方向", "学习率决定步长",
               "批次决定噪声", "动量看历史", "收敛看验证集"],
  "cards": [
    {
      "title": "损失函数",
      "body": ["衡量偏离多少，", "训练把它压小"],
      "back": ["损失是方向盘；", "方向错了，", "跑得越快越糟。"],
      "icon": "shield"
    }
  ]
}
```

`cards` 和 `captions` 都必须恰好 6 项。完整样例见 `examples/grid6.json`。

### 3.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `kicker` | str | 否 | 省略时用 `TEACHING CARD / 06` |
| `title` | str | 是 | 非空；44px 主标题；建议 ≤11 汉字 |
| `subtitle` | str | 否 | 省略时用 `点方格翻面 · 每 4 秒高亮下一格` |
| `captions` | list | 是 | 恰好 6 条；每条非空；`len(caption) <= 10` 是硬校验（Python 字符数，不是显示宽度）；过 `check_glyphs` |
| `cards` | list | 是 | 恰好 6 项 |
| `cards[].title` | str | 是 | 单行 282px@36；约 7 汉字，建议 ≤5 |
| `cards[].body` | str 或 list | 是 | 正面正文，2 行 ×282px@27；建议每行 ≤10 汉字 |
| `cards[].back` | str 或 list | 是 | 背面结论，最多 4 行 ×282px@27；建议 3-4 行、每行 ≤10 汉字 |
| `cards[].icon` | str | 否 | 6 种之一：`grid` `timeline` `motion` `tap` `shield` `phone`；省略默认 `grid` |

### 3.4 图标映射

图标是语义锚点，不画细节。示例映射：

| 卡主题 | 图标 |
| --- | --- |
| 损失函数、约束、边界 | `shield` |
| 梯度、方向、运动 | `motion` |
| 学习率、点击、操作 | `tap` |
| 批次、网格、并行 | `grid` |
| 动量、时间、历史 | `timeline` |
| 收敛、评估、上线 | `phone` |

`icon_animated` 内部固定使用 2s/2.4s/2.6s/3s/6s 的本地微动效，模板不改这些值。

### 3.5 点击与审计

- 每张卡 330×306 整卡翻面；`Canvas.click` 生成深色背板，背面文字全为 cream。
- `expect(cards=6, slots=6, captions=6, clickables=6)`。
- 动画：frame 1 + captions 6 + 图标 gate 6 + 图标微动效 7 + 点击 6 = 26。
- 当前实测：17.1KB / 205 元素 / 26 动画 / 350 字。
- 讲稿每格 ≤10 字是硬限制；讲稿只做索引，不能是某条结论的唯一出处。

---

## 4 mindmap · 动态思维导图

**解决什么**：一个中心概念向 6 个方向发散，连线逐条生长，点分支看例子。

**元数据**：`TITLE = "动态思维导图"`，`CANVAS = (750, 1080)`，`CLICK = 6`，24s，6 支，26 个动画。没有 `Canvas.frame`，所以没有 `slots`。

### 4.1 几何

- 页眉：kicker 66，主标题 124（40px），副标题 160（22px），右上 `06`。
- 中心 150×110 在 (300,480)，圆心 (375,535)，深色底。
- 分支 228×100：左列 x=36，右列 x=486；行 y=185 / 485 / 785。
- 6 条三次贝塞尔连线；左控制点 282，右 468；先画线，后画中心与卡片，线端被卡片盖住。
- 页脚：线 932；小标签 954；讲稿 976/998/1020；底线 1050。

### 4.2 JSON 形状

```json
{
  "kicker": "MIND MAP / 06",
  "title": "AI 模型训练的核心结构",
  "subtitle": "从中心向外生长 · 点分支看例子",
  "center": {"title": "训练", "subtitle": "闭环", "tag": "6 环节"},
  "branches": [
    {
      "title": "数据",
      "detail": "采样与清洗",
      "example": ["batch 决定噪声，", "清洗决定上限"]
    }
  ],
  "captions": ["数据决定上限", "前向算出预测", "损失给出方向",
               "反向传播梯度", "更新改参数", "评估决定上线"]
}
```

`branches` 和 `captions` 都必须恰好 6 项。完整样例见 `examples/mindmap.json`。

### 4.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `center.title` | str | 是 | 单行 126px@34，cream；建议 ≤3 汉字 |
| `center.subtitle` | str | 是 | 单行 108px@27，cream；建议 ≤4 汉字；这是 `body@345` 的来源之一 |
| `center.tag` | str | 是 | 单行 126px@18，cream；建议 ≤6 单位 |
| `branches[].title` | str | 是 | 单行 164px@30；建议 ≤5 汉字 |
| `branches[].detail` | str | 是 | 单行 192px@27；建议 ≤6 汉字；这是 `body@345` 的来源之一 |
| `branches[].example` | str 或 list | 是 | 最多 2 行 ×192px@20，cream；建议每行 ≤9 汉字；非空 |
| `captions` | list | 是 | 恰好 6 条；每条按 327px@20 单行校验；建议 ≤10 字 |

### 4.4 分支顺序

分支按 `i = 0..5` 交替放左右：

| i | 位置 |
| --- | --- |
| 0 | 左上，y=185 |
| 1 | 右上，y=185 |
| 2 | 左中，y=485 |
| 3 | 右中，y=485 |
| 4 | 左下，y=785 |
| 5 | 右下，y=785 |

写作时按“左上、右上、左中、右中、左下、右下”的顺序组织，`captions` 与 `branches` 一一对应。连线是装饰，不要用它表达跨分支关系；分支内容保持并列。

### 4.5 点击与审计

- 每个分支 228×100 翻面看例子；面板深色，例子 2 行 20 label cream。
- 中心是 `Canvas.add(card_shell, box=center, card=False)`，所以 `cards=6`。
- `expect(cards=6, captions=6, clickables=6)`；没有 `slots`。
- 动画：6 条连线 + 6 个高亮环 + 6 个点击 + 中心脉冲 + 6 个讲稿 ≈ 26。
- 当前实测：15.1KB / 156 元素 / 26 动画 / 239 字。文字量低于 300 是正常的，因为分支只写短语。

---

## 5 steps · 五步流程

**解决什么**：把一次训练迭代拆成 5 步，进度轨自上而下生长，点步骤看产出。

**元数据**：`TITLE = "五步流程"`，`CANVAS = (750, 1200)`，`CLICK = 5`，15s，5 槽，23 个动画，5 张卡。

### 5.1 几何

- 页眉：kicker 66，主标题 124（42px），副标题 160（22px），右上 `05`。
- 轨道 x=64，从 180 到 956；滑块 r=7；节点 r=17；节点环 r=27。
- 卡片 610×160，`x=104`，`y=196+170i`（196/366/536/706/876）；节点圆心在卡片 `y+80`。
- 内容底 1036；页脚线 1052；小标签 1074；讲稿 1096/1118/1140；底线 1170。

### 5.2 JSON 形状

```json
{
  "kicker": "TRAIN STEP / 05",
  "title": "一次训练迭代的 5 个步骤",
  "subtitle": "点步骤看产出 · 15 秒走一轮",
  "steps": [
    {
      "title": "采样 batch",
      "detail": ["从数据里取一批样本，", "决定这一步看什么"],
      "output": ["一个 batch 的张量；", "形状与显存占用"]
    }
  ],
  "captions": ["先有数据", "前向算预测", "损失给方向", "反向出梯度", "更新完才算一步"]
}
```

`steps` 和 `captions` 都必须恰好 5 项。完整样例见 `examples/steps.json`。

### 5.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `steps[].title` | str | 是 | 单行 566px@30；约 18 汉字，建议 ≤6 |
| `steps[].detail` | str 或 list | 是 | 2 行 ×566px@27；建议每行 ≤18 汉字 |
| `steps[].output` | str 或 list | 是 | 2 行 ×566px@27；只在点击面板出现；建议每行 ≤18 汉字 |
| `captions` | list | 是 | 恰好 5 条；每条按 327px@20 单行校验；建议 ≤10 字 |

### 5.4 写作要点

- `detail` 写“做什么、为什么”，`output` 写“得到什么、形状/状态”。两者不要重复同一句话。
- 步骤标题用动词短语，例如“采样 batch”“前向传播”“计算损失”“反向传播”“更新参数”。
- `captions` 写 5 条短索引，不要写完整结论；第 6 格不存在，不要补第 6 条。

### 5.5 点击与审计

- 5 张卡 610×160 任意位置可点；面板深色，kicker `产出` 18 annot cream，产出 2 行 27 body cream。
- `expect(cards=5, slots=5, captions=5, clickables=5)`。
- 动画：frame 1 + 轨道 1 + 滑块 1 + 节点环 5 + 左缘条 5 + 讲稿 5 + 点击 5 = 23。
- 当前实测：12.2KB / 129 元素 / 23 动画 / 297 字。
- 第 3 行讲稿只有左列，右列不建盒；这是 `caption_block` 的实际行为，不要 expect `captions=6`。

---

## 6 timeline · 时间线

**解决什么**：6 个里程碑沿一条时间轴展开，强调“顺序 + 阶段”。

**元数据**：`TITLE = "时间线"`，`CANVAS = (750, 1280)`，`CLICK = 6`，24s，6 槽，27 个动画，6 张卡。

### 6.1 几何

- 页眉：kicker 66，主标题 124（40px），副标题 160（22px），右上 `06`（可被 `deco` 覆盖）。
- 时间轴 x=80，从 190 到 1041；滑块 r=7；节点 r=15；节点环 r=24。
- 卡片 594×150，`x=120`，`y=196+154i`（196/350/504/658/812/966）；节点圆心在卡片 `y+75`。
- 内容底 1116；页脚线 1132；小标签 1154；讲稿 1176/1198/1220；底线 1250。

### 6.2 JSON 形状

```json
{
  "kicker": "LLM LIFECYCLE / 06",
  "title": "从预训练到上线的 6 个阶段",
  "subtitle": "点节点看说明 · 24 秒走一轮",
  "milestones": [
    {
      "phase": "01 / 预训练",
      "title": "预训练",
      "detail": ["海量文本预测下个词，", "得到基础模型"],
      "note": ["最贵一步；", "算力与数据定上限"]
    }
  ],
  "captions": ["先有基础模型", "SFT 对齐格式", "奖励模型学偏好",
               "RLHF 调策略", "评估卡门槛", "最后才是上线"]
}
```

`milestones` 和 `captions` 都必须恰好 6 项。完整样例见 `examples/timeline.json`。

### 6.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `deco` | str | 否 | 右上装饰数字，默认 `06`；100 deco |
| `milestones[].phase` | str | 是 | 单行 550px@20；建议 ≤10 单位，如 `01 / 预训练` |
| `milestones[].title` | str | 是 | 单行 550px@30；建议 ≤5 汉字 |
| `milestones[].detail` | str 或 list | 是 | 2 行 ×550px@27；建议每行 ≤17 汉字 |
| `milestones[].note` | str 或 list | 是 | 2 行 ×550px@27；只在点击面板出现；建议每行 ≤17 汉字 |
| `captions` | list | 是 | 恰好 6 条；每条按 327px@20 单行校验；建议 ≤10 字 |

### 6.4 示例数据

`timeline` 的页脚是讲稿型，没有注释位。`sample_data: true` 时模板硬性要求 `subtitle` 含“示例”（`scripts/templates/timeline.py:90-93`）；否则不要写具体数值，或把数值改成定性描述。

### 6.5 点击与审计

- 整张卡 594×150 可点；面板深色，kicker `说明` 18 annot cream，`note` 2 行 27 body cream。
- `expect(cards=6, slots=6, captions=6, clickables=6)`。
- 动画：frame 1 + 轨道 1 + 滑块 1 + 节点环 6 + 左缘条 6 + 讲稿 6 + 点击 6 = 27。
- 当前实测：15.0KB / 156 元素 / 27 动画 / 349 字。

---

## 7 before_after · 前后对比

**解决什么**：左右两栏逐行对比，4 个指标在两种条件下的差异，最后给一句结论。

**元数据**：`TITLE = "前后对比"`，`CANVAS = (750, 1100)`，`CLICK = 4`，12s，4 槽，14 个动画，4 行。

### 7.1 几何

- 页眉：主标题 124（44px），副标题 160（22px）。
- 栏标题胶囊 y=174；左栏 x=36，右栏 x=414；中缝 336-414。
- 行 678×132，`x=36`，`y=226+148i`（226/374/522/670）；行距 16。
- 结论框 678×150，`x=36`，`y=830`，底 980。
- 页脚线 1012；进度点圆心 1028；注释基线 1032。
- 行内部：标签 (16,32) 20；变化量右对齐 (662,32) 20；左值 (16,78) 27；右值 (380,78) 27；左条 (16,94) 240×8；右条 (380,94) 240×8；箭头 (300,64) 到 (368,64)。
- 结论框内部：小标题 (40,40) 20 cream；结论 2 行 (40,80)/(40,110) 27 cream；下划线 (40,128) 120×4，`path` + `anim_dash`。

### 7.2 JSON 形状

```json
{
  "kicker": "OVERFIT VS REG / 04",
  "title": "过拟合 vs 正则化",
  "subtitle": "无正则与加 L2 的 4 组对照",
  "sample_data": true,
  "left": {"title": "过拟合", "sub": "无正则项"},
  "right": {"title": "正则化", "sub": "加 L2 项"},
  "rows": [
    {
      "label": "训练误差",
      "left": "1.2%",
      "right": "2.8%",
      "lv": 0.12,
      "rv": 0.28,
      "delta": "↑1.6pt",
      "note": ["训练误差略升是代价；", "换来验证集上的泛化"]
    }
  ],
  "verdict": {"head": "一句话结论", "body": ["正则化不是让模型变差，", "是让它别背答案"]}
}
```

`rows` 必须恰好 4 项。完整样例见 `examples/before_after.json`。

### 7.3 字段

| 字段 | 类型 | 必填 | 校验与预算 |
| --- | --- | --- | --- |
| `left.title` / `right.title` | str | 是 | 单行 200px@30；建议 ≤5 汉字；显示在彩色胶囊里 |
| `left.sub` / `right.sub` | str | 是 | 单行，按胶囊后的剩余宽度动态 fit；建议 ≤4 汉字 |
| `rows[].label` | str | 是 | 单行 180px@20；建议 ≤5 汉字 |
| `rows[].left` / `right` | str | 是 | 单行 240px@27；建议 ≤4-6 汉字或短数值 |
| `rows[].lv` / `rv` | number | 是 | 0..1 的有限数；条长按此比例；不是百分数 |
| `rows[].delta` | str | 是 | 单行 140px@20；建议 ≤4 单位，如 `↑1.6pt` |
| `rows[].note` | str 或 list | 是 | 2 行 ×630px@27；只在点击面板出现；建议每行 ≤20 汉字 |
| `verdict.head` | str | 是 | 单行 598px@20，字距 2；建议 ≤8 汉字 |
| `verdict.body` | str 或 list | 是 | 2 行 ×598px@27；建议每行 ≤20 汉字 |

### 7.4 条形与数值

- 左右条是相对长度，不是精确刻度；`lv`/`rv` 要和显示的数值方向一致。
- 如果左值是 `1.2%`、右值是 `2.8%`，条长可以是 0.12/0.28 的比例；不要用 0.95 表示 95% 又写 1.2%。
- `delta` 用箭头字符（`↑`/`↓`）是允许的；不要用 emoji。
- 结论框不可点；4 个点击层只属于 4 行。

### 7.5 页脚与审计

- `sample_data: true` 时页脚注释为 `点任意一行看结论 · 示例数据`；否则为 `点任意一行看结论`。
- `expect(cards=4, slots=4, dots=4, clickables=4)`；结论框 `card=False`，不计卡。
- 动画：frame 1 + dots 4 + 4 个箭头高亮 + 下划线 1 + 点击 4 = 14。
- 当前实测：10.6KB / 124 元素 / 14 动画 / 290 字。

---

## 8 七套实测基线

来自 `out/manifest.json`（`strict: true`，所有 `check` 和 `check_svg` 均为 PASS）：

| 模板 | KB | 元素 | 动画 | 卡片 | 点击 | 文字量 | body@345 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `before_after` | 10.6 | 124 | 14 | 4/4 | 4 | 290 | 12.42 |
| `compare4` | 34.2 | 332 | 9 | 4/4 | 0 | 336 | 12.42 |
| `grid6` | 17.1 | 205 | 26 | 6/6 | 6 | 350 | 12.42 |
| `grid8` | 18.7 | 218 | 9 | 8/8 | 0 | 349 | 12.42 |
| `mindmap` | 15.1 | 156 | 26 | 6/6 | 6 | 239 | 12.42 |
| `steps` | 12.2 | 129 | 23 | 5/5 | 5 | 297 | 12.42 |
| `timeline` | 15.0 | 156 | 27 | 6/6 | 6 | 349 | 12.42 |

全量命令：

```bash
python -X utf8 scripts/generate_all.py --out out
python -X utf8 scripts/check_all.py --out out --strict
```

实测输出：

```text
generate_all: 7/7 PASS (0 errors, 0 warnings)
check_all: 7/7 PASS
```

注意：`compare4` 34.2KB / 332 元素，已经接近 40KB / 400 元素的目标线；`timeline` 27 个动画，`grid6`/`mindmap` 26 个，接近 30 的目标线。扩内容前先看预算，不要靠删检查规则过关。