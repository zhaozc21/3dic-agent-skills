"""Compare selected bonding-site coordinates with the final routed vias."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path


def sites(path):
    by_net = defaultdict(set)
    with path.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            point = int(row["x_dbu"]), int(row["y_dbu"])
            net = row["net"]
            if not net or point in by_net[net]:
                raise ValueError(f"Invalid or duplicate bonding site {point} in {path}")
            by_net[net].add(point)
    return by_net


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--routed", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    expected = sites(args.expected)
    routed = sites(args.routed)
    if not expected:
        raise ValueError("The selected bonding action has no expected contacts")
    mismatches = [
        {"net": net, "expected_dbu": sorted(expected.get(net, ())), "routed_dbu": sorted(routed.get(net, ()))}
        for net in sorted(expected.keys() | routed.keys())
        if routed.get(net) != expected.get(net)
    ]
    payload = {"checked_nets": len(expected), "mismatches": mismatches}
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    return int(bool(mismatches))


if __name__ == "__main__":
    raise SystemExit(main())
