# 自动化片段说明

本目录不是完整测试集，只保留**可读、可迁移的关键片段**，用于说明设计取舍。完整测试集依赖真机、插桩包与自建后端，不适合直接分发。

## 片段清单

| 文件 | 说明 | 为什么保留 |
|---|---|---|
| `conftest.py` | Appium driver fixture、失败自动截图、用例级标记 | 展示会话管理与失败留证的标准做法 |
| `pages/base_page.py` | PO 基类：显式等待、安全点击、toast 断言 | 展示分层边界，业务页面只声明定位器与业务方法 |
| `tests/test_coupon_scope.py` | 接口用例：券列表越权断言 | 展示"用统计口径判越权"，不靠肉眼 |
| `tests/test_login_add_to_cart.py` | UI 用例：登录 → 加购 → toast 断言 | 展示插桩定位与中文 toast 校验 |
| `pytest.ini` | smoke / regression / api / ui 四级 marker | 展示按通道与优先级分流执行 |
| `tools/weaknet_proxy.py` | 弱网限速代理（令牌桶） | 展示非功能专项的可用工具，而非只写"做了弱网测试" |

## 三个取舍

1. **不放整仓代码**：整仓依赖本地 APK、设备序列号与自建后端，clone 下来必然跑不通，反而削弱可信度。
2. **不放真实账号与域名**：示例统一用 `mall.example.com` 与占位账号。
3. **不追求覆盖率**：片段的目标是说明"为什么这么写"，不是"能跑多少条"。

## 运行

```bash
pip install -r requirements.txt
pytest -m api -q                       # 接口层，无需设备
pytest -m ui  --device <udid>           # UI 层，需 Appium 服务与设备
```

## 关键设计点

- **定位优先用 testTag**：源码加 `Modifier.testTag("xxx")` 后，用 `By.XPATH, "//*[@resource-id='xxx']"` 定位，比文本定位稳定，文案改动不会打断脚本。
- **禁动画**：构建时 `--duration-scale 0`，避免等待时长靠猜。
- **输入走 uiautomator2**：ColorOS 封了 `adb input` 与第三方输入法，改用 `set_text`（无障碍通道）。
- **失败留证**：fixture 收尾按用例名截图，失败与通过都留，便于复判。


