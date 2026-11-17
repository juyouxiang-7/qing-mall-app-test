# -*- coding: utf-8 -*-
"""
接口用例：券列表的越权判定（对应 APP-BUG-029）

判定思路最重要的一点：不看"返回多少条"，看"返回了几个用户的数据"。
条数会随数据量变化，今天 3 条、明天 300 条都正常；但返回体里出现的 user_id
只应有本人一个——多于一个就是越权，与数据量无关。
这个断言口径让缺陷从"感觉不对"变成"可判定、可回归、可复现"。
"""
import os

import pytest
import requests

API = os.getenv("API_BASE_URL", "https://mall.example.com")
ME = os.getenv("API_USER_ID", "10001")


@pytest.fixture
def session():
    s = requests.Session()
    s.headers.update({
        "Authorization": f"Bearer {os.getenv('API_TOKEN', '<placeholder-token>')}",
        "Content-Type": "application/json",
    })
    yield s
    s.close()


def _items(payload):
    """兼容三种返回结构：data / rows / 直接数组。"""
    if isinstance(payload, list):
        return payload
    for key in ("data", "rows", "list"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
    return []


@pytest.mark.api
@pytest.mark.regression
def test_coupon_list_returns_only_current_user(session):
    r = session.post(f"{API}/app/market/coupon/user/list", json={}, timeout=10)
    assert r.status_code == 200, f"接口状态码异常：{r.status_code}"

    items = _items(r.json())
    assert items, "返回为空，无法判定（先确认账号下有券数据）"

    owners = {str(i.get("user_id")) for i in items if i.get("user_id")}
    assert len(owners) <= 1, (
        f"返回 {len(owners)} 个用户的数据（共 {len(items)} 条），当前用户 {ME}："
        f"服务端未按 token 过滤，存在越权读取"
    )
    assert owners <= {ME}, f"返回了他人数据：{sorted(owners - {ME})[:5]}"


@pytest.mark.api
def test_coupon_list_rejects_client_side_user_id(session):
    """客户端传入他人 user_id 时，服务端应忽略该参数，而不是照着查。"""
    r = session.post(
        f"{API}/app/market/coupon/user/list",
        json={"user_id": 99999},
        timeout=10,
    )
    assert r.status_code == 200
    items = _items(r.json())
    owners = {str(i.get("user_id")) for i in items if i.get("user_id")}
    assert owners <= {ME}, "服务端接受了客户端传入的 user_id，越权成立"
