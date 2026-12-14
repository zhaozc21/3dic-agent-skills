"""Read the released ICCAD floorplan and technology records used in a repair."""
from functools import lru_cache
from pathlib import Path


def orient(angle, width, height, x, y):
    if angle == "R0":
        return x, y
    if angle == "R90":
        return height - y, x
    if angle == "R180":
        return width - x, height - y
    if angle == "R270":
        return y, width - x
    raise ValueError(f"unknown placement orientation {angle}")


def records(path):
    with Path(path).open() as stream:
        for line in stream:
            if fields := line.split():
                yield fields


@lru_cache(maxsize=4)
def read_floorplan(design_file, placement_file):
    types, masters, libraries, connections = {}, {}, {}, {}
    net = None
    for kind, *body in records(design_file):
        if kind == "Tech":
            technology = body[0]
        elif kind == "LibCell":
            _, name, w, h, _ = body
            width, height, points = int(w), int(h), {}
            libraries[technology, name] = width, height, points
        elif kind in ("TopDieTech", "BottomDieTech"):
            types[kind[0]] = body[0]
        elif kind == "Inst":
            instance, master = body
            masters[instance] = master
        elif kind == "Net":
            net = connections[body[0]] = []
        elif kind == "Pin" and net is None:
            name, x, y = body
            points[name] = int(x), int(y)
        elif kind == "Pin":
            net.append(tuple(body[0].split("/", 1)))
    positions, bonds = {}, {}
    for kind, *body in records(placement_file):
        if kind in ("TopDiePlacement", "BottomDiePlacement"):
            tier = kind[0]
        elif kind == "Inst":
            name, x, y, angle = body
            positions[name] = tier, int(x), int(y), angle
        elif kind == "Terminal":
            name, x, y = body
            bonds[name] = [int(x), int(y)]
    return types, masters, libraries, connections, positions, bonds


def decode_native(packet):
    source = packet["native_source"]
    types, masters, libs, connections, positions, bonds = read_floorplan(source["design"], source["placement"])
    moving = {actual: label for label, actual in source["cell_ids"].items()}
    nets = {}
    for label, net_id in source["net_ids"].items():
        fixed, variable = {"T": [], "B": []}, []
        for name, pin in connections[net_id]:
            master = masters[name]
            if name in moving:
                variable.append({"cell": moving[name], **{
                    die: list(libs[tech, master][2][pin]) for die, tech in types.items()
                }})
            else:
                tier, x, y, rotation = positions[name]
                width, height, offsets = libs[types[tier], master]
                dx, dy = orient(rotation, width, height, *offsets[pin])
                fixed[tier].append((x + dx, y + dy))
        for tier, points in fixed.items():
            if points:
                xs, ys = zip(*points)
                fixed[tier] = [[min(xs), min(ys)], [max(xs), max(ys)]]
        nets[label] = {"fixed_pins": fixed, "moving_pins": variable, "terminal": bonds.get(net_id)}
    return {**{key: value for key, value in packet.items() if key != "native_source"}, "nets": nets}
