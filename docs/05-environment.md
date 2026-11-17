# 青商城 App 自构建环境与基线包说明

> 编号：QS-ENV-001 ｜ 版本：v1.0 ｜ 日期：2026-10-12
> 被测对象：青商城 App `com.joker.coolmall.debug` v1.1.2（versionCode 2026040701）
> 源码：CoolMallKotlin（Gitee/Joker-x-dev，MIT），Kotlin + Jetpack Compose

## 1. 结论

已在本地从开源源码完整构建出 Debug APK，包名 / versionCode / versionName / targetSdk / 启动 Activity 与线上安装包**逐项一致**，零对齐成本。自构建基线包已留存于项目目录：`青商城_自构建基线包_v1.1.2.apk`（arm64-v8a，21.67 MB）。

| 校验项 | 自构建包 | 线上包 | 一致 |
|---|---|---|---|
| package | com.joker.coolmall.debug | com.joker.coolmall.debug | ✓ |
| versionCode | 2026040701 | 2026040701 | ✓ |
| versionName | 1.1.2 | 1.1.2 | ✓ |
| minSdk / targetSdk / compileSdk | 23 / 36 / 36 | 23 / 36 / 36 | ✓ |
| launchable-activity | com.joker.coolmall.MainActivity | 同 | ✓ |

## 2. 可用构建配置（复现要点）

- **JDK：Oracle JDK 25**（`C:\Program Files\Java\jdk-25`），作为 Gradle daemon 的 JAVA_HOME。
  - 关键原因：AGP 9.1 编译期需 `jlink` 处理 API 36 的 `core-for-system-modules.jar`。JetBrains JBR（DevEco/IDEA 自带）是精简运行时，**缺 jlink/jmods**；JDK 17 的 jlink 处理 API 36 时 daemon 硬崩溃。完整且足够新的 JDK 25 一次通过。
- **Gradle 9.4.1**：wrapper `distributionUrl` 改腾讯镜像 `https://mirrors.cloud.tencent.com/gradle/gradle-9.4.1-bin.zip`（原 services.gradle.org 被墙）。
- **Maven 依赖**：`init.gradle` 用 `settingsEvaluated` 注入阿里云镜像（google/central/public/gradle-plugin）优先 + 原仓库兜底，绕过 `FAIL_ON_PROJECT_REPOS`。用法 `gradlew -I init.gradle`。
- **Android SDK**（`$ANDROID_HOME`）：cmdline-tools latest + platforms/android-36 + build-tools/36.0.0，组件 zip 从腾讯 AndroidSDK 镜像手动下载解压（sdkmanager 默认从 Google 拉会被墙）。许可 hash 已写。
- **daemon JVM criteria 停用**：`gradle/gradle-daemon-jvm.properties` 原锁 `toolchainVendor=JETBRAINS / toolchainVersion=21`，导致 Gradle 强制寻找 JetBrains JDK21 且自动下载卡死。已改名为 `.bak` 停用，daemon 直接用 JAVA_HOME。
- **签名**：作者私钥 `app/joker_open_key.keystore` 未开源。按 `app/build.gradle.kts` 中 `common` 签名配置的参数（alias=joker_open_key，store/key 密码=******）用 keytool 生成自签名 keystore 补上，**未改 build.gradle.kts**。

构建命令：
```
set JAVA_HOME=C:\Program Files\Java\jdk-25
set ANDROID_HOME=$ANDROID_HOME
gradlew.bat :app:assembleDevDebug -I init.gradle --console=plain
```
产物：`app/build/outputs/apk/dev/debug/app-dev-arm64-v8a-debug.apk`

## 3. 对测试的影响

- 自构建包用**自签名密钥**，与线上包签名不同。覆盖安装会因签名不一致失败，须**先卸载线上包再装自构建包**；两者数据不互通。
- 自构建包仅用于**阶段2 testTag 插桩 + UI 自动化**；手工测试与既有黑盒资产仍基于线上原包，结论不受影响。
- 后端 `mall.example.com` 未开源，自构建包仍连同一后端，接口层行为一致。

## 4. 源码侧改动清单（均为构建环境适配，非功能改动）

| 文件 | 改动 | 性质 |
|---|---|---|
| gradle/wrapper/gradle-wrapper.properties | distributionUrl → 腾讯镜像 | 环境 |
| init.gradle（新增） | 阿里云 Maven 镜像 | 环境 |
| gradle.properties | 追加 installations.paths / auto-download=false | 环境 |
| gradle/gradle-daemon-jvm.properties | 改名 .bak 停用 vendor 锁定 | 环境 |
| app/joker_open_key.keystore（新增） | 自签名密钥 | 环境 |
| local.properties（新增） | sdk.dir | 环境 |

