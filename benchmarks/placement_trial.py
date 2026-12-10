"""Time placement or bond repairs and apply their full-layout judges."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .native import ToolFailure
from .trial import answer, codex_command, read_message, terminate
from .workspace import file_hash, read_json, write_json


def command(case, action):
    return [sys.executable, "-B", case.directory.parent / "evaluator/evaluate.py",
            action, "--case", case.directory]


def case_path(case, config, key):
    try:
        return Path(config[case.engine][key]).expanduser().resolve(strict=True)
    except (KeyError, OSError) as error:
        raise ValueError(f"Set {case.engine}.{key} to an existing local path") from error


def prepare_sources(case, config, out):
    archive = case_path(case, config, "archive")
    evaluator = case_path(case, config, "official")
    script = case.directory.parents[1] / "open3dbench/prepare_sources.py"
    subprocess.run([sys.executable, "-B", script, "--archive", archive,
                    "--evaluator", evaluator, "--out", out, "--group", case.engine], check=True)


def materialize_inputs(case, config, destination):
    locked = read_json(case.directory / "judge.json")["files"]
    for name in ("design.txt", "upstream.out"):
        path = destination / name
        if not path.is_file():
            source = case_path(case, config, "source_root") / case.directory.name / "question-source" / name
            shutil.copyfile(source, path)
        if file_hash(path) != locked[f"inputs/{name}"]:
            raise ValueError(f"The extracted question file differs: {name}")


def scorer(case, config):
    source = case_path(case, config, "source_root") / case.directory.name
    for name in ("design.txt", "placement.txt"):
        if not (source / name).is_file():
            raise ValueError(f"Run calibrate before grading {case.name}; missing {source / name}")
    official = case_path(case, config, "official")
    if case.engine == "placement":
        return [*command(case, "grade"), "--source", source, "--evaluator", official]
    tool = case.directory.parent / "evaluate.py"
    return [sys.executable, "-B", tool, "--case", case.directory, "--source", source, "--official", official]


def evaluate(grade, submission, out):
    log_path = out.with_suffix(".log")
    with log_path.open("x", encoding="utf-8") as log:
        result = subprocess.run([*grade, "--submission", submission, "--out", out],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=log, text=True)
    if result.returncode:
        raise ToolFailure(f"The full-layout scorer failed. See {log_path}")
    return json.loads(result.stdout)


def practice(case, config, root, submission):
    grader = scorer(case, config)
    if submission is None:
        submission = root / "baseline-submission.json"
        if case.engine == "placement":
            scenarios = read_json(case.directory / "inputs/case.json")["scenarios"]
            baseline = {"scenarios": dict.fromkeys(scenarios), "reason": "Use the supplied fallback layouts"}
        else:
            baseline = {"moves": {}}
        write_json(submission, baseline)
    return evaluate(grader, submission, root / "native")


def result_fields(case, result):
    if case.engine == "placement":
        detail = {"reason": result.get("reason"), "scenario_ranks": result.get("scenario_ranks", {})}
        for key in ("joined_wire_score", "joined_mode_scores"):
            if key in result:
                detail[key] = result[key]
        return result.get("valid", False), result.get("rank"), result.get("full_credit", False), detail
    return (result.get("legal", False), result.get("score"), result.get("full_credit", False),
            {key: result.get(key) for key in ("reason", "reference_gap", "cost_change")})


class Feedback:
    """Give a candidate one local check of up to three suggestions."""

    def __init__(self, trial):
        self.trial = trial
        self.used = False
        self.process = None

    def tick(self):
        if self.process is not None:
            code = self.process.poll()
            if code is None:
                return
            self.process = None
            response = (self.trial.grading / "feedback.log").read_text(encoding="utf-8")
            if code:
                result = {"status": "tool_error", "reason": "The local placement check could not complete"}
            else:
                result = json.loads(response)
            write_json(self.trial.receipts / "placement-check.json", result)
        if self.used:
            return
        data = read_message(self.trial.work / "placement-check.json", limit=1_048_576)
        if data is None:
            return
        self.used = True
        try:
            proposal = json.loads(data)
        except ValueError:
            write_json(self.trial.receipts / "placement-check.json",
                       {"status": "invalid", "reason": "Provide a JSON list of candidate placements"})
            return
        path = self.trial.grading / "placement-check.json"
        write_json(path, proposal)
        with (self.trial.grading / "feedback.log").open("x", encoding="utf-8") as log:
            self.process = subprocess.Popen([*command(self.trial.case, "check"), "--data", self.trial.assets,
                                             "--proposal", path],
                                            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                            start_new_session=True)


def run_layout_trial(trial, config, agent, model, effort, attempt, agent_name=None):
    trial.verify_inputs()
    grade = scorer(trial.case, config)
    prompt = (trial.assets / "PROMPT.md").read_text(encoding="utf-8")
    budget = trial.case.spec["budget_seconds"]
    prompt += f"\n总时限 {budget} 秒。请把最终答卷存到当前目录的 submission.json。\n"
    (trial.work / "task.txt").write_text(prompt, encoding="utf-8")
    run = None
    if agent == "codex":
        packages = case_path(trial.case, config, "python_packages")
        cli = config["codex"]
        local = {**config, "codex": {**cli, "tool_read_paths": [*cli.get("tool_read_paths", []), str(packages)]}}
        run = codex_command(trial, local, model, effort, prompt,
                            tool_environment={"PYTHONPATH": str(packages), "PATH": "/usr/bin:/bin"})
    feedback = Feedback(trial) if trial.case.engine == "placement" else None
    result, last, delivered, process = {}, None, None, None
    malformed = False
    start = time.monotonic()
    elapsed = 0.0
    print(f"Answer directory: {trial.work}", flush=True)
    with (trial.grading / "agent.log").open("x", encoding="utf-8") as log:
        try:
            if run:
                process = subprocess.Popen(run, cwd=trial.work, stdin=subprocess.DEVNULL,
                                            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            while (elapsed := time.monotonic() - start) < budget:
                if feedback is not None:
                    feedback.tick()
                elapsed = time.monotonic() - start
                if elapsed >= budget:
                    break
                candidate_path = trial.work / "submission.json"
                candidate = answer(candidate_path, limit=1_048_576)
                malformed = candidate is None and candidate_path.is_file()
                if candidate != last:
                    last = candidate
                    delivered = elapsed
                if process is not None and process.poll() is not None:
                    break
                if agent == "manual" and read_message(trial.work / "finish", limit=128) is not None:
                    break
                time.sleep(0.15)
        finally:
            terminate(process)
            if feedback is not None:
                terminate(feedback.process)
    trial.verify_inputs()
    if last is not None:
        submission = trial.grading / "submission.json"
        write_json(submission, last)
        try:
            result = evaluate(grade, submission, trial.grading / "native")
            valid, _, _, _ = result_fields(trial.case, result)
            status = "valid" if valid else "invalid"
            reason = result.get("reason")
        except ToolFailure as error:
            status, reason = "tool_error", str(error)
    elif malformed:
        status, reason = "invalid", "The submission could not be read as JSON"
    elif elapsed >= budget:
        status, reason = "timeout", "No final answer at the deadline"
    elif process is not None and process.returncode:
        status, reason = "tool_error", "The Agent process exited unsuccessfully"
    else:
        status, reason = "no_submission", "Agent exited without a final answer"
    _, score, full, details = result_fields(trial.case, result)
    record = {
        "case": trial.case.name, "case_version": trial.case.spec["version"],
        "model": model, "agent": "Codex" if agent == "codex" else agent_name or "Manual submission",
        "effort": effort if agent == "codex" else None, "protocol": "suite-timed-v1",
        "attempt": attempt, "mode": "bare", "status": status, "reason": reason,
        "budget_seconds": budget, "elapsed_seconds": round(min(delivered or elapsed, budget), 3),
        "score": score, "full_credit": full,
    }
    record.update({key: value for key, value in details.items() if key != "reason"})
    if feedback is not None:
        record["feedback_calls"] = int(feedback.used)
    write_json(trial.root / "result.json", record)
    return record
