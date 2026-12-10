"""Run or regrade a two-tier AES-128 implementation."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

from compare_candidates import parse_score
from compose_action import FIELDS, compose
from native_score import score
from run_case import action_environment


ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def replay_action(args):
    proposal = read(args.submission) if args.submission else None
    candidate = proposal.get("candidate") if isinstance(proposal, dict) else None
    if args.baseline or candidate == "reference":
        action = read(ROOT / "baseline.json")
        for key in ("cells", "bonds"):
            if key in action:
                action[key] = str(ROOT / action[key])
        return "reference", action

    if candidate is not None:
        if not isinstance(candidate, str):
            raise ValueError("The timed submission must specify a candidate ID")
        choices = candidate.split("-")
        if len(choices) != len(FIELDS):
            raise ValueError("A candidate ID must specify a partition, both tier placements and contacts")
        proposal = dict(zip(FIELDS, choices, strict=True))

    inputs = ROOT / "inputs"
    return compose(proposal, read(inputs / "choices.json"), inputs, args.out / "cells.tsv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--baseline", action="store_true")
    mode.add_argument("--submission", type=Path, help="four design choices or the timed submission JSON")
    mode.add_argument("--regrade", type=Path, help="trusted implementation directory from a previous native run")
    parser.add_argument("--taiwei", type=Path)
    parser.add_argument("--orfs", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    if args.regrade is None and (args.taiwei is None or args.orfs is None):
        parser.error("native replay requires --taiwei and --orfs")

    rules = read(ROOT / "scoring.json")
    mask_bytes = gzip.decompress((ROOT / "edge-mask.tsv.gz").read_bytes())
    if hashlib.sha256(mask_bytes).hexdigest() != rules["edge_mask_sha256"]:
        raise ValueError("The scoring grid failed its integrity check")
    args.out = args.out.resolve()
    args.out.mkdir()
    mask = args.out / "edge-mask.tsv"
    mask.write_bytes(mask_bytes)

    started = time.monotonic()
    identifier, returncode = None, 0
    implementation = args.regrade
    if implementation is None:
        try:
            identifier, action = replay_action(args)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        replay = args.out / "replay"
        completed = subprocess.run(
            ["bash", str(ROOT / "run_full_flow.sh"), str(args.taiwei.resolve(strict=True)),
             str(args.orfs.resolve(strict=True)), str(replay), action["partition"]],
            env=action_environment(action), check=False,
        )
        returncode = completed.returncode
        implementation = replay / "implementation"

    summary_path = implementation / "summary.json"
    native = read(summary_path) if summary_path.is_file() else None
    points = score(native, implementation, rules, mask) if native is not None and returncode == 0 else None
    result = {
        "candidate": identifier,
        "legal": points is not None,
        "score": points,
        "full_credit": points is not None and parse_score(points) <= parse_score(rules["best_score"]),
        "replay_seconds": None if args.regrade else round(time.monotonic() - started, 3),
        "returncode": returncode,
        "checks": native,
    }
    receipt = json.dumps(result, indent=2) + "\n"
    (args.out / "result.json").write_text(receipt)
    print(receipt, end="")
    return 0 if result["legal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
