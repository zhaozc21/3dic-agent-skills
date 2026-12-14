"""Time an AES trial and serve native replay receipts to a candidate."""

import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import time

from .native import ToolFailure, aes_command, aes_result, start_aes
from .workspace import file_hash, read_json, write_json


def read_message(path, limit=16384):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        data = stream.read(limit + 1)
    if len(data) <= limit:
        try:
            return data.decode()
        except UnicodeDecodeError:
            return None
    return None


def answer(path, limit=16384):
    data = read_message(path, limit)
    if data is None:
        return None
    try:
        result = json.loads(data)
    except ValueError:
        return None
    return result if isinstance(result, dict) else None


def terminate(process):
    if process is None or process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def codex_command(trial, config, model, effort, prompt, *, tool_environment=None):
    try:
        cli = config["codex"]
        launcher = Path(cli["launcher"]).expanduser().resolve(strict=True)
        binary = Path(cli["binary"]).expanduser().resolve(strict=True)
        with binary.open("rb") as stream:
            if stream.read(4) != b"\x7fELF" or not os.access(binary, os.X_OK):
                raise ValueError("codex.binary must identify the actual executable rather than its launcher")
    except (KeyError, OSError) as error:
        raise ValueError("Configure codex.launcher and codex.binary before starting a Codex trial") from error
    allowed = {
        ":minimal": "read", "/usr/bin": "read", str(binary): "read",
        str(trial.assets): "read", str(trial.receipts): "read",
        str(trial.grading): "deny", str(trial.work): "write",
    }
    for directory in cli.get("tool_read_paths", []):
        allowed[str(Path(directory).expanduser().resolve(strict=True))] = "read"
    shell_env = {"TMP": str(trial.work), "TMPDIR": str(trial.work), "TEMP": str(trial.work)}
    shell_env.update(tool_environment or {})
    permissions = ", ".join(f"{json.dumps(path)}={json.dumps(access)}" for path, access in allowed.items())
    return [
        str(launcher), "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "--json",
        "--enable", "skip_host_skill_discovery", "--disable", "skill_search", "--disable", "multi_agent",
        "--model", model, "--cd", str(trial.work),
        "-c", 'default_permissions="benchmark"',
        "-c", "permissions.benchmark.filesystem={" + permissions + "}",
        "-c", "permissions.benchmark.network.enabled=false",
        "-c", 'web_search="disabled"', "-c", 'approval_policy="never"',
        "-c", "apps._default.enabled=false", "-c", 'shell_environment_policy.inherit="none"',
        "-c", "model_reasoning_effort=" + json.dumps(effort),
        *[item for name, value in shell_env.items()
          for item in ("-c", f"shell_environment_policy.set.{name}=" + json.dumps(value))],
        "--", prompt,
    ]


def aes_prompt(trial, digest_path):
    task = (trial.assets / "task.md").read_text()
    budget = trial.case.spec["budget_seconds"]
    replays = trial.case.spec["max_candidate_replays"]
    return task + f"""
Read the files in ../inputs. Work in this directory for all writes.
First run sha256sum {digest_path} and write its hash alone to input-sha256.txt.
The baseline starts after this input-access check. Receipts appear in ../receipts.
The wall clock is {budget} seconds. You may request up to {replays} sequential candidate replays.
To request a replay, write your four choices as JSON to candidate-1.txt or candidate-2.txt.
The evaluator accepts each request file once. See the matching receipt before submitting.
Finish by writing submission.json with {{"candidate":"the ID in a completed legal receipt"}}.
"""


