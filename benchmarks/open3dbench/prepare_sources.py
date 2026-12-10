"""Reconstruct the Ariane and SweRV source designs from released archives."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

from prepare_native_source import write_source_files
from source_layout import Design


PACKAGE = Path(__file__).resolve().parents[1] / "3d-flow"
ARCHIVE_SHA = "b7409bf46c99e7a2ad5cdf9ed807c1ade5a787d6ce33865b15fbc3fd7129ad9b"
EVALUATOR_SHA = "4f2906e3db1f4ace6f5b760938d960a1c5e639fd6924017286288fd2a97331ac"
SOURCES = {
    "ariane": {
        "design": ("converted_input/default/ariane133.input",
                   "27f9cde87611108a21fb7e87f41033b385a2101c1835b795b849180cffeead7c"),
        "placement": ("iccad2023/tcad25/output/default/ariane133.txt",
                      "ec3922ca528610a0194e903d44fed95d0577571531286606bc88ae651d544d6e"),
        "baseline": 260910329,
    },
    "swerv": {
        "design": ("converted_input/default/swerv_wrapper.input",
                   "ed4346aa2d0b27b69e0f87e2b265601e41680b9fb3ca28f219ce8f23c4b0745e"),
        "placement": ("iccad2023/tcad25/output/default/swerv_wrapper.txt",
                      "9ec426b9cfcfc43ccbde9fd0a61576f6057b9695ea44c74142bbb8b3f18c3bdd"),
        "baseline": 209953857,
    },
    "bp": {
        "design": ("converted_input/default/bp.input",
                   "57a9886441479fe132326af5af12f42da19f446443b2ac1b8472b76d31a3e32b"),
        "placement": ("iccad2023/tcad25/output/default/bp.txt",
                      "a57f1f6b0e798460c31f25695f718554cdca2729fc99ce281a050f705e22a29a"),
        "baseline": 353277589,
    },
}
SCORE = re.compile(r"Total score for this design is (\d+)")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def extract(archive, output, selected):
    paths = {}
    for design, files in selected.items():
        folder = output / design
        folder.mkdir()
        for role in ("design", "placement"):
            source, sha = files[role]
            paths[source] = (folder / (role + ".txt"), sha)
    pending = set(paths)
    with tarfile.open(archive, "r|gz") as released:
        for member in released:
            match = next((key for key in pending if member.name.endswith("/" + key)), None)
            if match is None:
                continue
            if not member.isfile():
                raise ValueError(f"Expected a design data file at {member.name}")
            path, expected = paths[match]
            with released.extractfile(member) as source, path.open("xb") as dest:
                shutil.copyfileobj(source, dest)
            if digest(path) != expected:
                raise ValueError(f"Source hash differs: {member.name}")
            pending.remove(match)
            if not pending:
                break
    if pending:
        raise ValueError(f"The released archive lacks {sorted(pending)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--evaluator", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--group", choices=("placement", "bond"), default="placement")
    args = parser.parse_args()
    tool = args.evaluator.resolve(strict=True)
    if digest(args.archive) != ARCHIVE_SHA or digest(tool) != EVALUATOR_SHA:
        raise ValueError("The source archive or official evaluator differs from the frozen copy")
    output = args.out.resolve()
    output.mkdir(parents=True)
    if args.group == "placement":
        names = tuple(name for name in ("ariane", "swerv")
                      if (PACKAGE / name / "judge.json").is_file())
        if not names:
            raise ValueError("No placement benchmark packages are installed")
    else:
        names = ("swerv", "bp")
    selected = {name: SOURCES[name] for name in names}
    extract(args.archive, output, selected)
    checks = {}
    for name, sources in selected.items():
        folder = output / name
        result = subprocess.run([tool, "design.txt", "placement.txt"], cwd=folder, text=True,
                                capture_output=True, timeout=100, check=True)
        (folder / "official.log").write_text(result.stdout + result.stderr)
        reported = SCORE.findall(result.stdout)
        if not reported or int(reported[-1]) != sources["baseline"]:
            raise ValueError(f"Official baseline differs for {name}")
        if args.group == "placement":
            prepare_placement_question(name, folder)
        checks[name] = {"official_score": int(reported[-1]), "input_sha256": sources["design"][1],
                        "placement_sha256": sources["placement"][1]}
    (output / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(json.dumps(checks, indent=2))


def prepare_placement_question(name, folder):
    case = PACKAGE / name
    scenarios = json.loads((case / "inputs/case.json").read_text())["scenarios"]
    limits = json.loads((case / "judge.json").read_text())["files"]
    design = Design(folder / "design.txt", folder / "placement.txt")
    nets = {actual for item in scenarios.values() for actual in item["native_source"]["net_ids"].values()}
    instances = {instance for net in nets for instance, _ in design.nets[net]}
    packet = folder / "question-source"
    packet.mkdir()
    for path in write_source_files(packet, design, instances, nets):
        if digest(path) != limits[f"inputs/{path.name}"]:
            raise ValueError(f"Extracted question data differs for {name}/{path.name}")


if __name__ == "__main__":
    main()
