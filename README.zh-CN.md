# 3DIC 设计 Skill 与评测

这两份方法说明帮助 Agent 做两个实际决策。**RTL-3D** 选择值得复跑的逻辑分层，**BTAssign** 给争抢同一位置或出线路径的跨层信号安排键合接点。两项方法都要求结合原生工具的结果作判断。 [English](README.md) · [题目目录](benchmarks/README.md) · [评测细节](docs/evaluation.md)

| 3DIC 阶段 | 当前覆盖 |
|---|---|
| 架构与分层设计 | RTL-3D 按接口时序、面积和跨层端子预算比较候选分层 |
| RTL 设计和验证 | RTL、综合网表和接口约束是后续物理决策的输入 |
| 后端物理实现 | RTL-3D 复核实际布局布线、setup、hold、等价和物理检查 |
| 堆叠互连与物理场分析 | BTAssign 评估键合端子及上下两层的出线资源，并验证选定网络 |

## 怎样使用

- [RTL-3D 方法](skills/rtl-3d/SKILL.md)需要候选分层、工作模式、约束和可比较的原生时序结果。按照方法确定先测哪份方案，再根据实测选层。
- [BTAssign 方法](skills/btassign/SKILL.md)需要接点、上下层出线容量和现有分配。按照方法把互相阻挡的网络一起考虑，再检查改动后的合法性及连通。

RTL-3D 的冻结完整包在 TPU 4×4 和 JPEG 上各 **5/5 对提分**，逐对提分中位数为 **+10.18、+22.50 题分**。BTAssign 在 SweRV 和 `bp` 上共 **10/10 对**官方代价至少降低 200 分，两份设计的降分中位数为 **1,305、2,132**。 [评测口径与结果](docs/evaluation.md)

[RTL-3D 原论文](https://www.cse.cuhk.edu.hk/~byu/papers/C345-DAC2026-RTL-3D.pdf) · [BTAssign 原论文](https://www.cse.cuhk.edu.hk/~byu/papers/C202-ISPD2024-BTAssign.pdf)
