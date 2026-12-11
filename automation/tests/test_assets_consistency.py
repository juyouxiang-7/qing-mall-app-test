# -*- coding: utf-8 -*-
"""资产一致性自检：不依赖设备与后端，CI 与本地均可执行。

校验对象是公开版的三份数据表：用例全集、缺陷清单、追溯/阻塞 CSV。
判定口径与 09 报告一致：457 条用例、53 条缺陷、261 通过 / 58 失败 / 138 阻塞、
232 个测试点全部有对应用例、编号无重复。
"""
import collections
import csv
import os
import re

import openpyxl
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CASES = os.path.join(ROOT, "cases", "test-cases-full.xlsx")
DEFECTS = os.path.join(ROOT, "defects", "defect-list.xlsx")
RTM = os.path.join(ROOT, "cases", "rtm.csv")
BLOCKED = os.path.join(ROOT, "cases", "blocked.csv")

SHEETS = ["冒烟用例", "L1_主链路", "L2_分模块", "L3_异常场景", "L4_附属模块", "L5_非功能与专项"]
TP = re.compile(r"TP-[A-Z0-9-]+")


@pytest.fixture(scope="module")
def case_rows():
    wb = openpyxl.load_workbook(CASES, read_only=True, data_only=True)
    rows = []
    for sh in SHEETS:
        ws = wb[sh]
        hdr = [c.value for c in ws[1]]
        for r in ws.iter_rows(min_row=2, values_only=True):
            row = dict(zip(hdr, r))
            row["_sheet"] = sh
            rows.append(row)
    wb.close()
    return rows


@pytest.mark.offline
def test_case_total_and_status(case_rows):
    assert len(case_rows) == 457, f"用例数应为 457，实际 {len(case_rows)}"
    status = collections.Counter(r["执行状态"] for r in case_rows)
    assert status == {"通过": 261, "失败": 58, "阻塞": 138}, f"状态分布异常：{dict(status)}"
    per_sheet = collections.defaultdict(collections.Counter)
    for r in case_rows:
        per_sheet[r["_sheet"]][r["执行状态"]] += 1
    expect = {
        "冒烟用例": {"通过": 13, "失败": 1},
        "L1_主链路": {"通过": 30, "失败": 4, "阻塞": 12},
        "L2_分模块": {"通过": 97, "失败": 29, "阻塞": 44},
        "L3_异常场景": {"通过": 24, "失败": 6, "阻塞": 11},
        "L4_附属模块": {"通过": 64, "失败": 8, "阻塞": 32},
        "L5_非功能与专项": {"通过": 33, "失败": 10, "阻塞": 39},
    }
    for sh, exp in expect.items():
        assert dict(per_sheet[sh]) == exp, f"{sh} 分层统计异常：{dict(per_sheet[sh])}"


@pytest.mark.offline
def test_case_ids_unique_and_linked(case_rows):
    ids = [r["用例编号"] for r in case_rows]
    assert len(set(ids)) == len(ids), "用例编号存在重复"
    missing = [r["用例编号"] for r in case_rows if not TP.search(str(r["关联测试点"] or ""))]
    assert not missing, f"未挂测试点的用例：{missing[:5]}"


@pytest.mark.offline
def test_defect_total_and_source(case_rows):
    wb = openpyxl.load_workbook(DEFECTS, read_only=True, data_only=True)
    ws = wb["缺陷清单"]
    hdr = [c.value for c in ws[2]]
    rows = [dict(zip(hdr, r)) for r in ws.iter_rows(min_row=3, values_only=True) if r[0]]
    wb.close()
    assert len(rows) == 53, f"缺陷数应为 53，实际 {len(rows)}"
    ids = [r["缺陷编号"] for r in rows]
    assert len(set(ids)) == len(ids), "缺陷编号存在重复"
    bad = [r["缺陷编号"] for r in rows if r["严重级别"] not in {"S1", "S2", "S3", "S4", "S5"}]
    assert not bad, f"严重级别越界：{bad}"
    assert collections.Counter(r["严重级别"] for r in rows) == {"S1": 1, "S2": 11, "S3": 17, "S4": 22, "S5": 2}, "级别分布异常"
    assert collections.Counter(r["优先级"] for r in rows) == {"H": 12, "M": 21, "L": 20}, "优先级分布异常"
    status = collections.Counter(r["状态"] for r in rows)
    assert status.get("新建", 0) + status.get("已确认", 0) + status.get("观察项", 0) <= 53
    channel = collections.Counter(r["发现方式"] for r in rows)
    assert channel == {"UI 执行": 34, "接口脚本": 10, "源码研读": 6, "扩展用例": 2, "需求比对": 1}, \
        f"发现方式分布异常：{dict(channel)}"


@pytest.mark.offline
def test_rtm_and_blocked_csv(case_rows):
    with open(RTM, encoding="utf-8-sig") as fh:
        rtm = list(csv.DictReader(fh))
    assert len(rtm) == 232, f"追溯明细应为 232 行，实际 {len(rtm)}"
    covered = sum(int(r["用例数"]) for r in rtm)
    assert covered == 457, f"测试点覆盖用例合计应为 457，实际 {covered}"
    with open(BLOCKED, encoding="utf-8-sig") as fh:
        blocked = list(csv.DictReader(fh))
    assert len(blocked) == 138, f"阻塞明细应为 138 行，实际 {len(blocked)}"
    blocked_ids = {r["用例编号"] for r in blocked}
    actual = {r["用例编号"] for r in case_rows if r["执行状态"] == "阻塞"}
    assert blocked_ids == actual, "阻塞明细与用例表状态不一致"
