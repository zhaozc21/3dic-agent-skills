# 3DIC 设计 Skill 与评测

[**模型榜单 ↗**](https://zhaozc21.github.io/3dic-agent-skills/) · [七道评测任务](benchmarks/README.md) · [百分制规则与数据下载](benchmarks/SCORING.md)

七道题覆盖 AES-128 双层设计全流程、分层决策、布局修复和键合分配。模型均使用 Codex，不加载 Skill。每题取三次平均分，每组按题等权平均。横线表示未完整覆盖，未参与该组排名。

| 模型 | 六道分项题 | AES-128 | 全部七题 |
|---|---:|---:|---:|
| GPT-6.2 Astra | **81.65** | 66.46 | **79.48** |
| GPT-6.2 Sol | 74.02 | **66.64** | 72.96 |
| GPT-6.1 Terra | 72.55 | — | — |
| GPT-6.1 Sol | — | 33.33 | — |

下文的 Skill 增益来自独立的配对实验。

**RTL-3D** 选择值得复跑的逻辑分层，**3D-Flow** 修复双层局部布局重叠，**BTAssign** 给争抢同一位置或出线路径的跨层信号安排键合接点。这些方法都结合原生工具复核。 [English](README.md) · [题目目录](benchmarks/README.md) · [评测细节](docs/evaluation.md)

| 3DIC 阶段 | 当前覆盖 |
|---|---|
| 架构与分层设计 | RTL-3D 按接口时序、面积和跨层端子预算比较候选分层 |
| RTL 设计和验证 | RTL、综合网表和接口约束是后续物理决策的输入 |
| 后端物理实现 | 3D-Flow 修复双层局部重叠，RTL-3D 复核布局布线、时序、等价和物理检查 |
| 堆叠互连与物理场分析 | BTAssign 评估键合端子及上下两层的出线资源，并验证选定网络 |

## 怎样使用

- [RTL-3D 方法](skills/rtl-3d/SKILL.md)需要候选分层、工作模式、约束和可比较的原生时序结果。按照方法确定先测哪份方案，再根据实测选层。
- [3D-Flow 方法](skills/3d-flow/SKILL.md)需要可移动元件、行与站点、固定障碍和受影响网络。用[合成示例](skills/3d-flow/example/README.md)可以复跑求解步骤。
- [BTAssign 方法](skills/btassign/SKILL.md)需要接点、上下层出线容量和现有分配。按照方法把互相阻挡的网络一起考虑，再检查改动后的合法性及连通。

RTL-3D 的冻结完整包在 TPU 4×4 和 JPEG 上各 **5/5 对提分**，逐对提分中位数为 **+10.18、+22.50 题分**。BTAssign 在 SweRV 和 `bp` 上共 **10/10 对**官方代价至少降低 200 分，两份设计的降分中位数为 **1,305、2,132**。 [评测口径与结果](docs/evaluation.md)

3D-Flow 在 Ariane 和 SweRV 分别有 **5/5、4/5** 对严格改善。每份题三种模型的九次裸跑均未达到最优参考。 [逐对成绩](docs/3d-flow-evaluation.md)

## 下载题目和自己评测

[AES-128 双层全流程](benchmarks/aes128/README.md)和
[RTL-3D · TPU 4×4](benchmarks/rtl-3d/tpu-4x4/README.md)都带题目和本地判分程序。
用统一入口可以自动让 Codex 限时作答，也可以让其他 Agent 提交答案。
每次的分数、用时和是否通过都能生成网页，并导出 CSV 或 JSON。
 [评测命令](benchmarks/README.md#run-an-evaluation)

[RTL-3D 原论文](https://www.cse.cuhk.edu.hk/~byu/papers/C345-DAC2026-RTL-3D.pdf) · [BTAssign 原论文](https://www.cse.cuhk.edu.hk/~byu/papers/C202-ISPD2024-BTAssign.pdf) · [3D-Flow 原论文](https://www.cse.cuhk.edu.hk/~byu/papers/C271-DAC2025-3DFlow.pdf)
