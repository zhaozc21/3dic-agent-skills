# Benchmark catalog

These are the four cases reported in the cross-circuit evaluations. Each benchmark compares a discrete decision under a fixed candidate set and tool budget.

| Method and circuit | Task | Upstream material |
|---|---|---|
| **RTL-3D · TPU 4×4** | Choose a tier assignment across compute, activation arrival, tight result timing, and compact layout conditions | The published TPU RTL was parameterized as a 4×4 array and implemented for this study. [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **RTL-3D · JPEG** | Choose layouts for nominal operation, reset release, tight output timing, and a late quantizer interface | [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **BTAssign · SweRV** | Reassign bonding sites for 384 selected cross-tier signals within available escape capacity | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |
| **BTAssign · `bp`** | Repeat the terminal assignment task on another circuit with its own routing resources | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |

For a derivative task, record the upstream revision, changed constraints, design and routing checkpoints, tool versions, native checks and scoring rule. The source links identify the upstream inputs. The derived tasks require project-specific candidate layouts and reference data. [Evaluation protocol](../docs/evaluation.md) · [ICCAD 2023 B official materials](https://www.iccad-contest.org/2023/Problems.html)
