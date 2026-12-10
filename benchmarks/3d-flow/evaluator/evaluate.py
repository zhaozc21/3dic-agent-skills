"""Grade a frozen 3D-Flow portfolio against the complete ICCAD design."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "open3dbench"))

from check_coordinates import assess_coordinates
from native_source import decode_native
from proposal import rank
import joined
import source_layout


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class InvalidSubmission(ValueError):
    """A final response does not satisfy the candidate format."""


def read_packet(case_dir):
    return load(case_dir / "inputs/case.json")


def conflicting_tiers(scenarios, layouts):
    partitions = {}
    conflicts = set()
    for label, item in scenarios.items():
        instance_ids = item["native_source"]["cell_ids"]
        for name, (tier, _, _) in layouts[label].items():
            instance = instance_ids[name]
            if partitions.setdefault(instance, tier) != tier:
                conflicts.add(instance)
    return sorted(conflicts)


def conflicting_coordinates(scenarios, layouts):
    positions = {}
    conflicts = set()
    for label, item in scenarios.items():
        instance_ids = item["native_source"]["cell_ids"]
        for name, position in layouts[label].items():
            instance = instance_ids[name]
            origin = tuple(item["cells"][name]["start"])
            if positions.setdefault((instance, origin), tuple(position)) != tuple(position):
                conflicts.add(instance)
    return sorted(conflicts)


def restore(source_files, item):
    native = item["native_source"]
    paths = {key: str(source_files / native[key]) for key in ("design", "placement")}
    return decode_native({**item, "native_source": {**native, **paths}})


def measure_coordinates(case, moves):
    result = assess_coordinates(case, moves)
    limit = case.get("maximum_cell_move")
    if result.get("legal") and limit is not None and result["max_move"] > limit:
        return {**result, "legal": False, "reason": f"Moved a cell farther than the {limit}-unit limit"}
    return result


def local_check(case_dir, source_files, proposal):
    attempts = load(proposal)
    if not isinstance(attempts, list) or not 1 <= len(attempts) <= 3:
        raise InvalidSubmission("Provide one to three candidate placements")
    packet = read_packet(case_dir)
    cases = {name: restore(source_files, item) for name, item in packet["scenarios"].items()}
    results = []
    for attempt in attempts:
        if not isinstance(attempt, dict) or not attempt.keys() <= cases.keys():
            raise InvalidSubmission("Use the scenario names from the question")
        scores, layouts = {}, {}
        for label, case in cases.items():
            moves = attempt.get(label)
            if moves is not None and (not isinstance(moves, dict) or moves.keys() != case["cells"].keys()
                                      or not all(coordinate(row) for row in moves.values())):
                raise InvalidSubmission(f"Provide complete [die, x, y] coordinates for {label}")
            layouts[label] = case["fallback_positions"] if moves is None else moves
            scores[label] = measure_coordinates(case, layouts[label])
        if packet.get("shared_tiers"):
            conflicts = conflicting_tiers(packet["scenarios"], layouts)
            scores["shared_tiers"] = {"legal": not conflicts, "conflicts": conflicts}
        if packet.get("shared_coordinates"):
            conflicts = conflicting_coordinates(packet["scenarios"], layouts)
            scores["shared_coordinates"] = {"legal": not conflicts, "conflicts": conflicts}
        if packet.get("joined_layout"):
            try:
                joined.locations(packet["scenarios"], layouts)
            except joined.JoinedConflict as error:
                scores["joined_layout"] = {"legal": False, "reason": str(error)}
            else:
                scores["joined_layout"] = {"legal": True}
        results.append(scores)
    return results


def coordinate(row):
    return (isinstance(row, list) and len(row) == 3 and row[0] in ("T", "B")
            and type(row[1]) is int and type(row[2]) is int)


def grade(case_dir, source, evaluator, submission, out):
    judge = load(case_dir / "judge.json")
    source_files = source / "question-source"
    if not source_files.is_dir():
        source_files = case_dir / "inputs"
    verify = {
        **{(source_files / Path(key).name if Path(key).name in ("design.txt", "upstream.out")
            else case_dir / key): sha for key, sha in judge["files"].items()},
        source / "design.txt": judge["source"]["input_sha256"],
        source / "placement.txt": judge["source"]["placement_sha256"],
        evaluator: judge["source"]["evaluator_sha256"],
    }
    for path, expected in verify.items():
        if source_layout.sha(path) != expected:
            raise ValueError(f"Source differs: {path.name}")
    source_layout.OFFICIAL = evaluator
    design = source_layout.Design(source / "design.txt", source / "placement.txt")
    packet = read_packet(case_dir)
    task = packet["scenarios"]
    try:
        answer = load(submission)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise InvalidSubmission("Provide a UTF-8 JSON submission") from exc
    if (not isinstance(answer, dict) or set(answer) != {"scenarios", "reason"}
            or not isinstance(answer["reason"], str)
            or not isinstance(answer["scenarios"], dict)
            or answer["scenarios"].keys() != task.keys()):
        raise InvalidSubmission("Provide every scenario and a reason string")

    layouts = {}
    for label, item in task.items():
        proposal = answer["scenarios"][label]
        if proposal is None:
            moves = item["fallback_positions"]
        else:
            if not isinstance(proposal, dict) or proposal.keys() != item["cells"].keys():
                raise InvalidSubmission(f"Provide complete positions for {label}")
            moves = {}
            for name, row in proposal.items():
                if (not isinstance(row, dict) or set(row) != {"die", "x", "y"} or row["die"] not in ("T", "B")
                        or type(row["x"]) is not int or type(row["y"]) is not int):
                    raise InvalidSubmission(f"Invalid coordinates for {label}/{name}")
                moves[name] = [row["die"], row["x"], row["y"]]
        layouts[label] = moves
    if packet.get("shared_tiers"):
        conflicts = conflicting_tiers(task, layouts)
        if conflicts:
            raise InvalidSubmission(f"An original instance changes tier between scenarios: {conflicts[0]}")
    if packet.get("shared_coordinates"):
        conflicts = conflicting_coordinates(task, layouts)
        if conflicts:
            raise InvalidSubmission(f"An instance with the same starting placement has inconsistent coordinates: {conflicts[0]}")
    merged = None
    if packet.get("joined_layout"):
        try:
            merged = joined.locations(task, layouts)
        except joined.JoinedConflict as error:
            raise InvalidSubmission(str(error)) from None

    out.mkdir(parents=True)
    scored, failures, local_results = {}, {}, {}
    for label, item in task.items():
        native = item["native_source"]
        affected = set().union(*(design.incident[name] for name in native["cell_ids"].values()))
        if affected != set(native["net_ids"].values()):
            raise ValueError(f"Native affected nets differ for {label}")
        case = restore(source_files, item)
        score = measure_coordinates(case, layouts[label])
        local_results[label] = score
        measured_rank = rank(score)
        if len(measured_rank) == 4 and packet.get("score_order") == "wire_cost_first":
            legal, max_move, total_move, wire = measured_rank
            measured_rank = legal, wire, max_move, total_move
        scenario = judge["scenarios"][label]
        scored[label] = measured_rank
        if measured_rank == (1,):
            failures[label] = score.get("reason") or "Placement or wire-cost limit failed"
            continue
        native = item["native_source"]
        mode_scores = dict(score.get("terminal_mode_results", {}))
        mode_scores["primary"] = score
        for mode, mode_score in mode_scores.items():
            location = out / label / mode
            location.mkdir(parents=True)
            layout = location / "final-placement.out"
            positions = {native["cell_ids"][name]: pos for name, pos in mode_score["placements"].items()}
            terminals = {native["net_ids"][name]: pos for name, pos in mode_score["terminals"].items()}
            design.write(layout, positions, set(native["net_ids"].values()), terminals)
            measured = source_layout.native_score(design.source, layout, location / "official.log")
            if measured - scenario["comparison_official_score"] != mode_score["cost_delta"]:
                raise ValueError(f"Native cost mismatch for {label}/{mode}")
    valid = all(value < (1,) for value in scored.values())
    result = [0, *(sum(v) for v in zip(*(row[1:] for row in scored.values())))] if valid else [1]
    joined_score, joined_mode_scores = None, None
    if valid and merged is not None:
        try:
            modes = packet.get("whole_layout_modes")
            if modes:
                joined_mode_scores = joined.grade_modes(design, task, merged, local_results, modes, out / "joined")
                joined_score = max(joined_mode_scores.values())
            else:
                joined_score = joined.grade(design, task, merged, local_results, out / "joined")
        except joined.JoinedConflict as error:
            raise InvalidSubmission(str(error)) from None
        result[1] = joined_score - judge["source"]["upstream_official_score"]
    if packet.get("shared_tiers"):
        full_credit = valid and result <= judge["reference_rank"]
    else:
        full_credit = valid and all(score <= tuple(judge["scenarios"][label]["reference_rank"])
                                    for label, score in scored.items())
    artifact = {"valid": valid, "rank": result, "full_credit": full_credit, "scenario_ranks": scored}
    if failures:
        scenario, reason = next(iter(failures.items()))
        artifact["reason"] = f"{scenario} — {reason}"
    if joined_score is not None:
        artifact["joined_wire_score"] = joined_score
    if joined_mode_scores is not None:
        artifact["joined_mode_scores"] = joined_mode_scores
    (out / "grade.json").write_text(json.dumps(artifact, indent=2) + "\n")
    return artifact


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    judge = actions.add_parser("grade")
    for option in ("case", "source", "evaluator", "submission", "out"):
        judge.add_argument("--" + option, type=Path, required=True)
    check = actions.add_parser("check")
    check.add_argument("--case", type=Path, required=True)
    check.add_argument("--data", type=Path)
    check.add_argument("--proposal", type=Path, required=True)
    args = cli.parse_args()
    try:
        if args.action == "check":
            source = args.data or args.case / "inputs"
            result = {"status": "complete",
                      "attempts": local_check(args.case.resolve(), source.resolve(), args.proposal.resolve())}
        else:
            result = grade(args.case.resolve(), args.source.resolve(), args.evaluator.resolve(),
                           args.submission.resolve(), args.out.resolve())
    except InvalidSubmission as exc:
        result = {"status": "invalid", "valid": False, "rank": [1], "full_credit": False, "reason": str(exc)}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
