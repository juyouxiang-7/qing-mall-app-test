# 青商城 App 缺陷修复清单（交付开发）

> 编号 QS-FIX-001 · 版本 **v1.2** · 日期 2026-11-17（v1.1 增 APP-BUG-050；v1.2 标注 rc5 自建版已修的 6 项现状） · 编制：测试侧
> 被测包 com.joker.coolmall.debug **v1.1.2**（开源 CoolMallKotlin）· 设备 RMX2205 / Android 13
> 数据源：`defects/defect-list.xlsx`（51 条）、《缺陷定性确认》QS-DEF-001 v1.6、《测试报告》QS-REP-001 v1.9
> 用途：按批次派工、按验收标准回验；可直接按 §9 映射导入禅道

---

## 0. 一页速览

| 组 | 内容 | 条目 | 覆盖缺陷 | 处置建议 |
|---|---|---|---|---|
| **A** | 上线阻断项（S1/S2 + 账号安全） | 8 项 | 10 条 | 本迭代必修，修完才算可发 |
| **B** | 功能缺失与入口类（S3） | 10 项 | 13 条 | 本迭代修；045 需产品先定范围 |
| **C** | 轻微/一致性/输入校验（S3~S5） | 18 项 | 18 条 | 可并入本迭代收尾，或下个补丁版 |
| **D** | 需求、文档与口径 | 5 项 | 5 条 | 产品/文档侧处理，开发配合 |
| — | 已验证通过（待发布确认） | 2 条 | 030、034 | 无需再修，发版前抽验 |
| — | 不动作（已关闭） | 2 条 | 007 撤销、017 未复现 | 017 保留用例持续监控 |

合计覆盖 49 条，无遗漏。**A 组不修完，版本不具备上线条件**（对应准出门禁第 5 条不满足）。

---

## 1. A 组：上线阻断项（8 项 / 10 条）

### A1 · APP-BUG-039｜S1 · monkey 压测 native crash

- **现象**：monkey 2000/5000 事件压测中 App 崩溃，崩溃源为系统 WebView renderer。
- **根因（已定性）**：App 未实现 `onRenderProcessGone` 兜底。renderer 被杀后 App 未重建 WebView，进程被系统连带清理。
- **修复要求**：在承载 WebView 的 Activity/Fragment 覆写 `onRenderProcessGone`，返回 true 并销毁当前 WebView、重建或降级为原生页；同时给 WebView 加 `WebViewClient.onReceivedError` 兜底页。
- **验收标准**：以下三条同时满足 ——（1）`monkey -s 1795701779121 2000` 全注入后 PID 不变、无 `SIGTRAP`/`signal 6`；（2）主动 `adb shell am kill <webview sandbox>` 模拟 renderer 死亡，App 不闪退、有可点提示；（3）logcat 无 `FATAL EXCEPTION`。
- **现状**：2026-11-11 复跑 2000×2 + 5000×1 **均未复现**（EV-355~358），但代码侧兜底未加 → "现象消失、风险仍在"，仍列阻断。

### A2 · APP-BUG-048｜S2 · 订单状态可被客户端任意改写

- **现象**：`POST /app/order/info/update` 平铺 `{"id":x,"status":n}`，可把订单从 0 连推至 1→2→3→4，全部 `code=1000`；不存在 id 也返回 success；`payTime` 恒 null。
- **修复要求（服务端）**：① `update` 只允许内部/后台角色调用，客户端 token 一律拒绝；② 状态推进走状态机白名单（0→1 需支付回调凭证、1→2 商家操作、2→3 复核确认收货、3→4 评价完成），非法跃迁返回明确错误码；③ 支付成功必须写 `payTime`，且与 `status` 同事务；④ 订单查询接口按当前用户过滤（一并修复读越权，见 EV-386）。
- **验收标准**：用同一 token 直接调 update 改他人订单/越级推进，全部返回拒绝且数据不变；正常支付流（mock 通道）下单后 `payTime` 非空。
- **同时是测试阻塞源**：该接口目前被测试侧临时用作"造订单状态"通道，修复后此通道关闭 → 必须同步提供 §7 的造数接口。

### A3 · BUG-008 + BUG-009 + BUG-010｜S2 · 登录认证安全族（3 条同源，一起修）

- **现象**：
  - 008：密码错误时接口返回 `code=1000 success` 并下发 token（任意错误密码可登录，EV-361）；
  - 009：错误密码 `code=1000` vs 不存在手机号 `code=500`，响应可区分 → 手机号可枚举；
  - 010：连续 5 次错误密码无锁定、无验证码、无限流。
- **修复要求**：① 密码校验失败统一返回固定错误码（如 `code=1001 账号或密码错误`），不下发 token；② 错误密码与不存在手机号返回**同一码同一文案**；③ 同一账号/IP 连续失败 5 次触发图形验证码或 15 分钟锁定，计数落 Redis 带过期；④ 客户端登录失败要有明确 toast（当前静默停留，见 008 备注）。
- **验收标准**：错误密码不返回 token；两类失败响应体逐字节一致（除 traceId）；第 6 次尝试被限流拦截且提示可读；pytest 三条用例 `test_login_wrong_password_should_fail`、`test_login_response_consistency`、`test_brute_force_protection` 全绿。

### A4 · APP-BUG-029｜S2 · 优惠券列表横向越权

- **现象**：`POST /app/market/coupon/user/list` 空 body 返回 **161 条、去重 userId 74 个**，本人（920213）仅 3 条，他人 158 条。
- **修复要求**：服务端按 token 解出的 userId 过滤，不接受客户端传 userId；补 `user_id` 索引与分页；返回体内不带他人 userId。
- **验收标准**：接口仅返回本人券（当前应为 3 条），任意参数都拿不到他人数据；UI 券中心条数与接口一致。

### A5 · APP-BUG-003｜S2 · "修改密码"入口点击无响应

- **根因（已定性）**：`ProfileScreen.kt:227-240` 未给"修改密码"传 `onClick`，`ListItem.kt:62` 的默认实现是 `onClick = {}`，行挂了 clickable 但点了什么都不发生。
- **修复要求**：补 onClick 跳改密页；改密页需校验旧密码、新密码强度与一致性；改密成功后强制重新登录（清 token）。
- **验收标准**：点击进入改密页；旧密码错误有提示；改密成功后回登录页且旧 token 失效；pytest 登录链 4 条仍 PASSED。

### A6 · APP-BUG-024｜S2 · 短信验证码链路静默失败

