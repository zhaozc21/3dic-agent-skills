"""Read measured AES signoff and initial routing results from a completed run."""

import argparse
import csv
import json
import math
from pathlib import Path
import re


def unique_match(log, pattern):
    matches = re.findall(pattern, log, re.M)
    if len(matches) != 1:
        raise ValueError(f"Expected one native metric for {pattern}, got {len(matches)}")
    return matches[0]


def initial_overflow(path):
    initial = path.read_text().split("Final congestion report:", 1)
    if len(initial) != 2:
        raise ValueError(f"Initial global route did not report congestion in {path}")
    totals = re.search(
        r"^Total\s+\d+\s+\d+\s+[0-9.]+%\s+\d+\s*/\s*\d+\s*/\s*(\d+)\s*$", initial[1], re.M
    )
    if not totals:
        raise ValueError(f"Initial global route total overflow is missing in {path}")
    return int(totals.group(1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("global_route_log", type=Path)
    parser.add_argument("detail_route_log", type=Path)
    parser.add_argument("--upper-global-route-log", type=Path)
    parser.add_argument("--upper-detail-route-log", type=Path)
    args = parser.parse_args()
    run = args.run
    with (run / "grade/timing.tsv").open() as stream:
        timing = {row["check"]: float(row["value_ns"]) for row in csv.DictReader(stream, delimiter="\t")}
    expected = {"setup_wns", "setup_tns", "hold_wns", "hold_tns"}
    if timing.keys() != expected or not all(map(math.isfinite, timing.values())):
        raise ValueError("Incomplete setup or hold timing")
    route_audit = (run / "route-audit.log").read_text()
    final_drc = int(unique_match(route_audit, r"^AES_FINAL_DRC count=(\d+)$"))
    cross_count, sites, missing, duplicates = map(
        int, unique_match(route_audit, r"^AES_CONTACTS crossing_nets=(\d+) unique_sites=(\d+) missing=(\d+) duplicates=(\d+)$")
    )
    annotated = int(unique_match(route_audit, r"^vcd\s+(\d+)$"))
    unannotated = int(unique_match(route_audit, r"^unannotated\s+(\d+)$"))
    overflow = initial_overflow(args.global_route_log)
    if bool(args.upper_global_route_log) != bool(args.upper_detail_route_log):
        parser.error("Supply both routing logs for the second tier")
    detail_logs = [args.detail_route_log]
    if args.upper_global_route_log:
        overflow += initial_overflow(args.upper_global_route_log)
        detail_logs.append(args.upper_detail_route_log)
    connectivity_errors = [
        marker for path in detail_logs
        for marker in re.findall(r"DRT-0206|checkConnectivity error", path.read_text())
    ]
    thermal = json.loads((run / "thermal/summary.json").read_text())
    placement = json.loads((run / "grade/placement.json").read_text())
    functional = all(
        len(re.findall(r"^AES_CHECK .* PASS .* waited_cycles=11$", (run / sim / "simulation.log").read_text(), re.M)) == 2
        for sim in ("rtl-sim", "gate-sim")
    )
    equivalence = all(
        json.loads((run / evidence / "equivalence.json").read_text())["equivalent"]
        for evidence in ("rtl-equivalence", "post-route-equivalence")
    )
    violations = [
        test for test, passed in (
            ("function", functional),
            ("equivalence", equivalence),
            ("setup", timing["setup_wns"] >= 0 and timing["setup_tns"] == 0),
            ("hold", timing["hold_wns"] >= 0 and timing["hold_tns"] == 0),
            ("drc", final_drc == 0),
            ("detailed_routing_connectivity", not connectivity_errors),
            ("assembly", cross_count > 0 and sites > 0 and missing == 0 and duplicates == 0),
            ("placement", placement["checked_instances"] > 0 and not placement["violations"]),
            ("power_activity", annotated > 0 and unannotated == 0),
        )
        if not passed
    ]
    result = {
        "legal": not violations,
        "violations": violations,
        "clock_ns": 0.87,
        "timing_ns": timing,
        "drc_count": final_drc,
        "cross_tier_nets": cross_count,
        "unique_hbt_sites": sites,
        "global_route_initial_total_overflow": overflow,
        "vcd_annotated_pins": annotated,
        "vcd_unannotated_pins": unannotated,
        "gate_workload_thermal": thermal,
    }
    (run / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return int(bool(violations))


if __name__ == "__main__":
    raise SystemExit(main())
