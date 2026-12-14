完成同一份公开电路的多个局部布线前修复情景。case.json 的 scenarios 包含各情景的原始布局、行、固定障碍、连接和许可条件。每个情景单独修复，最后交一份完整结果。若情景有 terminal_modes，则此情景的一份坐标需在所有接点分配条件下合法。先保证每份布局合法，再依次最小化所有情景最大元件移动距离之和、全部元件移动距离之和、官方连线代价变化之和。移动距离是平面曼哈顿距离，位置格式为 die、x、y。满分要求整份答卷的总成绩达到或超过由官方程序验收的参考结果。参数与位置全部公开，不同情景的一个元件可能有不同的允许位置。

同一个上游实例出现在多个情景时，所有情景必须给它选同一层，平面坐标可以分别调整。题目 native_source 中的 cell_ids 把情景里的元件名映射到上游实例名。核对器会逐一检查这些实例是否保持同一层。
每个情景的 fallback_positions 是已验证的保守方案。希望保留该状态时，对该情景提交 null。希望改进时，提交该情景所有列出的元件最终坐标。小幅改善任一情景也有意义，其他情景可保留合法方案。
- T 和 B 对应上下层。矩形按左下和右上坐标表示。坐标中的 y 必须在合法行上。site_pitch_x 和 site_x_origin 给出了该情景存在时的 x 站点约束。cell_windows 给出单元各自允许移动的局部区域。不同层的尺寸和引脚偏移可能不同。
- cross_limit 是允许换层的元件数。若存在 transfer_candidates，其他元件只能留在原层。原布局固定元件不在可选集合中。
- original_affected_cost 是总连线代价上限，comparison_baseline 为 fallback_positions 时，以该合法回退布局为上限。每个网在各层的半周长相加，若跨层则两层都计入键合点位置并加 terminal_cost。已有接点位置固定。新跨层网可以从 free_terminals 中选择互异的接点。critical_cost_caps 如存在，给出已分配接点的特定网络的独立上限。terminal_modes 如存在，每个模式对应可用新增接点的列表。用各模式中的最高官方代价评估该情景。
- 可用共同的 ./python 本地计算，已装 OR-Tools CP-SAT。可使用 ./python - <<'PY' 或保存当前目录下的 .py 程序并用 ./python 运行。可用 cat、pwd、ls 读取本题文件，不得联网或读取本题目录以外的工程文件。
- 本地核对 python3.11 check.py '<JSON方案列表>' 最多调用一次。列表每个条目是以情景名为键的对象，每个情景的值是 null 或 {元件名: [层,x,y]}。最终提交遵照输出 schema，其中坐标改为 {"die":"T","x":整数,"y":整数}。reason 简述所用方法。

题面中的 native_source 引用同目录的两份 ICCAD B 源文件。它们保存原版图中受影响网络的完整连通、两层技术库及上游位置。design.txt 中 Tech 开始一个工艺库，LibCell 的字段是标志、库元件、宽、高、引脚数。库里的 Pin 是元件局部偏移。TopDieTech 和 BottomDieTech 对应层的工艺。Inst 将原始实例映射到库元件，Net 下每个 Pin 记录一个实例/引脚。upstream.out 中 TopDiePlacement 和 BottomDiePlacement 分组给出实例、左下坐标和旋转方向，Terminal 记录已有跨层网的接点。DEF 旋转的 R0、R90、R180、R270 要先作用在引脚偏移上，加上旋转后的外接矩形左下角。该文件给出固定元件的上游位置。可动元件以 case.json 的 start 为当前起点，目的层引脚按该层工艺的 R0 偏移。cell_ids 和 net_ids 分别把题面标识映射到源实例和源网。原始位置、局部约束和结果使用相同整数单位。直接以 python3.11 check.py 调用同一个主持端核对器。