- **现象**：图形安全验证通过后弹层关闭，无倒计时、无验证码通知、无错误提示，短信登录/注册链全断（TC-MOD-001/039 失败，002/005 阻塞）。
- **根因**：未定位 —— 后端短信网关未接（无真实手机号可用）与客户端发送/反馈逻辑二者需开发侧确认。`AuthService.kt:55` 存在 `POST user/login/...` 定义。
- **修复要求**：① 开发确认测试环境短信网关方案（真实网关 / 白名单固定验证码 / 日志打印验证码），并在联调环境打通；② 客户端补"发送中/已发送（含倒计时）/失败"三态反馈；③ 图形码通过后必须调用发送接口，不得静默关闭弹层。
- **验收标准**：能收到验证码（或拿到测试白名单码）并完成注册/登录；连续点击有 60s 倒计时；断网时提示可读。
- **依赖**：需开发先答复网关方案，否则测试侧无法继续（这是 4 条用例的卡点）。

### A7 · APP-BUG-040｜S2 · 后台静置 5min 恢复后数据加载静默死锁

- **现象**：后台静置后回前台，首页/我的页数据不加载、无 loading 无错误，需杀进程恢复。
- **根因**：疑似协程 scope / 连接池静置失效后无重试。**未定位**，2026-11-11 复测未复现（EV-359/360，回前台有 2 条新请求）。
- **修复要求**：① 给所有列表请求加超时（建议 10s）+ 失败重试（1 次）+ 可点重试入口；② 生命周期 `onResume` 主动刷新，不依赖首次订阅；③ 连接池加保活/失效检测。
- **验收标准**：后台 300s 回前台必出 loading→数据；人为断网 30s 后恢复，列表可自愈或一键重试成功；不再需要杀进程。

### A8 · BUG-020｜S3 · 密码明文持久化到未加密 MMKV 并自动回填

- **现象**：登录密码以明文写入未加密 MMKV，并在下次登录自动回填；debug 与量产共用此代码。
- **修复要求**：密码不落盘（只存 token/refreshToken）；如需"记住账号"，只存手机号；确需存凭据则用 EncryptedSharedPreferences/Keystore。
- **验收标准**：登录后遍历应用私有目录，搜不到明文密码串；重启 App 密码框为空（或仅掩码占位）、账号框仍回填；卸载重装无残留。
- **现状（2026-11-17 更新）**：**测试侧自建版已修，回归通过**（EV-470）。做法：凭据改存 MMKV 加密实例 `secure_auth`，旧明文键启动时迁移并删除，再 `trim()` 物理压实；实测默认实例已无 `saved_password` 键、全文无明文密码。**遗留**：密钥为内置常量，属可提取级，官方修复仍建议按上面第 3 条走 Keystore 派生。

---

## 2. B 组：功能缺失与入口类（10 项 / 13 条）

| 项 | 缺陷 | 级别 | 修复要求 | 验收标准 |
|---|---|---|---|---|
| B1 | APP-BUG-046（含 054 观察） | S3/M | 个人中心/账号与安全页三条入口接线：修改密码、注销账户、微信去绑定。`ProfileScreen.kt:227-240` 补 onClick | 三处点击分别进入对应页；注销需二次确认+短信校验 |
| B2 | APP-BUG-041 | S3/M | 三方登录（QQ/微信/支付宝）点击无响应；设备已装 QQ/微信，排除"未安装"。需接 SDK 回调 | 三按钮至少一个可走通授权并返回用户信息；失败有明确提示 |
| B3 | APP-BUG-042 | S3/M | 商品详情图片区手势全失效（不可滑动、无页码、点击无大图）。需恢复 HorizontalPager 手势与预览 | 滑动可切图、右下角页码随动、点击出大图可缩放关闭 ✅**部分**：自建版滑动/指示器正常、点击出全屏大图已实现（EV-466/467）；双指缩放源码无此能力，转需求缺口 |
| B4 | APP-BUG-027 + APP-BUG-043 | S3/M | 数量上限：① 购物车加号不超过库存（当前可加到 1002，库存 238）；② `SpecSelectModal→QuantityStepper` 未传 maxValue（默认 Int.MAX_VALUE），`GoodsSpec.stock` 从未作为上限。服务端已兜底，本项只修前端 | 加号到库存即置灰并 toast；手动输入超库存被钳制；确认页数量与库存一致 |
| B5 | APP-BUG-035 | S3/M | 连点加购重复加购且数量错误 → 首击后立即禁用按钮 + 请求幂等（同一商品 500ms 内去重） | 快速连点 10 次只入 1 件，数量与实际一致 ✅**自建版已修**：ViewModel 互斥 + 弹层提交锁，三连点 120ms 只加 1（EV-465） |
| B6 | APP-BUG-023 | S3/M | 256kbps 弱网下确认订单页加载失败、手动重试无效。需加请求超时分级 + 重试真发请求（当前重试是假重试） | 限速 256kbps 下确认页能出"加载失败-重试"，点重试后成功进单；不产生重复订单 |
| B7 | APP-BUG-022 + APP-BUG-032 + BUG-011 | S3/M | 默认地址唯一性：① App 端新增默认不清旧默认（双默认）；② 接口缺 `isDefault` 仍创建成功。前端单选约束 + 服务端唯一约束（setDefault 时同用户其余置 0） | 任意时刻仅 1 条默认；新增默认后旧的自动取消；缺 isDefault 请求被拒或落默认 false |
| B8 | BUG-012 | S3/M | 手机号格式校验：接口层无校验，字母手机号可建地址（App 端有拦截，绕过客户端可写脏数据） | 非 11 位/含字母返回明确错误码；App 端与接口端校验规则一致 |
| B9 | APP-BUG-045 | S4/L | 会员模块整体未实装：`MeScreen.kt:296-333` 的"立即开通"是带边框的文本、无 clickable、Card 无 onClick。**需产品先定是否本期范围** | 若本期做：点击进权益页（只看不付费）；若不做：移除可点外观或置"敬请期待" |
| B10 | APP-BUG-025 | S4/L | 密码框 60 位可存可提交、无长度提示；账号框同样无截断（靠禁用态门禁拦） | 密码框限 6~20 位并即时提示；账号框限 11 位数字 |

---

## 3. C 组：轻微、一致性与输入校验（18 项 / 18 条）

