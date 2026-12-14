"""Case selection and on-disk trial format shared by the benchmark commands."""

from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    temp = path.with_suffix(".tmp")
    with temp.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    temp.replace(path)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_hashes(directory):
    return {path.relative_to(directory).as_posix(): file_hash(path)
            for path in sorted(directory.rglob("*")) if path.is_file()}


def cases():
    return read_json(ROOT / "suite.json")["cases"]


def unpack_inputs(package, target):
    index = package / "packed-inputs.json"
    if not index.is_file():
        return
    for name, expected in read_json(index).items():
        raw = target / name
        packed = raw.with_suffix(raw.suffix + ".gz")
        with gzip.open(packed, "rb") as stream, raw.open("wb") as output:
            shutil.copyfileobj(stream, output)
        if file_hash(raw) != expected:
            raise ValueError(f"Archived question file differs: {name}")
        packed.unlink()


@dataclass(frozen=True)
class Case:
    name: str
    spec: dict

    @classmethod
    def load(cls, name):
        try:
            spec = cases()[name]
        except KeyError as error:
            raise ValueError(f"Unknown case {name}") from error
        return cls(name, spec)

    @property
    def directory(self):
        package = self.spec.get("directory")
        if not package:
            raise ValueError(f"{self.name} is listed in the catalog and has no runnable package yet")
        directory = ROOT / package
        if not (directory / "inputs").is_dir():
            raise ValueError(f"The inputs for {self.name} are not installed")
        return directory

    @property
    def engine(self):
        return self.spec["engine"]


@dataclass(frozen=True)
class Trial:
    root: Path
    case: Case

    @property
    def assets(self):
        return self.root / "inputs"

    @property
    def work(self):
        return self.root / "work"

    @property
    def receipts(self):
        return self.root / "receipts"

    @property
    def grading(self):
        return self.root / "grading"

    def verify_inputs(self):
        manifest = read_json(self.root / "trial.json")
        if manifest["case"] != self.case.name or manifest["case_version"] != self.case.spec["version"]:
            raise ValueError("The prepared trial uses a different case or version")
        if manifest["inputs"] != tree_hashes(self.assets):
            raise ValueError("The prepared inputs changed")

    @classmethod
    def prepare(cls, root, case, materialize=None):
        source = case.directory / "inputs"
        trial = cls(root.resolve(), case)
        trial.root.mkdir(parents=True)
        shutil.copytree(source, trial.assets)
        unpack_inputs(case.directory, trial.assets)
        if materialize is not None:
            materialize(trial.assets)
        for directory in (trial.work, trial.receipts, trial.grading):
            directory.mkdir()
        # These question packets use paths relative to the answer directory.
        if case.engine in ("tier", "placement", "bond"):
            for path in trial.assets.iterdir():
                (trial.work / path.name).symlink_to(Path("..") / "inputs" / path.name,
                                                     target_is_directory=path.is_dir())
        write_json(trial.root / "trial.json", {
            "case": case.name, "case_version": case.spec["version"],
            "budget_seconds": case.spec["budget_seconds"], "inputs": tree_hashes(trial.assets),
        })
        return trial
