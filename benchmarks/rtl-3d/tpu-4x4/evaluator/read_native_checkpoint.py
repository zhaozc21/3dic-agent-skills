"""Read numeric timing and routing evidence from a completed native checkpoint."""

import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re


PS_PER_UNIT = {"s": 10**12, "ms": 10**9, "us": 10**6, "ns": 1000, "ps": 1, "fs": Decimal("0.001")}
METRIC = re.compile(r"^(worst slack|tns) (min|max) ([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))$", re.M)
UNITS = re.compile(r"^\s*time\s+(?:1\s*)?(s|ms|us|ns|ps|fs)\s*$", re.M | re.I)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_checkpoint(folder):
    log = (folder / "native.log").read_text(encoding="utf-8")
    if not re.search(r"^TIMING_CHECKPOINT_COMPLETE$", log, re.M):
        raise ValueError("OpenROAD did not finish the checkpoint")
    time_unit = UNITS.search(log)
    if time_unit is None:
        raise ValueError("Native timing report did not declare a time unit")
    routed = re.findall(r"^TIMING_DESIGN_ROUTED ([01])$", log, re.M)
    if len(routed) != 1:
        raise ValueError("Native routing status is missing or ambiguous")
    values = {}
    for kind, direction, value in METRIC.findall(log):
        key = f"{'setup' if direction == 'max' else 'hold'}_{'worst_slack' if kind == 'worst slack' else 'tns'}_ps"
        if key in values:
            raise ValueError(f"Native metric is repeated: {key}")
        values[key] = float(Decimal(value) * PS_PER_UNIT[time_unit.group(1).lower()])
    if len(values) != 4:
        raise ValueError("Native checkpoint lacks setup or hold timing metrics")
    manifest = {}
    endpoints = {}
    for direction in ("setup", "hold"):
        path = folder / f"{direction}-paths.json"
        report = json.loads(path.read_text(encoding="utf-8"))["checks"]
        if not report:
            raise ValueError(f"Native checkpoint has no {direction} paths")
        worst = min(report, key=lambda row: row["slack"])
        endpoints[direction] = {key: worst[key] for key in ("startpoint", "endpoint", "path_group")}
        manifest[path.name] = sha256(path)
    for name in ("native.log", "constraint-checks.txt", "routed.def", "routed.odb", "routed.spef",
                 "detailed-route.drc", "contacts.tsv"):
        path = folder / name
        if path.is_file():
            manifest[name] = sha256(path)
    return {"routed": routed == ["1"], "timing": values, "worst_paths": endpoints, "sha256": manifest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    print(json.dumps(load_checkpoint(args.checkpoint), indent=2))


if __name__ == "__main__":
    main()
