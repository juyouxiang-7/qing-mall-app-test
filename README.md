# 青商城 App 全流程测试项目

[![assets-ci](https://github.com/juyouxiang-7/qing-mall-app-test/actions/workflows/assets-ci.yml/badge.svg)](https://github.com/juyouxiang-7/qing-mall-app-test/actions/workflows/assets-ci.yml)

以开源 Android 电商 App（CoolMallKotlin，包名 `com.joker.coolmall.debug`，v1.1.2）为被测对象的完整测试实践：从环境构建、测试计划、测试点、用例设计，到真机与接口双通道执行、缺陷定性、自建修复与回归，最后收口成报告与复盘。

本仓库是**测试过程资产的方法展示**，不是被测系统的源码仓库。

---

## 流程

```mermaid
flowchart LR
    A["0 环境与构建<br/>自签包 · 插桩 · 弱网"] --> B["1 测试计划<br/>范围 · 门禁 · 红线"]
    B --> C["2 测试点<br/>232 个 · L1~L5"]
    C --> D["3 用例<br/>457 条 · 12 字段"]
    D --> E["4 执行<br/>真机 / 接口 / UI自动化 / 专项"]
    E --> F["5 缺陷<br/>51 条 · 定性 · 分级"]
    F --> G["6 报告<br/>覆盖率 · 阻塞归因 · 结论"]
    G --> H["7 复盘<br/>口径收敛 · 证据索引"]
```
## 结论先行

| 维度 | 结果 |
|---|---|
| 测试用例 | **457 条**，执行率 100%（0 未执行） |
| 执行分布 | **261 通过 / 58 失败 / 138 阻塞**；执行内通过率 81.8%（261/319），全量通过率 57.1%（261/457），阻塞率 30.2%（138/457） |
| 测试点 | 232 个（L1 主链路 / L2 分模块 / L3 异常 / L4 附属 / L5 非功能） |
| 接口覆盖 | 51/61 = 83.6%；剔除 4 个红线端点（注销/支付/退款/绑定）后 51/57 = 89.5% |
| 缺陷 | **51 条**（BUG-001~025、APP-BUG-026~051）；S1×1 / S2×11 / S3×16 / S4×21 / S5×2；发现方式 UI 32 / 接口 10 / 源码 6 / 扩展 2 / 需求 1 |
| 自建修复 | 5 批 19 项，**18 项回归通过 + 1 项部分通过** |
| 性能基线 | 冷启 544ms / 热启 100ms（P50，debug 包，n=5）；60Hz 下滑动卡顿率 15.8%；首页内存峰值 183MB（图形 90MB），无泄漏 |
| 上线结论 | **官方包 No-Go**；自建版仅覆盖客户端可修部分 |

> 口径：执行率分母 457，阻塞计为已执行；通过率均为执行内口径，分母 319（261 通过 + 58 失败），全量通过率分母 457；接口覆盖率剔红线时分母 57。
>
> 测试账号：截图与用例中的账号均为自注册演示账号，文档内统一脱敏为 `136****0001`（账号密码登录）与 `136****0002`（短信登录），口令统一写作 `******`；掩码为占位符，非真实号码。

---

## 这个项目做了什么

1. **黑盒全流程**：需求梳理 → 232 个测试点 → 测试计划与评审 → 457 条用例 → 真机 + 接口双通道执行 → 缺陷定性 → 回归 → 报告。编号体系 QS / TP / TC / BUG / EV 全程不重复、可反查。
2. **源码增强**：读 Kotlin 源码为缺陷定性，区分"未实现"与"实现错误"；自签构建 APK、加 `testTag` 插桩、禁动画，打通 pytest + Appium 登录链。
3. **接口层验证**：61 个接口逐条核对，抓出越权、状态机缺失、错误码不一致等**服务端**问题；用 `order/info/update` 作为造数通道补测 12 条阻塞用例。
4. **自建修复**：在源码副本上分批修复 19 项客户端缺陷，逐项真机取证后回归，验证"客户端可修部分已闭环"。

---

## 仓库结构

```
.
├── README.md                      本页：结论与导览
├── docs/
│   ├── 00-overview.md             项目总览：六阶段骨架与关键口径
│   ├── 01-background.md           被测对象、架构、测试账号
│   ├── 02-test-plan.md            测试计划 QS-PLAN-001：范围、G0~G4 门禁、轮次
│   ├── 03-test-points/            测试点体系（L1~L5 + BUG 反查）
│   ├── 04-plan-review.md          测试计划评审 QS-REV-001
│   ├── 05-environment.md          环境与构建：自签包、插桩、弱网代理
│   ├── 06-execution-method.md     执行方法：四通道并行与阻塞处置
│   ├── 07-defect-triage.md        缺陷定性 QS-DEF-001 + 源码研读 QS-SRC-001
│   ├── 08-fix-regression.md       派工清单 QS-FIX-001 + 变更记录 QS-FIX-002
│   ├── 09-test-report.md          测试报告 QS-REP-001
│   ├── 10-retrospective.md        阶段复盘：最终口径与阻塞归因
│   ├── 11-blocked-and-untested.md 阻塞与未测项清单 QS-BLK-001
│   ├── rtm-traceability.md        追溯矩阵 QS-RTM-001
│   ├── appendix-numbering-map.md  APP-* 交付编号与资产主键的映射
│   └── appendix-evidence-index.md 证据编号索引（原始帧未入库）
├── cases/
│   ├── test-cases-full.xlsx       457 条用例全集（12 字段）
│   ├── csv/                       按层级拆分的 CSV，便于 diff 与检索
│   ├── rtm.csv                    232 个测试点的追溯明细
│   ├── blocked.csv                138 条阻塞的卡点与归类
│   └── README.md                  字段说明与阅读方式
├── reports/
│   └── 接口自动化测试执行报告_2026-11-28.md
├── defects/
│   ├── defect-list.xlsx           51 条缺陷清单（18 字段）
│   └── README.md                  字段、分级、状态流转
└── automation/
    ├── README.md                  片段说明与取舍
    ├── conftest.py                driver fixture 与失败钩子
    ├── pages/base_page.py         PO 基类三个核心方法
    ├── tests/                     接口用例与 UI 用例各一条示例
    ├── pytest.ini                 marker 分级
    └── tools/                     用例生成、弱网代理等工具
```

---

## 按目的阅读

- **只看结果**：本页 → `docs/09-test-report.md` §1 → `docs/10-retrospective.md` §20
- **看方法**：`docs/02-test-plan.md`（门禁与红线）→ `docs/03-test-points/`（五层展开）→ `docs/04-plan-review.md`
- **看执行**：`docs/06-execution-method.md`（四通道与阻塞归因）→ `docs/09-test-report.md` §2~§4
- **看缺陷能力**：`docs/07-defect-triage.md`（定性判据）→ `docs/08-fix-regression.md`（派工与验收）
- **看代码**：`automation/README.md`

---

## 环境与复现

| 项 | 说明 |
|---|---|
| 语言 | Python 3.11+ |
| UI 自动化 | Appium 2.x + uiautomator2 3.7.1 |
| 接口自动化 | pytest + requests |
| 报告 | Allure / JUnit XML |
| 设备 | 真机 RMX2205 / Android 13 / ColorOS |
| 后端 | 本项目自建测试环境，文档中统一写作 `mall.example.com` |

```bash
pip install -r automation/requirements.txt
pytest -m api                    # 仅接口
pytest -m ui                     # 仅 UI（需先启动 Appium 与模拟器/真机）
```

`automation/` 内是可运行的最小骨架与关键片段，不是完整测试集。

---

## 边界声明

1. **官方包结论为 No-Go**，自建版是测试侧产物（自签名 + QA 插桩），19 项修复只说明客户端可修部分闭环，不构成被测系统可上线的证据。
2. 服务端缺陷不由客户端修复；未实装模块（会员、埋点、PUSH、三方登录）按需求缺口记录，不按缺陷派工。
3. 测试止于支付页/收银台，**不点击真实支付渠道、不产生资金、不触碰他人数据**。
4. 所有接口地址、账号、手机号已脱敏；证据原始帧因含真实账号与订单数据，不入库，仅保留编号索引。
5. 被测 App 为 MIT 协议开源项目，本项目不对其源码做再分发。

---

## 授权

- 文档：CC BY-NC 4.0
- 代码（`automation/`）：MIT



