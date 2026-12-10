"""Replay one AES candidate from a portable action manifest."""

import argparse
import json
import os
from pathlib import Path
import subprocess


ACTION_ENV = {
    "cells": "AES_CELL_CHANGES",
    "bonds": "AES_CONTACT_OVERRIDES",
    "congestion_only": "AES_CONGESTION_ONLY",
    "protect_split_inputs": "AES_PROTECT_GP_SPLIT_INPUTS",
    "target_balance": "PAR_SCALE_FACTOR",
}


def action_environment(action):
    env = os.environ.copy()
    for name in (
        *ACTION_ENV.values(),
        "AES_LATE_CELL_CHANGES", "AES_LOWER_BOND_ESCAPE",
        "AES_DETAIL_SEED_BOTTOM", "AES_DETAIL_SEED_UPPER",
        "AES_FIXED_DIE_SIZE_UM", "AES_EXPECTED_OUTLINE_DBU",
    ):
        env.pop(name, None)
    for key, name in ACTION_ENV.items():
        if key in action:
            env[name] = str(action[key])
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--taiwei", type=Path, required=True)
    parser.add_argument("--orfs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    manifest = args.cases.resolve(strict=True)
    candidates = json.loads(manifest.read_text())["candidates"]
    if args.candidate not in candidates:
        parser.error("unknown candidate")
    action = candidates[args.candidate]
    for key in ("cells", "bonds"):
        if key in action:
            action[key] = (manifest.parent / action[key]).resolve(strict=True)
    runner = Path(__file__).with_name("run_full_flow.sh").resolve()
    return subprocess.run(
        ["bash", str(runner), str(args.taiwei), str(args.orfs), str(args.out), action["partition"]],
        env=action_environment(action),
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
