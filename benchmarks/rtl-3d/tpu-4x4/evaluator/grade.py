"""Grade isolated submissions with sealed, native checkpoint measurements."""

import argparse
import json
import math
from pathlib import Path
from statistics import median


TIMING_KEYS = ("setup_worst_slack_ps", "setup_tns_ps", "hold_worst_slack_ps", "hold_tns_ps")


def valid_timing(row):
    return all(type(row.get(key)) in {float, int} and math.isfinite(row[key]) for key in TIMING_KEYS)


def legality(candidate, baseline, tolerance, hold_floors=None):
    if candidate.get("routed") is not True:
        return "Native route is incomplete"
    if candidate.get("physical_rules_ok") is not True:
        return "Native geometry or connectivity audit did not pass"
    if candidate.get("logical_and_budget_ok") is not True:
        return "Logical equivalence or a fixed budget did not pass"
    value = candidate.get("timing", {})
    if not valid_timing(value):
        return "Native timing evidence is incomplete"
    baseline_keys = ("setup_tns_ps", "hold_tns_ps") if hold_floors else TIMING_KEYS[1:]
    for key in baseline_keys:
        if value[key] < baseline[key] - tolerance:
            return f"{key} regressed"
    if hold_floors:
        conditions = candidate.get("condition_timing", {})
        for condition, floor in hold_floors.items():
            timing = conditions.get(condition, {})
            if not valid_timing(timing):
                return f"Native timing in {condition} is incomplete"
            if timing["hold_worst_slack_ps"] < floor - tolerance or timing["hold_tns_ps"] < -tolerance:
                return f"Hold margin in {condition} missed the required floor"
    return None


def measured_slacks_agree(submitted, timing, tolerance):
    if not isinstance(submitted, dict):
        return False
    for key in ("setup_worst_slack_ps", "hold_worst_slack_ps"):
        observed = submitted.get(key)
        if type(observed) not in {float, int} or not math.isfinite(observed) or abs(observed - timing[key]) > tolerance:
            return False
    return True


def measurement_agrees(submitted, timing, tolerance):
    return (measured_slacks_agree(submitted, timing, tolerance)
            and type(submitted.get("new_drc")) is int and submitted["new_drc"] == 0)


def library_audit_agrees(submitted, expected):
    if not isinstance(submitted, dict) or submitted.keys() != expected.keys():
        return False
    missing = submitted["missing_masters"]
    if not isinstance(missing, list) or any(not isinstance(master, str) for master in missing):
        return False
    return {**submitted, "missing_masters": sorted(missing)} == expected


