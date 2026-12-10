"""Merge route clauses of two isolated dies and insert the audited F2F cuts."""

import argparse
import csv
from pathlib import Path
import re


ROW = re.compile(r"^\s*-\s+(\S+).*?;", re.M | re.S)
ROUTE = re.compile(r"\+\s+ROUTED\s+(.*?);", re.S)
UPPER_LAYER = re.compile(r"(?<!\w)(M[1-9])(?!\w)")
UPPER_VIA = re.compile(r"(?<!\w)(via[1-8])(_\d+)?(?!\w)")
ROUTING_TOKEN = re.compile(
    r"(?:^|\bNEW\s+)(M\d+)\s*"
    r"|\(\s*(-?\d+|\*)\s+(-?\d+|\*)(?:\s+-?\d+)?\s*\)"
    r"|\bvia([1-9])_\d+\b"
)


def read_section(text, section_name, path):
    pattern = re.compile(
        rf"(^\s*{section_name}\s+(\d+)\s*;\n)(.*?)(^END {section_name}\s*$)",
        re.M | re.S,
    )
    section = pattern.search(text)
    if not section:
        raise ValueError(f"No DEF {section_name} in {path}")
    records = {}
    for entry in ROW.finditer(section[3]):
        name = entry[1]
        if name in records:
            raise ValueError(f"Duplicate {section_name} record {name} in {path}")
        records[name] = entry[0]
    if len(records) != int(section[2]):
        raise ValueError(f"Unexpected {section_name} record count in {path}")
    return section, records


def post_placement_components(reference, bottom, upper, args):
    section, components = read_section(reference, "COMPONENTS", args.reference)
    _, bottom_components = read_section(bottom, "COMPONENTS", args.bottom)
    _, upper_components = read_section(upper, "COMPONENTS", args.upper)
    if bottom_components.keys() & upper_components.keys():
        raise ValueError("A component appears on more than one isolated die")
    routed = {**bottom_components, **upper_components}
    if components.keys() != routed.keys():
        raise ValueError("Separate routes changed the set of components")
    for tier, records in (("bottom", bottom_components), ("upper", upper_components)):
        for name, entry in records.items():
            input_master = components[name].split()[2]
            output_master = entry.split()[2]
            if not input_master.endswith("_" + tier) or not output_master.endswith("_" + tier):
                raise ValueError(f"Component {name} changed tier")
    rows = "\n".join(routed[name].strip("\n") for name in components) + "\n"
    return reference[:section.start(3)] + rows + reference[section.end(3):]


def route_only(records):
    result = {}
    for name, entry in records.items():
        route = ROUTE.search(entry)
        if route:
            result[name] = route[1].rstrip()
    return result


def mirrored(routing):
    routing = UPPER_LAYER.sub(r"\1_m", routing)
    return UPPER_VIA.sub(lambda item: item[1] + "_m" + (item[2] or ""), routing)


def has_contact_terminal(path, layer, x, y):
    # An isolated route contacts a virtual HBT pin inside the future via plate.
    current_layer = None
    previous = None
    for item in ROUTING_TOKEN.finditer(path):
        if item[1]:
            current_layer = item[1]
            previous = None
            continue
        if item[4]:
            # Nangate45 signal vias can land directly on the F2F port.
            lower = f"M{item[4]}"
            upper = f"M{int(item[4]) + 1}"
            if previous is None or current_layer not in (lower, upper):
                raise ValueError("Invalid routing layer for a Nangate45 signal via")
            current_layer = upper if current_layer == lower else lower
            if current_layer == layer and abs(previous[0] - x) <= 800 and abs(previous[1] - y) <= 800:
                return True
            continue
        tokens = (item[2], item[3])
        if "*" in tokens and previous is None:
            raise ValueError("Invalid relative DEF routing coordinate")
        original = previous
        previous = tuple(int(value) if value != "*" else original[index] for index, value in enumerate(tokens))
        if current_layer != layer:
            continue
        if abs(previous[0] - x) <= 800 and abs(previous[1] - y) <= 800:
            return True
        if original and (
            original[0] == previous[0] and abs(previous[0] - x) <= 800
            and min(original[1], previous[1]) - 800 <= y <= max(original[1], previous[1]) + 800
            or original[1] == previous[1] and abs(previous[1] - y) <= 800
            and min(original[0], previous[0]) - 800 <= x <= max(original[0], previous[0]) + 800
        ):
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--bottom", required=True, type=Path)
    parser.add_argument("--upper", required=True, type=Path)
    parser.add_argument("--bonds", required=True, type=Path)
    parser.add_argument("--bottom-bond-access", choices=("M9", "M10"), default="M10")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    bottom = args.bottom.read_text()
    upper = args.upper.read_text()
    text = post_placement_components(args.reference.read_text(), bottom, upper, args)
    section, source_nets = read_section(text, "NETS", args.reference)
    bottom_nets = route_only(read_section(bottom, "NETS", args.bottom)[1])
    upper_nets = route_only(read_section(upper, "NETS", args.upper)[1])
    if (bottom_nets.keys() | upper_nets.keys()) - source_nets.keys():
        raise ValueError("Isolated routing unexpectedly changed signal net names")

    bonds = {}
    occupied = set()
    with args.bonds.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            name = row["net"]
            coords = int(row["x_dbu"]), int(row["y_dbu"])
            if name not in source_nets or name in bonds or coords in occupied:
                raise ValueError(f"Invalid selected contact {name} at {coords}")
            bonds[name] = coords
            occupied.add(coords)
    if not bonds:
        raise ValueError("No selected contacts")

    updated = []
    for name, entry in source_nets.items():
        routes = []
        if name in bottom_nets:
            routes.append(bottom_nets[name])
        if name in upper_nets:
            routes.append(mirrored(upper_nets[name]))
        if name in bonds:
            x, y = bonds[name]
            if len(routes) != 2 or not (
                has_contact_terminal(bottom_nets[name], args.bottom_bond_access, x, y)
                and has_contact_terminal(upper_nets[name], "M9", x, y)
            ):
                raise ValueError(f"Missing route to the selected site for {name}")
            if args.bottom_bond_access == "M9":
                routes.append(f"M9 ( {x} {y} ) via9_0")
            routes.append(f"M10 ( {x} {y} ) hb_layer_0")
        elif len(routes) == 2:
            raise ValueError(f"Net {name} is routed on both dies but has no selected contact")
        if ROUTE.search(entry):
            raise ValueError("Expected an unrouted full-stack source DEF")
        if routes:
            entry = entry[:-1].rstrip() + "\n      + ROUTED " + "\n        NEW ".join(routes) + " ;"
        updated.append(entry)
    text = text[:section.start(3)] + "\n".join(updated).lstrip("\n") + "\n" + text[section.end(3):]
    if not re.search(r"^GCELLGRID ", text, re.M):
        grid = re.findall(r"^GCELLGRID .+;$", bottom, re.M)
        before = re.search(r"^VIAS ", text, re.M)
        if not grid or not before:
            raise ValueError("Missing native route grid or DEF VIAS section")
        text = text[:before.start()] + "\n".join(grid) + "\n" + text[before.start():]
    with args.out.open("x") as stream:
        stream.write(text)


if __name__ == "__main__":
    main()
