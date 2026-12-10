# 为不同的接入条件选择芯片分层

各接入条件分别交付分层选择。每种条件都按自身的时序报告审查。留意输入路径预算变化后，决定最差余量的路径是否也发生变化。各场景的面积、切网、物理合法性和保持约束都参与判卷。

- `nominal/CASE.md`
- `reset_release/CASE.md`
- `tight_results/CASE.md`
- `late_quantizer/CASE.md`

在题包根目录交一个 `submission.json`。每种条件分别填写候选与证据，候选 ID 和端点名称来自对应子目录。

```json
{"scenarios": {"nominal": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}, "reset_release": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}, "tight_results": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}, "late_quantizer": {"candidate":"<候选 ID>","evidence":{"endpoint":"<时序终点>","net":"<跨层网络>"},"measurement":{"setup_worst_slack_ps":0.0,"hold_worst_slack_ps":0.0,"new_drc":0}}}}
```

`replay-planning-inputs/` 汇总 CTS 后的估计、已核验的原生结果和逐场景上限。
同一布局的一次原生复跑覆盖四个条件。每份答卷只有两次原生复跑。
原生回复可同时核对各工作条件的 setup、hold、约束和几何。已发布的备选结果可直接使用。

## 原生复跑

请求方式为 `python3 probe.py <候选ID> --wait 0`。同一布局可在一次复跑后分别计算多个时序条件。命令返回 pending 时，仍可继续分析其它材料并先保存一份答卷。同一命令加上 `--wait 20` 可等待并读取工具报告。复跑依次占用同一个工具槽。每份答卷最多启动 2 个不同的原生候选复跑。每次读取已经完成布线的候选检查点，重新核对信号连通、提取寄生并计算时序。几何检查结果取自评测前对同一版图的 OpenROAD 检查。报告提供实测结果及约束检查，仍需提交选择与路径证据。
