#!/usr/bin/env python3
"""续火花随机时刻：每天第一次打开 App 抽一次时刻、当天不变、跨零点 12 小时保护。"""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
keeper = (root / "DouDuo/DYStreakKeeper.swift").read_text(encoding="utf-8")
sett = (root / "DouDuo/DYStreakSettings.swift").read_text(encoding="utf-8")
guide = (root / "docs/douduo-features-guide.md").read_text(encoding="utf-8")
doc = (root / "docs/streak-random-time.md").read_text(encoding="utf-8")
errs = []


def need(cond, msg):
    if not cond:
        errs.append(msg)


# 1. 不再固定在零点
need("hour: 0, minute: 0, second: 3" not in keeper, "不能再用固定的 00:00:03 排程")
need("nextDate(after:" not in keeper, "零点排程要整体撤掉")

# 2. 随机窗口与抽签结果都要落盘
need('static let window = "douduo_streak_window_v3"' in keeper, "窗口要落盘（v3 键）")
need('static let fireAt = "douduo_streak_fire_v3"' in keeper, "抽到的时刻要落盘（v3 键）")
need("static let windowPresets = [1, 3, 5, 10, 30, 60]" in keeper, "窗口档位")
need("static let defaultWindow = 5" in keeper, "默认 5 分钟")
need("@Published var windowMinutes: Int" in keeper, "窗口要是可观察属性，设置页才跟得上")

# 3. fireDate：按天缓存，没有记录才抽
fire = keeper.split("private func fireDate(", 1)[1].split("func bootstrap()", 1)[0]
need('rec["day"] as? String == today' in fire, "同一天要复用已抽的时刻，不能重抽")
need("return Date(timeIntervalSince1970: ts)" in fire, "命中缓存要直接返回")
need(fire.index("return Date(timeIntervalSince1970: ts)") < fire.index("Double.random(in: 0...span)"),
     "先读缓存再抽，顺序不能反")
need("reason=window pick delay=" in fire, "抽签要打日志，真机可筛")

# 4. 排程改成排抽到的时刻，过点直接交给 tick
need('await self.tick(reason: "window")' in keeper, "到点走 tick(reason=window)")
need("while let self, !Task.isCancelled" not in keeper, "旧的零点 while 循环要删掉")
need("guard wait > 0.5" in keeper, "时刻已过就别空睡")
tick = keeper.split("func tick(reason:", 1)[1].split("func runNow()", 1)[0]
need("let fireAt = fireDate()" in tick, "tick 要按抽到的时刻判断")
need("reason=skip-window" in tick, "没到点要留日志")
need(tick.index("reason=skip-window") < tick.index("reason=skip-backoff"),
     "窗口判断要在退避判断之前（先窗口，后退避）")

# 5. 跨零点 12 小时保护
need("static let minGapHours = 12" in keeper, "12 小时最小间隔")
att = keeper.split("private func attempt(", 1)[1].split("// MARK: - 幂等与退避", 1)[0]
need("reason=push" in att, "跨零点顺延要打日志")
need("sentAt < todayStart / 1000" in att, "只对昨天及更早的消息顺延，今天的幽灵消息还得补发")
need("forKey: Keys.fireAt)" in att, "顺延要改写今天的时刻，而不是丢掉随机")
need("retryAt = next" in att, "顺延期间不要再发")

# 6. 退避抖动
need("Double.random(in: 0.8...1.2)" in keeper, "重试退避要 ±20% 抖动")

# 7. 手动触发不受窗口限制
need('await attempt(t, reason: "manual")' in keeper, "立即续一次要跳过随机窗口")

# 8. 设置页
need('accessibilityIdentifier("settings.streak.window")' in sett, "设置页要给发送时间控件 identifier")
need("DYStreakKeeper.windowPresets" in sett, "设置页档位要跟 keeper 同源")
need("keeper.windowMinutes" in sett, "设置页要绑 keeper 的窗口")

# 9. 文档
need("00:00:03" not in guide, "功能指南不能还写 00:00:03")
need("打开 App 后 5 分钟内随机" in guide, "功能指南要写新的随机规则")
need("douduo_streak_fire_v3" in doc, "设计文档要记 key")

if errs:
    print("FAIL")
    for e in errs:
        print(" -", e)
    sys.exit(1)
print("ok")
