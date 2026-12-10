"""Prepare, run, grade and report the 3DIC benchmark."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from .native import (
    ToolFailure, calibrate_tier, check_aes_environment, check_tier_environment,
    grade_aes, grade_tier, settings, tier_config,
)
from .placement_trial import materialize_inputs, practice as practice_layout, prepare_sources, result_fields, run_layout_trial
from .report import build
from .tier_trial import run_tier
from .trial import run_timed
from .workspace import Case, Trial, cases, write_json


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="show the case catalog")
    prepare = commands.add_parser("prepare", help="copy a case into a fresh trial directory")
    prepare.add_argument("case")
    prepare.add_argument("--out", type=Path, required=True)
    prepare.add_argument("--config", type=Path, help="also check the host's EDA configuration")
    run = commands.add_parser("run", help="time one Agent and serve native tool feedback")
    run.add_argument("case")
    run.add_argument("--agent", choices=("codex", "manual"), default="codex")
    run.add_argument("--agent-name", help="Agent name to record for a manual timed session")
    run.add_argument("--model", required=True)
    run.add_argument("--effort", default="high")
    run.add_argument("--attempt", type=int, default=1)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--config", type=Path, required=True)
    calibrate = commands.add_parser("calibrate", help="recompute the reference for a checkpoint case")
    calibrate.add_argument("case")
    calibrate.add_argument("--config", type=Path, required=True)
    calibrate.add_argument("--out", type=Path, required=True)
    calibrate.add_argument("--workers", type=int, default=2)
    grade = commands.add_parser("grade", help="grade a manual submission or verify a baseline")
    grade.add_argument("case")
    mode = grade.add_mutually_exclusive_group(required=True)
    mode.add_argument("--baseline", action="store_true")
    mode.add_argument("--submission", type=Path)
    mode.add_argument("--regrade", type=Path, help="trusted implementation from the native evaluator")
    grade.add_argument("--config", type=Path)
    grade.add_argument("--out", type=Path, required=True)
    report = commands.add_parser("report", help="build a score website and downloadable records")
    report.add_argument("--out", type=Path, required=True)
    report.add_argument("records", type=Path, nargs="*")
    args = cli.parse_args(argv)

    try:
        if args.action == "list":
            for name, spec in cases().items():
                print(f"{name}\t{spec['status']}\t{spec['budget_seconds']}s\t{spec['title']}")
            return 0
        if args.action == "report":
            print(build(args.out, args.records))
            return 0
        case = Case.load(args.case)
        config = settings(args.config)
        materialize = None
        if case.engine == "placement":
            materialize = lambda path: materialize_inputs(case, config, path)
        if args.action == "prepare":
            check = {"aes": check_aes_environment, "tier": check_tier_environment}.get(case.engine)
            if args.config is not None and check is not None:
                check(case, config)
            trial = Trial.prepare(args.out, case, materialize)
            trial.verify_inputs()
            print(trial.root)
            return 0
        if args.action == "run":
            root = args.out.resolve()
            trial = Trial(root, case) if (root / "trial.json").is_file() else Trial.prepare(root, case, materialize)
            runner = {"aes": run_timed, "tier": run_tier, "placement": run_layout_trial, "bond": run_layout_trial}[case.engine]
            record = runner(trial, config, args.agent, args.model, args.effort,
                            args.attempt, args.agent_name)
            print(json.dumps(record, ensure_ascii=False, indent=2))
            return 0 if record["status"] == "valid" else 1
        root = args.out.resolve()
        if args.action == "calibrate":
            if case.engine in ("placement", "bond"):
                prepare_sources(case, config, root)
                return 0
            if case.engine != "tier":
                raise ValueError(f"Use grade --baseline for {case.name}")
            if args.workers < 1:
                raise ValueError("Use at least one calibration worker")
            calibrate_tier(case, config, root, args.workers)
            return 0
        root.mkdir(parents=True)
        if case.engine == "tier":
            if args.submission is None:
                raise ValueError(f"Use grade --submission or calibrate for {case.name}")
            tools = tier_config(config, "calibration")
            result = grade_tier(case, tools["calibration"], args.submission.resolve(strict=True))
            detail = {"scenarios": result.get("scenarios", {}), "reason": result.get("reason")}
            valid = result["valid"]
            full = result["full_score"]
        elif case.engine in ("placement", "bond"):
            if args.regrade is not None:
                raise ValueError("Use grade --submission or grade --baseline for a placement case")
            result = practice_layout(case, config, root, args.submission)
            valid, score, full, detail = result_fields(case, result)
            result["score"] = score
        else:
            valid, full, result, detail = practice_aes(case, config, root, args)
        record = {
            "case": case.name, "case_version": case.spec["version"], "mode": "practice",
            "status": "valid" if valid else "invalid", "protocol": "suite-practice-v1",
            "score": result["score"], "full_credit": full, **detail,
        }
        write_json(root / "result.json", record)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0 if valid else 1
    except (ValueError, OSError, ToolFailure, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 2


def practice_aes(case, config, root, args):
    result = grade_aes(case, config, root / "native",
                       submission=args.submission, baseline=args.baseline, regrade=args.regrade)
    detail = {"native_seconds": result["replay_seconds"], "native_report": "native/result.json"}
    return result["legal"], result["full_credit"], result, detail


if __name__ == "__main__":
    raise SystemExit(main())
