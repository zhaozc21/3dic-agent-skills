"""Cut an auditable benchmark packet from the released source record formats."""


def write_source_files(folder, design, instance_ids, net_ids):
    classes = {design.inst[name] for name in instance_ids}
    original = folder / "design.txt"
    with original.open("w") as stream:
        stream.write(f"NumTechnologies {len(design.lib)}\n")
        for technology, library in design.lib.items():
            stream.write(f"Tech {technology} {len(classes)}\n")
            for name in sorted(classes):
                macro, (width, height), pins = library[name]
                stream.write(f"LibCell {macro} {name} {width} {height} {len(pins)}\n")
                for pin, (x, y) in pins.items():
                    stream.write(f"Pin {pin} {x} {y}\n")
        stream.write(f"DieSize {' '.join(map(str, design.bounds))}\n")
        for die, legible in (("T", "Top"), ("B", "Bottom")):
            stream.write(f"{legible}DieTech {design.tech[die]}\n")
            stream.write(f"{legible}DieRows {' '.join(map(str, design.rows[die]))}\n")
            stream.write(f"{legible}DieMaxUtil {design.util[die]}\n")
        stream.write(f"TerminalCost {design.terminal_cost}\n")
        stream.write(f"NumInstances {len(instance_ids)}\n")
        for name in sorted(instance_ids):
            stream.write(f"Inst {name} {design.inst[name]}\n")
        stream.write(f"NumNets {len(net_ids)}\n")
        for net in sorted(net_ids):
            links = design.nets[net]
            stream.write(f"Net {net} {len(links)}\n")
            for instance, pin in links:
                stream.write(f"Pin {instance}/{pin}\n")

    placement = folder / "upstream.out"
    with placement.open("w") as stream:
        for die, legible in (("T", "Top"), ("B", "Bottom")):
            placed = [name for name in sorted(instance_ids) if design.locations[name][0] == die]
            stream.write(f"{legible}DiePlacement {len(placed)}\n")
            for name in placed:
                _, x, y, angle = design.locations[name]
                stream.write(f"Inst {name} {x} {y} {angle}\n")
        occupied = net_ids & design.terminals.keys()
        stream.write(f"NumTerminals {len(occupied)}\n")
        for name in sorted(occupied):
            x, y = design.terminals[name]
            stream.write(f"Terminal {name} {x} {y}\n")
    return original, placement
