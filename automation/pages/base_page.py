# -*- coding: utf-8 -*-
"""
BasePage —— Page Object 基类

职责边界：只封装"所有页面都一样的操作"（等待、定位、点击、输入、读文本、截图）。
业务页面继承本类后，只声明自己的定位器与业务方法，不重复写等待逻辑。

三条约定（本项目实际踩过的坑）：
1. 全部用显式等待，不用 implicitly_wait：隐式等待会把"元素不存在"也拖成超时，
   定位错误与加载慢无法区分。
2. 点击前先确认元素可见且可点：Compose 页面栈回退后坐标会漂移，
   直接按坐标点会误触系统页面。
3. toast 用"出现-消失"两段等待：只等出现会读到上一条残留 toast，
   这是典型的假阳性来源。
"""
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


class BasePage:
    def __init__(self, driver, timeout=10):
        self.driver = driver
        self.timeout = timeout

    # ---------- 定位 ----------
    def find(self, locator, timeout=None):
        """等待元素可见并返回。locator 形如 (AppiumBy.XPATH, "//*[@resource-id='btn_login']")"""
        return WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.visibility_of_element_located(locator))

    def finds(self, locator):
        return self.driver.find_elements(*locator)

    def is_visible(self, locator, timeout=3):
        """不抛异常的存在性判断，用于"不该出现"类断言"""
        try:
            return self.find(locator, timeout).is_displayed()
        except Exception:
            return False

    # ---------- 交互 ----------
    def click(self, locator):
        el = self.find(locator)
        WebDriverWait(self.driver, self.timeout).until(
            EC.element_to_be_clickable(locator))
        el.click()

    def input(self, locator, text):
        """清空后输入。部分页面 clear() 无效，改用 set_text 走无障碍通道。"""
        el = self.find(locator)
        el.clear()
        el.send_keys(str(text))

    def get_text(self, locator):
        return self.find(locator).text.strip()

    # ---------- 断言辅助 ----------
    def wait_toast(self, text, toast_locator, timeout=8):
        """
        等待 toast 出现且文本匹配，再等它消失。
        只断言"出现"会命中残留 toast；只断言文本会漏掉"提示了但没消失"的遮挡缺陷。
        """
        el = self.find(toast_locator, timeout)
        actual = el.text.strip()
        assert text in actual, f"toast 文案不符：期望包含「{text}」，实际「{actual}」"
        WebDriverWait(self.driver, timeout).until(
            EC.invisibility_of_element_located(toast_locator))
        return actual

    # ---------- 留证 ----------
    def screenshot(self, path):
        self.driver.save_screenshot(path)
