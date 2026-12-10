"""Check Nangate45 site alignment and same-tier block overlap after routing."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path


BOUNDS = ("xmin", "ymin", "xmax", "ymax")
PLACED_STATES = {"PLACED", "FIRM", "LOCKED", "COVER"}
ROW_ORIENTATIONS = {
    "R0": {"R0", "MY"},
    "MX": {"MX", "R180"},
}


def rows(path):
    with path.open() as stream:
        yield from csv.DictReader(stream, delimiter="\t")


def verify(root, expected_outline=None):
    die, = rows(root / "die.tsv")
    die_x0, die_y0, die_x1, die_y1 = (int(die[key]) for key in BOUNDS)
    actual_outline = (die_x0, die_y0, die_x1, die_y1)
    violations = []
    if expected_outline is not None and actual_outline != expected_outline:
        violations.append({
            "rule": "fixed_die_outline",
            "expected_dbu": expected_outline,
            "actual_dbu": actual_outline,
        })
    legal_rows = defaultdict(list)
    for row in rows(root / "rows.tsv"):
        x0, y0, x1, y1 = (int(row[key]) for key in BOUNDS)
        legal_rows[y0].append((x0, x1, y1, int(row["step"]), row["orient"]))
    if not legal_rows:
        raise ValueError("Final DEF contains no standard-cell rows")
    placed = defaultdict(list)
    names = set()
    for item in rows(root / "placement.tsv"):
        name = item["instance"]
        tier = item["master"].rsplit("_", 1)[-1]
        if tier not in ("bottom", "upper") or name in names:
            raise ValueError(f"Invalid tier or duplicate instance {name}")
        names.add(name)
        x0, y0, x1, y1 = (int(item[key]) for key in BOUNDS)
        if item["status"] not in PLACED_STATES or not (
            die_x0 <= x0 < x1 <= die_x1 and die_y0 <= y0 < y1 <= die_y1
        ):
            violations.append({"instance": name, "rule": "placed_inside_die"})
            continue
        if not any(
            a <= x0 < x1 <= b and y1 == top and step > 0
            and (x0 - a) % step == 0 and (x1 - x0) % step == 0
            and item["orient"] in ROW_ORIENTATIONS.get(orient, ())
            for a, b, top, step, orient in legal_rows[y0]
        ):
            violations.append({"instance": name, "rule": "site_grid_and_orientation"})
            continue
        placed[tier, y0].append((x0, x1, name))

    for (tier, y), cells in placed.items():
        end = None
        other = None
        for x0, x1, name in sorted(cells):
            if end is not None and x0 < end:
                violations.append({"instance": name, "other": other, "tier": tier, "row_y_dbu": y, "rule": "same_tier_overlap"})
            if end is None or x1 > end:
                end, other = x1, name
    if not names or len({tier for tier, _ in placed}) != 2:
        raise ValueError("Expected a populated standard-cell floorplan on both tiers")
    return {"checked_instances": len(names), "violations": violations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--outline-dbu", type=int, nargs=4)
    args = parser.parse_args()
    outline = None if args.outline_dbu is None else tuple(args.outline_dbu)
    result = verify(args.audit, outline)
    (args.audit / "placement.json").write_text(json.dumps(result, indent=2) + "\n")
    return int(bool(result["violations"]))


if __name__ == "__main__":
    raise SystemExit(main())
