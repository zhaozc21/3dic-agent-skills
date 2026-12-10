"""Compare AES-128 RTL and mapped checkpoints with Yosys."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


TOP = "aes_cipher_top"
TIER_MASTER = re.compile(r"^(\s*)([A-Za-z0-9_]+)_(?:upper|bottom)(\s+[^\s(]+\s*\()", re.M)
SYMMETRIC_CELL = re.compile(r"^\s*(NAND[234]|HA)_X\d+\s+([^\s(]+)\s*\(", re.M)
SYMMETRIC_PINS = {
    "NAND2": ("A1", "A2"),
    "NAND3": ("A1", "A2", "A3"),
    "NAND4": ("A1", "A2", "A3", "A4"),
    "HA": ("A", "B"),
}


def prepare_netlist(path, target, aliases):
    normalized = TIER_MASTER.sub(r"\1\2\3", path.read_text())
    target.write_text(normalized)
    for function, cell in SYMMETRIC_CELL.findall(normalized):
        cell = cell.lstrip("\\")
        aliases.update(f"{cell}.{pin}" for pin in SYMMETRIC_PINS[function])


def yosys_model(liberty, read_input, name, from_rtl=False):
    # The generic synthesis passes preserve the corresponding state at
    # the outputs of AES S-box ROMs when read-port registers are absorbed.
    lower = f"synth -top {TOP} -flatten -noabc\nsplitnets\n" if from_rtl else "proc\nflatten\nmemory_map\n"
    return f"""read_liberty -ignore_miss_func -ignore_miss_dir {json.dumps(str(liberty))}
{read_input}
hierarchy -check -top {TOP}
{lower}opt_clean
rename {TOP} {name}
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yosys", default="yosys")
    parser.add_argument("--liberty", type=Path, required=True)
    parser.add_argument("--rtl", type=Path, nargs="+")
    parser.add_argument("--mapped", type=Path)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    if bool(args.rtl) == bool(args.mapped):
        parser.error("Provide either --rtl sources or --mapped as the gold input")

    out = args.out.resolve()
    out.mkdir()
    aliases = set()
    if args.rtl:
        source_dir = json.dumps(str(args.rtl[0].resolve(strict=True).parent))
        sources = " ".join(json.dumps(str(path.resolve(strict=True))) for path in args.rtl)
        gold_model = f"read_verilog -I{source_dir} {sources}"
    else:
        prepare_netlist(args.mapped, out / "gold.v", aliases)
        gold_model = "read_verilog gold.v"
    prepare_netlist(args.candidate, out / "gate.v", aliases)

    # Logic-equivalent swaps can change these named internal cutpoints.
    compare = "equiv_make gold gate equiv"
    if aliases:
        (out / "symmetric-pin-aliases.txt").write_text("\n".join(sorted(aliases)) + "\n")
        compare = "equiv_make -blacklist symmetric-pin-aliases.txt gold gate equiv"
    liberty = args.liberty.resolve(strict=True)
    script = (
        yosys_model(liberty, gold_model, "gold", from_rtl=bool(args.rtl))
        + "design -stash gold_input\n"
        + yosys_model(liberty, "read_verilog gate.v", "gate")
        + f"""design -copy-from gold_input -as gold gold
{compare}
hierarchy -top equiv
equiv_simple -short -seq 2
equiv_simple -seq 2
equiv_induct -seq 4
equiv_status -assert
"""
    )
    (out / "equiv.ys").write_text(script)
    with (out / "yosys.log").open("w") as log:
        subprocess.run(
            [args.yosys, "-Q", "-T", "-s", "equiv.ys"],
            cwd=out, stdout=log, stderr=subprocess.STDOUT, timeout=args.timeout, check=True,
        )
    gold_inputs = args.rtl or [args.mapped]
    report = {
        "equivalent": True,
        "gold_sha256": {path.name: digest(path) for path in gold_inputs},
        "candidate_sha256": digest(args.candidate),
        "liberty_sha256": digest(liberty),
        "proof_log_sha256": digest(out / "yosys.log"),
        "symmetric_aliases_excluded": len(aliases),
    }
    (out / "equivalence.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