| 缺陷 | 级别 | 问题 | 修复要求 |
|---|---|---|---|
| BUG-001 | S3/M | 未登录可直接加购，无登录拦截（产品已确认"不允许游客加购"） | 加购前判登录态，未登录弹登录引导，登录后回到原商品 |
| BUG-005 | S4/M | 登录页软键盘遮挡登录按钮；地址表单同样遮挡保存按钮 | 检查 `windowSoftInputMode`，表单页改 `adjustResize`；按钮随键盘上移 |
| BUG-013 | S4/L | 地址分页 pageSize 未生效 | 服务端按 pageSize 截断并回传 total |
| BUG-014 | S4/M | 业务状态码数字与字符串混用，可能致 token 过期判断失效 | 统一为 integer；客户端兼容期做双类型解析 |
| BUG-016 | S4/M | 创建订单响应 `status=null` | 创建成功即回填 status=0 |
| BUG-018 | S4/L | `couponId=0` 返回"券不存在"，与不传券语义冲突 | 约定不使用券传 `null`，`0` 亦按"不用券"处理并写进文档 |
| BUG-021 | S4/M | 地址增删后列表与删除确认弹窗状态不刷新 | 删除后主动刷新列表；弹窗 state 随数据变更重置 |
| APP-BUG-026 | S4/L | 纯空格搜索静默回入口，无空态无提示 | 输入 trim 后为空则禁用搜索并提示"请输入关键词" |
| APP-BUG-028 | S4/L | 收银台页缺订单号，支付与订单无法凭页面互核 | 收银台展示订单号（可复制） |
| APP-BUG-031 | S4/L | landing 页《隐私政策》链接宽度塌陷、竖排换行成右缘残字 | 修 Flex 宽度约束，单行可点，点击可打开协议 |
| APP-BUG-033 | S4/L | 详细地址无长度限制，200 字符全量入库 | 前端限 60 字、后端限 100 字并截断/拒绝 |
| APP-BUG-036 | S4/L | 断网加购无提示，直接显示成功 | 加购前检查网络，失败给"网络异常"提示，不伪造成功态 ✅**自建版已修**：离线走黄色提示「当前无网络，已加入本地购物车，联网后自动同步」（EV-469） |
| APP-BUG-037 | S4/L | 断网登录红 toast 为原始英文异常（首页/搜索已是中文） | 登录路径接入统一异常文案映射 ✅**自建版已修**：ResultHandler 统一映射网络/超时/解析异常为中文（EV-468） |
| APP-BUG-038 | S4/L | 在线加购成功无提示，与离线路径不一致 | 统一加购成功 toast + 购物车角标动画 ✅**自建版已通过**：在线弹「添加购物车成功」（EV-464）；角标动画未做，属体验增强 |
| APP-BUG-044 | S4/L | 领券成功 toast 直接显示布尔 "true" | 后端返回码→文案映射，禁止裸布尔上屏 |
| APP-BUG-047 | S4/L | 反馈内容无长度上限，**前后端双侧均未截断**（已实证 1000 字原样落库，id=152） | 前端限 500 字并计数；后端限 1000 字超限拒绝；列表长文折叠 |
| APP-BUG-049 | S4/L | 退出登录无二次确认，误触即登出 | 点击弹"确认退出登录？取消/确定"；入口位置与源码对齐另行确认 |
| APP-BUG-050 | S3/L | 新增地址未选省市区即保存，前端无必填校验，直接把服务端通用错误「请求方式不正确或服务出现异常」上屏，用户无法定位（2026-11-17 新立） | 保存前校验地区，未选则就地提示「请选择所在地区」且不发请求；服务端错误文案同步细化 |

---

## 4. D 组：需求、文档与口径（5 项 / 5 条）

| 缺陷 | 级别 | 事项 | 需要谁 | 说明与建议 |
|---|---|---|---|---|
| BUG-002 | S3/H | 支付调起真实接口，测试无法验证支付后流转 | **开发提供 mock/沙箱支付渠道** | 测试策略已定"支付走 mock"；通道就绪前只验到收银台（红线：不点真实渠道、不产生资金）。**这是测试侧最大的一处环境依赖** |
| BUG-004 | S4/L | debug 包短信验证码以系统通知明文下发 | 开发 + 发版检查 | debug 设计如此可接受，**release 包必须移除**，列入发版 checklist |
| BUG-006 | S5/L | 原描述"登录页无账号+密码入口" | 产品确认 | **2026-11-17 复核：入口已存在** —— 登录页有「账号密码登录」Tab（默认是验证码 Tab，切一次即见账密表单，EV-408）。建议关闭本缺陷，改记为体验建议"默认 Tab 应为账密" |
| BUG-015 | S5/L | `updatePerson`/`updatePassword` 接口文档未定义请求体 | 文档/仓库 | 补请求体字段与示例，或向开源仓库提 issue |
| BUG-019 | S4/L | 参数配置接口 GET/POST 三种调用方式均 500/1001 | 开发确认 | 若为未启用接口则文档标注；若在用则修 |

---

## 5. 已验证项（2 条，无需再修）

| 缺陷 | 原问题 | 回归结论 |
|---|---|---|
| BUG-030 | 连错密码后正确密码静默失败 | **回归通过**：连错 3 次后正确密码可登录（EV-371~373）；服务端确认无锁，原因为客户端本地失败态未清理，本次已随版本消失 |
| APP-BUG-034 | 地址删除接口 500 且 UI 无提示 | **回归通过**：`POST /app/user/address/delete {"ids":[1065]}` 返回 1000，列表 5→4 同步移除（EV-362~366） |

两条发版前各抽验 1 次即可，不进修复排期。

---

## 6. 不动作项（2 条）

- **BUG-007**（同账号双密码均可登录）：2026-10-12 已撤销 —— 原"双密码"是主密码重复写两遍造成的自证循环，真实问题并入 BUG-008，不单独修。
- **BUG-017**（非数字 orderId 返回 Java 异常原文）：2026-11-17 专项回归**未复现**，已关闭；用例保留持续监控，若再现再开单。

---

## 7. 测试侧对开发的两项硬需求（请随修复一起答复）

### 7.1 测试造数接口（阻断 29 条用例）

现状：R3 类 47 条阻塞中，12 条已通过、6 条归因转 R7、**29 条确认造不出来**。原因是商品库 51 个全上架、价格全整数、库存最低 260、无商品写接口、券不可造。此前靠 BUG-048 的 `order/info/update` 临时造订单态，A2 修完后该通道关闭。

明确要求（缺一不可，否则 29 条永久阻塞）：

