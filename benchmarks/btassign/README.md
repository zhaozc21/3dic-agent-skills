# BTAssign bond assignment

Choose new bonding sites and spare routing exits for 384 selected signals
in one of two public Open3DBench designs. The existing edge occupancy remains
reserved. The checker enforces spacing, the movement windows, and the
shared capacity on the two layers facing the bond.

- [SweRV task](swerv/inputs/PROMPT.md)
- [bp task](bp/inputs/PROMPT.md)

Download the archive linked from the [Open3DBench LoL documentation](https://github.com/lamda-bbo/Open3DBench/blob/e6d23148beed101b7741960f8aa967544259b0df/Place-LoL/README.md)
and the Linux x86-64 evaluator from [ICCAD 2023 Problem B](https://www.iccad-contest.org/2023/Problems.html).
The setup command verifies their hashes and both original full-design scores.

Set these paths in your local config. Use the same source directory for both
cases and set it to the absolute path of the setup command's output.

```json
{
  "bond": {
    "archive": "/absolute/path/to/binaries.tar.gz",
    "official": "/absolute/path/to/ProblemB_evaluator_20230418",
    "source_root": "/absolute/path/to/runs/bond-sources",
    "python_packages": "/absolute/path/to/bond-python-packages"
  }
}
```

For automatic Codex trials, install OR-Tools 9.14.6206 with Python 3.11
into the `python_packages` directory and set the shared `codex` fields
described in the [benchmark guide](../README.md).

```bash
python3.12 -m benchmarks calibrate btassign-swerv \
  --config local-config.json --out runs/bond-sources
python3.12 -m benchmarks run btassign-swerv --model MODEL --effort medium \
  --config local-config.json --out runs/swerv-bond
python3.12 -m benchmarks grade btassign-bp --config local-config.json \
  --submission submission.json --out runs/bp-bond-practice
```

Each timed trial runs for seven minutes. The question includes a local
geometry and capacity checker. The official score is computed from a full
placement with the requested bond edits. Lower cost is better. The
independent reference scored 209,952,178 for SweRV and 353,274,640 for bp.
Three models each made three attempts per circuit without Skills. All
eighteen submissions were legal. On each circuit all nine attempts tied.
The SweRV attempts scored 745 above the reference, and the bp attempts
scored 784 above the reference.

[Individual results](../results/btassign-v1.json) ·
[SweRV input provenance](swerv/provenance.json) ·
[bp input provenance](bp/provenance.json)
