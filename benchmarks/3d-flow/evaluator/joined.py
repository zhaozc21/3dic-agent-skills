"""Assemble one complete placement from the local repair windows."""

from collections import defaultdict
from itertools import combinations

import source_layout
from proposal import minimum_cost_choices, net_cost


class JoinedConflict(ValueError):
    """Local repairs cannot be placed together on the original chip."""


def locations(scenarios, layouts):
    moves, rectangles = {}, {}
    for label, item in scenarios.items():
        names = item["native_source"]["cell_ids"]
        for local, position in layouts[label].items():
            name = names[local]
            tier, x, y = position
            width, height = item["cells"][local]["size"][tier]
            if moves.setdefault(name, tuple(position)) != tuple(position):
                raise JoinedConflict(f"Different final positions for {name}")
            rectangles[name] = tier, x, y, x + width, y + height
    for a, b in combinations(rectangles, 2):
        tier, x, y, right, top = rectangles[a]
        other, px, py, edge, upper = rectangles[b]
        if tier == other and max(x, px) < min(right, edge) and max(y, py) < min(top, upper):
            raise JoinedConflict(f"Cells {a} and {b} overlap in the joined layout")
    return moves


def allocate_bonds(options):
    occupied = {}

    def place(net, seen):
        for point in sorted(options[net]):
            if point in seen:
                continue
            seen.add(point)
            if point not in occupied or place(occupied[point], seen):
                occupied[point] = net
                return True
        return False

    for net in sorted(options, key=lambda name: (len(options[name]), name)):
        if not place(net, set()):
            raise JoinedConflict(f"No distinct nominal bonding site for {net}")
    return {net: point for point, net in occupied.items()}


def grade(design, scenarios, moves, local_results, output):
    options = defaultdict(set)
    for label, result in local_results.items():
        selected = result.get("terminal_mode_results", {}).get("nominal", result)
        names = scenarios[label]["native_source"]["net_ids"]
        for local, point in selected["terminals"].items():
            options[names[local]].add(tuple(point))

    touched = set().union(*(design.incident[cell] for cell in moves))
    terminals, required = {}, {}
    for net in touched:
        layers = {(moves[cell] if cell in moves else design.locations[cell])[0]
                  for cell, _ in design.nets[net]}
        if len(layers) != 2:
            continue
        if net in design.terminals:
            terminals[net] = design.terminals[net]
        else:
            required[net] = options[net]
    terminals.update(allocate_bonds(required))
    return native_layout_score(design, moves, touched, terminals, output)


def native_layout_score(design, moves, touched, terminals, output):
    output.mkdir()
    placement, log = output / "final-placement.out", output / "official.log"
    design.write(placement, moves, touched, terminals)
    try:
        return source_layout.native_score(design.source, placement, log)
    except ValueError:
        if log.is_file() and "Not legal" in log.read_text():
            raise JoinedConflict("ICCAD rejected the assembled full placement") from None
        raise


def profile_sites(window, profile):
    sites = window["free_terminals"] if profile == "primary" else window["terminal_modes"][profile]
    return set(map(tuple, sites))


def assign_available_sites(design, moves, touched, eligible):
    terminals, costs = {}, {}
    for net in sorted(touched):
        points = {"T": [], "B": []}
        for cell, pin in design.nets[net]:
            if cell in moves:
                die, x, y = moves[cell]
                _, _, offsets = design.libcell(cell, die)
                dx, dy = offsets[pin]
                point = (x + dx, y + dy)
            else:
                die, point = design.fixed_pin(cell, pin)
            points[die].append(point)
        if not points["T"] or not points["B"]:
            continue
        if net in design.terminals:
            terminals[net] = design.terminals[net]
            continue
        if not eligible[net]:
            raise JoinedConflict(f"No available whole-design bonding site for {net}")
        costs[net] = {site: net_cost(points, site, design.terminal_cost) for site in eligible[net]}
    if not costs:
        return terminals

    sites = sorted(set().union(*(set(values) for values in costs.values())))
    if len(sites) < len(costs):
        raise JoinedConflict("Too few distinct whole-design bonding sites")
    forbidden = 1 + sum(max(values.values()) for values in costs.values())
    selected = minimum_cost_choices([[values.get(site, forbidden) for site in sites]
                                    for values in costs.values()])
    for net, index in zip(costs, selected, strict=True):
        if sites[index] not in costs[net]:
            raise JoinedConflict(f"No distinct whole-design bonding site for {net}")
        terminals[net] = sites[index]
    return terminals


def grade_modes(design, scenarios, moves, local_results, modes, output):
    """Grade the same full placement under each declared bonding-site profile."""
    output.mkdir()
    touched = set().union(*(design.incident[cell] for cell in moves))
    nominal = {label: profile_sites(window, modes["nominal"][label])
               for label, window in scenarios.items()}
    scores = {}
    for mode, windows in modes.items():
        available = {label: profile_sites(scenarios[label], profile)
                     for label, profile in windows.items()}
        # A reservation changes availability across the assembled design.
        reserved = set().union(*(nominal[label] - sites for label, sites in available.items()))
        eligible = defaultdict(set)
        for label, result in local_results.items():
            profile = windows[label]
            selected = result if profile == "primary" else result["terminal_mode_results"][profile]
            names = scenarios[label]["native_source"]["net_ids"]
            for net in selected["terminals"]:
                eligible[names[net]].update(available[label] - reserved)
        try:
            terminals = assign_available_sites(design, moves, touched, eligible)
            scores[mode] = native_layout_score(design, moves, touched, terminals, output / mode)
        except JoinedConflict as error:
            raise JoinedConflict(f"{mode} — {error}") from None
    return scores
