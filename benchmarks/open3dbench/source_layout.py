"""Read contest-format files and preserve the complete design for native judging."""

from collections import defaultdict
from hashlib import file_digest
from pathlib import Path
import re
import subprocess


OFFICIAL = Path(__file__).resolve().parents[3] / "docs/iccad2023b/ProblemB_evaluator_20230418"
SCORE_RE = re.compile(r"Total score for this design is (\d+)")


def sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def rows_of(path):
    with Path(path).open() as stream:
        for line in stream:
            if fields := line.split():
                yield fields


class Design:
    def __init__(self, source, placement):
        self.source = Path(source).resolve()
        self.placement = Path(placement).resolve()
        self.lib = {}
        self.inst = {}
        self.nets = {}
        self.incident = defaultdict(set)
        self.rows = {}
        self.tech = {}
        self.util = {}
        self.locations = {}
        self.terminals = {}
        net = None
        for kind, *args in rows_of(self.source):
            if kind == "Tech":
                technology = args[0]
                self.lib[technology] = {}
            elif kind == "LibCell":
                flag, name, w, h, _ = args
                self.lib[technology][name] = flag, (int(w), int(h)), {}
            elif kind == "Inst":
                self.inst[args[0]] = args[1]
            elif kind == "Net":
                net = args[0]
                self.nets[net] = []
            elif kind == "Pin" and net is None:
                self.lib[technology][name][2][args[0]] = tuple(map(int, args[1:]))
            elif kind == "Pin":
                cell, pin = args[0].split("/", 1)
                self.nets[net].append((cell, pin))
                self.incident[cell].add(net)
            elif kind == "DieSize":
                self.bounds = tuple(map(int, args))
            elif kind.endswith("DieRows"):
                self.rows[kind[0]] = tuple(map(int, args))
            elif kind.endswith("DieTech"):
                self.tech[kind[0]] = args[0]
            elif kind.endswith("DieMaxUtil"):
                self.util[kind[0]] = int(args[0])
            elif kind == "TerminalCost":
                self.terminal_cost = int(args[0])
            elif kind == "TerminalSize":
                self.terminal_size = tuple(map(int, args))
            elif kind == "TerminalSpacing":
                self.terminal_spacing = int(args[0])
        for kind, *args in rows_of(self.placement):
            if kind in ("TopDiePlacement", "BottomDiePlacement"):
                die = kind[0]
            elif kind == "Inst":
                cell, x, y, angle = args
                if cell in self.locations:
                    raise ValueError(f"duplicate placement for {cell}")
                self.locations[cell] = die, int(x), int(y), angle
            elif kind == "Terminal":
                name, x, y = args
                if name in self.terminals:
                    raise ValueError(f"duplicate terminal for {name}")
                self.terminals[name] = int(x), int(y)
        if self.locations.keys() != self.inst.keys():
            raise ValueError("source and placement have different instance sets")
        crossed = {name for name, pins in self.nets.items() if len({self.locations[c][0] for c, _ in pins}) == 2}
        if self.terminals.keys() != crossed:
            raise ValueError("terminal list does not match cross-die nets")
        x0, y0, x1, y1 = self.bounds
        self.area = (x1 - x0) * (y1 - y0)
        self.used = {"T": 0, "B": 0}
        self.rects = {}
        for cell, (die, x, y, angle) in self.locations.items():
            _, (w, h), _ = self.libcell(cell, die)
            self.used[die] += w * h
            if angle in ("R90", "R270"):
                w, h = h, w
            self.rects[cell] = (x, y, x + w, y + h)

    def libcell(self, cell, die):
        return self.lib[self.tech[die]][self.inst[cell]]

    def fixed_pin(self, cell, pin):
        die, x, y, angle = self.locations[cell]
        _, (w, h), offsets = self.libcell(cell, die)
        dx, dy = offsets[pin]
        dx, dy = {"R0": (dx, dy), "R90": (h - dy, dx),
                  "R180": (w - dx, h - dy), "R270": (dy, w - dx)}[angle]
        return die, (x + dx, y + dy)

    def write(self, path, moves, touched_nets, terminals):
        loc = self.locations | {cell: (*pos, "R0") for cell, pos in moves.items()}
        all_terminals = {net: point for net, point in self.terminals.items() if net not in touched_nets}
        all_terminals.update(terminals)
        groups = {"T": [], "B": []}
        for cell, (die, x, y, angle) in loc.items():
            groups[die].append(f"Inst {cell} {x} {y} {angle}\n")
        with Path(path).open("w") as stream:
            for die, title in (("T", "Top"), ("B", "Bottom")):
                stream.write(f"{title}DiePlacement {len(groups[die])}\n")
                stream.writelines(groups[die])
            stream.write(f"NumTerminals {len(all_terminals)}\n")
            stream.writelines(f"Terminal {n} {x} {y}\n" for n, (x, y) in all_terminals.items())


def native_score(source, placement, log):
    placement = Path(placement).resolve()
    command = [str(OFFICIAL), str(Path(source).resolve()), str(placement)]
    run = subprocess.run(command, cwd=placement.parent, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=100, text=True)
    Path(log).write_text(run.stdout)
    scores = SCORE_RE.findall(run.stdout)
    if run.returncode or not scores:
        raise ValueError(f"ICCAD evaluator rejected {placement.name} (rc={run.returncode}, see {log})")
    return int(scores[-1])
