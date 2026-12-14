# 3DIC Agent Skills

[**Live leaderboard ↗**](https://zhaozc21.github.io/3dic-agent-skills/) · [Seven tasks](benchmarks/README.md) · [Scoring and downloads](benchmarks/SCORING.md)

The benchmark measures two-tier chip design across a full AES-128 flow and six stage tasks. Each reported task mean covers three Codex attempts without Skills. Only models with complete coverage enter each comparison. Scores use a 100-point display scale. The original engineering metrics and acceptance rules remain available for every attempt.

| Model | Six stage tasks | AES-128 | All seven |
|---|---:|---:|---:|
| GPT-6.2 Astra | **81.65** | 66.46 | **79.48** |
| GPT-6.2 Sol | 74.02 | **66.64** | 72.96 |
| GPT-6.1 Terra | 72.55 | — | — |
| GPT-6.1 Sol | — | 33.33 | — |

The following Skill studies use separate paired experiments.

Paper-derived workflows cover **tier assignment, local placement repair, and cross-tier connections** in face-to-face 3D IC design. Each method describes its inputs, the decision it supports, and the evidence to inspect.

[简体中文](README.zh-CN.md) · [Benchmark catalog](benchmarks/README.md) · [Evaluation results](docs/evaluation.md)

## Skills

| Skill | Design stage | What it helps you decide |
|---|---|---|
| [RTL-3D](skills/rtl-3d/SKILL.md) | Architecture and tier partitioning | Which proposed tier assignment to replay and whether the routed result meets interface timing and physical constraints |
| [3D-Flow](skills/3d-flow/SKILL.md) | Physical implementation | How to repair local overlaps under row, site, movement, and cross-tier wire constraints |
| [BTAssign](skills/btassign/SKILL.md) | Stack interconnect | Which signals competing for bonding sites or escape resources should be reassigned together |

The broader workflow covers architecture and tier partitioning, RTL design and verification, physical implementation, and stack interconnect and multiphysics analysis. The methods address specific decisions and use physical implementation feedback to check them. [Chiplet design automation survey](https://doi.org/10.1145/3796529) · [3D IC physical design survey](https://www.cse.cuhk.edu.hk/~byu/papers/C255-ISPD2025-3DSurvey.pdf)

## Start here

1. Open the relevant `SKILL.md` and give it to your coding agent as instructions.
2. Supply your permitted candidates, design constraints, and tool reports. For RTL-3D, have one known legal routed comparison available. For 3D-Flow, provide the allowed placement windows, row sites, and affected nets. For BTAssign, supply bonding geometry and escape capacities.
3. Use the workflow to choose the next replay or joint edit. Keep the physical checks and original timing or routing evidence with the final decision.

## Reported results

| Method | Cases | Matched comparisons |
|---|---|---|
| RTL-3D | TPU 4×4 and JPEG | 5/5 improvements on each circuit. Median paired gains of +10.18 and +22.50 benchmark points |
| 3D-Flow | Ariane and SweRV | 5/5 and 4/5 strict improvements. [Paired results](docs/3d-flow-evaluation.md) |
| BTAssign | SweRV and `bp`, 384 cross-tier signals per case | 10/10 comparisons improved official cost by at least 200 points. Median cost reductions of 1,305 and 2,132 |

The results were measured with the frozen configurations described in the evaluation notes. Each method's evaluation describes its own score and units. [Evaluation protocol and scope](docs/evaluation.md)

## Sources

The method names follow the original papers. The reader-facing instructions describe the decisions tested in this project. The repository layout draws on the per-skill entry points and verification reports in [r2g-skills](https://github.com/ShenShan123/r2g-skills) and the [Auto-EDA workflow](https://github.com/amir-ghz/Auto-EDA#how-it-works).

[RTL-3D paper](https://www.cse.cuhk.edu.hk/~byu/papers/C345-DAC2026-RTL-3D.pdf) · [BTAssign paper](https://www.cse.cuhk.edu.hk/~byu/papers/C202-ISPD2024-BTAssign.pdf) · [3D-Flow paper](https://www.cse.cuhk.edu.hk/~byu/papers/C271-DAC2025-3DFlow.pdf)
