# 青商城 App 项目架构（adb 实测 + 开源仓库情报）

## 基本信息
- 包名 `com.joker.coolmall.debug`（debug 包）· v1.1.2（versionCode 2026040701）
- minSdk 23 / targetSdk 36 · 主入口 `com.joker.coolmall.MainActivity`
- 技术栈：Kotlin + Jetpack Compose + MVVM（开源项目 CoolMallKotlin，GitHub: Joker-x-dev）
- 后端：`https://mall.example.com`（61 个接口，Apifox 文档 coolmall.apifox.cn）
- 鉴权：Header Authorization token · 购物车为本地 Room 数据库实现（无后端购物车接口）
- 调试工具内嵌：LeakCanary（内存泄漏）+ Chucker（HTTP 抓包）
- 权限极简：仅 INTERNET/网络状态/WiFi/通知/读写存储 6 项

## 测试环境
| 环境 | 配置 |
| --- | --- |
| 真机（主） | realme RMX2205 · Android 13 · adb 已授权 |
| 模拟器（兼容） | MuMu |

## 测试账号
| 账号 | 用途 |
| --- | --- |
| 138****0002 | 短信验证码登录（验证码经 App 通知下发） |
| 138****0001 | 密码登录（凭据不入库） |

## 核心业务规则（接口层实测确认）
- 订单状态机：0待付款 → 7已取消；重复取消/已取消确认收货均被 500 拦截
- 优惠券：重复领取 500 拦截「已领取过该优惠券」；couponId=0 会报错（传 null 表示不用券）
- 创建订单响应 status=null（缺陷 BUG-016），需以详情接口为准
- 已知缺陷 51 条（见 `defects/defect-list.xlsx`），其中接口层 13 条（2026-11-20 统一口径；原稿 62 接口 / 19 条为 11-14 初稿值）
- PUSH 推送：2026-09-26 源码核查已定性——全库无推送 SDK、无统计 SDK，判「功能未实现」，归需求缺口（原"待验证"已闭环）

## 待确认项
- ~~PUSH 推送：App 是否集成推送通道待验证（app-checklist 要求三态推送测试）~~ → 已闭环，见上「功能未实现」（2026-09-26）
- 支付：接真实支付宝 SDK，测试只到支付页（BUG-002 阻塞项）




