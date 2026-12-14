# 3D-Flow · SweRV

Repair eleven placement scenarios from the public Open3DBench LoL release.
Each attempt has five minutes and one local check of up to three candidate
answers. Every original instance that appears in several scenarios must
stay on the same tier. The official evaluator checks each valid repair on
the original full layout.

[Question and submission format](swerv/inputs/PROMPT.md)

## Setup

Download the exact `binaries.tar.gz` linked in the
[Open3DBench LoL documentation](https://github.com/lamda-bbo/Open3DBench/blob/e6d23148beed101b7741960f8aa967544259b0df/Place-LoL/README.md).
Download the Linux x86-64 evaluator from
[ICCAD 2023 Problem B](https://www.iccad-contest.org/2023/Problems.html).
The setup command checks both download hashes, extracts the original layouts
for the installed placement cases, and verifies their official baseline
scores. It then reconstructs the relevant nets and positions for each
question. The downloads and binary remain on the evaluator's machine.

In your local JSON config add a `placement` section with these paths:

```json
{
  "placement": {
    "archive": "/absolute/path/to/binaries.tar.gz",
    "official": "/absolute/path/to/ProblemB_evaluator_20230418",
    "source_root": "/absolute/path/to/runs/placement-sources",
    "python_packages": "/absolute/path/to/placement-python-packages"
  }
}
```

The top-level commands use Python 3.12. Candidate programs have Python 3.11
and OR-Tools 9.14.6206. Install the Python 3.11 packages into the directory
described by `python_packages` for automatic Codex trials.

```bash
python3.11 -m pip install --target /path/to/placement-python-packages \
  -r benchmarks/3d-flow/swerv/inputs/requirements.txt

python3.12 -m benchmarks calibrate 3d-flow-swerv --config local-config.json \
  --out runs/placement-sources
```

Set `placement.source_root` to the calibration output above.

## Run or submit

```bash
python3.12 -m benchmarks prepare 3d-flow-swerv --config local-config.json \
  --out runs/swerv-placement
python3.12 -m benchmarks run 3d-flow-swerv --config local-config.json \
  --model MODEL --effort medium --out runs/swerv-placement
python3.12 -m benchmarks grade 3d-flow-swerv --config local-config.json \
  --submission submission.json --out runs/swerv-placement-grade
```

Use `--agent manual --agent-name NAME` on the timed command to evaluate
another Agent. The timed workspace contains the reconstructed question.
The five-minute limit applies to submitting an answer. Official grading
runs after submission.

Legal answers compare the sum of the maximum displacement per scenario,
then total movement, then the change in official wire cost. Lower values
are better. A result at or better than the verified reference earns full
credit.

## Model results

Three models each made three attempts without Skills. All nine submissions
were legal and none reached full credit. The timed manual entry also
reproduced the reference score from the reconstructed sources.

[Individual scores](../results/3d-flow-swerv-v6.json)
