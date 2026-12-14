"""Validate a bond assignment and score it in the original complete design."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit_origin(geometry, settings, design):
    signals = geometry["signals"]
    pitch = [size + design.terminal_spacing for size in design.terminal_size]
    x0, y0, x1, y1 = design.bounds
    mx, my = [(size + 1) // 2 + design.terminal_spacing for size in design.terminal_size]
    bounds = [x0 + mx, y0 + my, x1 - mx, y1 - my]
    selection = settings["selection"]
    if (pitch != geometry["minimum_center_pitch"] or bounds != geometry["allowed_center_bounds"]
            or [x + selection["phase"] for x in bounds[:2]] != geometry["grid_origin"]):
        raise ValueError("Bond spacing, bounds or origin differ from the original design")
    div = selection["grid_div"]
    if ([(x + div - 1) // div for x in pitch] != geometry["grid_step"]
            or len(signals) != selection["count_per_window"] * selection["windows"]):
        raise ValueError("Bond grid or signal count differs from the frozen extraction")
    radius = int(max(pitch) * selection["radius"])
    for name, row in signals.items():
        if design.terminals[name] != tuple(row["original"]) or row["maximum_xy_move"] != [radius, radius]:
            raise ValueError(f"The original site or movement limit differs for {name}")
        pins = defaultdict(list)
        for cell, pin in design.nets[name]:
            tier, point = design.fixed_pin(cell, pin)
            pins[tier].append(list(point))
        if dict(pins) != row["pins"] or set(pins) != {"T", "B"}:
            raise ValueError(f"The original pins differ for {name}")
        for tier, points in pins.items():
            xs, ys = zip(*points)
            if [min(xs), min(ys), max(xs), max(ys)] != row["tier_boxes"][tier]:
                raise ValueError(f"The original pin bounds differ for {name}/{tier}")
    fixed = {tuple(point) for point in geometry["fixed_contacts"]}
    actual = {point for name, point in design.terminals.items() if name not in signals}
    if not fixed <= actual:
        raise ValueError("One of the fixed bonds is absent in the original layout")
    for x, y in actual - fixed:
        for row in signals.values():
            px, py = row["original"]
            if abs(x - px) < radius + pitch[0] and abs(y - py) < radius + pitch[1]:
                raise ValueError("The question omitted a fixed bond near a movement window")


def evaluate(case, source, official, submission, out):
    shared = Path(__file__).resolve().parents[1] / "open3dbench"
    sys.path[:0] = [str(case / "inputs"), str(shared)]
    import source_layout
    from check import check
    from base_geometry import contact_cost

    settings = read(case / "judge.json")
    original = source / "design.txt"
    initial = source / "placement.txt"
    locked = {
        original: settings["source"]["design"],
        initial: settings["source"]["placement"],
        official: settings["source"]["evaluator"],
        **{case / "inputs" / name: digest for name, digest in settings["technical_inputs"].items()},
    }
    if any(source_layout.sha(path) != digest for path, digest in locked.items()):
        raise ValueError("A frozen benchmark input changed")
    source_layout.OFFICIAL = official
    geometry = read(case / "inputs/geometry.json")
    capacity = read(case / "inputs/capacity.json")
    design = source_layout.Design(original, initial)
    audit_origin(geometry, settings, design)
    base_wire = sum(contact_cost(row, row["original"])[0] for row in geometry["signals"].values())
    if base_wire != settings["source_wire"]:
        raise ValueError("The original signal cost changed")
    try:
        answer = read(submission)
        moves = answer["moves"]
    except (ValueError, KeyError, TypeError):
        return {"legal": False, "reason": "Provide a JSON object with a moves mapping"}
    local = check(geometry, capacity, moves)
    if not local["legal"]:
        return {**local, "reason": local["error"]}
    out.mkdir(parents=True)
    layout = out / "graded.out"
    contacts = {name: tuple(row["point"]) for name, row in moves.items()}
    design.write(layout, {}, set(contacts), contacts)
    official_score = source_layout.native_score(original, layout, out / "official.log")
    delta = official_score - settings["source_score"]
    if delta != local["wire"] - base_wire:
        raise ValueError("The local cost change differs from the official full-design score")
    return {**local, "score": official_score, "cost_change": delta,
            "reference_gap": official_score - settings["reference_score"],
            "full_credit": official_score <= settings["reference_score"]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("case", "source", "official", "submission", "out"):
        cli.add_argument("--" + key, type=Path, required=True)
    args = cli.parse_args()
    result = evaluate(*(getattr(args, key).resolve() for key in ("case", "source", "official", "submission", "out")))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
