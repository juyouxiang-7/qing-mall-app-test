# -*- coding: utf-8 -*-
"""
UI 用例：登录 → 加购主链（冒烟集）

定位一律走 testTag（构建时注入 Modifier.testTag），不用文案定位：
文案一改脚本就断，而 testTag 是开发与测试约定的稳定契约。
"""
import os

import pytest
from appium.webdriver.common.appiumby import AppiumBy

from pages.base_page import BasePage


def by_tag(tag):
    """testTag 注入后，在 UI 树里表现为 resource-id。"""
    return (AppiumBy.XPATH, f"//*[@resource-id='{tag}']")


TAB_MINE = by_tag("tab_mine")
BTN_LOGIN_ENTRY = by_tag("btn_login_entry")
INPUT_PHONE = by_tag("input_phone")
INPUT_PASSWORD = by_tag("input_password")
BTN_LOGIN = by_tag("btn_login")
AVATAR = by_tag("img_avatar")
TAB_HOME = by_tag("tab_home")
CARD_FIRST_GOODS = by_tag("card_goods_0")
BTN_ADD_CART = by_tag("btn_add_cart")
TOAST = (AppiumBy.XPATH, "//android.widget.Toast")


@pytest.mark.ui
@pytest.mark.smoke
def test_login_then_add_to_cart(driver, capture_on_finish):
    page = BasePage(driver)

    # 1. 从"我的"页进入登录
    page.click(TAB_MINE)
    page.click(BTN_LOGIN_ENTRY)

    # 2. 账号密码登录：用占位账号，真实凭据由环境变量注入
    phone = os.getenv("TEST_PHONE")
    password = os.getenv("TEST_PASSWORD")
    if not (phone and password):
        pytest.skip("未设置 TEST_PHONE / TEST_PASSWORD")
    page.input(INPUT_PHONE, phone)
    page.input(INPUT_PASSWORD, password)
    page.click(BTN_LOGIN)

    # 3. 断言登录成功：用"我的"页头像出现作为判据，
    #    比断言 toast 稳（toast 会消退，头像不会）
    assert page.is_visible(AVATAR, timeout=10), "登录后未进入我的页"

    # 4. 回首页，进入第一个商品详情
    page.click(TAB_HOME)
    page.click(CARD_FIRST_GOODS)

    # 5. 加购并断言中文 toast
    #    这里刻意不断言"数量+1"：购物车计数有异步刷新缺陷（另立缺陷），
    #    混在一个用例里会让失败的归因变模糊
    page.click(BTN_ADD_CART)
    page.wait_toast("加购成功", TOAST)
