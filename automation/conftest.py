# -*- coding: utf-8 -*-
"""
conftest —— 会话管理与失败留证

设计取舍：
1. driver 用 session 级 fixture：真机启动一次、全程复用，避免每条用例重装 App 的 30 秒开销；
   代价是会话状态会跨用例残留，所以每条用例收尾必须显式恢复（登出/清缓存），不能假设干净。
2. 截图在 fixture 收尾统一做，失败与通过都留：失败才截图会丢掉"通过时界面长什么样"这一参照，
   复判缺陷时就无法区分"功能正常"与"断言写错"。
3. 设备号从命令行传入，不写死在代码里：多人共用仓库时，硬编码 udid 必然冲突。
"""
import os
import time

import pytest
from appium import webdriver
from appium.options.android import UiAutomator2Options


def pytest_addoption(parser):
    parser.addoption("--device", action="store", default=os.getenv("DEVICE_UDID"),
                     help="真机 udid 或模拟器名称，也可用环境变量 DEVICE_UDID")
    parser.addoption("--app", action="store", default=os.getenv("APP_PATH"),
                     help="被测 apk 路径，缺省则启动设备上已安装的包")


@pytest.fixture(scope="session")
def driver(request):
    udid = request.config.getoption("--device")
    if not udid:
        pytest.skip("未指定设备：使用 --device 或设置 DEVICE_UDID")

    options = UiAutomator2Options()
    options.device_name = udid
    options.app_package = "com.joker.coolmall.debug"
    options.app_activity = "com.joker.coolmall.MainActivity"   # 全组件名，短名会报 activity not found
    options.no_reset = True              # 复用已安装包，避免每次重装
    options.new_command_timeout = 120
    # 禁动画在构建期已用 --duration-scale 0 处理，此处不再重复设置

    app_path = request.config.getoption("--app")
    if app_path:
        options.app = app_path

    drv = webdriver.Remote("http://127.0.0.1:4723", options=options)
    drv.implicitly_wait(0)               # 一律显式等待，不用隐式等待兜底
    yield drv
    drv.quit()


@pytest.fixture(scope="session")
def api_base_url():
    return os.getenv("API_BASE_URL", "https://mall.example.com")


@pytest.fixture
def artifacts_dir():
    path = os.path.join("reports", "screenshots")
    os.makedirs(path, exist_ok=True)
    return path


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """把用例结果挂到 item 上，供 fixture 收尾判断是否需要额外留证。"""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)


@pytest.fixture
def capture_on_finish(request, driver, artifacts_dir):
    """挂在需要留证的用例上：无论通过与否都截一张，文件名带用例名与时间。"""
    yield
    rep = getattr(request.node, "rep_call", None)
    status = "PASS" if rep and rep.passed else "FAIL"
    name = request.node.name.replace("[", "_").replace("]", "")
    stamp = time.strftime("%H%M%S")
    driver.save_screenshot(os.path.join(artifacts_dir, f"{name}_{status}_{stamp}.png"))
