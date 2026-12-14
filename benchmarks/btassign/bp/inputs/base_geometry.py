"""Check local contact legality and compute the contest wirelength estimate."""

import json
from pathlib import Path
import sys


def close(a, b, pitch):
    return all(abs(x-y) < p for x, y, p in zip(a, b, pitch))


def contact_cost(net, point):
    x, y = point
    wire = sum(max(x, max_x) - min(x, min_x) + max(y, max_y) - min(y, min_y)
               for min_x, min_y, max_x, max_y in net["tier_boxes"].values())
    ox, oy = net["original"]
    return wire, abs(x-ox)+abs(y-oy)


def positions(net, packet):
    x, y = net["original"]
    rx, ry = net["maximum_xy_move"]
    x0, y0, x1, y1 = packet["allowed_center_bounds"]
    ax, ay = packet["grid_origin"]
    sx, sy = packet["grid_step"]
    low_x, low_y = max(x0, x-rx), max(y0, y-ry)
    high_x, high_y = min(x1, x+rx), min(y1, y+ry)
    start_x, start_y = low_x+(ax-low_x)%sx, low_y+(ay-low_y)%sy
    for gx in range(start_x, high_x+1, sx):
        for gy in range(start_y, high_y+1, sy):
            yield gx, gy


def check(packet, moves):
    if not isinstance(moves, dict) or set(moves) != set(packet["signals"]):
        return {"legal":False,"error":"Provide precisely one point for each named signal"}
    occupied = list(packet["fixed_contacts"])
    wire = movement = 0
    pitch = packet["minimum_center_pitch"]
    for name, point in moves.items():
        if not isinstance(point, list) or len(point)!=2 or any(type(v) is not int for v in point):
            return {"legal":False,"error":f"Invalid integer coordinates: {name}"}
        net = packet["signals"][name]
        if tuple(point) not in set(positions(net, packet)):
            return {"legal":False,"error":f"Off grid, out of region, or out of movement limit: {name}"}
        if any(close(point, fixed, pitch) for fixed in occupied):
            return {"legal":False,"error":f"Insufficient contact separation: {name}"}
        occupied.append(point)
        length, distance = contact_cost(net, point)
        wire += length
        movement += distance
    return {"legal":True,"wire":wire,"movement":movement}


if __name__=="__main__":
    packet=json.loads(Path("geometry.json").read_text())
    answer=json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(check(packet, answer.get("moves", answer)), ensure_ascii=False))
