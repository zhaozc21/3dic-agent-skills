"""Render recorded results or new evaluator receipts as a standalone HTML report."""

import argparse
from fractions import Fraction
from html import escape
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def formatted(score):
    if score is None:
        return ("—", "—", "—")
    overflow, utilization, excess = score.split(",")
    return (overflow, f"{float(Fraction(utilization)):.2%}", f"{int(excess) / 10:.1f}")


def row(name, status, score):
    cells = (name, status, *formatted(score))
    return "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("receipt", type=Path, nargs="*", help="result.json written by evaluate.py")
    args = parser.parse_args()
    if args.receipt:
        results = [(path.parent.name, read(path)) for path in args.receipt]
    else:
        results = [(item["model"], item) for item in read(ROOT / "evidence/difficulty.json")["runs"]]
    rules = read(ROOT / "scoring.json")
    rows = [row("Baseline", "Reference", rules["baseline_score"]),
            row("Full-credit target", "Reference", rules["best_score"])]
    for name, result in results:
        if result["legal"]:
            status = "Full credit" if result.get("full_credit") else "Valid"
        else:
            status = "No valid submission" if not args.receipt else "Replay did not qualify"
        rows.append(row(name, status, result["score"]))
    body = "\n".join(rows)
    page = f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AES-128 scores</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font: 16px/1.45 system-ui, sans-serif; max-width: 66rem; margin: 2rem auto; padding: 0 1rem; }}
  .table {{ overflow-x: auto; }}
  table {{ border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }}
  th, td {{ text-align: left; padding: .6rem; border-bottom: 1px solid GrayText; }}
  th:nth-child(n+3), td:nth-child(n+3) {{ text-align: right; }}
</style>
<h1>AES-128 scores</h1>
<div class="table">
<table aria-label="AES-128 results in native score order">
<thead><tr><th>Run</th><th>Result</th><th>Overflow</th><th>Q95</th><th>Demand over 90% (tracks)</th></tr></thead>
<tbody>{body}</tbody>
</table>
</div>
</html>
"""
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(page)


if __name__ == "__main__":
    main()
