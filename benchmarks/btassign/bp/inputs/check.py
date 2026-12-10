"""Check local geometry, the native spare-edge reservation, and the contest objective."""

from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import sys

from base_geometry import close, contact_cost, positions


DIRS = {"S": ("metal10", 0, -1), "N": ("metal10", 0, 0),
        "W": ("metal11", -1, 0), "E": ("metal11", 0, 0)}
SHIFTS = tuple(product((-1, 0, 1), repeat=2))


def cell(point, native):
    dx, dy = native["pin_center_offset"]
    scale = native["scale"]
    x, y = point
    return (bisect_right(native["x_edges"], scale*x+dx)-1,
            bisect_right(native["y_edges"], scale*y+dy)-1)


def edge_key(index, direction):
    ix, iy = index
    metal, dx, dy = DIRS[direction]
    return f"{metal},{ix+dx},{iy+dy}"


def headroom(native, edge):
    cap, occupied = native["edges"].get(edge, (0, 0))
    return max(0, int(cap-occupied))


def available(point, native):
    at = cell(point, native)
    return [[direction for direction in choices if headroom(native, edge_key(at, direction))]
            for choices in ("SN", "WE")]


class ContactBins:
    def __init__(self, pitch, fixed):
        self.pitch = pitch
        self.points = defaultdict(list)
        for point in fixed:
            self.add(point)

    def key(self, point):
        return tuple(v // p for v, p in zip(point, self.pitch))

    def add(self, point):
        self.points[self.key(point)].append(point)

    def conflicts(self, point):
        x, y = self.key(point)
        return any(close(point, other, self.pitch) for i, j in SHIFTS
                   for other in self.points.get((x+i, y+j), ()))


def check(geometry, native, moves):
    signals = geometry["signals"]
    if not isinstance(moves, dict) or not set(moves) <= set(signals):
        return {"legal":False, "error":"Moves must name only repairable signals"}
    occupied = ContactBins(geometry["minimum_center_pitch"], geometry["fixed_contacts"])
    reservation = Counter()
    wire = movement = 0
    for name, row in signals.items():
        point = row["original"]
        if name in moves:
            choice = moves[name]
            if not isinstance(choice, dict):
                return {"legal":False, "error":f"Describe the new point and both exits for {name}"}
            point = choice.get("point")
            bottom, top = choice.get("bottom"), choice.get("top")
            if (not isinstance(point, list) or len(point) != 2 or any(type(n) is not int for n in point)
                    or point == row["original"] or tuple(point) not in set(positions(row, geometry))
                    or bottom not in ("S", "N") or top not in ("W", "E")):
                return {"legal":False, "error":f"Invalid new point or exit direction for {name}"}
            for direction in (bottom, top):
                edge = edge_key(cell(point, native), direction)
                reservation[edge] += 1
                if reservation[edge] > headroom(native, edge):
                    return {"legal":False, "error":f"Spare routing capacity exhausted at {edge}"}
        if occupied.conflicts(point):
            return {"legal":False, "error":f"Insufficient contact spacing at {name}"}
        occupied.add(point)
        cost, change = contact_cost(row, point)
        wire += cost
        movement += change
    return {"legal":True, "wire":wire, "movement":movement, "moved":len(moves),
            "reserved_edges": len(reservation)}


if __name__ == "__main__":
    geometry = json.loads(Path("geometry.json").read_text())
    native = json.loads(Path("capacity.json").read_text())
    solution = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(check(geometry, native, solution["moves"]), ensure_ascii=False))
