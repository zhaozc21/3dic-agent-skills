# RTL-3D · TPU 4×4

Choose a tier assignment for a face-to-face systolic array under five timing
and area conditions. The released task contains ten routed layouts and the
same candidate data for each Agent. The time limit is seven minutes. Each
Agent can send four distinct candidates to one serial tool slot.

[Task and submission format](inputs/PROMPT.md) ·
[Operating conditions and capacity limits](inputs/replay-planning-inputs/scopes.json)

## Set up and run

Use a Linux x86-64 environment with Python 3.12, OpenROAD
`26Q2-1164-g08f67ee5ec` with Python enabled, and Yosys `0.50`. The
[official OpenROAD installation guide](https://openroad.readthedocs.io/en/latest/user/Build.html)
links to the Ubuntu packages. For Ubuntu 22.04, install
`openroad_26Q2-1164-g08f67ee5ec_amd64-ubuntu-22.04.deb`. Its SHA-256 is
`1fe0e084dfc67a807f31a67a8f941e8d6dc4c3242cae0bdb0a67e1dae6f1c4a6`.
The package's embedded Python uses the corresponding system Python standard
library. Set `tier.openroad` and `tier.yosys` to the executable paths in a
local JSON configuration.

Run the following commands from the repository root. Calibration replays all
ten layouts, proves mapped-netlist equivalence and derives the scoring
reference under the released constraints. Keep the calibration directory on
the evaluator side.

```bash
python3.12 -m benchmarks calibrate rtl-3d-tpu-4x4 \
  --config local-config.json --workers 4 --out runs/tpu-calibration
```

Set `tier.calibration` in the configuration to the absolute path of the
generated `calibration.json`. Use the [common evaluation guide](../../README.md)
to configure Codex.

```bash
python3.12 -m benchmarks run rtl-3d-tpu-4x4 --model MODEL --effort high \
  --config local-config.json --out runs/tpu-trial
```

For a different Agent, pass `--agent manual --agent-name NAME` and give it the
printed answer directory. The task uses `probe.py` to request native feedback.
Save the final `submission.json` in that directory. Create an empty `finish`
file to end the manual session early. The score is written to `result.json`.

Use `python3.12 -m benchmarks grade rtl-3d-tpu-4x4 --config local-config.json
--submission submission.json --out runs/tpu-practice` to score an existing
answer. The host applies the same scoring table.

## Released model results

Nine independent Codex attempts used the same seven-minute limit and high
reasoning effort, with no Skill loaded. All nine submitted legal answers
and used the four available replays. None reached the independently
reproduced 100-point reference.

| Model | Scores out of 100 |
|---|---|
| GPT-6.1 Terra | 89.82, 87.82, 87.82 |
| GPT-6.2 Astra | 89.82, 89.82, 89.82 |
| GPT-6.2 Sol | 89.82, 89.82, 89.82 |

The tight result-timing condition accounted for the largest loss on every
attempt. See the [individual scores and times](../../results/tpu-4x4-open-1.json).

## What counts toward the score

Each condition is scored out of 100. The selected layout must meet the area
and cut-net limits and pass the native geometry, connectivity, netlist and
timing checks. The timing gate enforces minimum-delay limits and disallows
specified regressions against the comparator. The late-input conditions
deliberately include negative setup slack. Up to 90 points measure timing performance against the
condition's comparator and reference. The other 10 points require the
specified path evidence, including measured slacks in the two conditions that
request them. The final score averages the five conditions.

OpenROAD checks the layout geometry and extracts parasitics anew from each
archived routed DEF. The connectivity check walks the actual metal, vias and
transformed pin geometry, including the face-to-face bond. The OpenROAD DRC
reads the whole stack. The stage that created the original routed DEF used
Innovus. The open evaluator reuses those layouts and applies local same-net
metal patches where necessary for the released OpenROAD DRC.

## Sources and licenses

The TPU RTL comes from [Zero ASIC LogikBench](https://github.com/zeroasiccorp/logikbench)
via [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D/tree/92420e3889216c65aa5518e9de7efc94f9776c81/designs/src/tpu/nangate45).
This study configured a 4×4 array and generated the candidate assignments,
layouts, clock and interface constraints. The technology view uses the
[Nangate45 3D platform](https://github.com/CODA-Team/TaiWei-Pin-3D/tree/92420e3889216c65aa5518e9de7efc94f9776c81/platforms/nangate45_3D).
See [upstream licenses](licenses/) and the [checkpoint digests](checkpoints/manifest.json).