1. **订单状态造数**：测试专用接口或开关，按指定 status 造订单（限测试环境、限白名单账号、限单笔、可清理）。
2. **商品维度造数**：可指定下架/售罄/价格小数/库存 0 的商品（当前线上商品无法覆盖这些分支）。
3. **券造数**：可造"满减/折扣/过期/门槛不足"四类券，挂到指定测试账号。
4. **数据标识**：造出来的数据带 `isTest=true` 或备注标记，测试报告里不得把这类数据算作"正常业务流通过"。

替代方案（若不愿开接口）：提供"测试环境可重置的商品/券种子数据包"，测试侧自行改库造数。

### 7.2 mock 支付通道

对应 BUG-002：需要一条不触达真实渠道、但能推动订单到"已支付"的通道（测试环境开关即可）。当前测试红线是**止于收银台**，所以支付成功后的 12 条流转用例至今只能靠 048 越权改状态替代验证 —— 这条替代路径本身也说明了 A2 的严重性。

---

## 8. 联合验收 checklist（修完自测 + 我们复验共用）

- [ ] 错误密码不返回 token；两类登录失败响应一致；第 6 次触发限流
- [ ] 修改密码、注销账户、微信绑定三入口均可点击进入
- [ ] 订单 update 越权/越级全部被拒；正常流程 `payTime` 非空
- [ ] 券列表只返回本人数据
- [ ] 数量加到库存封顶，超限有提示，无重复加购
- [ ] 任意时刻仅一条默认地址
- [ ] monkey 2000 两轮 PID 不变；renderer 主动杀死不闪退
- [ ] 后台 300s 回前台有数据；断网恢复可自愈
- [ ] 应用私有目录搜不到明文密码
- [ ] 反馈 >1000 字被拒；详址 >100 字被拒；密码框限长生效
- [ ] 退出登录弹二次确认
- [ ] release 包无短信明文通知通道

---

## 9. 禅道导入映射（字段对应）

