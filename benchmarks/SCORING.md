# 3DIC Benchmark · 百分制展示规则

[在线榜单](https://zhaozc21.github.io/3dic-agent-skills/) · [均分 CSV](https://zhaozc21.github.io/3dic-agent-skills/leaderboard.csv) · [逐次 CSV](https://zhaozc21.github.io/3dic-agent-skills/results.csv) · [完整 JSON](https://zhaozc21.github.io/3dic-agent-skills/results.json)

## 比较范围

本版有 64 条归档记录。榜内 63 次均使用 Codex，未加载 Skill。每题每模型取编号 1、2、3 三次的算术平均数，题组内等权平均，展示两位小数。六道分项题、AES 全流程、全部七题分别要求完整覆盖。仅三次作答，分差不代表统计显著性。不同模型没有使用完全相同的七题题集。

主榜使用[目录](README.md)列出的时限和推理档，AES 用 published-aes-v1，键合用 btassign-native-v1，其他题用 suite-timed-v1。额外一次 GPT-6.2 Sol high 的 AES 统一入口复测与原协议不同，只保留在明细。传给 report 的本地记录也单独展示。

## 换算

[display-v1](display_scores.py) 是针对已有成绩制定的展示尺度。原始成绩、判卷优先级和满分标记都保留。模型的增删不会改变已有答卷的分数。

- 原判卷器给出满分时记 100。无效、超时、缺交为 0。工具故障、缺测和未定义换算的版本留空。未获满分最高 99.99。
- TPU 与 JPEG 保留原百分制。其余题的有效提交从 50 分起算，基线或更差的合法解均为 50 分。此保底可能压缩差异，比较并列结果时请看原始值。
- 越小越好的指标取改善比例 p = (基线 − 实测) / (基线 − 参考)，截断到 [0,1]。一段得分为下限 + p × (上限 − 下限)。按原顺序逐项比较，当前项追平参考才进入下一段。基线与参考相同的字段只作门槛，超越参考以原判卷结果为准。
- 布局向量第一项 0 表示合法。下表的数字按判卷顺序列出。

| 题号 | 合法基线 | 满分参考 | 分段 |
|---|---|---|---|
| T01 | 0, 4/5, 8230 | 0, 16/21, 7251 | 溢出需为 0。Q95 占 50–90，高拥塞需求占 90–100 |
| T04 | 0, 4350, 2343, 39522 | 0, 2301, 2343, 37429 | 最坏线长代价增量占 50–90。最大位移之和需达标，总位移占 90–100 |
| T05 | 0, 3166, 22965, 0 | 0, 1894, 20401, −35 | 最大位移之和占 50–90，总位移占 90–99，连线代价变化占 99–100 |
| T06 | 209953857 | 209952178 | 官方代价占 50–100 |
| T07 | 353277589 | 353274640 | 官方代价占 50–100 |

AES 基线和参考来自[原生验证](aes128/README.md)。布局基线来自题包的 fallback_positions，参考来自 [Ariane](3d-flow/ariane/judge.json) 和 [SweRV](3d-flow/swerv/judge.json) 的 reference_rank。键合采用[原始布局代价](open3dbench/prepare_sources.py)和[独立参考](btassign/README.md)。

例如 T06 的 209952923 对应 50 + 50 × 934 / 1679 = 77.81。T01 的 0, 16/21, 7260 对应 90 + 10 × 970 / 979 = 99.91。T05 主指标达到 1894、总位移为 20452 时得 98.82，尚未达到满分。

## 复核与导出

在仓库根目录使用 Python 3.12 执行以下命令。报告仅读取归档成绩，无需启动 EDA 工具。

```bash
python -B -m unittest benchmarks.test_display_scores
python -B -m benchmarks report --out runs/score-preview
```

打开输出目录的 index.html。leaderboard.csv 中 stages、flow、all 分别为分项、全流程和七题均分。results.csv 的 score 是原始工程值，score_100 是展示分，ranked 标明是否属于榜内协议。results.json 同时提供分数、任务参数和工况明细。

展示思路参考 [DigitalICDesignBenchmark](https://github.com/EasySilicon/DigitalICDesignBenchmark) 与 [DICD 榜单](https://dicd.easysilicon.top/)。两套评测使用各自的题目与计分尺度，分数不能横向比较。
