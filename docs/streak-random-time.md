# 续火花：每天打开后随机时刻发送

改动前：`DYStreakKeeper` 把发送时刻硬编码在**每天 00:00:03**（`scheduleNextRun` 里 `DateComponents(hour: 0, minute: 0, second: 3)`），
App 没在零点运行就退化成「一打开 App 就发」。两种都是很硬的机器特征：前者全年同一秒，后者开 App 后 2～3 秒内必到。

改动后：**每天第一次需要发送的那次 tick（正常就是当天第一次打开 App）在 0～N 分钟里随机抽一个时刻**，抽完落盘，当天不再变。

## 为什么要落盘

`fireDate()` 每次调用先读 `douduo_streak_fire_v3`（`{day, ts}`），只有「今天没有记录」才抽。
如果只存在内存里，那么每一次「回前台 / 冷启动 / 视图重建」都会重新抽一次——
窗口是 0～5 分钟，重抽十次里有几次会抽到 0～10 秒，表现出来就是**一打开就发**，随机等于没做。
所以随机种子必须按天持久化，这是这个功能唯一的正确性要点。

## 时刻表

| 场景 | 行为 |
| --- | --- |
| 当天第一次打开 App | 抽时刻（`reason=window pick delay=…`），`skip-window` 等到点 |
| 等到了（App 一直前台） | `tick(reason=window)` → 发送 |
| 窗口内切到后台 | `cancelNextRun` 取消定时器，回前台重排；时刻不变 |
| 窗口已过才回来 | 不再抽，`fireDate` 已过 → 直接发 |
| 今天已确认送达 | `skip-done`，不再抽也不再发 |
| 距上一条我方消息 < 12 小时（昨天深夜刚发） | 把今天的时刻推到「上次发送 + 12h」，`reason=push` |
| 发送失败 | 30s / 2min / 10min 各带 ±20% 抖动退避，三次走完当天不再自动重试 |

## 存储键

- `douduo_streak_auto_v2` 开关（沿用）
- `douduo_streak_text_v2` 内容（沿用）
- `douduo_streak_target_v2` 目标会话（沿用）
- `douduo_streak_done_v2` 幂等：`uid|会话id|yyyy-MM-dd`（沿用，只在确认送达后写）
- `douduo_streak_window_v3` 随机窗口（分钟，默认 5，选 0 等于打开即发）
- `douduo_streak_fire_v3` 今天抽到的时刻 `{day, ts}`，当天只写一次

## 日志筛法（真机导出诊断后直接筛 DDSTREAK）

- `reason=window pick delay=… window=…m` 抽签结果
- `reason=skip-window wait=…` 还没到点
- `reason=push gap=… wait=…` 跨零点顺延（12 小时保护）
- `reason=skip-done` 今天已经发过
- `reason=skip-already-chatted` 聊天记录里今天我方消息已对对方可见
- `reason=fail … next=…s` 失败退避（秒数带抖动，不会总是 30/120/600）

## 怎么验（真机）

1. 设置「打开后 5 分钟内随机」，选一个好友单聊，关掉再打开 App。
2. 日志应出现 `DDSTREAK reason=window pick delay=Xs window=5m`，X 在 0～300 之间。
3. 紧接着是 `reason=skip-window wait=X`，等待期间再切后台/回前台，`wait` 只会变小，`delay` 不会重抽。
4. 到点后出现 `reason=begin` → `reason=submitted` → `reason=delivered`。
5. 同一天再杀进程重开：不应再出现 `window pick`，而是 `reason=skip-done`。
6. 若前一天 23:30 之后才发过，第二天打开应先看到 `reason=push gap=…`，12 小时后才发。

## 已知限制

- 没有 `BGTaskScheduler`，App 不在前台不可能「到点发」，只能等下次打开（随机量已抽过，打开即发不算突变）。
- 只支持一个目标会话（v16 起），不提供「多会话各自随机间隔」。
- 窗口设很大（比如 60 分钟）时，如果当天只开一次 App 且几十秒就退掉，实际发送会被顺延到下次打开。