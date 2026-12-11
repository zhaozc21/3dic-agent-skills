"""Prove mapped logic with matching sequential primitives as named state boundaries."""

import argparse
import json
from pathlib import Path
import re
import subprocess

from check_nangate_equivalence import TIER_MASTER
from read_native_checkpoint import sha256


SEQUENTIAL = re.compile(r"^(?:\$_(?:S?DFF|DLATCH)[A-Z0-9_]*|\$(?:a|s)?dff(?:e|sr)?|\$dlatch)$")


def yosys(tool, folder, name, program, timeout):
    script = folder / f"{name}.ys"
    script.write_text(program, encoding="utf-8")
    with (folder / f"{name}.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(tool), "-Q", "-T", "-s", script.name], cwd=folder, stdout=log,
                       stderr=subprocess.STDOUT, timeout=timeout, check=True)


def decompose(module):
    """Expose state outputs as arbitrary inputs and all state-driving pins as outputs."""
    states = {}
    for name, cell in list(module["cells"].items()):
        if not SEQUENTIAL.fullmatch(cell["type"]):
            continue
        instance, separator, _ = name.removeprefix("$flatten\\").rpartition(".$auto$liberty.")
        if not separator or instance in states:
            raise ValueError(f"Cannot associate sequential primitive with its mapped instance: {name}")
        ports = cell["port_directions"]
        states[instance] = {
            "type": cell["type"],
            "parameters": cell["parameters"],
            "ports": {pin: [ports[pin], len(bits)] for pin, bits in cell["connections"].items()},
        }
        for pin, bits in cell["connections"].items():
            key = f"__mapped_state__{instance}.{pin}"
            if key in module["ports"] or key in module["netnames"]:
                raise ValueError(f"Duplicate state-boundary port: {key}")
            direction = {"input": "output", "output": "input"}[ports[pin]]
            module["ports"][key] = {"direction": direction, "bits": bits}
            module["netnames"][key] = {"hide_name": 0, "bits": bits, "attributes": {}}
        del module["cells"][name]
    if not states:
        raise ValueError("The mapped design has no recognized sequential cells")
    return states


def prove(args):
    args.out.mkdir()
    tool = args.yosys.resolve(strict=True)
    library = json.dumps(str(args.lib.resolve(strict=True)))
    boundaries = {}
    port_types = {}
    for role, netlist in (("gold", args.seed), ("gate", args.candidate)):
        mapped = args.out / f"{role}-mapped.v"
        mapped.write_text(TIER_MASTER.sub(r"\1\2\3", netlist.read_text(encoding="utf-8")), encoding="utf-8")
        yosys(tool, args.out, f"{role}-flatten", f"""read_liberty -ignore_miss_func -ignore_miss_dir {library}
read_verilog {mapped.name}
hierarchy -check -top {args.top}
proc
flatten
opt_clean
write_json {role}-flatten.json
""", args.timeout)
        document = json.loads((args.out / f"{role}-flatten.json").read_text(encoding="utf-8"))
        module = document["modules"][args.top]
        boundaries[role] = decompose(module)
        port_types[role] = {name: (port["direction"], len(port["bits"]))
                            for name, port in module["ports"].items()}
        (args.out / f"{role}-transition.json").write_text(
            json.dumps({"modules": {role: module}}), encoding="utf-8")

    if boundaries["gold"] != boundaries["gate"] or port_types["gold"] != port_types["gate"]:
        raise ValueError("The sequential state types or functional port boundaries differ")
    (args.out / "state-boundaries.json").write_text(json.dumps(boundaries["gold"], indent=2), encoding="utf-8")
    yosys(tool, args.out, "transition-equivalence", """read_json gold-transition.json
read_json gate-transition.json
miter -equiv -flatten gold gate miter
hierarchy -top miter
opt -full
abc -g AND
opt_clean
sat -verify -prove trigger 0
""", args.timeout)
    return {"equivalent": True, "top": args.top,
            "seed_sha256": sha256(args.seed), "candidate_sha256": sha256(args.candidate),
            "liberty_sha256": sha256(args.lib), "async_reset_model": "matching primitive pins",
            "matched_state_cells": len(boundaries["gold"]),
            "proof_log_sha256": sha256(args.out / "transition-equivalence.log")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("yosys", "seed", "candidate", "lib", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--top", required=True)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", args.top) or args.timeout <= 0:
        parser.error("Supply a supported top-level identifier and positive timeout")
    print(json.dumps(prove(args), indent=2))


if __name__ == "__main__":
    main()
