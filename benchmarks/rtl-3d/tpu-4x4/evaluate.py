"""Replay and grade a portable RTL-3D case."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CHECKPOINTS = ROOT / "checkpoints"
RUNTIME = ROOT / "evaluator"
sys.path.insert(0, str(RUNTIME))
from grade import grade, legality
from read_native_checkpoint import load_checkpoint, sha256


def load(path):
    return json.loads(read_text(path))


def read_text(path):
    if path.is_file():
        return path.read_text(encoding="utf-8")
    with gzip.open(path.with_suffix(path.suffix + ".gz"), "rt", encoding="utf-8") as stream:
        return stream.read()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def manifest():
    path = CHECKPOINTS / "manifest.json"
    data = load(path)
    for name, expected in data["files"].items():
        path = CHECKPOINTS / name
        if path.is_file():
            observed = sha256(path)
        else:
            with gzip.open(path.with_suffix(path.suffix + ".gz"), "rb") as stream:
                observed = hashlib.file_digest(stream, "sha256").hexdigest()
        if observed != expected:
            raise ValueError(f"Checkpoint differs from the published case: {name}")
    return data


def case_digest():
    return sha256(CHECKPOINTS / "manifest.json")


def binding(path, switch, version):
    executable = path.resolve(strict=True)
    raw = subprocess.check_output([executable, switch], text=True)
    if version not in raw.split():
        raise ValueError(f"Expected tool version {version}; received {raw.strip()}")
    return executable


def expand(source, path):
    if isinstance(source, str):
        archive = CHECKPOINTS / source
    else:
        archive = path.with_name(path.name + ".gz")
        with archive.open("xb") as stream:
            for part in source:
                with (CHECKPOINTS / part).open("rb") as block:
                    shutil.copyfileobj(block, stream)
    try:
        with gzip.open(archive, "rb") as compressed, path.open("xb") as output:
            shutil.copyfileobj(compressed, output)
    finally:
        if not isinstance(source, str):
            archive.unlink()
    return path


def local_asset(name, directory):
    source = CHECKPOINTS / name
    if source.is_file():
        return source
    target = directory / source.name
    target.parent.mkdir(exist_ok=True)
    return expand(name + ".gz", target)


def execute(tool, directory, environment, script, log, *, python=False):
    directory.mkdir()
    optional = ["-python"] if python else ["-no_init"]
    env = environment | {"TIMING_OUT": str(directory), "TMPDIR": str(directory)}
    with (directory / log).open("x", encoding="utf-8") as stream:
        subprocess.run([tool, *optional, "-exit", RUNTIME / script], cwd=directory, env=env,
                       stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, check=True)


def native(candidate, tool, data, out, *, yosys=None, calibrated_drc=None):
    out.mkdir()
    checkpoint = data["candidates"][candidate]
    environment = {k: v for k, v in os.environ.items()
                   if not k.startswith(("TIMING_", "TPU_"))}
    for name, key in (("lefs", "lef"), ("libs", "liberty")):
        paths = [local_asset(source, out / "technology") for source in data[key]]
        (out / name).write_text("".join(f"{path}\n" for path in paths))
    layout = expand(checkpoint["def"], out / "routed.def")
    environment.update({
        "TIMING_DEF": str(layout), "TIMING_LEFS": str(out / "lefs"), "TIMING_LIBS": str(out / "libs"),
        "TIMING_TOP": data["top"], "TIMING_THREADS": "4", "TIMING_DEF_ROUTED": "1",
        "TIMING_SDC": str(CHECKPOINTS / checkpoint["constraints"]["nominal"]),
        "TIMING_RCX_RULES": str(CHECKPOINTS / data["rcx_rules"]),
        "TPU_TIMING_SCRIPT": str(RUNTIME / "open3dbench_checkpoint.tcl"),
    })
    proof = None
    if yosys is not None:
        verilog = expand(checkpoint["verilog"], out / "routed.v")
        seed = local_asset(data["seed"], out / "technology")
        command = [sys.executable, RUNTIME / "prove_transition_equivalence.py",
                   "--yosys", yosys, "--seed", seed, "--candidate", verilog,
                   "--lib", local_asset(data["logic_model"], out / "technology"),
                   "--out", out / "logic", "--top", data["top"]]
        proof = json.loads(subprocess.check_output(command, cwd=out, text=True))
    polygon_report = out / "connectivity.json"
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = [
            pool.submit(execute, tool, out / "connectivity",
                        environment | {"TPU_SIGNAL_REPORT": str(polygon_report)},
                        "check-tpu-polygon-connectivity.py", "openroad.log", python=True),
            pool.submit(execute, tool, out / "nominal", environment, "verify-signals.tcl", "native.log"),
        ]
        if calibrated_drc is None:
            checks.append(pool.submit(execute, tool, out / "geometry", environment,
                                      "verify-geometry.tcl", "geometry.log"))
        for work in checks:
            work.result()
    if calibrated_drc is None:
        markers = [line.split()[-1] for line in (out / "geometry/geometry.log").read_text().splitlines()
                   if line.startswith("TPU_NATIVE_DRC ")]
        if len(markers) != 1:
            raise ValueError("The native DRC result is missing or ambiguous")
        marker_count = int(markers[0])
    else:
        marker_count = calibrated_drc
    connectivity = load(polygon_report)
    scenarios = {"nominal": timing(out / "nominal")}
    with (out / "nominal/wire-status.tsv").open() as stream:
        wires = list(csv.DictReader(stream, delimiter="\t"))
    with (out / "nominal/bond-sites.tsv").open() as stream:
        bonds = list(csv.DictReader(stream, delimiter="\t"))
    signal_wires = [row for row in wires if int(row["pins"]) >= 2]
    if connectivity["checked"] != len(signal_wires):
        raise ValueError("The two connectivity reads disagree on signal scope")
    crosses = [row for row in signal_wires if row["upper"] == row["bottom"] == "1"]
    sites = {(site["x_dbu"], site["y_dbu"]) for site in bonds}
    connectivity.update({
        "crossing_signals": len(crosses), "bond_count": len(bonds),
        "missing_bonds": [row["net"] for row in crosses if row["bonds"] == "0"],
        "duplicate_bond_sites": len(bonds) - len(sites),
    })
    alternate = environment | {"TIMING_SPEF": str(out / "nominal/routed.spef")}
    del alternate["TIMING_RCX_RULES"]
    def measure(item):
        key, sdc = item
        execute(tool, out / key, alternate | {"TIMING_SDC": str(CHECKPOINTS / sdc)},
                "open3dbench_checkpoint.tcl", "native.log")
        return key, timing(out / key)

    additional = [(key, sdc) for key, sdc in checkpoint["constraints"].items() if key != "nominal"]
    if calibrated_drc is not None:
        # The scenarios share a read-only SPEF generated by the nominal run.
        with ThreadPoolExecutor(max_workers=len(additional) or 1) as pool:
            scenarios.update(pool.map(measure, additional))
    else:
        scenarios.update(map(measure, additional))
    result = {
        "status": "complete", "candidate": candidate, "case_digest": case_digest(),
        "source": "routed_checkpoint", "routed": scenarios["nominal"]["routed"],
        "new_drc": marker_count, "no_drc_markers": marker_count == 0,
        "geometry_source": "checkpoint_calibration" if calibrated_drc is not None else "live",
        "signal_connectivity_ok": not any(
            connectivity[key] for key in ("failures", "missing_bonds", "duplicate_bond_sites")
        ),
        "connectivity": connectivity, "scenarios": scenarios,
    }
    result.update(scenarios["nominal"])
    if proof is not None:
        result["equivalence"] = proof
    save(out / "result.json", result)
    return result


def timing(path):
    row = load_checkpoint(path)
    checks = (path / "constraint-checks.txt").read_text().splitlines()
    return row | {"constraint_checks_ok": not any(line.strip() for line in checks)}


def witnesses(assignment, paths):
    affected = []
    for path in paths:
        crossed = {net for driver, sink, net in path["driver_sink_net"]
                   if driver in assignment and sink in assignment and assignment[driver] != assignment[sink]}
        if crossed:
            affected.append((path["early_slack_ps"], path["endpoint"], crossed))
    evidence = set()
    for delay in (15, 30, 60):
        worst = sorted(affected, key=lambda row: (row[0] - len(row[2]) * delay, row[1]))[:12]
        evidence.update((ending, net) for _, ending, nets in worst for net in nets)
    return [{"endpoint": end, "net": net} for end, net in sorted(evidence)]


def scoring_table(observations, settings):
    packet = ROOT / "inputs"
    scopes = load(packet / "replay-planning-inputs/scopes.json")
    table, reference = {"scenarios": {}}, {"scenarios": {}}
    for name, scope in scopes.items():
        condition = settings.get(name, {})
        choices = load(packet / name / "candidates.json")
        paths = load(packet / name / "paths.json")
        candidates = {}
        mode = scope["native_mode"]
        for identifier, choice in choices.items():
            row = observations[identifier]
            measured = row["scenarios"][mode]
            assignment = dict(line.split() for line in read_text(packet / name / choice["assignment"]).splitlines())
            budget_ok = (max(choice["label_area_um2"]) <= scope["max_tier_area_um2"]
                         and choice["cut_nets"] <= scope["max_cut_nets"])
            candidates[identifier] = {
                "routed": measured["routed"],
                "physical_rules_ok": row["no_drc_markers"] and row["signal_connectivity_ok"],
                "logical_and_budget_ok": row["equivalence"]["equivalent"] and budget_ok
                                         and measured["constraint_checks_ok"],
                "timing": measured["timing"],
                "condition_timing": {key: value["timing"] for key, value in row["scenarios"].items()},
                "witnesses": witnesses(assignment, paths),
            }
        control = scope["reference"]
        baseline = candidates[control]
        tolerance = 0.1
        hold = scope.get("hold_requirements")
        if legality(baseline, baseline["timing"], tolerance, hold):
            raise ValueError(f"The designated control did not pass the native checks for {name}")
        eligible = {key: row for key, row in candidates.items()
                    if row["witnesses"] and not legality(row, baseline["timing"], tolerance, hold)}
        best = max(eligible, key=lambda key: eligible[key]["timing"]["setup_worst_slack_ps"])
        floor = condition.get("score_floor_candidate")
        if floor is not None and floor not in eligible:
            raise ValueError(f"The frozen scoring comparator is ineligible for {name}")
        comparator = baseline if floor is None else candidates[floor]
        keep = (floor is None and eligible[best]["timing"]["setup_worst_slack_ps"]
                <= comparator["timing"]["setup_worst_slack_ps"] + tolerance)
        if keep:
            best = control
        rule = {"reference": best, "control": control, "candidates": candidates,
                "baseline": baseline, "native_tolerance_ps": tolerance, "allow_baseline_only": keep}
        if hold:
            rule["mode_hold_floors_ps"] = hold
        if floor is not None:
            rule["score_floor_candidate"] = floor
        winner = candidates[best]
        expected = {"candidate": best, "evidence": winner["witnesses"][0]}
        if condition.get("requires_native_measurement", name in {"tight_result", "activation_window"}):
            rule["requires_native_measurement"] = True
            expected["measurement"] = {**winner["timing"], "new_drc": observations[best]["new_drc"]}
        table["scenarios"][name] = rule
        reference["scenarios"][name] = expected
    return table, reference


def calibrated_marker_count(path, candidate):
    cache = load(path)
    if cache["case_digest"] != case_digest():
        raise ValueError("The native geometry calibration is for a different checkpoint version")
    count = cache.get("native_drc", {}).get(candidate)
    if type(count) is not int or count < 0:
        raise ValueError(f"Missing calibrated native geometry result for {candidate}")
    return count


def evaluate(submission, calibration):
    calibration = load(calibration)
    if calibration["case_digest"] != case_digest():
        raise ValueError("Calibration refers to another checkpoint version")
    return grade(calibration["judge"], submission)


def main():
    global ROOT, CHECKPOINTS
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--case-root", type=Path, default=ROOT)
    commands = cli.add_subparsers(dest="command", required=True)
    calibrate = commands.add_parser("calibrate")
    calibrate.add_argument("--openroad", type=Path, required=True)
    calibrate.add_argument("--yosys", type=Path, required=True)
    calibrate.add_argument("--workers", type=int, default=2)
    calibrate.add_argument("--out", type=Path, required=True)
    probe = commands.add_parser("probe")
    probe.add_argument("candidate")
    probe.add_argument("--openroad", type=Path, required=True)
    probe.add_argument("--calibration", type=Path)
    probe.add_argument("--out", type=Path, required=True)
    score = commands.add_parser("grade")
    score.add_argument("--calibration", type=Path, required=True)
    score.add_argument("--submission", type=Path, required=True)
    args = cli.parse_args()
    ROOT = args.case_root.resolve()
    CHECKPOINTS = ROOT / "checkpoints"
    if args.command == "grade":
        result = evaluate(load(args.submission), args.calibration)
    else:
        data = manifest()
        tool = binding(args.openroad, "-version", data["openroad"])
        out = args.out.resolve()
        if args.command == "probe":
            cached = None
            if args.calibration is not None and data.get("timed_drc") == "calibration":
                cached = calibrated_marker_count(args.calibration, args.candidate)
            result = native(args.candidate, tool, data, out, calibrated_drc=cached)
        else:
            yosys = binding(args.yosys, "-V", data["yosys"])
            out.mkdir(parents=True)

            def replay(candidate):
                return candidate, native(candidate, tool, data, out / candidate, yosys=yosys)

            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                observations = dict(pool.map(replay, data["candidates"]))
            table, reference = scoring_table(observations, data.get("scoring", {}))
            result = grade(table, reference)
            if not (result["full_score"] and result["score"] == 100):
                raise ValueError("Independent native reference did not reach full credit")
            save(out / "calibration.json", {
                "case_digest": case_digest(), "judge": table,
                "native_drc": {candidate: row["new_drc"] for candidate, row in observations.items()},
            })
            save(out / "reference-submission.json", reference)
            save(out / "reference-score.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
