"""Native routing score from the evaluated AES benchmark."""

from collections import Counter
import csv
from fractions import Fraction
import hashlib

from compare_candidates import EDGE_FIELDS, TAIL_METRIC, native_tail_excess, read_edges, score_text


def score(summary, result_path, ranking, mask_path):
    if not summary["legal"]:
        return None
    if ranking["metric"] == "global_route_initial_total_overflow":
        return str(summary["global_route_initial_total_overflow"])
    composed = ranking.get("mode") == "composition"
    if ranking["metric"] != TAIL_METRIC and not composed:
        raise ValueError("Unknown frozen grade metric")
    if hashlib.sha256(mask_path.read_bytes()).hexdigest() != ranking["edge_mask_sha256"]:
        raise ValueError("The common native edge mask changed")
    edges = read_edges(result_path / "grade/grt-edges.tsv")
    distribution = Counter()
    observations = []
    with mask_path.open() as stream:
        for item in csv.DictReader(stream, delimiter="\t"):
            edge = tuple(item[field] for field in EDGE_FIELDS)
            capacity, usage = edges.get(edge, (0, 0))
            if capacity <= 0:
                return None
            distribution[Fraction(usage, capacity)] += 1
            observations.append((capacity, usage))
    rank = (95 * sum(distribution.values()) + 99) // 100
    if rank <= 0:
        raise ValueError("The frozen common edge mask is empty")
    for ratio, count in sorted(distribution.items()):
        rank -= count
        if rank <= 0:
            utilization = ratio, native_tail_excess(observations)
            if composed:
                utilization = (int(summary["global_route_initial_total_overflow"]), *utilization)
            return score_text(utilization)
    raise RuntimeError("Invalid Q95 distribution")
