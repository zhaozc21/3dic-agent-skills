"""Invoke each frozen case's grader without assuming an Agent vendor."""

import json
import os
from pathlib import Path
import subprocess
import sys

from .workspace import ROOT, file_hash, read_json


class ToolFailure(RuntimeError):
    """The evaluator could not produce an authoritative score."""


def settings(path):
    return read_json(path.resolve(strict=True)) if path else {}


def aes_command(case, config, out, *, submission=None, baseline=False, regrade=None):
    command = [sys.executable, str(case.directory / "evaluate.py"), "--out", str(out)]
    environment = os.environ.copy()
    if regrade:
        return command + ["--regrade", str(regrade.resolve(strict=True))], environment
    try:
        aes = config["aes"]
        taiwei = Path(aes["taiwei"]).expanduser().resolve(strict=True)
        orfs = Path(aes["orfs"]).expanduser().resolve(strict=True)
    except (KeyError, OSError) as error:
        raise ValueError("The AES configuration needs existing aes.taiwei and aes.orfs checkouts") from error
    environment.update(aes.get("environment", {}))
    environment.setdefault("PYTHON_EXE", sys.executable)
    command += ["--taiwei", str(taiwei), "--orfs", str(orfs)]
    if baseline:
        command.append("--baseline")
    else:
        command += ["--submission", str(submission.resolve(strict=True))]
    return command, environment


def start_aes(case, config, out, **options):
    command, environment = aes_command(case, config, out, **options)
    log = out.with_suffix(".log")
    with log.open("x") as stream:
        return subprocess.Popen(command, env=environment, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)


def aes_result(out, returncode):
    receipt = out / "result.json"
    if not receipt.is_file():
        raise ToolFailure(f"Native tool did not write {receipt}. See {out.with_suffix('.log')}")
    result = read_json(receipt)
    if result.get("checks") is None:
        raise ToolFailure(f"Native route or essential verification did not finish. See {out}")
    if (returncode == 0) != result["legal"]:
        raise ToolFailure("Native grader exit status disagrees with its receipt")
    return result


def grade_aes(case, config, output, *, submission=None, baseline=False, regrade=None):
    process = start_aes(case, config, output, submission=submission, baseline=baseline, regrade=regrade)
    return aes_result(output, process.wait())


def tier_config(config, *keys):
    try:
        return {key: Path(config["tier"][key]).expanduser().resolve(strict=True) for key in keys}
    except (KeyError, OSError) as error:
        raise ValueError("Configure existing tier paths for " + ", ".join(keys)) from error


def tier_arguments(case, command):
    evaluator = ROOT / "rtl-3d/tpu-4x4/evaluate.py"
    return [sys.executable, "-B", str(evaluator), "--case-root", str(case.directory), command]


def calibrate_tier(case, config, out, workers):
    tools = tier_config(config, "openroad", "yosys")
    subprocess.run([*tier_arguments(case, "calibrate"), "--openroad", tools["openroad"], "--yosys", tools["yosys"],
                    "--workers", str(workers), "--out", out], check=True)


def tier_judge(case, calibration):
    path = case.directory / "checkpoints/manifest.json"
    result = read_json(calibration)
    if result["case_digest"] != file_hash(path):
        raise ValueError("The timing calibration is for a different checkpoint version")
    return result


def grade_tier(case, calibration, submission):
    tier_judge(case, calibration)
    output = subprocess.check_output([*tier_arguments(case, "grade"), "--calibration", calibration,
                                      "--submission", submission], text=True)
    return json.loads(output)
