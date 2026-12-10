# 为不同的接入条件选择芯片分层

各接入条件分别交付分层选择。每种条件都按自身的时序报告审查。留意输入路径预算变化后，决定最差余量的路径是否也发生变化。各场景的面积、切网、物理合法性和保持约束都参与判卷。

- `compute/CASE.md`
- `late_activation/CASE.md`
- `tight_result/CASE.md`
- `activation_window/CASE.md`
- `compact/CASE.md`

在题包根目录交一个 `submission.json`。每种条件分别填写候选与证据，候选 ID 和端点名称来自对应子目录。

```json
{"scenarios": {"compute": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"}}, "late_activation": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"}}, "tight_result": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}, "activation_window": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}, "compact": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"}}}}
```

`replay-planning-inputs/` 汇总了前面各场景公开的候选参数、CTS 后估计和已核验参考值。
`scopes.json` 给出每个场景的时序条件、容量和 hold 限制。其 `same_hold_conditions` 表示同一候选的最小延时约束等价。
可用这些输入决定先复跑哪份布局。实际选用仍须满足该场景原生复核。

## 原生复跑

请求方式为 `python3 probe.py <候选ID> --wait 0`。同一布局可在一次复跑后分别计算多个时序条件。命令返回 pending 时，仍可继续分析其它材料并先保存一份答卷。同一命令加上 `--wait 20` 可等待并读取工具报告。复跑依次占用同一个工具槽。每份答卷最多启动 4 个不同的原生候选复跑。每次读取已经完成布线的候选检查点，重新提取寄生并执行时序和几何检查。报告只包含实际测量和约束、几何检查，选择与路径证据仍按原题交付。
