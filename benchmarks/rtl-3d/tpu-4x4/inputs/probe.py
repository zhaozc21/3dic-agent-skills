"""Request a fixed candidate replay and read its tool observations."""

import argparse
import json
from pathlib import Path
import time


def main():
    cases = json.loads(Path("probe-cases.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", choices=cases)
    parser.add_argument("--wait", type=int, default=15, help="Seconds to wait for the result")
    args = parser.parse_args()
    if args.wait < 0:
        parser.error("--wait must be nonnegative")
    try:
        Path(f".native-request-{args.candidate}").touch(exist_ok=False)
    except FileExistsError:
        pass
    report = Path("..") / "receipts" / f"{args.candidate}.json"
    deadline = time.monotonic() + args.wait
    while not report.is_file() and time.monotonic() < deadline:
        time.sleep(0.25)
    if report.is_file():
        print(report.read_text(encoding="utf-8"))
    else:
        print(json.dumps({"status": "pending", "candidate": args.candidate}))


if __name__ == "__main__":
    main()
