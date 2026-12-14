# Benchmark catalog

[**Live results**](https://zhaozc21.github.io/3dic-agent-skills/) · [Display score and comparison policy](SCORING.md) · [Per-attempt records](results/README.md)

| ID | Circuit | Decision | Budget | Effort |
|---|---|---|---:|---|
| T01 | [AES-128](aes128/) | Full two-tier implementation | 5,607 s | Unrecorded |
| T02 | [TPU 4×4](rtl-3d/tpu-4x4/) | Tier assignment | 420 s | High |
| T03 | [JPEG](rtl-3d/jpeg/) | Tier assignment | 420 s | Medium |
| T04 | [Ariane](3d-flow/ariane/) | Joint placement repair | 300 s | Medium |
| T05 | [SweRV](3d-flow/) | Displacement reduction | 300 s | Medium |
| T06 | [SweRV](btassign/) | Bond assignment | 420 s | Medium |
| T07 | [bp](btassign/) | Bond assignment | 420 s | Medium |

## Run an evaluation

Use Python 3.12 or later and run these commands from the repository root.
`list` shows which cases have a downloadable package and the time allowed
for each. The [AES-128 guide](aes128/README.md) gives the pinned EDA setup.
Pass `--config` to `prepare` to check the host's EDA settings before it
creates the trial. AES-128 checks the source revisions and executable paths
and compiles a small simulation to verify the Verilator C++20 toolchain.
RTL-3D checks the OpenROAD and Yosys versions, plus the calibration if
configured. You can prepare the task files on their own by omitting `--config`.

```bash
python3.12 -m benchmarks list
python3.12 -m benchmarks prepare aes128 --config local-config.json --out runs/aes128-trial
python3.12 -m benchmarks run aes128 --model MODEL --effort high \
  --config local-config.json --out runs/aes128-trial
```

In your local JSON configuration, set `codex.launcher` to the Codex command and
`codex.binary` to its actual executable. Set `aes.taiwei` and `aes.orfs` to the
two pinned checkouts. Put the EDA tool paths from the AES-128 guide in
`aes.environment` if they differ from your shell. A Codex trial opens a fresh
agent environment with the prepared case. The `work/` directory holds the
answer, `receipts/` holds tool feedback, and the completed trial writes
`result.json`.

For example, an AES-128 configuration records the local tool locations like
this. The [toolchain guide](aes128/toolchain.md) lists all tool variables.

```json
{
  "codex": {
    "launcher": "/path/to/codex",
    "binary": "/path/to/codex-executable"
  },
  "aes": {
    "taiwei": "/path/to/TaiWei-Pin-3D",
    "orfs": "/path/to/ORFS-Research",
    "environment": {
      "OPENROAD_EXE": "/path/to/research-openroad",
      "OPENROAD_CTS_EXE": "/path/to/stock-openroad",
      "HOTSPOT_EXAMPLE": "/path/to/HotSpot/examples/3D_swerv_wrapper"
    }
  }
}
```

For another Agent, start the same timed session with `--agent manual` and point
your Agent at the prepared `work/` directory. Add `--agent-name NAME` to label
its scores. The grader applies the same deadline and tool rules. Save the final
answer and create the empty file `finish` to end the session before the
deadline. To score a saved answer without a timer, use `grade`.
You can pass `work/submission.json` from a timed run directly to `grade`.
The operator supplies only `work/`, the read-only `inputs/`, and the read-only
`receipts/` to a timed Agent. Keep the evaluator and its reference results in
the host environment.

```bash
python3.12 -m benchmarks grade aes128 --config local-config.json \
  --submission submission.json --out runs/aes128-practice
python3.12 -m benchmarks report --out runs/score-site runs/aes128-trial/result.json
```

Open the generated `index.html` to see individual attempts. The same output
directory contains downloadable CSV and JSON records.

## Full-flow benchmark

[AES-128 F2F](aes128/README.md) bundles the task inputs, pinned tools, native evaluator and score report. It starts from public RTL and runs through two-tier layout, bonding, timing, and thermal analysis. Three models made three attempts each without Skills. Eight submitted legal designs on time and none reached full credit.

## Stage-specific cases

These cases support matched, cross-circuit evaluations under the fixed tool budgets in the [evaluation notes](../docs/evaluation.md).

| Method and circuit | Task | Upstream material |
|---|---|---|
| **[RTL-3D · TPU 4×4](rtl-3d/tpu-4x4/README.md)** | Choose tier assignments under five timing and area conditions. The package includes the open evaluator and nine model scores. | The published TPU RTL was parameterized as a 4×4 array and implemented for this study. [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **[RTL-3D · JPEG](rtl-3d/jpeg/README.md)** | Choose layouts for four timing conditions. The package includes the open evaluator and nine model scores. | [TaiWei Pin-3D](https://github.com/CODA-Team/TaiWei-Pin-3D) |
| **[3D-Flow · Ariane](3d-flow/ariane/README.md)** | Repair eleven local placement windows and verify the assembled layout | [Open3DBench release](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df) |
| **[3D-Flow · SweRV](3d-flow/README.md)** | Evaluate the same repair method on a different released design | [Open3DBench release](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df) |
| **[BTAssign · SweRV](btassign/README.md)** | Reassign bonding sites for 384 selected cross-tier signals within available escape capacity | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |
| **[BTAssign · `bp`](btassign/README.md)** | Repeat the terminal assignment task on another circuit with its own routing resources | [Open3DBench](https://github.com/lamda-bbo/Open3DBench) |

For a derivative task, record the upstream revision, changed constraints, design and routing checkpoints, tool versions, native checks and scoring rule. The source links identify the upstream inputs. The derived tasks require project-specific candidate layouts and reference data. [Evaluation protocol](../docs/evaluation.md) · [ICCAD 2023 B official materials](https://www.iccad-contest.org/2023/Problems.html)
