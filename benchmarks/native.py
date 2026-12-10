"""Invoke each frozen case's grader without assuming an Agent vendor."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .workspace import ROOT, file_hash, read_json


class ToolFailure(RuntimeError):
    """The evaluator could not produce an authoritative score."""


def settings(path):
    return read_json(path.resolve(strict=True)) if path else {}


def aes_environment(config):
    environment = os.environ.copy()
    try:
        aes = config["aes"]
        taiwei = Path(aes["taiwei"]).expanduser().resolve(strict=True)
        orfs = Path(aes["orfs"]).expanduser().resolve(strict=True)
    except (KeyError, OSError) as error:
        raise ValueError("The AES configuration needs existing aes.taiwei and aes.orfs checkouts") from error
    environment.update(aes.get("environment", {}))
    environment.setdefault("PYTHON_EXE", sys.executable)
    return taiwei, orfs, environment


def aes_command(case, config, out, *, submission=None, baseline=False, regrade=None):
    command = [sys.executable, str(case.directory / "evaluate.py"), "--out", str(out)]
    if regrade:
        return command + ["--regrade", str(regrade.resolve(strict=True))], os.environ.copy()
    taiwei, orfs, environment = aes_environment(config)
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


def check_aes_environment(case, config):
    taiwei, orfs, environment = aes_environment(config)
    programs = {
        "OPENROAD_CTS_EXE": "openroad",
        "OPENROAD_EXE": "openroad",
        "YOSYS_EXE": "yosys",
        "VERILATOR_EXE": "verilator",
        "HOTSPOT_EXE": "hotspot",
        "PYTHON_EXE": "python3",
    }
    for variable, default in programs.items():
        program = environment.get(variable, default)
        if shutil.which(program, path=environment.get("PATH")) is None:
            raise ValueError(f"Set aes.environment.{variable} to an executable on this host. Found: {program}")
    example = environment.get("HOTSPOT_EXAMPLE")
    if not example or not Path(example).is_dir():
        raise ValueError("Set aes.environment.HOTSPOT_EXAMPLE to the pinned HotSpot example directory")
    subprocess.run(
        ["bash", case.directory / "run_to_cts.sh", "--check-inputs", taiwei, orfs],
        env=environment, check=True, timeout=15,
    )
    if shutil.which("rg", path=environment.get("PATH")) is None:
        raise ValueError("Install ripgrep (rg) and include it in the AES tool PATH")
    with TemporaryDirectory(prefix="3dic-aes-simulator-") as scratch:
        source = Path(scratch) / "check_simulator.sv"
        source.write_text("module check_simulator; initial begin #1; $finish; end endmodule\n")
        compiler_check = subprocess.run(
            [environment.get("VERILATOR_EXE", "verilator"), "--binary", "--timing",
             "--top-module", "check_simulator", "-j", "2", "-CFLAGS", "-std=c++20", source],
            cwd=scratch, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=60,
        )
        if compiler_check.returncode != 0:
            detail = "\n".join(compiler_check.stdout.splitlines()[-16:])
            raise ValueError(f"Verilator could not build a C++20 simulation. Check the compiler in the AES tool PATH.\n{detail}")


def tier_config(config, *keys):
    try:
        return {key: Path(config["tier"][key]).expanduser().resolve(strict=True) for key in keys}
    except (KeyError, OSError) as error:
        raise ValueError("Configure existing tier paths for " + ", ".join(keys)) from error


def check_tier_environment(case, config):
    tools = tier_config(config, "openroad", "yosys")
    expected = read_json(case.directory / "checkpoints/manifest.json")
    for key, switch in (("openroad", "-version"), ("yosys", "-V")):
        observed = subprocess.check_output([tools[key], switch], text=True, timeout=15)
        if expected[key] not in observed.split():
            raise ValueError(f"Expected tier.{key} {expected[key]}. Found: {observed.strip()}")
    if "calibration" in config["tier"]:
        tier_judge(case, tier_config(config, "calibration")["calibration"])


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
