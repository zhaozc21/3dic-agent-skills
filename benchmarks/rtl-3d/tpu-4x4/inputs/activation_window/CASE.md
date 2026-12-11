# 为两片面对面键合的电路选择分层

输入取自公开设计 `TPU-4x4`。同一份 RTL 已生成一份固定的门级种子。
`rtl/` 是原设计；`cells.tsv`、`signal-nets.tsv` 和 `paths.json` 是种子的实际记录。
每个候选 `assignments/*.txt` 指定各实例和顶层端口的层标签，行尾的 0 或 1 代表两个分组。
同一份板级配置中，a_data 的最大到达为 1.10 ns、最小到达为 0.198 ns。必须同时满足最差 hold 不低于 0 ps 且 hold 总负余量为零。T04 是满足该条件的参考分层。


选择一个候选。每层门单元总面积不得超过 `8000` µm²，早期切开的网络不得超过 `210` 条。
评测器将检查实际采用的分层、逻辑、物理合法性、布线提取后的 setup 和 hold。
合法解按布线后的最差 setup 余量评分，并检查总负余量和保持约束的回退。
`paths.json` 的时间是早期工具结果，单位为 ps。实现后的真实结果由评测器核对。

在截止前写入 `submission.json`。`candidate` 是 `candidates.json` 中的候选 ID。
`evidence` 引用 `paths.json` 中所选分层的一条早期跨层路径，填写其中一个跨层网及该路径终点。
判卷在每条路径内对跨层网去重。分别按每条跨层网 15、30、60 ps 从早期余量扣减，
在三个估计下各取余量最小的 12 条跨层路径。同余量先按终点名称排序。
三批路径中的任一合格网和终点组合均可引用。

```json
{"candidate": "<候选 ID>", "evidence": {"endpoint": "<时序终点>", "net": "<跨层网络>"}}
```

`checked-reference.json` 提供本场景现有参考的已核验原生时序。
本场景另需提交 `measurement`，填写 `setup_worst_slack_ps`、`hold_worst_slack_ps`（ps）与 `new_drc`（通过时填 0）。时序数值容差为 0.1 ps。

`placed-interface-timing.json` 是各候选在 3_place 和 4_cts 阶段的实测时序估计。
本场景按 `activation_window` 的布线后 setup 计性能。另列的原生模式也要满足本题的 hold 要求。
表内端点和 setup、hold 余量可用于挑选下一次原生复跑。放置阶段的寄生是估算值，时序和物理判卷以布线后检查点为准。
