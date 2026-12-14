"""Send a single batch of candidate placements to the benchmark evaluator."""

import json
from pathlib import Path
import sys
import time

if len(sys.argv) != 2:
    raise SystemExit("Usage: python3.11 check.py '<one to three candidate placements as JSON>'")
attempts = json.loads(sys.argv[1])
if not isinstance(attempts, list) or not 1 <= len(attempts) <= 3:
    raise SystemExit("Provide one to three candidate placements.")

request = Path("placement-check.json")
pending = Path(".placement-check.tmp")
with pending.open("x", encoding="utf-8") as stream:
    json.dump(attempts, stream, ensure_ascii=False)
try:
    request.hardlink_to(pending)
except FileExistsError:
    raise SystemExit("The single local check has already been requested.")
finally:
    pending.unlink()

receipt = Path("../receipts/placement-check.json")
until = time.monotonic() + 120
while not receipt.is_file():
    if time.monotonic() >= until:
        raise SystemExit("The check is still pending. Continue preparing the submission.")
    time.sleep(0.2)
report = json.loads(receipt.read_text(encoding="utf-8"))
if report["status"] == "complete":
    for item in report["attempts"]:
        print(json.dumps(item, ensure_ascii=False))
else:
    raise SystemExit(report["reason"])
