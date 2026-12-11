# AES-128 F2F full-flow benchmark

Implement the public OpenCores AES-128 RTL using two face-to-face Nangate45 tiers. Choose a tier partition, a placement profile for each tier, and a bonding plan. The fixed clock is 0.87 ns and the die is 123.755 µm square. The native flow checks RTL and final-netlist function, equivalence, timing, routing, physical bond connectivity, power, and temperature.

[Task](inputs/task.md) · [Allowed choices](inputs/choices.json) · [Pinned Linux tools](toolchain.md) · [Nine model runs](evidence/bare-results.csv)

## Reproduce the baseline

Set up the Linux tools and check out the two pinned source revisions in [toolchain.md](toolchain.md). Set `taiwei_checkout` and `orfs_checkout` to their absolute paths. Run from this directory. Each run needs a new output directory.

```sh
mkdir -p runs
python3.12 evaluate.py --baseline \
  --taiwei "$taiwei_checkout" --orfs "$orfs_checkout" --out "$PWD/runs/baseline"
```

The reference score in `runs/baseline/result.json` is `0,4/5,8230`. The runner saves the physical files and raw native reports under `runs/baseline/replay/`. Run `sha256sum -c MANIFEST.sha256` to verify the distributed files.

## Evaluate an agent

1. Give the agent the [inputs directory](inputs/) and one native receipt for the baseline. Accept a JSON object with the four keys `partition`, `bottom`, `upper` and `contacts`. Each value comes from `inputs/choices.json` and must belong to the selected partition.
2. For a timed comparison, give each agent the same 5,607 seconds and tools, with the baseline and up to two additional sequential native replays. Run the two candidate replays on the evaluator's machine. Share the resulting receipt after each run. Count a final answer only if the corresponding legal receipt and submission both exist before the deadline.
3. Keep the answer files and timing records. Use the same evaluator command for each agent.

```sh
python3.12 evaluate.py --submission submission.json \
  --taiwei "$taiwei_checkout" --orfs "$orfs_checkout" --out "$PWD/runs/agent-a"
```

The evaluator accepts proposals from any model or agent. The timed model runs reported here used Codex. The command above executes a single replay. The test operator handles model calls, the deadline, and the number of attempts. To regrade artifacts produced by the evaluator, pass `--regrade path/to/replay/implementation` and a new `--out` directory. Grade artifacts from your own replay environment.

The shared `benchmarks grade` command also accepts the timed session's
`work/submission.json` directly. It repeats the selected baseline or design
choices and checks the resulting implementation with the native tools.

## Read the scores

The three numbers are global routing overflow, Q95 edge utilization on the frozen common grid, and routing demand above 90% of edge capacity in tenths of a track. Lower is better. Compare the first number, then the second if tied, then the third. A score counts after the native function, connectivity, layout, timing, and DRC checks pass. The reported temperature comes from an activity-driven research thermal model.

An independent native replay achieved the full-credit threshold of `0,16/21,7251`. The baseline scores `0,4/5,8230`. Three models each made three independent no-Skill attempts. Eight of the nine submitted a legal design on time. None reached full credit. The closest reached `0,16/21,7260`. The published receipts identify the model and score. The operator retains the reference solution and the detailed answer files.

Open [the CSV](evidence/bare-results.csv) in a spreadsheet or generate a small HTML score report.

```sh
python3.12 report.py --out runs/scores.html
python3.12 report.py --out runs/agent-scores.html runs/agent-a/result.json
```

[Native baseline summary](evidence/baseline-summary.json) · [Independent full-credit summary](evidence/full-credit-summary.json) · [Difficulty records](evidence/difficulty.json)

## Sources

The [toolchain guide](toolchain.md) pins TaiWei Pin-3D, ORFS-Research, OpenROAD Research, and Open3DBench. [Upstream notices](licenses/) accompany the derived inputs.
