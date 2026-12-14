"""Serve one serial tool slot during a timed RTL-3D benchmark trial."""

import subprocess
import time

from .native import grade_tier, tier_arguments, tier_config, tier_judge
from .trial import answer, codex_command, read_message, terminate
from .workspace import read_json, write_json


class TierReplay:
    def __init__(self, trial, settings):
        self.trial = trial
        self.openroad = settings["openroad"]
        self.calibration_path = settings["calibration"]
        self.calibration = tier_judge(trial.case, self.calibration_path)
        self.allowed = read_json(trial.assets / "probe-cases.json")
        self.attempted = set()
        self.current = None
        self.fault = None

    def tick(self):
        if self.current:
            name, directory, process = self.current
            code = process.poll()
            if code is None:
                return
            self.current = None
            path = directory / "result.json"
            if code != 0 or not path.is_file():
                self.fault = f"Native probe failed for {name}"
                write_json(self.trial.receipts / f"{name}.json", {"status": "tool_error", "candidate": name})
                return
            data = read_json(path)
            if data["case_digest"] != self.calibration["case_digest"]:
                self.fault = f"Native probe used a different checkpoint version for {name}"
                return
            write_json(self.trial.receipts / f"{name}.json", data)
        if len(self.attempted) >= self.trial.case.spec["max_candidate_replays"]:
            return
        for name in self.allowed:
            request = self.trial.work / f".native-request-{name}"
            if name in self.attempted or read_message(request, limit=128) is None:
                continue
            directory = self.trial.grading / name
            command = [*tier_arguments(self.trial.case, "probe"), name,
                       "--openroad", self.openroad, "--calibration", self.calibration_path, "--out", directory]
            with directory.with_suffix(".log").open("x") as log:
                process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                           start_new_session=True)
            self.current = name, directory, process
            self.attempted.add(name)
            break

    def close(self):
        if self.current:
            terminate(self.current[2])


def run_tier(trial, config, agent, model, effort, attempt, agent_name=None):
    trial.verify_inputs()
    tools = tier_config(config, "openroad", "calibration")
    replays = TierReplay(trial, tools)
    prompt = (trial.assets / "PROMPT.md").read_text(encoding="utf-8")
    budget = trial.case.spec["budget_seconds"]
    prompt += f"\n总时间为 {budget} 秒。把最终的 submission.json 写在当前目录。\n"
    (trial.work / "task.txt").write_text(prompt, encoding="utf-8")
    command = codex_command(trial, config, model, effort, prompt) if agent == "codex" else None
    print(f"Answer directory: {trial.work}", flush=True)
    last = None
    malformed = False
    submitted_at = None
    process = None
    start = time.monotonic()
    with (trial.grading / "agent.log").open("x") as log:
        try:
            if command:
                process = subprocess.Popen(command, cwd=trial.work, stdin=subprocess.DEVNULL,
                                           stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            while (elapsed := time.monotonic() - start) < budget:
                replays.tick()
                if replays.fault:
                    break
                elapsed = time.monotonic() - start
                if elapsed >= budget:
                    break
                path = trial.work / "submission.json"
                current = answer(path)
                malformed = current is None and path.is_file()
                if current != last:
                    last = current
                    submitted_at = elapsed if last is not None else None
                if process is not None and process.poll() is not None:
                    break
                if agent == "manual" and read_message(trial.work / "finish", limit=128) is not None:
                    break
                time.sleep(0.15)
        finally:
            terminate(process)
            replays.close()
    trial.verify_inputs()
    if replays.fault:
        status, reason = "tool_error", replays.fault
    elif last is None and malformed:
        status, reason = "invalid", "The submission could not be read as JSON"
    elif last is None and elapsed >= budget:
        status, reason = "timeout", "No final answer at the deadline"
    elif last is None:
        status, reason = "no_submission", "Agent exited without a final answer"
    else:
        status, reason = "invalid", None
    result = {}
    if last is not None and not replays.fault:
        submission = trial.grading / "submission.json"
        write_json(submission, last)
        result = grade_tier(trial.case, tools["calibration"], submission)
        status = "valid" if result["valid"] else "invalid"
        reason = result.get("reason")
    record = {
        "case": trial.case.name, "case_version": trial.case.spec["version"],
        "model": model, "agent": "Codex" if agent == "codex" else agent_name or "Manual submission",
        "effort": effort if agent == "codex" else None, "protocol": "suite-timed-v1",
        "attempt": attempt, "mode": "bare", "status": status, "reason": reason,
        "budget_seconds": budget, "elapsed_seconds": round(min(submitted_at or elapsed, budget), 3),
        "score": result.get("score"), "full_credit": result.get("full_score", False),
        "scenarios": result.get("scenarios", {}), "native_replays": sorted(replays.attempted),
        "native_replay_count": len(replays.attempted),
    }
    write_json(trial.root / "result.json", record)
    return record
