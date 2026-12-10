"""Prove equivalence with the common Nangate45 logic models after tier mapping."""

import argparse
import json
from pathlib import Path
import re
import subprocess

from read_native_checkpoint import sha256


TIER_MASTER = re.compile(r"^(\s*)([A-Za-z0-9_]+)_(?:upper|bottom)(\s+[^\s(]+\s*\()", re.M)
SYMMETRIC_CELL = re.compile(r"^\s*(NAND[234]|HA)_X\d+\s+([^\s(]+)\s*\(", re.M)
SYMMETRIC_PINS = {"NAND2": ("A1", "A2"), "NAND3": ("A1", "A2", "A3"),
                  "NAND4": ("A1", "A2", "A3", "A4"), "HA": ("A", "B")}


def statement(top, lib, netlist, renamed, sampled_reset):
    reset_pass = "async2sync\n" if sampled_reset else ""
    return f"""read_liberty -ignore_miss_func -ignore_miss_dir {json.dumps(str(lib))}
read_verilog {json.dumps(netlist)}
hierarchy -check -top {top}
proc
flatten
{reset_pass}opt_clean
rename {top} {renamed}
"""


def verify(args):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_$]*", args.top):
        raise ValueError("Unsupported top-level identifier")
    args.out.mkdir(parents=True, exist_ok=False)
    tool = args.yosys.resolve(strict=True)
    aliases = set()
    for netlist, name in ((args.seed, "gold.v"), (args.candidate, "gate.v")):
        text = netlist.read_text(encoding="utf-8")
        normalized = TIER_MASTER.sub(r"\1\2\3", text)
        (args.out / name).write_text(normalized, encoding="utf-8")
        if args.symmetry_aware:
            for function, cell in SYMMETRIC_CELL.findall(normalized):
                cell_name = cell.lstrip("\\")
                aliases.update(f"{cell_name}.{pin}" for pin in SYMMETRIC_PINS[function])
    compare_command = "equiv_make gold gate equiv"
    if aliases:
        (args.out / "symmetric-pin-aliases.txt").write_text("\n".join(sorted(aliases)) + "\n", encoding="utf-8")
        compare_command = "equiv_make -blacklist symmetric-pin-aliases.txt gold gate equiv"
    library = args.lib.resolve(strict=True)
    short_pass = "equiv_simple -short -seq 2\n" if args.short_first else ""
    script = args.out / "equiv.ys"
    script.write_text(statement(args.top, library, "gold.v", "gold", args.sample_async_reset)
                      + "design -stash gold_input\n"
                      + statement(args.top, library, "gate.v", "gate", args.sample_async_reset) + f"""
design -copy-from gold_input -as gold gold
{compare_command}
hierarchy -top equiv
{short_pass}equiv_simple -seq 2
equiv_induct -seq 4
equiv_status -assert
""", encoding="utf-8")
    with (args.out / "yosys.log").open("w", encoding="utf-8") as log:
        subprocess.run([str(tool), "-Q", "-T", "-s", script.name], cwd=args.out,
                       stdout=log, stderr=subprocess.STDOUT, timeout=args.timeout, check=True)
    return {"equivalent": True, "top": args.top, "seed_sha256": sha256(args.seed),
            "candidate_sha256": sha256(args.candidate), "liberty_sha256": sha256(library),
            "proof_log_sha256": sha256(args.out / "yosys.log"), "symmetric_aliases_excluded": len(aliases),
            "async_reset_model": "yosys_async2sync" if args.sample_async_reset else "native"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("yosys", "seed", "candidate", "lib", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--top", required=True)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--symmetry-aware", action="store_true",
                        help="Do not constrain permutable NAND and half-adder input aliases as cutpoints")
    parser.add_argument("--sample-async-reset", action="store_true",
                        help="Use Yosys async2sync semantics for both versions of an async-reset design")
    parser.add_argument("--short-first", action="store_true",
                        help="Try shared-node cones before the full proof passes")
    print(json.dumps(verify(parser.parse_args()), indent=2))


if __name__ == "__main__":
    main()
