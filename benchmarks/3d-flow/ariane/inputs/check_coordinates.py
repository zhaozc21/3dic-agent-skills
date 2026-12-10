"""Validate submitted coordinates with the existing placement checker."""

import json
from pathlib import Path
import sys

from proposal import net_cost, net_points, try_assess


def assess_one(case, moves):
    if not isinstance(moves, dict) or moves.keys() != case["cells"].keys():
        return {"legal": False, "reason": "请给出所有可移动元件的坐标"}
    for cell, position in moves.items():
        if (
            not isinstance(position, list) or len(position) != 3
            or position[0] not in ("T", "B")
            or any(type(value) is not int for value in position[1:])
        ):
            return {"legal": False, "reason": f"{cell} 的坐标必须是 [层, 整数 x, 整数 y]"}
    for capacity in case.get("region_area_caps", []):
        die = capacity["tier"]
        occupied = sum(case["cells"][cell]["size"][die][0] * case["cells"][cell]["size"][die][1]
                       for cell in capacity["cells"] if moves[cell][0] == die)
        if occupied > capacity["max_area"]:
            return {"legal": False, "reason": f"{die} 层超出该区域的面积上限"}
    for cell, bounds in case.get("cell_windows", {}).items():
        die, x, y = moves[cell]
        w, h = case["cells"][cell]["size"][die]
        if x < bounds[0] or y < bounds[1] or x + w > bounds[2] or y + h > bounds[3]:
            return {"legal": False, "reason": f"{cell} 超出其局部维修区域"}
    packet = {
        **case,
        "positions": moves,
        "cells": {cell: {**data, "options": [cell]} for cell, data in case["cells"].items()},
    }
    graded = try_assess(packet, {cell: cell for cell in moves})
    if graded["legal"] and "site_pitch_x" in case:
        for cell, (_, x, _) in moves.items():
            if (x - case["site_x_origin"]) % case["site_pitch_x"]:
                return {"legal": False, "reason": f"{cell} 的 x 坐标偏离放置站点"}
    if graded["legal"] and case.get("critical_cost_caps"):
        actual = {}
        for net, limit in case["critical_cost_caps"].items():
            points = net_points(case["nets"][net], moves)
            actual[net] = net_cost(points, graded["terminals"].get(net), case["terminal_cost"])
        graded["critical_net_costs"] = actual
        if any(actual[net] > limit for net, limit in case["critical_cost_caps"].items()):
            return {**graded, "legal": False, "reason": "关键网超过连线代价上限"}
    if graded["legal"] and "transfer_candidates" in case:
        forbidden = [name for name, info in case["cells"].items()
                     if name not in case["transfer_candidates"] and moves[name][0] != info["start"][0]]
        if forbidden:
            return {**graded, "legal": False, "reason": "移动了必须保留原层的元件"}
    return graded


def assess_coordinates(case, moves):
    terminal_modes = case.get("terminal_modes")
    if terminal_modes is None:
        return assess_one(case, moves)
    by_mode = {
        mode: assess_one({**case, "free_terminals": sites}, moves)
        for mode, sites in terminal_modes.items()
    }
    for mode, result in by_mode.items():
        if not result["legal"] or not result["within_cost"]:
            detail = result.get("reason") or "超过连线代价上限"
            return {**result, "reason": f"情景 {mode} · {detail}"}
    worst = max(by_mode, key=lambda mode: by_mode[mode]["cost_delta"])
    return {**by_mode[worst], "terminal_mode_results": by_mode, "worst_terminal_mode": worst}


if __name__ == "__main__":
    try:
        with Path(".one-trial").open("x"):
            pass
    except FileExistsError:
        raise SystemExit("已使用一次试交。请提交最终方案。")
    case = json.loads(Path("case.json").read_text())
    submissions = json.loads(sys.argv[1])
    if not isinstance(submissions, list) or not 1 <= len(submissions) <= 3:
        raise SystemExit("请一次提交 1 到 3 个方案。")
    print(json.dumps([assess_coordinates(case, moves) for moves in submissions], ensure_ascii=False))
