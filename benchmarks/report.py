"""Build the portable 3DIC score site from evaluator records."""

import csv
import json
from pathlib import Path
import shutil

from .workspace import ROOT, cases, read_json, write_json


FIELDS = (
    "case", "case_version", "model", "agent", "effort", "protocol", "attempt", "status",
    "score", "full_credit", "elapsed_seconds", "budget_seconds", "native_replay_count", "feedback_calls",
    "cost_change", "reference_gap", "mode", "reason",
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
    sources = dict.fromkeys(path.resolve() for path in (*released, *records))
    results = [*published_aes(), *read_results(sources)]
    for row in results:
        if row.get("case") not in catalog or row.get("status") not in STATUSES:
            raise ValueError("Result refers to an unknown case or status")
        if row.get("mode") not in MODES or not row.get("case_version"):
            raise ValueError("A result needs a known run mode and a case version")
        if row["status"] == "valid" and row.get("score") is None:
            raise ValueError("A valid result needs a score")
    output = out.resolve()
    output.mkdir(parents=True)
    data = {"cases": catalog, "runs": results}
    write_json(output / "results.json", data)
    with (output / "results.csv").open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)

    site = ROOT / "site"
    template = (site / "index.html").read_text(encoding="utf-8")
    # Embed the small result set so a downloaded index also works offline.
    embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    (output / "index.html").write_text(template.replace("@@DATA@@", embedded), encoding="utf-8")
    for name in ("site.css", "site.js"):
        shutil.copy2(site / name, output / name)
    return output
