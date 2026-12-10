"""Checks one submitted move set. The candidate tool uses only the visible packet."""

import json
import sys


def intersects(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def box(position, size):
    _, x, y = position
    w, h = size
    return [x, y, x + w, y + h]


def hpwl(points):
    return sum(max(axis) - min(axis) for axis in zip(*points)) if points else 0


def net_points(net, placements):
    points = {die: list(values) for die, values in net["fixed_pins"].items()}
    for pin in net["moving_pins"]:
        die, x, y = placements[pin["cell"]]
        dx, dy = pin[die]
        points[die].append((x + dx, y + dy))
    return points


def net_cost(points, terminal, terminal_cost):
    if points["T"] and points["B"]:
        return terminal_cost + sum(hpwl(pins + [terminal]) for pins in points.values())
    return hpwl(points["T"] or points["B"])


def minimum_cost_choices(costs):
    rows, columns = len(costs), len(costs[0])
    base = columns + 1
    scale = base ** rows
    # The secondary term reproduces the previous lexicographic tie break.
    weighted = [
        [cost * scale + index * base ** (rows - row - 1)
         for index, cost in enumerate(row_costs)]
        for row, row_costs in enumerate(costs)
    ]
    row_potential = [0] * (rows + 1)
    site_potential = [0] * (columns + 1)
    owner = [0] * (columns + 1)
    previous = [0] * (columns + 1)
    for next_row in range(1, rows + 1):
        owner[0] = next_row
        distance = [None] * (columns + 1)
        visited = [False] * (columns + 1)
        site = 0
        while True:
            visited[site] = True
            row = owner[site]
            step = None
            for option in range(1, columns + 1):
                if visited[option]:
                    continue
                cost = weighted[row - 1][option - 1] - row_potential[row] - site_potential[option]
                if distance[option] is None or cost < distance[option]:
                    distance[option] = cost
                    previous[option] = site
                if step is None or distance[option] < step:
                    step, next_site = distance[option], option
            for option in range(columns + 1):
                if visited[option]:
                    row_potential[owner[option]] += step
                    site_potential[option] -= step
                elif distance[option] is not None:
                    distance[option] -= step
            site = next_site
            if owner[site] == 0:
                break
        while site:
            predecessor = previous[site]
            owner[site] = owner[predecessor]
            site = predecessor
    selected = [0] * rows
    for site, row in enumerate(owner[1:]):
        if row:
            selected[row - 1] = site
    return selected


def assign_new_terminals(nets, sites, terminal_cost):
    if len(nets) > len(sites):
        raise ValueError("没有足够的空闲跨层连接点")
    if not nets:
        return 0, {}
    costs = [[net_cost(points, site, terminal_cost) for site in sites] for _, points in nets]
    selected = minimum_cost_choices(costs)
    cost = sum(costs[row][site] for row, site in enumerate(selected))
    return cost, {net: sites[j] for (net, _), j in zip(nets, selected)}


def assess(case, moves):
    if not isinstance(moves, dict) or not set(moves) <= set(case["cells"]):
        raise ValueError("用 moves 对象填写可改元件及位置编号")
    placements = {}
    rects = {"T": [], "B": []}
    distances = []
    crosses = 0
    for cell, data in case["cells"].items():
        slot = moves.get(cell)
        if cell in moves and (not isinstance(slot, str) or slot not in data["options"]):
            raise ValueError(f"{cell} 的位置编号不在允许选项内")
        start = data["start"]
        position = case["positions"][slot] if slot is not None else start
        die, x, y = position
        x0, y0, x1, y1 = case["bounds"]
        row_x, row_y, row_w, row_h, row_n = case["rows"][die]
        rect = box(position, data["size"][die])
        if (
            rect[0] < max(x0, row_x) or rect[2] > min(x1, row_x + row_w)
            or rect[1] < max(y0, row_y) or rect[3] > min(y1, row_y + row_h * row_n)
            or (y - row_y) % row_h or data["size"][die][1] != row_h
        ):
            raise ValueError(f"{cell} 在 {die} 层超出有效放置行")
        if any(intersects(rect, f) for f in case["obstacles"][die] + rects[die]):
            raise ValueError(f"{cell} 在 {die} 层发生重叠")
        rects[die].append(rect)
        placements[cell] = position
        distances.append(abs(x - start[1]) + abs(y - start[2]))
        crosses += die != start[0]
    if crosses > case["cross_limit"]:
        raise ValueError("跨层移动元件数超出限制")

    area = {die: case["fixed_area"][die] for die in rects}
    for cell, position in placements.items():
        die = position[0]
        w, h = case["cells"][cell]["size"][die]
        area[die] += w * h
    if any(area[die] * 100 > case["die_area"] * case["util_limit"][die] for die in area):
        raise ValueError("裸片的使用面积超过限制")

    terminals = {}
    new_nets = []
    affected_cost = 0
    for name, net in case["nets"].items():
        points = net_points(net, placements)
        if points["T"] and points["B"]:
            if net["terminal"] is None:
                new_nets.append((name, points))
                continue
            terminals[name] = net["terminal"]
        affected_cost += net_cost(points, terminals.get(name), case["terminal_cost"])
    cost, new_terminals = assign_new_terminals(new_nets, case["free_terminals"], case["terminal_cost"])
    terminals.update(new_terminals)
    total_cost = affected_cost + cost
    original_cost = case["original_affected_cost"]
    limit = case.get("max_affected_cost", original_cost)
    return {
        "legal": True, "within_cost": total_cost <= limit, "cost_delta": total_cost - original_cost,
        "max_move": max(distances, default=0), "total_move": sum(distances), "crosses": crosses,
        "hbt_delta": len(terminals) - sum(n["terminal"] is not None for n in case["nets"].values()),
        "terminals": terminals, "placements": placements,
    }


def try_assess(case, moves):
    try:
        return assess(case, moves)
    except ValueError as exc:
        return {"legal": False, "reason": str(exc)}


def rank(result):
    if not result.get("legal") or not result.get("within_cost"):
        return (1,)
    return 0, result["max_move"], result["total_move"], result["cost_delta"]


def main():
    case = json.load(open("case.json", encoding="utf-8"))
    submissions = json.loads(sys.argv[1])
    if not isinstance(submissions, list) or not 1 <= len(submissions) <= 3:
        raise SystemExit("Provide one list containing 1 to 3 move objects.")
    print(json.dumps([try_assess(case, moves) for moves in submissions], ensure_ascii=False))


if __name__ == "__main__":
    main()
