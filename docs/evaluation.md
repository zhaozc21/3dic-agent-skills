# Evaluation

## Protocol

The RTL-3D and BTAssign circuits used five pairs of separate Terra sessions with a 420-second budget. Within a pair, case inputs, evaluation rules and native replay access were the same. The RTL-3D treatment supplied the frozen complete Skill package. The BTAssign treatment supplied the method text while both groups could program and use the same checks. The files in this repository describe the tested procedures in portable form. The figures below were measured with those original frozen configurations.

## RTL-3D

| Circuit | Pairs with an improvement | Median paired gain | Full-credit responses without and with the package |
|---|---:|---:|---:|
| TPU 4×4 | 5/5 | +10.18 | 0/5 → 5/5 |
| JPEG | 5/5 | +22.50 | 0/5 → 4/5 |

All five responses in each arm were valid for each circuit. At the earlier screening stage, three models each answered three times without the package. Each case produced zero full-credit responses across those nine attempts. Full credit was verified using a native reference. TPU and JPEG were used in development diagnostics before the frozen cross-circuit reruns. Scores summarize decisions and evidence within each candidate set. [RTL-3D paper](https://www.cse.cuhk.edu.hk/~byu/papers/C345-DAC2026-RTL-3D.pdf)

## BTAssign

| Circuit | Pairs with a cost drop of at least 200 | Median paired cost drop |
|---|---:|---:|
| SweRV | 5/5 | 1,305 |
| `bp` | 5/5 | 2,132 |

All twenty submissions passed the official validity checks. Lower official contest cost is better. Native OpenROAD rechecks covered the selected nets in the first pair for each design, so the physical evidence concerns those local routing scopes. [BTAssign paper](https://www.cse.cuhk.edu.hk/~byu/papers/C202-ISPD2024-BTAssign.pdf) · [ICCAD 2023 B official scoring materials](https://www.iccad-contest.org/2023/Problems.html)

## 3D-Flow

See the [3D-Flow evaluation](3d-flow-evaluation.md) for local placement repair on Ariane and SweRV, including the matched protocol and OpenROAD checks.

## Evidence for a new design

Track the selected candidate, validity, the paired score change, and the physical result in its original units. A useful replay receipt includes the layout or assignment it measured, the constraints and tool version, and the relevant timing, connectivity, and geometry reports. For a new held-out case, freeze the protocol and inputs before the case is used to revise the method.