class AesTrial:
    def __init__(self, trial, config):
        self.trial = trial
        self.config = config
        self.choices = read_json(trial.assets / "choices.json")
        self.digest = file_hash(trial.assets / "cases.tsv")
        self.pending = None
        self.receipts = {}
        self.requests = set()
        self.started_baseline = False
        self.fault = None

    def request(self):
        for index in range(1, self.trial.case.spec["max_candidate_replays"] + 1):
            request = f"candidate-{index}"
            if request in self.requests:
                continue
            proposal = answer(self.trial.work / (request + ".txt"))
            if proposal is None or set(proposal) != {"partition", "bottom", "upper", "contacts"}:
                continue
            if not all(isinstance(value, str) for value in proposal.values()):
                continue
            partition = self.choices.get(proposal["partition"])
            if partition and all(proposal[key] in partition[key] for key in ("bottom", "upper", "contacts")):
                self.requests.add(request)
                return request, proposal
        return None

    def tick(self):
        if self.pending is not None:
            process, directory, identifier = self.pending
            returncode = process.poll()
            if returncode is None:
                return
            self.pending = None
            try:
                receipt = aes_result(directory, returncode)
            except ToolFailure as error:
                self.fault = str(error)
                write_json(self.trial.receipts / f"{identifier}.json", {"status": "tool_error"})
                return
            write_json(self.trial.receipts / f"{identifier}.json", receipt)
            if receipt["legal"]:
                self.receipts[receipt["candidate"]] = receipt
            elif identifier == "baseline":
                self.fault = "The baseline did not pass the native checks"

        if self.fault:
            return
        if not self.started_baseline:
            checksum = read_message(self.trial.work / "input-sha256.txt", limit=128)
            if checksum is not None and checksum.strip() == self.digest:
                self.started_baseline = True
                self.start("baseline", baseline=True)
        elif request := self.request():
            identifier, proposal = request
            submitted = self.trial.grading / f"{identifier}-input.json"
            write_json(submitted, proposal)
            self.start(identifier, submission=submitted)

    def start(self, identifier, **options):
        directory = self.trial.grading / identifier
        self.pending = (start_aes(self.trial.case, self.config, directory, **options), directory, identifier)

    def close(self):
        if self.pending:
            terminate(self.pending[0])


def run_timed(trial, config, agent, model, effort, attempt, agent_name=None):
    if trial.case.engine != "aes":
        raise ValueError(f"Timed evaluation for {trial.case.name} is still being qualified")
    trial.verify_inputs()
    native = AesTrial(trial, config)
    aes_command(trial.case, config, trial.grading / "baseline", baseline=True)
    prompt = aes_prompt(trial, "../inputs/cases.tsv")
    command = codex_command(trial, config, model, effort, prompt) if agent == "codex" else None
    prompt_path = trial.work / "task.txt"
    with prompt_path.open("x", encoding="utf-8") as stream:
        stream.write(prompt)
    print(f"Answer directory: {trial.work}", flush=True)
    budget = trial.case.spec["budget_seconds"]
    start = time.monotonic()
    selected = None
    read_elapsed = None
    parsed_submission = None
    malformed = False
    model_process = None
    expired = False
    with (trial.grading / "agent.log").open("x") as log:
        try:
            if command:
                model_process = subprocess.Popen(command, cwd=trial.work, stdin=subprocess.DEVNULL,
                                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            while time.monotonic() - start < budget:
                native.tick()
                if native.fault:
                    break
                elapsed = time.monotonic() - start
                if elapsed >= budget:
                    expired = True
                    break
                path = trial.work / "submission.json"
                submission = answer(path)
                proposed = None
                if submission is not None and isinstance(submission.get("candidate"), str):
                    proposed = submission["candidate"]
                malformed = proposed is None and path.is_file()
                receipt = native.receipts.get(proposed)
                if proposed != parsed_submission or receipt is not selected:
                    parsed_submission = proposed
                    selected = receipt
                    read_elapsed = elapsed if receipt is not None else None
                if agent == "manual" and read_message(trial.work / "finish", limit=128) is not None:
                    break
                if model_process is not None and model_process.poll() is not None and native.pending is None:
                    break
                time.sleep(0.15)
            else:
                expired = True
        finally:
            terminate(model_process)
            native.close()
    trial.verify_inputs()

    if native.fault:
        status, reason = "tool_error", native.fault
    elif selected:
        status, reason = "valid", None
    elif parsed_submission is not None:
        status, reason = "invalid", "No matching native replay finished and passed before the deadline"
    elif malformed:
        status, reason = "invalid", "The submission does not specify a candidate"
    elif expired:
        status, reason = "timeout", "No final answer at the deadline"
    else:
        status, reason = "no_submission", "Agent exited without a final answer"
    if status != "valid":
        selected = {}
    record = {
        "case": trial.case.name, "case_version": trial.case.spec["version"],
        "model": model, "agent": "Codex" if agent == "codex" else agent_name or "Manual submission",
        "effort": effort if agent == "codex" else None, "protocol": "suite-timed-v1",
        "attempt": attempt, "mode": "bare",
        "status": status, "reason": reason, "budget_seconds": budget,
        "elapsed_seconds": round(read_elapsed if status == "valid" else min(time.monotonic() - start, budget), 3),
        "score": selected.get("score"), "full_credit": selected.get("full_credit", False),
        "candidate": selected.get("candidate"),
        "native_replay_count": len(native.requests),
    }
    write_json(trial.root / "result.json", record)
    return record
