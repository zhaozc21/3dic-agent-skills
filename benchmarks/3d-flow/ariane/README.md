# 3D-Flow · Ariane

Repair eleven local placement windows extracted from the Ariane design in
[Open3DBench LoL](https://github.com/lamda-bbo/Open3DBench/tree/e6d23148beed101b7741960f8aa967544259b0df/Place-LoL).
Each cell has one final tier and one final position across all windows.
Cells from different windows must also fit together without overlaps.

Read the [task and submission format](inputs/PROMPT.md). The timed session
gives the Agent five minutes and one local check of up to three proposals.

## Run

Follow the [shared tool and archive setup](../README.md#setup). The
calibration step verifies the upstream layout with the ICCAD evaluator and
extracts the design data for the included cases.

```bash
python3.12 -m benchmarks calibrate 3d-flow-ariane --config local-config.json \
  --out runs/placement-sources
python3.12 -m benchmarks prepare 3d-flow-ariane --config local-config.json \
  --out runs/ariane-placement
python3.12 -m benchmarks run 3d-flow-ariane --config local-config.json \
  --model MODEL --effort medium --out runs/ariane-placement
python3.12 -m benchmarks grade 3d-flow-ariane --config local-config.json \
  --submission submission.json --out runs/ariane-grade
```

Set `placement.source_root` to the calibration output before preparing or
grading. For another Agent, add `--agent manual --agent-name NAME` to the
timed command and give the Agent the prepared answer directory.
The timed runner handles the check requests described in `inputs/PROMPT.md`.

## Scoring

Each proposed layout must pass the area, site, movement, wire-cost and
bonding constraints in every window. Where several bond allocations are
specified, the grader uses the highest cost across those allocations.
The setup records a separate wire-cost limit for each window. The supplied
fallback combines into a legal placement of the complete design.

The scorer assembles one complete placement and runs the ICCAD evaluator
under four bonding-site availability conditions defined in
`inputs/case.json`. The same placement must pass the standard allocation,
the signal and test reservations, and the congestion reservation. Ranking
uses the highest whole-design wire cost across those four conditions, minus
the original placement's cost. Ties compare the sum of the maximum
displacement per window and then the sum of all displacements. Lower
values are better. Run `grade --baseline` to reproduce the fallback.

A site available in a window's nominal condition and removed from that
window's current condition is reserved across the assembled design. The
scorer assigns each newly crossing net a distinct available site and
minimizes the total wire cost of those assignments before the ICCAD check.

The fourth window reserves lower-tier area equivalent to four placement sites.
Its moving cells may occupy at most 883120 square database units on the lower
tier. The supplied fallback fits that budget.

In that same window, the upper-tier moving cells may occupy at most 808640
square database units. Moving cells to free lower-tier space uses part of
the upper-tier budget.

## Model results

Three models each completed three fresh five-minute trials without loading
the 3D-Flow Skill. All nine submitted legal layouts and zero reached full
credit. The best model answer's worst-case wire cost was 260,912,739.
The full-credit reference measured 260,912,630 after an independent replay
with the ICCAD evaluator. [Individual scores and times](../../results/3d-flow-ariane-two-tier-refined.json)