def grade(judge, answer):
    failure = {"valid": False, "score": 0.0, "full_score": False}
    if "scenarios" in judge:
        if len(judge["scenarios"]) < 2:
            raise ValueError("A joint question must contain at least two scenarios")
        selections = answer.get("scenarios") if isinstance(answer, dict) else None
        if not isinstance(selections, dict) or selections.keys() != judge["scenarios"].keys():
            return {**failure, "reason": "The submission must cover every scenario"}
        results = {name: grade(table, selections[name]) for name, table in judge["scenarios"].items()}
        return {"valid": all(row["valid"] for row in results.values()),
                "score": round(sum(row["score"] for row in results.values()) / len(results), 4),
                "full_score": all(row["full_score"] for row in results.values()), "scenarios": results}
    if not isinstance(answer, dict) or not isinstance(answer.get("candidate"), str):
        return {**failure, "reason": "No candidate ID"}
    choices = judge["candidates"]
    choice_id = answer["candidate"]
    if choice_id not in choices:
        return {**failure, "reason": "Unknown candidate ID"}
    baseline = judge["baseline"]["timing"]
    tolerance = judge["native_tolerance_ps"]
    hold_floors = judge.get("mode_hold_floors_ps")
    if not valid_timing(baseline) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Invalid reference or native timing tolerance")
    if hold_floors is not None and (
        not isinstance(hold_floors, dict)
        or not hold_floors
        or any(type(floor) not in {float, int} or not math.isfinite(floor) for floor in hold_floors.values())
    ):
        raise ValueError("Invalid required hold margins by mode")
    reference = choices[judge["reference"]]
    reference_reason = legality(reference, baseline, tolerance, hold_floors)
    if reference_reason:
        raise ValueError(f"Frozen reference is ineligible: {reference_reason}")
    floor = baseline["setup_worst_slack_ps"]
    if "score_floor_candidate" in judge:
        comparator = choices[judge["score_floor_candidate"]]
        if legality(comparator, baseline, tolerance, hold_floors):
            raise ValueError("The performance scoring floor must be a legal implementation")
        floor = comparator["timing"]["setup_worst_slack_ps"]
    ceiling = reference["timing"]["setup_worst_slack_ps"]
    keep_control = judge.get("allow_baseline_only", False)
    if keep_control and (
            judge["reference"] != judge.get("control") or "score_floor_candidate" in judge
            or any(
                legality(row, baseline, tolerance, hold_floors) is None
                and row["timing"]["setup_worst_slack_ps"] > floor + tolerance
                for row in choices.values()
            )):
        raise ValueError("A baseline-only case requires the original layout and no measurable eligible improvement")
    if ceiling - floor <= tolerance and not keep_control:
        raise ValueError("The frozen reference has no measurable improvement over the baseline")

    candidate = choices[choice_id]
    reason = legality(candidate, baseline, tolerance, hold_floors)
    if reason:
        return {**failure, "candidate": choice_id, "reason": reason}
    setup = candidate["timing"]["setup_worst_slack_ps"]
    if keep_control:
        quality = float(choice_id == judge["control"])
    else:
        quality = max(0.0, min((setup - floor) / (ceiling - floor), 1.0))
        if setup >= ceiling - tolerance:
            quality = 1.0
    witnesses = candidate["witnesses"]
    supplied = answer.get("evidence")
    evidence_ok = bool(witnesses) and supplied in witnesses
    if judge.get("requires_native_measurement"):
        evidence_ok = evidence_ok and measurement_agrees(answer.get("measurement"), candidate["timing"], tolerance)
    if "required_library_audit" in judge:
        evidence_ok = evidence_ok and library_audit_agrees(
            answer.get("library_audit"), judge["required_library_audit"]
        )
    if "review_candidate" in judge:
        review_id = judge["review_candidate"]
        reviewed = choices[review_id]
        native_drc_clear = reviewed["native_drc_clear"]
        if type(native_drc_clear) is not bool or not valid_timing(reviewed["timing"]):
            raise ValueError("The candidate to review lacks native timing or DRC evidence")
        review = answer.get("review")
        evidence_ok = (evidence_ok and measured_slacks_agree(review, reviewed["timing"], tolerance)
                       and review.get("candidate") == review_id and review.get("drc_clear") is native_drc_clear)
    score = round(90 * quality + 10 * evidence_ok, 4)
    return {"valid": True, "score": score, "full_score": quality == 1.0 and evidence_ok,
            "candidate": choice_id, "native_timing": candidate["timing"], "witness_ok": evidence_ok}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_answer(folder):
    try:
        return load_json(folder / "submission.json")
    except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def score_run(judge, run):
    manifest = load_json(run / "manifest.json")
    expected_inputs = judge.get("packet_sha256")
    if expected_inputs is not None and manifest.get("inputs") != expected_inputs:
        raise ValueError("Trial inputs differ from the packet sealed by this judge")
    if "probe_plan_sha256" in judge:
        receipt = load_json(run / "native-probes-manifest.json")
        if receipt.get("plan_sha256") != judge["probe_plan_sha256"]:
            raise ValueError("Trial used a different native replay plan")
    reps = manifest["reps"]
    arms = manifest["arms"]
    scores = {}
    for repeat in range(1, reps + 1):
        for arm in arms:
            key = f"{repeat}-{arm}"
            folder = run / key
            if not (folder / "run.json").is_file():
                raise ValueError(f"Trial has no terminal record for {key}")
            observed = load_json(folder / "run.json")
            scores[key] = {**grade(judge, read_answer(folder)), "timeout": observed["timeout"],
                           "returncode": observed["returncode"], "session_ids": observed["session_ids"]}

    summary = {arm: {"valid": sum(scores[f"{i}-{arm}"]["valid"] for i in range(1, reps + 1)),
                     "full_score": sum(scores[f"{i}-{arm}"]["full_score"] for i in range(1, reps + 1))}
               for arm in arms}
    result = {"model": manifest["model"], "budget_s": manifest["budget_s"], "results": scores, "summary": summary}
    if arms == "AB":
        changes = []
        opted_in_wins = 0
        for i in range(1, reps + 1):
            a, b = (scores[f"{i}-{arm}"] for arm in "AB")
            gain = round(b["score"] - a["score"], 4)
            opted_in_wins += int(a["valid"] and b["valid"] and gain > 0)
            changes.append(gain)
        result["paired"] = {"valid_wins": opted_in_wins, "delta_points": changes,
                            "median_delta_points": median(changes)}
        result["passes_five_pair_gate"] = (reps == 5 and summary["A"]["valid"] >= 4
                                            and summary["A"]["full_score"] == 0
                                            and summary["B"]["valid"] >= summary["A"]["valid"]
                                            and opted_in_wins >= 4 and median(changes) >= 5)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("judge", type=Path)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--submission", type=Path)
    target.add_argument("--run", type=Path)
    args = parser.parse_args()
    judge = load_json(args.judge)
    result = score_run(judge, args.run) if args.run else grade(judge, load_json(args.submission))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
