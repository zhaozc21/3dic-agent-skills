"""Compute the frozen overflow or edge-utilization scores of native AES runs."""

import argparse
import csv
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path


EDGE_FIELDS = ("layer", "direction", "x_dbu", "y_dbu", "step_dbu")
TAIL_METRIC = "global_route_initial_q95_then_90pct_capacity_excess"


def native_tail_excess(values):
    """Demand over 90 percent of capacity, in tenths of a routing track."""
    return sum(max(10 * usage - 9 * capacity, 0) for capacity, usage in values)


def score_text(value):
    return ",".join(map(str, value)) if isinstance(value, tuple) else str(value)


def parse_score(text):
    parts = text.split(",")
    if len(parts) == 3:
        overflow, q95, excess = parts
        return int(overflow), Fraction(q95), int(excess)
    if len(parts) == 2:
        q95, excess = parts
        return Fraction(q95), int(excess)
    return Fraction(text)


def read_edges(path):
    edges = {}
    with path.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            key = tuple(row[field] for field in EDGE_FIELDS)
            capacity, usage = int(row["capacity"]), int(row["usage"])
            if key in edges or row["direction"] not in ("H", "V") or capacity < 0 or usage < 0:
                raise ValueError(f"Invalid native edge {key} in {path}")
            edges[key] = (capacity, usage)
    if not edges:
        raise ValueError(f"No native routing edges in {path}")
    return edges


def q95_scores(runs):
    edges = {name: read_edges(path / "grade/grt-edges.tsv") for name, path in runs.items()}
    first = next(iter(edges.values()))
    if any(data.keys() != first.keys() for data in edges.values()):
        raise ValueError("Candidate runs do not share the same native edge geometry")
    # Freeze a single eligible edge mask for the entire legal set.
    eligible = [
        edge for edge in sorted(first)
        if all(data[edge][0] > 0 for data in edges.values())
    ]
    if not eligible:
        raise ValueError("Candidates have no common positive-capacity edges")
    rank = math.ceil(Fraction(95, 100) * len(eligible)) - 1
    scores = {}
    for name, data in edges.items():
        ratios = sorted(Fraction(data[edge][1], data[edge][0]) for edge in eligible)
        excess = native_tail_excess(data[edge] for edge in eligible)
        scores[name] = ratios[rank], excess
    return scores, eligible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("run", type=Path, nargs="+")
    args = parser.parse_args()
    if len({run.name for run in args.run}) != len(args.run):
        raise ValueError("Candidate runs must have distinct directory names")
    runs = {run.name: run for run in args.run}
    summaries = {name: json.loads((run / "summary.json").read_text()) for name, run in runs.items()}
    legal = {name: runs[name] for name, report in summaries.items() if report["legal"] is True}
    if not legal:
        raise ValueError("Candidate set has no legal implementation")
    scores = {name: int(summaries[name]["global_route_initial_total_overflow"]) for name in legal}
    if min(scores.values()) < 0:
        raise ValueError("Native overflow must be nonnegative")
    metric = "global_route_initial_total_overflow"
    eligible = []
    if not any(scores.values()):
        scores, eligible = q95_scores(legal)
        metric = TAIL_METRIC
    best = min(scores.values())
    out = args.out
    out.mkdir()
    result = {
        "metric": metric,
        "lower_is_better": True,
        "discriminating": len(set(scores.values())) >= 2,
        "best_score": score_text(best),
        "best_candidates": sorted(name for name, score in scores.items() if score == best),
        "scores": {name: score_text(score) for name, score in sorted(scores.items())},
        "illegal": {name: report["violations"] for name, report in summaries.items() if name not in legal},
    }
    if eligible:
        mask = "\t".join(EDGE_FIELDS) + "\n" + "\n".join("\t".join(key) for key in eligible) + "\n"
        (out / "edge-mask.tsv").write_text(mask)
        result["edge_mask_sha256"] = hashlib.sha256(mask.encode()).hexdigest()
        result["edge_mask_entries"] = len(eligible)
        result["tail_threshold"] = "9/10"
        result["tail_units"] = "tenths of a routing track"
    (out / "ranking.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return int(not result["discriminating"])


if __name__ == "__main__":
    raise SystemExit(main())
