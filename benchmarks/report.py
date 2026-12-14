"""Build the portable 3DIC score site from evaluator records."""

import csv
import json
import os
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from .display_scores import annotate
from .workspace import ROOT, cases, read_json, write_json


FIELDS = (
    "score_100", "scale", "ranked", "case", "case_version", "model", "agent", "effort", "protocol", "attempt", "status",
    "score", "full_credit", "elapsed_seconds", "budget_seconds", "native_replay_count", "feedback_calls",
    "cost_change", "reference_gap", "mode", "reason", "joined_wire_score", "joined_mode_scores",
)
STATUSES = {"valid", "invalid", "timeout", "no_submission", "tool_error"}
MODES = {"bare", "skill", "practice"}


def published_aes():
    source = ROOT / "aes128/evidence/difficulty.json"
    history = read_json(source)
    attempts = {}
    for item in history["runs"]:
        model = item["model"]
        attempts[model] = attempts.get(model, 0) + 1
        elapsed = item["elapsed_seconds"]
        expired = elapsed is not None and elapsed >= history["budget_seconds"]
        yield {
            "case": "aes128", "case_version": "1", "model": model, "agent": "Codex",
            "protocol": "published-aes-v1", "attempt": attempts[model],
            "status": "valid" if item["legal"] else "timeout" if expired else "no_submission",
            "score": item["score"], "full_credit": False,
            "elapsed_seconds": elapsed, "budget_seconds": history["budget_seconds"],
            "mode": "bare", "version_origin": "published AES-128 trial",
        }


def read_results(records):
    for path in records:
        data = read_json(path)
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list):
            raise ValueError(f"{path} must contain a result or a list of results")
        for item in data:
            if not isinstance(item, dict):
                raise ValueError(f"{path} contains a malformed result")
            yield item


def build(out, records=()):
    catalog = cases()
    released = sorted((ROOT / "results").glob("*.json"))
    results = [*published_aes(), *read_results(released)]
    archived_count = len(results)
    extra = dict.fromkeys(path.resolve() for path in records)
    results.extend(read_results(p for p in extra if p not in released))
    for row in results:
        if row.get("case") not in catalog or row.get("status") not in STATUSES:
            raise ValueError("Result refers to an unknown case or status")
        if row.get("mode") not in MODES or not row.get("case_version"):
            raise ValueError("A result needs a known run mode and a case version")
        if row["status"] == "valid" and row.get("score") is None:
            raise ValueError("A valid result needs a score")
    board = annotate(catalog, results, archived_count)
    output = out.resolve()
    source_tree = os.environ.get(
        "BENCHMARK_SOURCE_TREE", "https://github.com/zhaozc21/3dic-agent-skills/tree/main"
    ).rstrip("/")
    source = urlsplit(source_tree)
    if source.scheme != "https" or not source.hostname or source.username or source.query or source.fragment:
        raise ValueError("BENCHMARK_SOURCE_TREE must be an HTTPS repository tree URL")
    data = {"leaderboard": board, "cases": catalog, "runs": results, "source_tree": source_tree}
    output.mkdir(parents=True)
    write_json(output / "results.json", data)
    with (output / "results.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            csv_row = dict(row)
            if "joined_mode_scores" in csv_row:
                csv_row["joined_mode_scores"] = json.dumps(csv_row["joined_mode_scores"], sort_keys=True)
            writer.writerow(csv_row)

    with (output / "leaderboard.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        columns = list(board["pools"]["all"])
        writer.writerow(["model", *board["pools"], *columns])
        for model, item in board["models"].items():
            values = [*item["averages"].values(), *(item["scores"].get(k) for k in columns)]
            writer.writerow([model, *("" if x is None else f"{x:.2f}" for x in values)])

    site = ROOT / "site"
    template = (site / "index.html").read_text(encoding="utf-8")
    # Embed the small result set so a downloaded index also works offline.
    embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    (output / "index.html").write_text(template.replace("@@DATA@@", embedded), encoding="utf-8")
    for name in ("site.css", "site.js"):
        shutil.copy2(site / name, output / name)
    return output
