# V2 设计说明：把“静态图解”升级成“原理演示”

## 目标

用户反馈：图示布局可以，但变化太简单，复杂技术没有直观展示原理。V2 不重做版式，重点升级每张卡片里的迷你图：当卡片被高亮时，图内要按 3-5 个节拍演示机制，而不是只换一个外框。

## 通用动画契约

- 保持 24s 总循环；每张卡在自己的高亮窗口内演示。
- 只用微信白名单动画：`opacity`、`x/y/width/height`、`stroke-dashoffset`、`fill`、`animateTransform` 的 `translate/scale/rotate`。
- 不用 id/class/defs/script/style 元素/a/滤镜/渐变/外链。
- 文字保持静态可读；动画加在图形、色块、连线、遮罩、小圆点、复制体上。
- 每个节拍必须有语义：token 进入、块被分配、瓦片搬到 SRAM、草稿被验证、请求进出、位宽变窄、Q 连到 KV、前缀命中、梯度回传、曲线分叉。
- 每张 SVG 目标 <40KB，最多不超过 60KB；元素 <800；动画数量控制在 100 个以内。
- 必须 `check_svg.py` PASS；750 和 430 宽截图不能溢出、不能压字。

## 文件边界

只改自己负责的模板和 examples/v2 下的 JSON，不改：
- `scripts/svgkit/*` 共享引擎
- `scripts/generate.py`、`scripts/check_svg.py`
- 其他模板
- v1 的 `examples/*.json` 和 `out/*.svg`

输出统一写到 `out/series-v2/<name>.svg` 和 `.html`，截图写到 `out/series-v2/review/`。

生成命令：

```bash
python -X utf8 scripts/generate.py --template <template> --content examples/v2/<name>.json --out out/series-v2/<name>.svg --preview out/series-v2/<name>.html
python -X utf8 scripts/check_svg.py out/series-v2/<name>.svg
```

## 分工与每张图的原理节拍

### A. grid8：01 / 08 / 10

01 LLM 推理加速：

1. KV 缓存：旧 token 逐个变蓝进入缓存，新 token 计算，计数 28→7。
2. PagedAttention：逻辑块映射到物理页，块逐个分配，碎片页高亮。
3. FlashAttention：4×4 瓦片逐个点亮并复制到 SRAM，写回计数保持 0。
4. 投机解码：4 个草稿 token 出现，3 个对勾逐个画出，第 4 个红叉。
5. 连续批处理：请求条结束、新请求进入，利用率 59%→92%。
6. 量化：16/8/4/2 位条逐个变窄，显存 14→7→3.5GB。
7. GQA：8 个 Q 连到 2 组 KV，连线逐条画出，KV 组脉冲。
8. 前缀缓存：共享前缀高亮，新 token 追加，命中标记出现。

08 Transformer：

1. 词嵌入：token 方块变成向量条。
2. 位置编码：位置条叠加到 token 条。
3. 多头注意力：3 个 Q 各连到自己的 KV（不是 all-to-all），每头独立。
4. 残差与归一化：两条支路相加，再压回归一化条。
5. 前馈网络：输入条扩成隐藏条，再压回输出条。
6. 残差旁路：梯度小点沿旁路回传，主路高亮。
7. Softmax：分数条归一化，概率条出现明显主峰。
8. 输出头：词表分布条逐个出现，采样 token 高亮。

10 分布式训练：

1. 数据并行：数据切 4 片，4 个模型副本，梯度 all-reduce 箭头。
2. 张量并行：矩阵按列切到 2 卡，部分结果合并。
3. 流水并行：层切 3 段，micro-batch 流过。
4. 序列并行：序列切段，attention 处 all-gather。
5. ZeRO：优化器/梯度/参数分片，显存条下降。
6. FSDP：参数分片，all-gather 后计算，reduce-scatter 后释放。
7. 梯度累积：4 个 micro-batch 累加，一次 update。
8. 通信重叠：计算条和通信条并行推进。

grid8 允许把卡片高度从 280 加到 300-320、画布高度加到 1500-1600，换取更大的图内空间；保持 750 宽、2×4。

### B. grid6 + compare4：03 / 09 / 02

09 注意力机制（grid6）：

1. Q/K/V：一个输入向量分出三条投影，Q/K/V 三个块出现。
2. 缩放点积：Q 行乘 K 矩阵得到分数行，除以 √d，softmax 出权重。
3. 多头：4 个头并行，各自 Q/K/V，最后 concat。
4. 因果掩码：4×4 矩阵，上三角逐个盖上遮罩，下三角保留。
5. KV 缓存：历史 token 的 K/V 进入缓存，新 token 只读缓存。
6. 复杂度：n×n 矩阵从 4×4 长到 8×8，曲线变陡。

grid6 增加可选 `visual` 字段（`qkv|dot|heads|mask|cache|complexity|loss|gradient|lr|batch|momentum|converge`），没有该字段时保持原来的 icon。视觉区放在卡片右上 190×84 区域，不挤压标题和正文。

03 梯度下降（grid6）：

1. 损失面：小球从高损失点向下滚。
2. 梯度：切线/负梯度箭头指向下降方向。
3. 学习率：三条轨迹，小步/过大/合适。
4. 批次：一个 batch 的噪声梯度小点。
5. 动量：速度箭头累积。
6. 收敛：曲线变平，步长变小。

02 后训练对比（compare4）：

- 四个方法卡各自演示：轨迹边逐条画出、学生 token 沿轨迹移动、成功率条增长、下方曲线绘出。
- 当前高亮卡才播放；非当前卡保持静态，避免四个同时动。

### C. steps + timeline：05 / 06

05 训练迭代（steps）：

- 数据包从“采样”出发，沿轨道依次经过前向、损失、反向、更新；每步产出 chip 出现；更新后箭头回到采样，表示下一 batch。
- 当前步骤卡高亮时，数据包在该卡附近停留并点亮对应输出。

06 LLM 训练时间线（timeline）：

- 进度轨从预训练推进到上线；节点逐个点亮；每个阶段的数据包/模型图标出现；到部署时输出“可用模型”标记。
- 当前阶段卡高亮时，轨道滑块停在该节点。

### D. before_after + mindmap：07 / 04

07 过拟合 vs 正则化（before_after）：

- 左栏训练/验证曲线先一起下降，随后验证曲线分叉上升；右栏正则化后验证曲线被拉回。
- 正则化箭头/遮罩在右栏出现，逐行对比高亮。

04 训练核心结构（mindmap）：

- 保留分支逐条生长；在中心到分支的连线上加一个数据小点，沿连线移动到分支节点；节点到达时脉冲。
- 不重做版式，重点是让“数据流”可见。

## 交付

每个 agent 返回：改了哪些文件、生成了哪些 SVG/HTML、check 结果、动画节拍、截图路径、未解决问题。截图至少覆盖当前卡高亮的一个中间态。