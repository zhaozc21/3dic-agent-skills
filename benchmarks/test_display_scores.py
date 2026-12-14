import csv
from pathlib import Path
import tempfile
import unittest

from .display_scores import RULES, normalized, policy
from .report import build
from .workspace import ROOT, read_json, write_json


def score(case, value, status="valid", full=False):
    return normalized(dict(case=case, case_version=policy(case)["version"], score=value,
                           status=status, full_credit=full))


class DisplayTests(unittest.TestCase):
    def test_anchors(self):
        for case in RULES:
            d = policy(case)
            if d["baseline"] is not None:
                self.assertEqual(score(case, d["baseline"]), 50)
            self.assertEqual(score(case, d["reference"], full=True), 100)
            self.assertLess(score(case, d["reference"]), 100)
            if case.startswith("3d-flow-"):
                judge = read_json(ROOT / "3d-flow" / case.removeprefix("3d-flow-") / "judge.json")
                self.assertEqual(d["reference"], judge["reference_rank"])

    def test_native_priority(self):
        self.assertEqual(score("aes128", "0,4/5,1"), 50)
        self.assertAlmostEqual(score("aes128", "0,16/21,7260"), 90 + 10 * 970 / 979, places=5)
        self.assertEqual(score("3d-flow-swerv", [0, 1894, 20401, 0]), 99)
        self.assertLess(score("3d-flow-swerv", [0, 1894, 20452, -1000]), 99)
        self.assertAlmostEqual(score("btassign-swerv", 209952923), 50+50*934/1679, places=5)
        self.assertEqual(score("rtl-3d-jpeg", 77.5), 77.5)

    def test_status(self):
        for state in ("timeout", "invalid", "no_submission"):
            self.assertEqual(score("aes128", None, state), 0)
        self.assertIsNone(score("aes128", None, "tool_error"))
        self.assertIsNone(normalized(dict(case="aes128", case_version="future", status="valid")))

    def test_release_snapshot_and_local_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            extra = folder / "local.json"
            write_json(extra, read_json(ROOT / "results/jpeg-open-2.json")[0])
            out = build(folder / "site", [extra])
            data = read_json(out / "results.json")
            self.assertEqual(len(data["runs"]), 65)
            self.assertFalse(data["runs"][-1]["ranked"])
            ranked = [r for r in data["runs"] if r["ranked"]]
            self.assertEqual(len(ranked), 63)
            self.assertEqual(sum(r["status"] == "valid" for r in ranked), 62)
            self.assertTrue(all(0 <= r["score_100"] < 100 for r in ranked))
            with (out / "leaderboard.csv").open(encoding="utf-8-sig") as f:
                board = {r["model"]: r for r in csv.DictReader(f)}
            self.assertEqual(board["gpt-6.2-astra"]["all"], "79.48")
            self.assertEqual(board["gpt-6.2-sol"]["flow"], "66.64")
            self.assertEqual(board["gpt-6.1-terra"]["all"], "")
            self.assertEqual(board["gpt-6.1-sol"]["flow"], "33.33")