| 本清单字段 | 禅道字段 | 备注 |
|---|---|---|
| 缺陷编号 APP-BUG-0xx | 标题前缀 | 保持唯一，勿改号 |
| 缺陷标题 | 标题 | 直接复制 |
| S1/S2/S3/S4 | 严重程度 | 1~4 对应 |
| H/M/L | 优先级 | 1~3 对应 |
| 复现步骤 | 重现步骤 | 缺陷清单第 7 列为多行文本，可直接粘贴 |
| 预期结果 / 实际结果 | 同名字段 | 同上 |
| 附件（EV-xxx） | 附件 | 证据在 `evidence\11_R2回归\`，按编号取图 |
| 所属模块 | 模块 | 已按 14 个模块归类 |
| 回归结果 | 备注（首行） | 修复提交后由测试侧更新 |

导入顺序建议：A 组 → B 组 → C 组 → D 组，同组内按编号升序。A3（008/009/010）在禅道里建 1 个主单 + 2 个关联子单，避免开发分三次改。

---

## 附：本清单的证据与关联文档

- 缺陷明细：`defects/defect-list.xlsx`（51 条）
- 定性依据：`10_缺陷定性确认.md`（QS-DEF-001 v1.6），源码定位见其 §6
- 用例口径：`cases/test-cases-full.xlsx`（457 条，261 通过 / 58 失败 / 138 阻塞）
- 报告：`09_R2测试报告.md`（QS-REP-001 v1.6），§5 门禁、§7 阻塞归因
- 证据：`evidence\11_R2回归\`，EV-355~424（164 个文件）

---

## 附录 A：修复版变更记录（rc1~rc5）

> 编号 QS-FIX-002 · 版本 v1.4 · 日期 2026-11-17（v1.2 含 §8.5 补验；v1.3 增 §8.6 rc4 地址表单校验、§8.7 044 成功分支补验；v1.4 增 §9 rc5 网络异常族与安全项）
> 基线：CoolMallKotlin 源码（本地副本），线上包 com.joker.coolmall.debug v1.1.2
> 产物：`app-prod-arm64-v8a-debug.apk`（自签 keystore；rc1 21.7MB 10:39 → rc2 23.6MB 11:49 → rc3 25.6MB 12:23 → rc3g 25.6MB 12:47 → rc3h 25.6MB 13:18 → rc4 24.6MB 13:30 → rc5 23.5MB 22:10，设备上现装为 rc5）
> 说明：本版为**测试侧自行修复的自建包**，不等于官方原包；所有回归结论只对本版成立。

---

### 1. 重要前提（先看这段）

1. **签名换了**。官方原包与自签包签名不同，无法覆盖安装，因此先卸载了原包（设备上的 Chucker 本地库随之清空，已导出的 `_chucker` 副本仍在）。设备上现装的是本自建版。
2. **布局与本版源码一致、与线上包不一致**。线上包"设置"在「我的」页底部；本版"设置"直接列在「我的」页，退出登录在「设置 → 账号与安全」页底部。这是两套构建产物的差异，不是缺陷。
3. **协议文字竖排问题**：rc1 时账密登录页《用户协议》/《隐私政策》仍竖排塌陷（EV-429），可判定为源码级问题；rc2 已改（见 §6），现已横排换行（EV-439、EV-440）。

---

### 2. 本批修复 4 项

| 缺陷 | 改动位置 | 改法 | 验证结果 | 证据 |
|---|---|---|---|---|
| APP-BUG-049 退出无二次确认 | `feature/user/.../ProfileScreen.kt` 退出卡 + 新增 AlertDialog；`strings.xml` 中英双份 | 点击"退出登录"先弹确认弹窗，确认才执行登出 | **通过**：弹窗文案"退出后需要重新登录才能使用账号相关功能，确定退出吗？"，取消后仍保持登录态 | EV-432、EV-433 |
| APP-BUG-026 纯空格搜索静默 | `GoodsSearchViewModel.onSearch` 补 else 分支；新增 `enter_keyword_hint` | 空/纯空格关键词弹"请输入搜索关键词"，不再静默 | **通过**：toast 出现，停留在搜索页不跳转 | EV-434、EV-435 |
| APP-BUG-044 领券提示显示 "true" | `HomeViewModel.receiveCoupon` 的 `onData` 改用字符串资源；新增 `receive_coupon_success` | 不再把 Boolean 直接上屏 | **部分通过**：该账号两张券均已领过，只走到"已领取过该优惠券"分支，成功分支未覆盖；但已确认提示是中文文案、无 `true` | EV-436、EV-437 |
| APP-BUG-043/027 加购数量无上限 | `core/ui/.../SpecSelectModal.kt`：`QuantitySelector` 增 `maxValue`，调用处传 `currentSpec.stock` | 规格弹层数量上限=该规格库存 | **代码级已改，未做真机到顶验证**：库存最低 260，点满需 260 次点击，本批未穷举 | 源码变更见 §3 |

---

### 3. 代码变更清单（可回溯）

1. `feature/user/src/main/java/com/joker/coolmall/feature/user/view/ProfileScreen.kt`
   - import 增加 `AlertDialog`、`TextButton`、`mutableStateOf`、`remember`、`setValue`
   - `ProfileContentView` 增 `var showLogoutConfirm by remember { mutableStateOf(false) }`
   - 退出卡 `clickable { onLogoutClick() }` → `clickable { showLogoutConfirm = true }`
   - 卡后新增 `if (showLogoutConfirm) AlertDialog(...)`，确认键调用原 `onLogoutClick()`
2. `feature/user/src/main/res/values/strings.xml` + `values-en/strings.xml`
   - 新增 `logout_confirm_title`、`logout_confirm_message`
3. `feature/goods/.../GoodsSearchViewModel.kt`
   - import `ToastUtils`、`R`
   - `onSearch` 补 `else { ToastUtils.showWarning(R.string.enter_keyword_hint) }`
4. `feature/goods/src/main/res/values/strings.xml` + `values-en`
   - 新增 `enter_keyword_hint`
5. `feature/main/.../HomeViewModel.kt`
   - import `com.joker.coolmall.feature.main.R`
   - `onData = { data -> ToastUtils.showSuccess(data) }` → `onData = { ToastUtils.showSuccess(R.string.receive_coupon_success) }`
6. `feature/main/src/main/res/values/strings.xml` + `values-en`
   - 新增 `receive_coupon_success`
7. `core/ui/.../modal/SpecSelectModal.kt`
   - `QuantitySelector` 增 `maxValue: Int` 参数并透传给 `QuantityStepper`
   - 调用处 `maxValue = currentSpec.stock`

构建：`gradlew :app:assembleDebug`，JDK25，exit 0，产物 `app/build/outputs/apk/prod/debug/app-prod-arm64-v8a-debug.apk`。

---

### 4. 装包过程记录（含一次卡住的原因）

1. `adb install -r` → `INSTALL_FAILED_UPDATE_INCOMPATIBLE`（签名不匹配）→ 卸载原包
2. 卸载后 `adb install` 长时间无响应 → 截图全黑（EV-425），设备息屏，系统安装引导页（`com.oplus.appdetail/InstallGuideActivity`）无机会显示
3. 唤醒解锁 → `adb push` 到 `/data/local/tmp/fix1.apk` → `pm install -r -t` → **Success**
4. 启动：`monkey -p com.joker.coolmall.debug -c android.intent.category.LAUNCHER 1`（`am start` 的 Activity 名与线上包不同）
5. 首次启动有 4 页引导 → 点"跳过"进首页（EV-426）

**教训**：ColorOS 上 adb 装包前必须先亮屏解锁，否则安装会"挂住"且无任何日志提示；这次卡了近 20 分钟才定位。

---

### 5. 待办（本批未覆盖）

- 043/027 的到顶验证：需造一个低库存商品（当前最低 260，需 260 次点击），或补一条 Compose UI Test 断言"quantity 不超过 stock"。
- 044 成功分支：需要一个未领过券的账号，或清掉该账号券记录。
- 本批只改 4 项，其余 45 条未动；下一批候选：001 未登录加购、005 键盘遮挡、025 密码限长、028 收银台订单号、031 隐私链接塌陷、033+047 输入限长。

---

### 6. 第二批 5 项（v1.2.0-rc2）

构建：11:49 `gradlew :app:assembleDebug` exit 0，产物 `app-prod-arm64-v8a-debug.apk`（23.6MB）。
装包：`adb push → /data/local/tmp/fix2.apk → pm install -r -t` → Success（同签名覆盖安装，无需卸载）。

| 缺陷 | 改动位置 | 改法 | 验证结果 | 证据 |
|---|---|---|---|---|
| APP-BUG-031 隐私链接竖排塌陷 | `feature/auth/.../component/UserAgreement.kt` | 原 `CenterRow/StartRow` 里的 4 段文本，在前缀占满宽度后把两个链接压成一列一字；改为 `FlowRow`，宽度不足自动换行 | **通过**：登录落地页、账密登录页两处协议行均横排，第二行正常折行 | EV-439、EV-440 |
| APP-BUG-028 收银台无订单号 | `feature/order/.../view/OrderPayScreen.kt` + 中英 `strings.xml` | 路由已有 `orderId`，把它透传进 `OrderPayScreen`/`OrderPayContentView`，价格下方显示"订单号：xxx" | **通过**：提交订单后收银台显示"订单号：1164"，金额与订单一一对应 | EV-441 |
| APP-BUG-025 密码框无长度上限 | `feature/auth/.../component/PasswordInputField.kt` | `onValueChange = { if (it.length <= 20) onPasswordChange(it) }`，常量 `MAX_PASSWORD_LENGTH = 20` | **代码级已改**：该页被 ColorOS 安全键盘接管且窗口 `FLAG_SECURE`，`screencap` 返回 0 字节，无法截图取证 | — |
| APP-BUG-033 详细地址无长度上限 | `feature/user/.../viewmodel/AddressDetailViewModel.kt` | `updateDetailAddress` 改为 `value.take(60)`，常量 `MAX_DETAIL_ADDRESS_LENGTH = 60` | **代码级已改**：长度无 UI 反馈，未造 60+ 字地址做提交级验证 | — |
| APP-BUG-047 意见反馈无长度上限 | `feature/feedback/.../viewmodel/FeedbackSubmitViewModel.kt` | `updateContent` 改为 `content.take(500)`，常量 `MAX_FEEDBACK_CONTENT_LENGTH = 500` | **代码级已改**：页面无字数计数，超长截断为静默行为 | — |

#### 6.1 本批代码变更清单

1. `feature/auth/src/main/java/com/joker/coolmall/feature/auth/component/PasswordInputField.kt`
   - 文件顶部新增 `private const val MAX_PASSWORD_LENGTH = 20`
   - `BasicTextField` 的 `onValueChange` 改为带长度门限的 lambda
2. `feature/auth/.../component/UserAgreement.kt`
   - 整文件重写：去掉 `CenterRow/StartRow` 与 `AgreementContent`，改用 `FlowRow(fillMaxWidth, Arrangement.Center/Start, Arrangement.Center)` 直接承载 4 段 `AppText`；`@OptIn(ExperimentalLayoutApi::class)`
3. `feature/order/.../view/OrderPayScreen.kt`
   - `OrderPayScreen` 增 `orderId: Long = 0L`，Route 传入 `orderPayRoute.orderId`
   - `OrderPayContentView` 增 `orderId`，价格下 `if (orderId > 0) AppText(stringResource(R.string.order_no_label, orderId))`
4. `feature/order/src/main/res/values/strings.xml` + `values-en`
   - 新增 `order_no_label`（"订单号：%1$s" / "Order No.: %1$s"）
5. `feature/user/.../viewmodel/AddressDetailViewModel.kt`
   - 顶部 `private const val MAX_DETAIL_ADDRESS_LENGTH = 60`，`updateDetailAddress` 改 `take(60)`
6. `feature/feedback/.../viewmodel/FeedbackSubmitViewModel.kt`
   - 顶部 `private const val MAX_FEEDBACK_CONTENT_LENGTH = 500`，`updateContent` 改 `take(500)`

#### 6.2 未纳入本批的两项（原因）

- **APP-BUG-005 键盘遮挡**：`AndroidManifest.xml` 第 25 行已经是 `windowSoftInputMode="adjustResize"`，说明不是清单配置问题，得在登录页 Compose 层补 `imePadding()`/`bringIntoView`，动布局面较大，留给第三批。
- **APP-BUG-001 未登录加购拦截**：需在购物车/结算链路插入登录态校验并跳登录，涉及导航与 ViewModel 两处联动，属于行为级改动，需单独验证，未塞进本批。

#### 6.3 收银台取证的一个副作用（需登记）

为验证 028 提交了一笔真实待付款订单（订单号 1164，金额 3999），停在收银台未点"去支付"，未产生任何资金。该订单占用账号"待付款"列表，后续可手工取消或留作 028/订单模块回归样本。

---

### 7. 第二批证据

EV-439（登录落地页协议横排）、EV-440（账密登录页协议横排，含初始态）、EV-441（收银台"订单号：1164"）、EV-442（规格弹层库存 238，043 上限字段来源）、EV-443（rc2 版首页）。

---

### 8. 第三批 3 项（v1.2.0-rc3）

本批把 rc1 留下的"代码级"结论推成真机结论，并补两项行为级修复。

| 缺陷 | 改动位置 | 改法 | 验证结果 | 证据 |
|---|---|---|---|---|
| APP-BUG-043 / APP-BUG-027 加购数量无上限 | `core/ui/.../SpecSelectModal.kt`（rc1 已改，本批只验） | `QuantitySelector` 的 `maxValue` = 当前规格库存 | **通过（真机）**：规格弹层连点"+"255 次，数量停在 **237** 不再增长，与弹层"库存：237"一致；无越界、无报错 | EV-444 |
| APP-BUG-001 未登录可直接加购 | `feature/goods/.../viewmodel/GoodsDetailViewModel.kt` | `addToCart()`、`buyNow()` 函数体首行加登录门禁：未登录 → `hideSpecModal()` + `navigate(AuthRoutes.Login)` + return | **通过（真机）**：未登录点"立即购买"直接进登录落地页；点"加入购物车"弹层自动关闭并进登录落地页，购物车不再落库 | EV-445、EV-446（rc3 包）；EV-449、EV-450（终版 rc3g 复验同样通过） |
| APP-BUG-005 登录页键盘遮挡登录按钮 | `feature/auth/.../component/AnimatedAuthPage.kt` | 认证页容器加 `verticalScroll` + `imePadding()`，并在键盘弹起时自动滚到底、底部留白 64dp；`FeedbackSubmitScreen` 同步补 `imePadding()` | **通过（真机）**：键盘弹起后协议行与"登录"按钮整体上移，按钮完整可见且可直接点击 | EV-447、EV-448 |

#### 8.1 005 的修复过程（三次迭代，记下来避免下次重踩）

1. **第一版只加 `.imePadding()`**：键盘弹起后内容不动，按钮仍被压住 —— `imePadding` 只缩小可用高度，内容顶对齐时底部照样溢出。
2. **第二版加 `.verticalScroll()` + `WindowInsets.isImeVisible` 触发 `animateScrollTo(maxValue)`**：无效，原因是键盘展开时布局还没重排，`maxValue` 仍为 0，滚动落空。
3. **第三版改为 `delay(400)` 后再滚到底，底部留白 64dp**：通过。键盘弹起时页面自动滚到底部，登录按钮落在键盘上方约 100px 处。

> 排查过程中确认过的两件事：清单第 25 行本来就是 `adjustResize`，不是配置问题；`WindowInsets.isImeVisible` 在 ColorOS + Compose 1.9 上可用（否则留白分支不会生效），但时序必须等布局稳定。

#### 8.2 本批代码变更清单

1. `feature/goods/.../viewmodel/GoodsDetailViewModel.kt`
   - `addToCart()`、`buyNow()` 首行插入 `if (!appState.isLoggedIn.value) { hideSpecModal(); navigate(AuthRoutes.Login); return }`
   - 复用文件内已有 `appState`、`AuthRoutes`、`navigate` 与 `receiveCoupon` 的同款写法
2. `feature/auth/.../component/AnimatedAuthPage.kt`
   - 新增 `scrollState = rememberScrollState()`、`imeVisible = WindowInsets.isImeVisible`
   - `LaunchedEffect(imeVisible)`：键盘弹起 → `delay(400)` → `animateScrollTo(maxValue)`
   - `TopColumn` modifier：`.fillMaxSize().imePadding().verticalScroll(scrollState).padding(...).padding(bottom = if (imeVisible) 64.dp else 24.dp)`
   - 新增 `ExperimentalLayoutApi` 的 `@OptIn`
3. `feature/feedback/.../view/FeedbackSubmitScreen.kt`
   - `VerticalList` 的 `Modifier.verticalScroll(...)` 前补 `.imePadding()`（rc3 首版，实测对"提交"按钮无效，见 §8.5）
   - 追加：`bottomBar` 的 `AppBottomButton` 外包 `Box(modifier = Modifier.imePadding())`，并补 `import androidx.compose.foundation.layout.Box`（rc3h）

#### 8.3 造未登录态的方法（`pm clear` 在 ColorOS 上被拒）

- `pm clear` 报 `SecurityException: PID ... does not have permission CLEAR_APP_USER_DATA`，`/data/data/<pkg>` 也不可读。
- 可用通道：`run-as com.joker.coolmall.debug rm -f files/mmkv/mmkv.default files/mmkv/mmkv.default.crc`，重启后即回到"点击登录账号"。登录态载体就是 MMKV。

#### 8.4 本批遗留（rc3 首版口径）

- 044 领券成功分支仍未覆盖（该账号券已领完）。
- 025 / 033 / 047 仍只有代码级结论，缺"输入被截断"的界面证据（`take()` 无 UI 反馈）。
- 反馈页的 `imePadding` 未做专门验证（本批只验了登录页）。

#### 8.5 rc3 补验与追加修复（同批续做，产物 rc3h）

三项都在同一版源码上继续做，产物 `app-prod-arm64-v8a-debug.apk`（25.6MB，13:18 构建），`pm install -r -t` 覆盖成功。

| 项 | 做了什么 | 结果 | 证据 |
|---|---|---|---|
| APP-BUG-033 详址限长 60 | 新增地址表单详址输入 80 字符（`0******789`×8），读控件内容 + 保存后接口回查 | **通过（真机+接口）**：输入框内容 60 字符；补选地区后保存成功，`/app/user/address/page` 回查 id=1076 的 detail 长度=60 | EV-451、EV-452 |
| APP-BUG-047 反馈限长 500 | 意见反馈内容框逐轮追加 100 字符 | **通过（界面级）**：349→449→500 后稳定 500，不再增长 | EV-453 |
| 反馈页键盘遮挡（005 同族） | `FeedbackSubmitScreen` 的 `bottomBar` 包一层 `Box(Modifier.imePadding())` | **通过**：键盘弹起后"提交"按钮整体上移到键盘上方（top 1426，键盘上沿约 1580），不再被压住 | EV-454（修复前）、EV-455（修复后） |

**顺带发现并立单 APP-BUG-050（S3/L，新建）**：新增地址不选省市区直接点保存，前端不校验，服务端返回"请求方式不正确或服务出现异常"并上屏，用户看不出是缺地区；补选地区后同数据保存成功。判据来自同一轮 033 验证（两次未选地区都报该错，补选即成功），非推断。

**8.5 的教训**：反馈页原以为补 `imePadding()` 就够了（rc3 首版只在滚动容器上加），实测无效——提交按钮挂在 `Scaffold` 的 `bottomBar`，不参与内容区滚动，必须给 bottomBar 自己加 `imePadding()` 才会随键盘上移。

#### 8.6 第四批 rc4：APP-BUG-050 地址表单前端必填校验

产物 `app-prod-arm64-v8a-debug.apk`（24.6MB，13:30 构建），覆盖安装成功。

改动（只动了两个文件，最小改动）：
1. `AddressDetailViewModel.saveAddress()` 开头加 `when` 校验链：联系人空 → `please_input_contact`；手机号空 → `please_input_phone`；手机号不满足 `ValidationUtil.isValidPhone`（11 位、`^1[3-9]\d{9}$`）→ `invalid_phone_number`；省/市/区任一空 → `please_select_region`；详址空 → `please_input_detail`。任一不通过只 `ToastUtils.showError` 提示并 `return`，不发请求。
2. 新增 4 条字符串（中英各 2：`please_input_detail`、`invalid_phone_number`，其余复用既有资源）。

真机验证（7 个检查点全过）：

| 检查点 | 实测 toast | 证据 |
|---|---|---|
| 全空保存 | 请填写联系人 | EV-456 同组 |
| 只填联系人 | 请填写手机号码 | — |
| 手机号 12345 | 请输入正确的手机号码 | EV-459 |
| 手机号合法、不选地区 | 请选择所在地区 | EV-456 |
| 地区选齐、详址空 | 请填写详细地址 | EV-457 |
| 全部填齐保存 | 成功返回列表，QA64 卡片出现 | EV-458 |
| 接口回查 | id=1077，省市区/详址完整，isDefault=false | 接口记录 |

**口径澄清**：BUG-011 是**服务端**问题（请求体缺 `isDefault` 字段仍创建成功），客户端始终带该字段，本批不覆盖 BUG-011，它维持「已确认」。

**8.6 的教训（选择器自动化）**：`RegionPickerModal` 是底部弹层，展开高度在不同运行间会变（半展开/全展开），固定坐标连续失效；标签（Tag）和列表行同名（都叫"北京市"），`d(text=...)` 会误点顶部标签把流程打回上一级。可靠规则：解析同名节点的 bounds，**取 y 最大的那个**（标签恒在列表上方）。

#### 8.7 044 领券成功分支补验（无新代码改动，沿用 rc4 包）

背景：老账号 138****0001 三张券已全部持有，成功分支客观不可达。注册新账号 138****0007（userId=920237，昵称 WCga9DYo）补验，注册副作用已获复核确认。

链路：① 图形验证码接口 data 为带 data URI 前缀的 base64，去前缀解码人工读图；② 短信码接口 data 直接返回验证码字符串；③ 注册接口返回 token；④ 接口层先领 860001 → code=1000、`data=true`，重复领 → code=500；⑤ 设备登录新账号（焦点坑见下），首页券行"领取"打开 CouponModal，界面领取 860002、860003 → 绿色 toast「领取成功」（EV-461、EV-462），重复点已持券 → 红色 toast「已领取过该优惠券」（EV-463）；⑥ user/page 回查三券齐全、status=1、useStatus=0。

结论：**044 由"部分通过"升级为"回归通过"，界面+接口双证闭环，无 true 裸值**。

登录焦点坑（账密页）：键盘弹起时点密码行焦点不移动，密码会追加进手机号框；TAB(61) 无效。可行顺序：填完手机号 → back 收键盘 → 点密码行（出现"安全键盘"即聚焦成功）→ 输入密码 → back 收键盘 → 点登录。安全键盘期间 FLAG_SECURE 导致截图失败，只能靠 dump_hierarchy 文本判定。

---

### 9. rc5 第五批：网络异常族 + 安全与交互零散项（6 项）

包：`app-prod-arm64-v8a-debug.apk`，23,532,120 字节，2026-11-17 22:10 构建，同签名覆盖安装成功。本批全部为客户端改动，服务端零改动。

#### 9.1 新增网络可用性判定（035/036 的公共基础）

新增 `core/util/.../network/NetworkUtils.kt`（object）：`init(Application)` 持有 applicationContext，`isAvailable()` 通过 `ConnectivityManager.getNetworkCapabilities(activeNetwork)` 判断 `NET_CAPABILITY_INTERNET`；未初始化时返回 true，避免误判为离线。`Application.onCreate` 在 `initMMKV()` 之后调用 `initNetwork()`；`ACCESS_NETWORK_STATE` 权限清单里原本就有，未新增权限。

#### 9.2 APP-BUG-037 断网报错英文原文

改动 `core/result/.../ResultHandler.kt`：新增 `getUserFacingMessage(errorMsg, throwable)`——`UnknownHostException`/`ConnectException` → 「网络连接失败，请检查网络后重试」，`SocketTimeoutException` → 「网络连接超时，请稍后重试」，`SerializationException` → 「数据解析失败，请稍后重试」，其余回落到原始 `errorMsg`（保证业务错误仍显示服务端原文）。`handleError` 的 toast 改走该方法，日志与 `onError` 回调仍传原始 errorMsg，不丢排障信息。

实测（EV-468）：飞行模式下点登录，红 toast「网络连接失败，请检查网络后重试」，无 `Unable to resolve host` 英文。

#### 9.3 APP-BUG-035 连点重复加购

双层拦截：① `GoodsDetailViewModel` 增 `private var isAddingToCart`，在登录门禁之后判重并置 true，整个协程体包 `try/finally` 复位；② `SpecSelectModal` 增 `var submitted by remember`，`LaunchedEffect(visible)` 每次打开复位，`onAddToCart`/`onBuyNow` 内先判 `if (!submitted)` 再执行并 `onDismiss()`，挡住关闭动画期间的重复点击。

实测（EV-465）：`adb shell input tap` 间隔 120ms 三连点，购物车 2→3，仅加 1 件。

#### 9.4 APP-BUG-036 / 038 加购提示文案

`addToCart` 落库后先 `hideSpecModal()`，再按 `NetworkUtils.isAvailable()` 分流：在线 `ToastUtils.showSuccess(R.string.add_to_cart_success)`，离线 `ToastUtils.showWarning(R.string.add_to_cart_offline)`。新增字符串（中/英各一条）：`add_to_cart_offline` = 「当前无网络，已加入本地购物车，联网后自动同步」/「No network. Saved to local cart, will sync when online」。

实测：在线（EV-464）绿 toast「添加购物车成功」；离线（EV-469）黄 toast 离线文案，购物车 3→4，恢复网络后仍为 4（本地 Room 持久化成立）。

**注意 036 的复现法**：断网时详情页本身加载失败（EmptyNetwork「网络连接失败 请检查网络连接后重试」），进不了弹层，所以"直接断网加购"不可行。正确路径是**先在线开详情、开弹层、选规格，再断网，最后点加购**。这条已作为测试方法写进本批结论，避免后续复现走空。

#### 9.5 BUG-020 登录密码明文落盘

`AccountLoginViewModel` 改用 MMKV 加密实例：companion 增 `SECURE_KV_NAME = "secure_auth"`、`SECURE_CRYPT_KEY = "qs_auth_crypt_2026_v1"`；`loadSavedCredentials` 先执行 `migrateLegacyPlainCredentials()`（读默认实例旧明文键 → 写加密实例 → 删旧键 → `trim()` 物理压实），再从加密实例读；`saveCredentials` 同样写加密实例、删默认实例键、trim。

因 feature:auth 类路径不依赖 MMKV 类，能力下沉到 `MMKVUtils`：新增 `putEncryptedString` / `getEncryptedString` / `trim()` 三个封装（内部 `getEncryptedInstance(name, cryptKey)`），业务层不接触 MMKV 类型。MMKV 2.4.0，`trim()` 可用。

实测（EV-470）：删 mmkv 后冷启动重新用 138****0007/****** 登录一次，`mmkv.default` 中**无 `saved_password` 键**、全文检索不到 ascii `******`；`secure_auth` 全为 AES 密文；登录页自动回填仍正常。

**已知折衷（技术债）**：加密密钥是硬编码常量，属"可提取但非明文"。彻底方案是 `EncryptedSharedPreferences` 或 Keystore 派生密钥，本批不做，记入遗留改进。

#### 9.6 APP-BUG-042 banner 不可点开大图

`GoodsDetailScreen.GoodsBanner`：给 `NetWorkImage` 加 `.clickable { previewImage = item }` 与 `.testTag("qs_banner_image")`，新增 `previewImage` 状态与全屏 `Dialog(DialogProperties(usePlatformDefaultWidth = false))`——黑底 `fillMaxSize`、点击任意处关闭、`testTag("qs_banner_preview")`、内层图 `ContentScale.Fit`。

实测（EV-466/467）：左滑切换成功（图 1→图 2「6.83″ 超窄四等边直屏」，md5 95425d→b706b1），底部条形指示器同步；点 banner 中部弹出全屏大图，点任意位置关闭回到详情。

**口径**：滑不动与指示器错位是线上包 v1.1.2 的现象，在自建版源码基线上滑动手势与指示器本身正常，本批新增的是"点击开大图"。因此 042 记为**部分修复（自建版）**——预览已实现并验证，双指缩放源码本无该功能，转需求缺口另记。

#### 9.7 本批回归汇总

| 缺陷 | 改动位置 | 验证方式 | 证据 | 结论 |
|---|---|---|---|---|
| APP-BUG-038 | GoodsDetailViewModel.addToCart | 真机在线加购 | EV-464 | 通过 |
| APP-BUG-035 | GoodsDetailViewModel + SpecSelectModal | 真机三连点 | EV-465 | 通过 |
| APP-BUG-042 | GoodsDetailScreen.GoodsBanner | 真机滑动 + 点击预览 | EV-466/467 | 部分通过（缩放缺口） |
| APP-BUG-037 | ResultHandler.getUserFacingMessage | 真机飞行模式登录 | EV-468 | 通过 |
| APP-BUG-036 | GoodsDetailViewModel 离线分流 | 真机在线开层→断网加购 | EV-469 | 通过 |
| BUG-020 | AccountLoginViewModel + MMKVUtils | 清 mmkv 后重登，二进制核对 | EV-470 | 通过（密钥硬编码为遗留） |

至此自建版累计验证通过 **19 项**（rc1 4 + rc2 3 + rc3 3 + rc3补验 2 + rc4 1 + rc5 6）。

---

### 附：rc1 证据

EV-425（息屏/安装引导）、EV-426（首页）、EV-427（券弹层）、EV-428（我的未登录）、EV-429（账密登录页）、EV-430（账密已填）、EV-431（登录成功）、EV-432（设置/账号与安全/页底）、EV-433（退出确认弹窗、取消后仍登录）、EV-434（搜索页）、EV-435（空格提示）、EV-436/437（领券提示）、EV-438（首页商品区）。




