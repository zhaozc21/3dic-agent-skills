"""Check connectivity of routed signal metal, via enclosures and pin metal."""

from collections import defaultdict
import json
import os
from pathlib import Path
import re

import odb
import openroad


class Conductors:
    def __init__(self):
        self.shapes = defaultdict(list)
        self.parents = []
        self.routes = []
        self.terminals = []

    def node(self):
        index = len(self.parents)
        self.parents.append(index)
        return index

    def root(self, index):
        while index != self.parents[index]:
            self.parents[index] = self.parents[self.parents[index]]
            index = self.parents[index]
        return index

    def union(self, a, b):
        self.parents[self.root(a)] = self.root(b)

    def metal(self, layer, rect, node, x=0, y=0):
        self.shapes[layer.getName()].append(
            (rect.xMin() + x, rect.yMin() + y, rect.xMax() + x, rect.yMax() + y, node)
        )

    def route(self):
        index = self.node()
        self.routes.append(index)
        return index

    def pin(self, name, shapes):
        index = self.node()
        self.terminals.append((name, index))
        for layer, rect in shapes:
            self.metal(layer, rect, index)

    def disconnected(self):
        for shapes in self.shapes.values():
            shapes.sort()
            for i, (_, ly, ux, uy, node) in enumerate(shapes):
                for j in range(i + 1, len(shapes)):
                    nx, ny, _, hy, neighbor = shapes[j]
                    if nx > ux:
                        break
                    if ny <= uy and hy >= ly:
                        self.union(node, neighbor)
        if not self.routes:
            return {"unconnected_pins": [name for name, _ in self.terminals], "floating_metal_groups": 0}
        route_groups = {self.root(node) for node in self.routes}
        pin_groups = defaultdict(list)
        for name, node in self.terminals:
            pin_groups[self.root(node)].append(name)
        # Select the group with the most terminals to explain the open. Ties
        # preserve pin order and only affect the diagnostic names.
        main = max(pin_groups.values(), key=len)
        return {
            "unconnected_pins": [name for name, _ in self.terminals if name not in main],
            "floating_metal_groups": len(route_groups - pin_groups.keys()),
        }


def read_routes(net, graph, patches):
    wire = net.getWire()
    if wire is None:
        return
    codec = odb.dbWireDecoder()
    shape = odb.dbShape()
    codec.begin(wire)
    previous = None
    patch_count = 0
    while (operation := codec.next()) != codec.END_DECODE:
        if operation in (codec.PATH, codec.JUNCTION, codec.SHORT, codec.VWIRE):
            previous = None
        elif operation in (codec.POINT, codec.POINT_EXT):
            point = codec.getPoint() if operation == codec.POINT else codec.getPoint_ext()[:2]
            if previous is not None and point != previous:
                wire.getShape(codec.getJunctionId(), shape)
                graph.metal(codec.getLayer(), shape, graph.route())
            previous = point
        elif operation == codec.RECT:
            patch_count += 1
        elif operation in (codec.VIA, codec.TECH_VIA):
            via = codec.getVia() if operation == codec.VIA else codec.getTechVia()
            x, y = previous
            index = graph.route()
            for box in via.getBoxes():
                layer = box.getTechLayer()
                if layer.getType() == "ROUTING":
                    graph.metal(layer, box, index, x, y)
    if patch_count != len(patches):
        raise ValueError(f"OpenDB and the DEF disagree on the RECT count for {net.getName()}")
    for layer, rect in patches:
        graph.metal(layer, rect, graph.route())


def inspect(net, iterms, bterms, patches):
    graph = Conductors()
    read_routes(net, graph, patches)
    for pin in iterms:
        name = f"{pin.getInst().getName()}/{pin.getMTerm().getName()}"
        graph.pin(name, pin.getGeometries())
    for pin in bterms:
        graph.pin(pin.getName(), [(box.getTechLayer(), box) for port in pin.getBPins() for box in port.getBoxes()])
    return graph.disconnected()


def def_patches(path, tech):
    # The pinned Python bindings expose the RECT opcode but no output bindings
    # for its offsets. Read the RECT syntax used by these immutable DEFs and
    # cross-check the count using the decoder so unsupported syntax fails.
    nets = path.read_text().split("\nNETS ", 1)[1].split("\nEND NETS", 1)[0]
    patches = defaultdict(list)
    rectangle = re.compile(
        r"^\s*(?:NEW|\+ ROUTED) (\S+) \( (-?\d+) (-?\d+) \)"
        r" RECT \( (-?\d+) (-?\d+) (-?\d+) (-?\d+) \)\s*;?\s*$"
    )
    name = None
    for line in nets.splitlines():
        if line.startswith("- "):
            name = line.split()[1]
        if " RECT " not in line:
            continue
        match = rectangle.fullmatch(line)
        if not match or name is None:
            raise ValueError(f"Unsupported RECT on {name}: {line}")
        layer, *coordinates = match.groups()
        x, y, lx, ly, ux, uy = map(int, coordinates)
        patches[name].append((tech.findLayer(layer), odb.Rect(lx + x, ly + y, ux + x, uy + y)))
    return patches


def main():
    tech = openroad.Tech()
    for path in Path(os.environ["TIMING_LEFS"]).read_text().splitlines():
        if path:
            tech.readLef(path)
    design = openroad.Design(tech)
    design.readDef(os.environ["TIMING_DEF"])
    block = design.getBlock()
    patches = def_patches(Path(os.environ["TIMING_DEF"]), block.getDb().getTech())
    names = json.loads(Path(os.environ["TPU_SIGNAL_NAMES"]).read_text()) if "TPU_SIGNAL_NAMES" in os.environ else None
    nets = block.getNets() if names is None else [block.findNet(name) for name in names]
    checked = 0
    failures = {}
    for net in nets:
        if net.isSpecial() or net.getSigType() in ("POWER", "GROUND"):
            continue
        iterms, bterms = list(net.getITerms()), list(net.getBTerms())
        if len(iterms) + len(bterms) < 2:
            continue
        checked += 1
        result = inspect(net, iterms, bterms, patches[net.getName()])
        if any(result.values()):
            failures[net.getName()] = result
    Path(os.environ["TPU_SIGNAL_REPORT"]).write_text(
        json.dumps({"checked": checked, "failures": failures}, indent=2) + "\n"
    )


main()
