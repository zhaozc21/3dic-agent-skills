"""Map the audited AES gate activity to a two-tier steady-state HotSpot model."""

import argparse
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess


TIERS = ("bottom", "upper")
TILES = 8
GRID = 64
AMBIENT_K = 318.15
TIER_LAYERS = {0: "bottom", 2: "upper"}


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def canonical_instance(name):
    return name.lstrip("\\").replace("\\[", "[").replace("\\]", "]")


def place_power(audit):
    bounds, = rows(audit / "die.tsv")
    x0, x1, y0, y1 = (int(bounds[key]) for key in ("xmin", "xmax", "ymin", "ymax"))
    scale = 1e-6 / int(bounds["dbu_per_um"])
    by_instance = {}
    for row in rows(audit / "placement.tsv"):
        name = canonical_instance(row["instance"])
        if name in by_instance:
            raise ValueError(f"Duplicate placed instance {name}")
        by_instance[name] = row
    watts = {}
    for line in (audit / "instance-power.rpt").read_text().splitlines():
        fields = line.split()
        if len(fields) != 5 or not re.fullmatch(r"[0-9.]+e[+-][0-9]+", fields[3], re.I):
            continue
        name = canonical_instance(fields[4])
        value = float(fields[3])
        if name in watts or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid power entry for {name}")
        watts[name] = value
    unknown = watts.keys() - by_instance.keys()
    missing = by_instance.keys() - watts.keys()
    missing_signal = [name for name in missing if not by_instance[name]["master"].startswith(("FILLCELL_", "TAPCELL_"))]
    if not watts or unknown or missing_signal:
        raise ValueError(f"Instance power cannot be joined to placement. Unknown {sorted(unknown)[:5]}, missing {sorted(missing_signal)[:5]}")
    tiles = {(tier, x, y): 0.0 for tier in TIERS for y in range(TILES) for x in range(TILES)}
    for name, value in watts.items():
        item = by_instance[name]
        tier = item["master"].rsplit("_", 1)[-1]
        center_x = (int(item["xmin"]) + int(item["xmax"])) / 2
        center_y = (int(item["ymin"]) + int(item["ymax"])) / 2
        x = math.floor((center_x - x0) * TILES / (x1 - x0))
        y = math.floor((center_y - y0) * TILES / (y1 - y0))
        if (tier, x, y) not in tiles:
            raise ValueError(f"Invalid tier or position for {name}")
        tiles[tier, x, y] += value
    total_row = re.search(r"^Total\s+\S+\s+\S+\s+\S+\s+(\S+)", (audit / "power.rpt").read_text(), re.M)
    if not total_row:
        raise ValueError("OpenSTA aggregate power is missing")
    total = float(total_row.group(1))
    mapped = math.fsum(tiles.values())
    if not math.isclose(mapped, math.fsum(watts.values()), rel_tol=1e-12):
        raise ValueError("Tile mapping did not conserve the per-instance power")
    # OpenSTA sums the instance rows and aggregate groups in different orders.
    # Each report uses single-precision power values.
    if not math.isfinite(total) or total <= 0 or not math.isclose(mapped, total, rel_tol=1e-5):
        raise ValueError(f"Mapped power {mapped} W differs from the aggregate OpenSTA report {total} W")
    return tiles, (x1 - x0) * scale, (y1 - y0) * scale, total, mapped, len(watts)


def hotspot_inputs(out, tiles, width, height):
    tile_width, tile_height = width / TILES, height / TILES
    labels, powers = [], []
    for tier in TIERS:
        plan = []
        for (plane, x, y), value in tiles.items():
            if plane != tier:
                continue
            label = f"{tier}_{x}_{y}"
            plan.append(f"{label} {tile_width:.15g} {tile_height:.15g} {x * tile_width:.15g} {y * tile_height:.15g}")
            labels.append(label)
            powers.append(f"{value:.15g}")
        (out / f"{tier}.flp").write_text("\n".join(plan) + "\n")
    (out / "aes.ptrace").write_text(" ".join(labels) + "\n" + " ".join(powers) + "\n")
    layers = [
        (0, "Y", "Y", "1.75e6", "0.01", "0.00015", "bottom.flp"),
        (1, "Y", "N", "4e6", "0.25", "2e-05", "bottom.flp"),
        (2, "Y", "Y", "1.75e6", "0.01", "0.00015", "upper.flp"),
        (3, "Y", "N", "4e6", "0.25", "2e-05", "upper.flp"),
    ]
    (out / "aes.lcf").write_text("\n\n".join("\n".join(map(str, layer)) for layer in layers) + "\n")


def read_peaks(path):
    layer = None
    temperatures = {name: [] for name in TIERS}
    for line in path.read_text().splitlines():
        match = re.fullmatch(r"Layer (\d+):", line)
        if match:
            layer = TIER_LAYERS.get(int(match.group(1)))
        elif layer and line.strip():
            _, value = line.split()
            temperatures[layer].append(float(value))
    for tier, values in temperatures.items():
        if len(values) != GRID * GRID or not all(map(math.isfinite, values)):
            raise ValueError(f"Invalid HotSpot grid for {tier}")
    return {tier: max(values) for tier, values in temperatures.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--hotspot", type=Path, required=True)
    parser.add_argument("--example", type=Path, required=True, help="Open3DBench HotSpot 3D_swerv_wrapper example")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    tiles, width, height, total, mapped, matched = place_power(args.audit)
    args.out.mkdir()
    hotspot_inputs(args.out, tiles, width, height)
    for name in ("test.config", "test.materials"):
        shutil.copyfile(args.example / name, args.out / name)
    with (args.out / "hotspot.log").open("w") as log:
        subprocess.run(
            [str(args.hotspot.resolve(strict=True)), "-c", "test.config", "-p", "aes.ptrace",
             "-grid_layer_file", "aes.lcf", "-materials_file", "test.materials",
             "-model_type", "grid", "-detailed_3D", "on", "-ambient", str(AMBIENT_K),
             "-grid_rows", str(GRID), "-grid_cols", str(GRID),
             "-steady_file", "blocks.steady", "-grid_steady_file", "grid.steady"],
            cwd=args.out, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300,
        )
    peaks = read_peaks(args.out / "grid.steady")
    result = {
        "scenario": "AES-128 two-vector gate-level activity, 0.87 ns clock",
        "ambient_k": AMBIENT_K,
        "model": "Open3DBench research stack and cooling assumptions",
        "die_size_m": [width, height],
        "power_input_instances": matched,
        "native_total_w": total,
        "mapped_instance_total_w": mapped,
        "mapped_minus_native_w": mapped - total,
        "tier_power_w": {tier: math.fsum(v for (plane, _, _), v in tiles.items() if plane == tier) for tier in TIERS},
        "tier_peak_k": peaks,
        "peak_k": max(peaks.values()),
    }
    (args.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
