---
name: 3d-flow
description: Repair local standard-cell overlaps in a two-tier placement. Use when choosing cells to shift or transfer under a displacement limit and a binding interconnect budget.
---

# 3D-Flow

## Run the bounded repair

For a case.json with named cells, fixed rectangles and explicit row grids, start with the executable example below. It analyzes all allowed choices of which cells transfer, searches the legal row intervals and preserves aggregate and per-net wire limits. For a shared placement under multiple terminal availability modes, it checks the same coordinates in every mode. Reuse the wire terms of single-tier nets and of cross-tier nets with fixed terminals. Assign distinct newly available bonding sites within each mode and compare the worst mode. It returns a complete candidate for independent checking. Normalize source frames first. For fixed pins, orient the local offset before transforming to assembly coordinates. For movable pins, use the destination tier's library offset and reflect it about the cell dimensions when the frame reverses an axis. Convert bonding coordinates with their own unit scale. If the input groups multiple repair scenarios, it solves each scenario under its own native constraints.

For a released ICCAD B source handoff, keep the original technology and placement files beside case.json. Use the scenario’s cell and net aliases to link the ECO window to the source records. Rebuild fixed pin positions from the original placement and use each candidate tier’s own library definition for movable pins. Record overlapping or misplaced candidates against the affected net list before running the native check.

If this exact Skill is available as SKILL.md in the case directory and the local Python launcher is ./python, this command runs the example and writes candidate.json.

    ./python -c 'from pathlib import Path; exec(Path("SKILL.md").read_text().split(chr(96)*3+"python",1)[1].split(chr(96)*3,1)[0].strip())'

Return the candidate's JSON after applying the task's check. The example uses OR-Tools CP-SAT. It is intended for a bounded set of local movable cells and a small transfer budget. A feasible timed-out branch is a candidate, and an optimum claim requires checking whether every relevant branch was proven.

## Repair workflow

Start with a legal same-tier fallback. Write down the maximum move, total move, and the affected interconnect cost. When both layers have free sites, compare joint repairs as follows.

1. **Find the bottleneck.** For a maximum Manhattan move of d and a candidate row at vertical offset dy, the allowed horizontal interval is centered on the starting x with radius d − |dy|. Intersect it with the available row segments, accounting for the destination cell width and legal sites. Include movable neighbors already occupying those segments. A movement chain can free a wide interval that is unavailable when each cell is placed in isolation.
2. **Use the transfer where it changes the result.** Consider moving the obstructed cell and moving the neighbor that blocks the shortest workable packing. Use the target tier's size, pin offsets and orientation. Where several repair windows share a transfer budget, compare a transfer in one window with a same-tier repair in the others. Count shared nets once. At a fixed maximum move, tighten every remaining cell toward its start.
3. **Repair an over-budget wire estimate without throwing away a good placement.** For each moved pin, see whether it defines the current minimum or maximum x or y of its net on that tier. Inside the existing envelope that coordinate contributes zero change. At an outer edge it contributes one unit of wire length per unit moved, until the pin reaches the next extremum. Sum these slopes across affected nets, including the existing bond terminal in each tier's envelope. When the candidate exceeds the limit, look for a short legal nudge with a large cost reduction per unit moved. Its available slack comes from the obstacle, neighbor, and maximum-displacement bounds. Recompute at each envelope edge or when crossing the tier boundary. Check whether the shorter cost-corrected repair beats the fallback.
4. **Verify a complete move set.** Recompute which nets cross and confirm distinct available terminals for new cross-tier nets. If native feedback is limited to one query, include the fallback and distinct complete candidates, such as a transfer plus its cost correction. Check the written result for row and site legality, overlap, fixed instances and connectivity. Retain the measured scope and the movement and wire-cost quantities used to choose it.

