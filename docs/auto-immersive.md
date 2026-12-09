# 自动沉浸

**一句话：** 视频放着不动，过了 N 秒（默认 4 秒）顶栏 / 右侧按钮栏 / 底栏 / 状态栏自己收起；
手指一落下立刻全部回来。用户自己开的沉浸不受影响。

## 代码在哪

| 东西 | 位置 |
| --- | --- |
| 状态机 `DYAutoImmersive`（`static let shared`） | `DouDuo/DYNavigationDock.swift` 末尾（沉浸主题本来就在这个文件） |
| 驱动 `DYAutoImmersiveDriver`（ViewModifier） | 同上 |
| 上游外壳（默认 / 简洁 / 极简）接线 | `DouyinFeedView.swift` 的 `DYUpstreamFeedScreen.body` + `immersiveOn` |
| 经典外壳接线 | `DouyinFeedView.swift` 的 `DYClassicFeedScreen.body` + `cleanScreen` |
| 设置项 | `DYSettingsScreen.swift`「界面」分组最后两行 |

**为什么不开新 .swift 文件：** 仓库里签入了 `DouDuo.xcodeproj/project.pbxproj` 并且逐文件列出，
新建文件不跑 `xcodegen` 就进不了构建。沉浸相关代码本来就在 `DYNavigationDock.swift`，追加在那里最省事。

## 两种「沉浸」怎么接上

项目里本来就有两种沉浸，自动模式只是「替用户点了一下」那一下：

| 外壳 | 沉浸状态 | 自动模式怎么用 |
| --- | --- | --- |
| `DYUpstreamFeedScreen`（默认 / 简洁 / 极简） | `DYImmersiveState.shared.on` | `immersiveOn` 读成 `DYImmersiveState.shared.on || DYAutoImmersive.shared.active`，**不改**用户的状态 |
| `DYClassicFeedScreen`（经典） | 页面私有 `@State cleanScreen` | `onChange(of: DYAutoImmersive.shared.active)` 里 `cleanScreen = on` |

经典用「赋值」是因为 `cleanScreen` 是页面私有 `@State`；靠 `alreadyImmersed` 保证用户手动清屏时根本不进，
所以这条赋值只可能落在「自动进的这一次」上。

## 两条规矩

1. **只退自己进去的那一次。** `alreadyImmersed`（用户手动开的沉浸 / 清屏）为真时 `armed == false`，压根不进；
   退出只发生在 `active == true` 时（`leave()` 第一行就是 `guard active else { return }`）。
2. **只认「没人碰」。** 触摸时刻由 `DYTouchSniffer` 记（挂在 window 上、只监听不拦截、按自身 bounds 过滤、0.25 秒节流），
   只记「最后一次碰的时刻」，不记按着 / 抬起（原因见 `DYTouchpad.swift` 里的注释）。触摸一落下就退。

## 进门条件（eligible）

| 外壳 | 条件 |
| --- | --- |
| 上游 | `tab == .recommend && current != nil && twoFingerEnabled && !commentsOpen && !paused` |
| 经典 | `mainTab == .home && tab == .recommend && current != nil && twoFingerEnabled && !hidesVideoChrome && !presentsLandscapeComments && !paused` |

`twoFingerEnabled` / `hidesVideoChrome` 是外壳本来就有的「没有搜索 / 设置 / 消息 / 登录 / 网页 / 直播间 / 作者页 / 评论盖着」判断，
直接复用，别另写一套。`paused` 是 `DYPlaybackVisibility.shared.paused`。

**不进的情况：** 关注页（切关注时沉浸本来就会被清掉）、直播间（横屏挂机自带 5 秒收起）、暂停（暂停 = 有操作）、
评论 / 简介 / 任何面板、设置 / 搜索 / 消息 / 网页 / 作者页盖着、还没加载出视频。

## 设置项

「设置 → 界面」最后两行：

- **自动沉浸**（开关，默认开，键 `douduo_auto_immersive_v1`）
- **自动沉浸延迟**（2 / 3 / 4 / 6 / 10 秒，默认 4 秒，键 `douduo_auto_immersive_delay_v1`；读的时候夹在 1–30 秒）

设置项只改 `DYSettingsScreen` 一处，四种界面模式通吃。**不要加「更多」菜单项**——那要同步 5 处（见 `docs/ui-modes.md`）。

## 已知取舍

- 视频页（`DYUpstreamVideoPage` / `DYClassicVideoPage`，从作者页点进去的单条播放页）不接自动沉浸：
  那里 `immersed` 只读手动状态。要在那儿生效得再挂一份驱动，先得想清楚「谁的条件说了算」。
- 自动沉浸期间状态栏一起收起（沿用现有沉浸的行为）。
- 自动沉浸时的退出按钮仍是「播放时隐藏」（`hidesWhilePlaying`），不用特判：任何触摸都会先退出自动模式。
- 切后台 / 回前台走 `suspend()`：计时器停下、状态清掉，回来重新计时，不会一回到前台就闪一下沉浸。
## 怎么验

1. 源码级：`python3 scripts/test_auto_immersive.py`（纯文本断言，本机 / Mac 都能跑）。
2. 编译：Mac 上 `xcodebuild -project DouDuo.xcodeproj -scheme DouDuo build` → `BUILD SUCCEEDED`。
3. 真机（四种模式各看一遍，顺序别换）：
   - 停在推荐页别碰屏幕 → 4 秒后顶栏 / （简洁极简的）模块圆钮 / 状态栏收起。
   - 手指一碰 → 立刻回来，并且**不再**自动进（说明计时从这次触摸重新开始）。
   - 手动进沉浸（更多菜单「沉浸模式」/ 经典底栏沉浸按钮）→ 等 10 秒 → 界面不能自己退出。
   - 暂停播放 → 不会自动进；恢复播放 → 重新计时。
   - 开评论、进设置、进直播间 → 不会自动进。
   - 设置里关掉「自动沉浸」→ 等 10 秒 → 不会自动进；把延迟改成 10 秒 → 要真的等 10 秒才进。
