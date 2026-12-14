"""Report-only scale. Never used by native grading or full-credit decisions."""

from fractions import Fraction
from statistics import mean

VERSION = "display-v1"
# id, case version, effort, baseline, reference, fields in native order
RULES = {
    "aes128": ("T01", "1", None, "0,4/5,8230", "0,16/21,7251", "布线溢出、Q95 利用率、高拥塞需求"),
    "rtl-3d-tpu-4x4": ("T02", "open-1", "high", None, 100, "五种时序和面积条件的平均分"),
    "rtl-3d-jpeg": ("T03", "open-2", "medium", None, 100, "四种时序条件的平均分"),
    "3d-flow-ariane": ("T04", "13-two-tier-refined", "medium",
                       [0, 4350, 2343, 39522], [0, 2301, 2343, 37429],
                       "合法标记、最坏连线代价增量、最大位移之和、总位移"),
    "3d-flow-swerv": ("T05", "6", "medium",
                      [0, 3166, 22965, 0], [0, 1894, 20401, -35],
                      "合法标记、最大位移之和、总位移、连线代价变化"),
    "btassign-swerv": ("T06", "1", "medium", 209953857, 209952178, "官方连线代价"),
    "btassign-bp": ("T07", "1", "medium", 353277589, 353274640, "官方连线代价"),
}


def policy(case):
    if case not in RULES:
        return {}
    code, version, effort, baseline, reference, fields = RULES[case]
    protocol = ("published-aes-v1" if case == "aes128" else
                "btassign-native-v1" if case.startswith("btassign-") else "suite-timed-v1")
    return dict(code=code, version=version, effort=effort, baseline=baseline,
                reference=reference, fields=fields, protocol=protocol)


def vector(score):
    parts = score.split(",") if isinstance(score, str) else score
    return tuple(Fraction(x) for x in (parts if isinstance(parts, list) else [parts]))


def normalized(row):
    rule = policy(row["case"])
    if not rule or row["case_version"] != rule["version"] or row["status"] == "tool_error":
        return None
    if row["status"] != "valid":
        return 0
    if row.get("full_credit"):
        return 100
    if rule["baseline"] is None:
        value = float(row["score"])
        if not 0 <= value <= 100:
            raise ValueError("Point score outside [0,100]")
        return min(value, 99.99)
    current, start, target = map(vector, (row["score"], rule["baseline"], rule["reference"]))
    if len(current) != len(target):
        raise ValueError("Unexpected native score dimensions")
    # Fixed guard fields (e.g. AES overflow) consume no points. Once a
    # decisive field differs from the reference, later fields cannot offset it.
    low = 50
    for i, (x, b, t) in enumerate(zip(current, start, target)):
        if b == t:
            if x != t:
                return low if x > t else 99.99
            continue
        high = 100 if i == len(target) - 1 else (90 if low == 50 else 99)
        if x != t:
            progress = max(0, min(1, (b - x) / (b - t)))
            return min(99.99, round(float(low + (high - low) * progress), 6))
        low = high
    return 99.99


def annotate(catalog, rows, archived_count):
    for case, spec in catalog.items():
        spec["display"] = policy(case)
    for i, row in enumerate(rows):
        spec = catalog[row["case"]]
        rule = spec["display"]
        row["score_100"] = normalized(row)
        row["scale"] = VERSION
        # Local reruns and the extra high-effort AES timing check remain
        # inspectable without silently changing the frozen leaderboard.
        row["ranked"] = bool(
            i < archived_count and rule and row["score_100"] is not None
            and row["mode"] == "bare" and row.get("agent") == "Codex"
            and row.get("protocol") == rule["protocol"] and row.get("effort") == rule["effort"]
            and row.get("budget_seconds") == spec["budget_seconds"]
            and row["case_version"] == spec.get("version")
        )

    available = [k for k, v in catalog.items() if v["status"] == "available" and v["display"]]
    pools = {"stages": [k for k in available if k != "aes128"],
             "flow": [k for k in available if k == "aes128"], "all": available}
    groups = {}
    for row in rows:
        if row["ranked"]:
            groups.setdefault(row["model"], {}).setdefault(row["case"], []).append(row)
    board = {}
    for model, cases in groups.items():
        values = {}
        for case, items in cases.items():
            if sorted(item["attempt"] for item in items) == [1, 2, 3]:
                values[case] = mean(r["score_100"] for r in items)
        board[model] = {"scores": values, "averages": {
            key: mean(values[c] for c in keys) if keys and all(c in values for c in keys) else None
            for key, keys in pools.items()
        }}
    return {"version": VERSION, "pools": pools, "models": board}