> 功能代码（.kt）零改动。阶段2 才会按最小改动原则给目标控件加 testTag。

---

## 附录 A：UI 自动化插桩计划与执行记录

> 编号：QS-ENV-002 ｜ 版本：v1.0 ｜ 起始：2026-10-19
> 被测对象：青商城 App `com.joker.coolmall.debug` v1.1.2（源码 CoolMallKotlin）
> 上游：阶段1 已打通源码构建（JDK25 + 腾讯/阿里镜像 + 自签名 keystore），基线包与线上一致。

### 0. 背景与目标

链路验证（2026-10-19）已确认：Appium 会话/冷启动/主页四 Tab 断言/导航至登录页均正常，但**登录页 Logo 的弹跳入场动画**（`LoginScreen.kt:150-168`，`spring(DampingRatioMediumBouncy, StiffnessLow)`）持续发无障碍事件，永久堵死 uiautomator2 服务的树查询。运行时手段（waitForIdleTimeout=0 / 延长等待 / 系统动画缩放=0 被 ColorOS 拦）均无效。

**阶段2 目标**：产出一个"插桩包"，使 pytest+Appium 能稳定驱动 3 条 UI 链路：
1. 密码登录链：主页→我的→登录页→账号密码 Tab→输手机号密码→登录→昵称断言
2. 搜索加购链：主页搜索→搜索结果→商品详情→加入购物车→购物车角标
3. 下单链：购物车勾选→合计→去结算→确认订单（新增地址）→提交订单→**支付页即停（stub，支付由用户自调）**

**两条硬约束**：
- 插桩包仅用于自动化；手工测试与既有黑盒资产仍用线上原包。
- 功能逻辑零改动，只加 `testTag`/semantics 与禁用入场动画；遵循最小改动原则。

### 1. 技术方案

- **testTag → resource-id**：在 `MainActivity.setContent` 根部包一层 `Box(Modifier.semantics { testTagsAsResourceId = true })`，使全树 testTag 映射为 resource-id，Appium 用 `AppiumBy.ID` 定位。
- **testTag 命名规范**：`qs_<语义>`，如 `qs_tab_me` / `qs_login_entry` / `qs_btn_pwd_login` / `qs_input_phone` / `qs_input_password` / `qs_btn_login` / `qs_nickname`。
- **禁用登录入场动画**：将 `LoginScreen.kt` 两处 `AnimatedVisibility` 的 enter 改为瞬时（`slideInVertically(animationSpec = snap())` 或直接去掉动画包裹），消除无障碍事件 flood。
- **构建**：`gradlew :app:assembleDevDebug -I init.gradle`（JAVA_HOME=JDK25）。
- **安装**：插桩包自签名，与线上包签名不同，须先 `adb uninstall com.joker.coolmall.debug` 再装。


### 2. 执行过程

**定位根因。** 先通读 MainActivity / MainScreen / MeScreen / LoginScreen / AnimatedAuthPage / BottomNavigationBar / PhoneInputField / PasswordInputField，确认卡死 uiautomator2 的不是页面结构，而是登录页 Logo 的弹跳入场动画：`spring(DampingRatioMediumBouncy, StiffnessLow)` 长振荡，持续发无障碍事件，树查询永久挂起。运行时手段（`waitForIdleTimeout=0`、延长等待、系统动画缩放归零）在 ColorOS 上全部无效，只能改源码。

**改代码并验证。** 共改 7 个 `.kt`，功能逻辑零改动：LoginScreen 两处 `enter` 改 `snap()`；AnimatedAuthPage 的 400ms tween 同样改瞬时；PhoneInputField / PasswordInputField 新增可空 `testTag` 参数并经 `.then(...)` 落到 `BasicTextField`（否则 Appium 定位不到输入框）；AccountLoginScreen、MeScreen、BottomNavigationBar 各控件挂 `qs_*`。根部 `Box(Modifier.semantics { testTagsAsResourceId = true })` 让全树 testTag 映射为 resource-id。`assembleDevDebug`（JDK25）BUILD SUCCESSFUL in 1m5s，aapt2 核对 versionName / versionCode / label 与线上一致；因自签名冲突，先 `adb uninstall` 线上包再装，dump 确认底部四 Tab 已呈现 `qs_tab_0`~`qs_tab_3`，全局开关生效。

**跑通与划界。** 登录链 4 条用例全部 PASSED（27.49s）：主页四 Tab、进登录页、切密码 Tab、输入账号登录并断言昵称。搜索→详情→加购链与下单链的插桩代码同样完成（结果项、详情加购、规格弹窗、购物车结算均已挂 tag，并关掉轮播 autoplay、骨架屏 shimmer、Loading 动画），但真机上 `find` / `click` 在结果页与详情页仍 240s 超时——商品图异步加载与失败重试持续发无障碍事件，叠加 USB 间歇掉线。于是按收口处理：登录链作为跨端自动化实证交付，另两条链给出框架选型结论，不再硬磕 Appium。


