# 编号映射：资产主键 ↔ APP-* 交付别名

> 版本 v1.0 ｜ 2026-11-29 ｜ 配套《测试计划》§12.1 编号体系声明

## 一、为什么是映射，不是改号

项目规则要求产出物带 `APP-REQ / APP-PLAN / APP-SCH / APP-CASE / APP-ENV / APP-EXE / APP-BUG / APP-REG / APP-REP / APP-SUM` 前缀，而现有资产的主键是 `QS- / TP- / TC- / SM- / BUG- / EV-`。两边正面冲突，处理方式只有两种：

1. 全面改号——457 条用例、53 条缺陷、472 个 EV 证据号全部重编，所有文档里的交叉引用同时失效；
2. 主键不动，`APP-*` 作交付别名——追溯链零损伤，对外交付仍能按规则写编号。

本项目取第 2 种：**编号唯一性依赖引用不变**——`EV-383` 指向那份阻塞归因 CSV，`BUG-008` 指向那份错误密码响应，改号等于把证据链剪断一次，而剪断后无法验证"改对了没有"。

## 二、交付编号与资产的对应

| 交付编号 | 对应资产 | 规模 / 版本 | 内部主键 |
|---|---|---|---|
| APP-REQ-01 | `docs/01-background.md` + `docs/04-plan-review.md` | 被测对象、架构、账号；计划评审 P0/P1 问题清单 | 无（叙述类） |
| APP-PLAN-01 | `docs/02-test-plan.md` | v1.28，G0~G4 门禁、范围、红线、轮次 | QS-PLAN-001 |
| APP-SCH-01 | `docs/02-test-plan.md` §4~§6 + `docs/05-environment.md` | 功能 / 兼容 / 弱网 / 稳定性 / 性能 / 安全六类策略，无独立文件 | — |
| APP-CASE-01 | `cases/test-cases-full.xlsx` 冒烟 + L1~L4 | 375 条（14 + 46 + 170 + 41 + 104） | SM- / TC-FLOW- / TC-MOD- / TC-EXC- / TC-SUB- |
| APP-CASE-COMP | 同上，`L5_非功能与专项` 兼容类 | 23 条 | TC-NFR- |
| APP-CASE-P | 同上，`L5_非功能与专项` 性能类 | 17 条 | TC-NFR- |
| APP-ENV-01 | `docs/05-environment.md` | 自构建包、插桩包、弱网代理、设备与版本 | QS-ENV-001 / QS-ENV-002 |
| APP-EXE-01 | `docs/06-execution-method.md` + 用例表 `实际结果/执行状态` 列 + `appendix-evidence-index.md` | 457 条执行记录，EV-001~472 | — |
| APP-BUG-001~053 | `defects/defect-list.xlsx` | 53 条，18 字段 | BUG-001~025、APP-BUG-026~053（原号直用） |
| APP-REG-01 | `docs/08-fix-regression.md` | 19 项自建修复，18 通过 + 1 部分 | QS-FIX-001 / QS-FIX-002 |
| APP-REP-01 | `docs/09-test-report.md` | v2.0，No-Go 结论 | QS-REP-001 |
| APP-SUM-01 | `docs/10-retrospective.md` | §20 最终口径、§21 阻塞九类归因 | QS-SUM-001 |

## 三、缺陷层为什么不给 APP-BUG 别名

`APP-BUG-026~053` 这 28 个号**已经在用**，指的是第二阶段那批缺陷；如果再给 `BUG-026` 起一个 `APP-BUG-026` 别名，同一个号就同时指向两条缺陷。所以缺陷对外一律沿用原编号：前 25 条是 `BUG-00x`，后 28 条本身就是 `APP-BUG-0xx`。

禅道导入按下表折算，不重编号：

| 交付口径 | 缺陷清单原号 |
|---|---|
| APP-BUG-001 ~ APP-BUG-025 | `BUG-001` ~ `BUG-025` |
| APP-BUG-026 ~ APP-BUG-051 | `APP-BUG-026` ~ `APP-BUG-051`（不变） |

导入字段对应见 `docs/08-fix-regression.md` §9。

## 四、三条使用规则

1. **写文档引资产，用主键**：`（EV-383）`、`TC-MOD-025`、`BUG-008` 不改写法。
2. **对外交付标别名**：文件名、封面、章节标题可写 `APP-PLAN-01`、`APP-REP-01`，正文内仍带主键。
3. **不回写别名到资产表**：用例与缺陷表不加 APP 列，避免两套号在同一张表里并存。

## 五、当前缺口（据实登记）

- 没有独立的《需求规格》与《测试方案》文件：需求以 Apifox 的 61 个端点与开源仓库情报替代，方案散在计划 §4~§6，`APP-REQ-01` / `APP-SCH-01` 只能映射到现有文档，不是独立产出物。
- 版本号仍为 v1.1.2，未按"迭代即升版"规则走过一次版本升级。