This procedure applies ideas from [3D-Flow](https://www.cse.cuhk.edu.hk/~byu/papers/C271-DAC2025-3DFlow.pdf) to local overlap repair.

For a larger ECO with several local windows, reuse geometric results across transfer choices. Relax the wire constraints and any overlap between windows to prove a lower bound on displacement in each window. Discard a transfer choice when its lower bound exceeds the measured legal incumbent. Search the remaining choices in increasing bound order and keep the best complete candidate the solver verifies within the time available.

## Bounded solver example

```python
import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import combinations
from math import ceil
from pathlib import Path
from time import monotonic
from ortools.sat.python import cp_model


def transform(angle, dx, dy, width, height):
    if angle == "R0":
        return dx, dy
    if angle == "MY":
        return width - dx, dy
    if angle == "R90":
        return height - dy, dx
    if angle == "R180":
        return width - dx, height - dy
    if angle == "R270":
        return dy, width - dx
    raise ValueError(f"Unsupported orientation {angle}")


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
                dx, dy = transform(rotation, *offsets[pin], width, height)
                fixed[tier].append((x + dx, y + dy))
        for tier, points in fixed.items():
            if points:
                xs, ys = zip(*points)
                fixed[tier] = [[min(xs), min(ys)], [max(xs), max(ys)]]
        nets[label] = {"fixed_pins": fixed, "moving_pins": variable, "terminal": bonds.get(net_id)}
    return {**{key: value for key, value in packet.items() if key != "native_source"}, "nets": nets}


def decode_case(packet):
    if "native_source" in packet:
        return decode_native(packet)
    if "pin_rows" not in packet:
        return packet
    frames = packet.get("pin_coordinate_frames")
    scale = packet.get("bond_dbu_per_unit", 1)
    terminal = {label: [x // scale, y // scale] for label, x, y in packet["bond_rows"]}
    nets = {}
    for name, category, *values in packet["pin_rows"]:
        entry = nets.setdefault(name, {
            "fixed_pins": {"T": [], "B": []}, "moving_pins": [], "terminal": terminal.get(name),
        })
        if category == "fixed":
            tier, x, y, width, height, angle, dx, dy = values
            tx, ty = transform(angle, dx, dy, width, height)
            assembled = x + tx, y + ty
            if frames:
                frame = frames[tier]
                assembled = tuple((origin + sign * coord) // frame["dbu_per_unit"]
                                  for origin, sign, coord in zip(frame["origin_dbu"], frame["axis_sign"], assembled))
            entry["fixed_pins"][tier].append(assembled)
        else:
            cell, tx, ty, bx, by = values
            offsets = {"T": [tx, ty], "B": [bx, by]}
            if frames:
                for tier in offsets:
                    frame = frames[tier]
                    size = packet["cells"][cell]["size"][tier]
                    offsets[tier] = [
                        pos // frame["dbu_per_unit"] if sign > 0 else n - pos // frame["dbu_per_unit"]
                        for pos, sign, n in zip(offsets[tier], frame["axis_sign"], size)
                    ]
            entry["moving_pins"].append({"cell": cell, **offsets})
    for entry in nets.values():
        for die, pins in entry["fixed_pins"].items():
            if pins:
                xs, ys = zip(*pins)
                entry["fixed_pins"][die] = [[min(xs), min(ys)], [max(xs), max(ys)]]
    return {**{k: v for k, v in packet.items() if k not in ("pin_rows", "bond_rows", "pin_coordinate_frames", "bond_dbu_per_unit")}, "nets": nets}


def solve_packet(case, certify=False):
    case = decode_case(case)
    cells, rows = case["cells"], case["rows"]
    start = {name: data["start"] for name, data in cells.items()}
    cap = case["original_affected_cost"]
    x0, y0, x1, y1 = case["bounds"]
    span = x1 - x0 + y1 - y0
    terminal_modes = case.get("terminal_modes", {"nominal": case["free_terminals"]})
    pin_extent = 2 * max(
        [abs(v) for net in case["nets"].values() for pins in net["fixed_pins"].values() for pt in pins for v in pt]
        + [abs(v) for net in case["nets"].values() for p in net["moving_pins"] for tier in rows for v in p[tier]]
        + [abs(v) for sites in terminal_modes.values() for point in sites for v in point]
        + [abs(v) for net in case["nets"].values() if net["terminal"] for v in net["terminal"]]
        + [abs(v) for v in case["bounds"]] + [10]
    )
    pitch, origin = case.get("site_pitch_x", 1), case.get("site_x_origin", 0)


    @lru_cache(maxsize=None)
    def legal_rows(name, tier):
        return tuple(gaps(name, tier))

    def gaps(name, tier):
        left, bottom, right, top = case.get("cell_windows", {}).get(name, case["bounds"])
        rx, ry, rw, rh, nr = rows[tier]
        w, h = cells[name]["size"][tier]
        if h != rh:
            return
        left, right = max(left, rx), min(right, rx + rw)
        for y in range(ry + max(0, -(-(bottom - ry) // rh)) * rh, min(top - h, ry + (nr - 1) * rh) + 1, rh):
            blocked = sorted((a, b) for a, lo, b, hi in case["obstacles"][tier] if lo < y + h and hi > y)
            cursor, intervals = left, []
            for a, b in blocked + [(right, right)]:
                lo, hi = -(-(cursor - origin) // pitch), (min(a, right) - w - origin) // pitch
                if lo <= hi:
                    intervals.append((lo, hi))
                cursor = max(cursor, b)
            if intervals:
                yield y, intervals


    def assigned_tiers(transfers):
        assigned = {name: start[name][0] for name in cells}
        for transfer in transfers:
            assigned[transfer] = "B" if assigned[transfer] == "T" else "T"
        return assigned

    def build_placement(names, assigned, whole_layout=False):
        model = cp_model.CpModel()
        coords, moves = {}, {}
        for tier in rows:
            local = [name for name in names if assigned[name] == tier]
            area = sum(cells[name]["size"][tier][0] * cells[name]["size"][tier][1] for name in local)
            if whole_layout and 100 * (case["fixed_area"][tier] + area) > case["die_area"] * case["util_limit"][tier]:
                return
            xs, ys = [], []
            for name in local:
                w, h = cells[name]["size"][tier]
                legal = legal_rows(name, tier)
                if not legal:
                    return
                xn = model.new_int_var((x0 - origin) // pitch, (x1 - origin) // pitch, f"site_{name}")
                x = origin + pitch * xn
                y = model.new_int_var(y0, y1, f"y_{name}")
                choices = []
                for row, limits in legal:
                    choose = model.new_bool_var(f"row_{name}_{row}")
                    model.add(y == row).only_enforce_if(choose)
                    model.add_linear_expression_in_domain(xn, cp_model.Domain.from_intervals(limits)).only_enforce_if(choose)
                    choices.append(choose)
                model.add_exactly_one(choices)
                xs.append(model.new_fixed_size_interval_var(x, w, f"xbox_{name}"))
                ys.append(model.new_fixed_size_interval_var(y, h, f"ybox_{name}"))
                dx, dy = [model.new_int_var(0, span, f"{axis}_{name}") for axis in ("dx", "dy")]
                model.add_abs_equality(dx, x - start[name][1])
                model.add_abs_equality(dy, y - start[name][2])
                coords[name], moves[name] = (x, y), dx + dy
            if xs:
                model.add_no_overlap_2d(xs, ys)
        return model, coords, moves

    @lru_cache(maxsize=None)
    def window_floor(names, transfers):
        built = build_placement(names, assigned_tiers(transfers))
        if built is None:
            return span + 1
        model, _, movements = built
        max_move = model.new_int_var(0, span, "window_peak")
        model.add_max_equality(max_move, list(movements.values()))
        model.minimize(max_move)
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.max_time_in_seconds = 0.35
        status = solver.solve(model)
        if status == cp_model.INFEASIBLE:
            return span + 1
        return max(0, ceil(solver.best_objective_bound - 1e-7))

    @lru_cache(maxsize=None)
    def cell_floor(name, tier):
        x, y = start[name][1:]
        left = (x - origin) // pitch
        return min((
            abs(x - (origin + pitch * min(high, max(low, index)))) + abs(y - row)
            for row, spans in legal_rows(name, tier)
            for low, high in spans for index in (left, left + 1)
        ), default=span + 1)

    def lower_bound(transfers, windows):
        assigned = assigned_tiers(transfers)
        peak = max(window_floor(names, tuple(cell for cell in transfers if cell in names)) for names in windows)
        total = sum(cell_floor(name, assigned[name]) for name in cells)
        return peak, total

    def solve(transfers, incumbent=None, locked=None):
        assigned = assigned_tiers(transfers)
        built = build_placement(cells, assigned, whole_layout=True)
        if built is None:
            return
        model, coords, moves = built
        if locked:
            for name, (_, x, y) in locked.items():
                model.add(coords[name][0] == x)
                model.add(coords[name][1] == y)

        def wire_cost(label, ends, terminal):
            wire_terms = [case["terminal_cost"]] if terminal is not None else []
            for pins in ends.values():
                points = [*pins, terminal] if terminal is not None else pins
                for axis in zip(*points) if len(points) > 1 else ():
                    lo = model.new_int_var(-pin_extent, pin_extent, "")
                    hi = model.new_int_var(-pin_extent, pin_extent, "")
                    model.add_min_equality(lo, list(axis))
                    model.add_max_equality(hi, list(axis))
                    wire_terms.append(hi - lo)
            value = sum(wire_terms)
            if label in case.get("critical_cost_caps", {}):
                model.add(value <= case["critical_cost_caps"][label])
            return value

        shared_cost, new_bonds = [], {}
        for label, net in case["nets"].items():
            ends = {tier: list(net["fixed_pins"][tier]) for tier in rows}
            for pin in net["moving_pins"]:
                name = pin["cell"]
                tier = assigned[name]
                ends[tier].append(tuple(a + b for a, b in zip(coords[name], pin[tier])))
            if all(ends.values()) and net["terminal"] is None:
                new_bonds[label] = ends
            else:
                existing = net["terminal"] if all(ends.values()) else None
                shared_cost.append(wire_cost(label, ends, existing))
        shared_cost = sum(shared_cost)

        def wire_cost_for(sites):
            if len(new_bonds) > len(sites):
                return
            terminal_ids, cost_terms = [], []
            for label, ends in new_bonds.items():
                index = model.new_int_var(0, len(sites) - 1, f"bond_{label}")
                terminal_ids.append(index)
                terminal = []
                for axis in zip(*sites):
                    target = model.new_int_var(min(axis), max(axis), "")
                    model.add_element(index, list(axis), target)
                    terminal.append(target)
                cost_terms.append(wire_cost(label, ends, terminal))
            if terminal_ids:
                model.add_all_different(terminal_ids)
            value = shared_cost + sum(cost_terms)
            model.add(value <= cap)
            return value

        costs = [wire_cost_for(sites) for sites in terminal_modes.values()]
        if any(cost is None for cost in costs):
            return
        if len(costs) == 1:
            wire_cost = costs[0]
        else:
            wire_cost = model.new_int_var(0, cap, "worst_mode_wire_cost")
            model.add_max_equality(wire_cost, costs)
        maximum = model.new_int_var(0, span, "max_move")
        model.add_max_equality(maximum, list(moves.values()))
        total = sum(moves.values())
        movement_weight = len(cells) * span + 1
        objective = (maximum * movement_weight + total) * (cap + 1) + wire_cost
        if incumbent is not None:
            peak_limit, total_limit, wire_delta = incumbent
            model.add(maximum <= peak_limit)
            model.add(objective < (peak_limit * movement_weight + total_limit) * (cap + 1) + cap + wire_delta)
        model.minimize(objective)
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 60 if certify else (5 if incumbent else 15)
        solver.parameters.num_workers = 1
        status = solver.solve(model)
        if certify and status not in (cp_model.OPTIMAL, cp_model.INFEASIBLE):
            raise RuntimeError(f"unproven branch: {transfers} {solver.status_name(status)}")
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return
        score = (solver.value(maximum), solver.value(total), solver.value(wire_cost) - cap)
        positions = {
            name: {"die": assigned[name], "x": solver.value(x), "y": solver.value(y)}
            for name, (x, y) in coords.items()
        }
        return score, positions, transfers


    allowed = case.get("transfer_candidates", list(cells))
    groups = [g for n in range(case["cross_limit"] + 1) for g in combinations(allowed, n)]
    with ThreadPoolExecutor(max_workers=6 if certify else 5) as pool:
        if len(groups) <= 80 or certify:
            candidates = [solution for solution in pool.map(solve, groups) if solution is not None]
        else:
            window_members = {}
            for name in cells:
                window = tuple(case.get("cell_windows", {}).get(name, case["bounds"]))
                window_members.setdefault(window, []).append(name)
            windows = [tuple(members) for members in window_members.values()]
            distinct = sorted((lower_bound(group, windows), group) for group in groups)
            fallback = case["fallback_positions"]
            fallback_crossings = tuple(name for name, pos in fallback.items() if pos[0] != start[name][0])
            initial = solve(fallback_crossings, locked=fallback)
            if initial is None:
                raise RuntimeError("The specified fallback could not be confirmed")
            best = initial[0]
            candidates = []
            deadline = monotonic() + 100
            for offset in range(0, len(distinct), 10):
                if distinct[offset][0] > best[:2] or monotonic() >= deadline:
                    break
                batch = [group for bound, group in distinct[offset:offset + 10] if bound <= best[:2]]
                results = list(pool.map(lambda group: solve(group, best), batch))
                promising = [result for result in results if result is not None]
                if promising:
                    candidates.extend(promising)
                    best = min(best, min(value[0] for value in promising))
    if certify:
        return candidates
    if candidates:
        score, moves, transferred = min(candidates, key=lambda row: row[0])
        answer = {"moves": moves, "reason": f"在取定换层次数和互连代价上限后，按词典序选择可行的局部修复。换层单元：{transferred}。"}
    else:
        answer = {
            "moves": {name: dict(zip(("die", "x", "y"), xy)) for name, xy in case["fallback_positions"].items()},
            "reason": "使用公开的合法回退布局。",
        }
    return answer

if __name__ == "__main__":
    data = json.loads(Path("case.json").read_text())
    if "scenarios" in data:
        answers = {name: solve_packet(case)["moves"] for name, case in data["scenarios"].items()}
        answer = {"scenarios": answers, "reason": "逐个情景求解行位置、允许换层和连线代价约束后合并结果。"}
    else:
        answer = solve_packet(data)
    Path("candidate.json").write_text(json.dumps(answer, ensure_ascii=False) + "\n")
    print(json.dumps(answer, ensure_ascii=False))
```