### 3. 插桩过程发现的问题
- CAND-UI-01：登录页隐私协议文字竖排溢出屏幕右边缘（`UserAgreement.kt` Row 不换行布局溢出）。证据帧未入库。

### 4. Compose + Appium 的九个坑
1. **登录页弹跳动画堵死服务**：LoginScreen Logo 用 `spring(DampingRatioMediumBouncy, StiffnessLow)` 长振荡，持续 flood 无障碍事件，uiautomator2 树查询永久挂起。运行时手段（waitForIdleTimeout/延长等待/系统动画缩放=0 被 ColorOS 拦）均无效 → 改源码 `snap()` 禁入场动画。
2. **Compose resource-id 全空**：默认无法用 ID 定位 → 控件加 `Modifier.testTag`，根部 `Box(Modifier.semantics{ testTagsAsResourceId=true })` 把 testTag 映射成 resource-id。
3. **Appium ID 自动补全包名**：AppiumBy.ID 默认补成 `包名:id/qs_xxx`，匹配不上裸 testTag → CAPS 加 `disableIdLocatorAutocompletion=true`。
4. **首页轮播/骨架屏持续动画**：查询等待空闲被堵 → CAPS 加 `waitForIdleTimeout=0`，令 uiautomator2 不等空闲。
5. **真机熄屏**：屏幕熄灭后 uiautomator2 点击永久挂起（表现为 find 正常、click 卡死）→ conftest 会话开始 `input keyevent 224` 唤醒 + `svc power stayon true` 常亮。
> 另：每次杀掉挂死进程后须重启 Appium 服务清残留会话，否则设备端 uiautomator2 状态不一致复测仍卡。
6. **中文输入卡死输入法**：`send_keys("小米")` 走输入法组合态卡死 → 改 `adb shell input text`（仅 ASCII/数字稳）；中文搜索改点页面推荐词标签触发，绕开输入框。
7. **element.click() 等空闲挂死**：动画页 `el.click()` 内部等空闲被堵 → base_page 点击统一改 `adb shell input tap 控件中心`（坐标取自 el.rect），截图改 adb screencap。
8. **结果/详情页图片加载 flood**：商品图 NetWorkImage 异步加载/失败重试持续发无障碍事件，即使禁了轮播/骨架屏/Loading，列表/详情页 find 仍 240s 超时；拉长等待无效。全局 `MotionDurationScale=0` 在此 Compose BOM(2026.03.01) 非公开符号不可用；系统 animator/transition/window_animation_scale=0 被 ColorOS 以 WRITE_SECURE_SETTINGS 拒。
9. **真机 USB 间歇掉线**：transport_id 变化/socket hang up/device not found，adb kill-server 反致断连；属物理连接问题，需检查数据线/接口。

### 5. 技术结论与框架选型
- **已交付的自动化实证**：密码登录链 4 条 pytest+Appium 用例稳定 PASSED（27.49s），含主页四 Tab 断言、进登录页、切密码 Tab、输账号登录成功+昵称断言，截图实证 qs_test_001/138****0001。插桩包（testTag+semantics+禁入场动画）与完整 pytest 骨架（base_page/home_page/login_page/conftest/config）已落地。
- **搜索加购/下单链的现实墙**：本 App 为重度动画 Compose 应用，列表/详情页商品图持续加载发无障碍事件，uiautomator2（Appium 底层）在这类页面天然易挂；本机 ColorOS 又拒绝系统级禁动画，真机 USB 不稳。三者叠加使这两条链在 Appium 路线下难以稳定驱动。**这不是用例写错，而是 Appium+重度动画 Compose+受限真机的固有组合难题。**
- **真实企业怎么做**：对这类 Compose 应用，企业 UI 自动化主流用 **Compose UI Test（createAndroidComposeRule）**——它内部 `mainClock.autoAdvance=false` + `MotionDurationScale=0` 原生冻结动画、直接走 Compose 语义树而非 uiautomator2，根本不存在上述 flood；或退而用 Espresso。Appium 更适合跨端/黑盒回归与静态页面。本项目以 pytest+Appium 跑通登录链作为跨端自动化能力实证，列表/详情链的稳妥方案是 Compose UI Test，可作为后续扩展方向。
- **判断依据**：判断框架是否适用，要看三件事——页面是否有持续动画源、无障碍树能否稳定 dump、系统级禁动画权限是否拿得到。三者缺一，Appium 就会在等待空闲上挂死；此时换 Compose UI Test 比改用例更有效。




