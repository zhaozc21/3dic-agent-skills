# Benchmark catalog

## Full-flow benchmark

[AES-128 F2F](aes128/README.md) bundles the task inputs, pinned tools, native evaluator and score report. It starts from public RTL and runs through two-tier layout, bonding, timing, and thermal analysis. Three models made three attempts each without Skills. Eight submitted legal designs on time and none reached full credit.

## Stage-specific cases

These cases support matched, cross-circuit evaluations under the fixed tool budgets in the [evaluation notes](../docs/evaluation.md).

| Method and circuit | Task | Upstream material |
|---|---|---|
| **RTL-3D · TPU 4×4** | Choose a tier assignment across compute, activation arrival, tight result timing, and compact layout conditions | The published TPU RTL was parameterized as a 4×4 array and implemented for this study. [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **RTL-3D · JPEG** | Choose layouts for nominal operation, reset release, tight output timing, and a late quantizer interface | [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **3D-Flow · Ariane** | Repair standard-cell overlap across a packet of local geometry, site and terminal constraints | [Open3DBench release](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df) |
| **3D-Flow · SweRV** | Evaluate the same repair method on a different released design | [Open3DBench release](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df) |
| **BTAssign · SweRV** | Reassign bonding sites for 384 selected cross-tier signals within available escape capacity | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |
| **BTAssign · `bp`** | Repeat the terminal assignment task on another circuit with its own routing resources | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |

For a derivative task, record the upstream revision, changed constraints, design and routing checkpoints, tool versions, native checks and scoring rule. The source links identify the upstream inputs. The derived tasks require project-specific candidate layouts and reference data. [Evaluation protocol](../docs/evaluation.md) · [ICCAD 2023 B official materials](https://www.iccad-contest.org/2023/Problems.html)
