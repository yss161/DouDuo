#!/usr/bin/env python3
"""自动沉浸：没人碰屏幕自己进沉浸，手指一落就退；用户手动开的沉浸不被它关掉。"""
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
dock = (root / "DouDuo/DYNavigationDock.swift").read_text(encoding="utf-8")
feed = (root / "DouDuo/DouyinFeedView.swift").read_text(encoding="utf-8")
sett = (root / "DouDuo/DYSettingsScreen.swift").read_text(encoding="utf-8")
live = (root / "DouDuo/DouyinLiveRoom.swift").read_text(encoding="utf-8")
errs = []


def need(cond, msg):
    if not cond:
        errs.append(msg)


# 1. 状态机写在 DYNavigationDock.swift 里（新 .swift 文件不跑 xcodegen 进不了 pbxproj）
need("@MainActor @Observable\nfinal class DYAutoImmersive" in dock, "要有 DYAutoImmersive 状态机")
auto = dock.split("final class DYAutoImmersive", 1)[1].split("struct DYAutoImmersiveDriver", 1)[0]
need("douduo_auto_immersive_v1" in auto, "开关的持久化键")
need("douduo_auto_immersive_delay_v1" in auto, "延迟的持久化键")
need("static let defaultDelay: Double = 4" in auto, "默认 4 秒")
need("private var armed: Bool { enabled && eligible && !alreadyImmersed }" in auto,
     "用户自己开的沉浸为真时不能自动进（armed 要含 !alreadyImmersed）")
need(re.search(r"private func leave\(\) \{\s*guard active else \{ return \}", auto) is not None,
     "leave() 只能退自己进去的那一次：开头就要 guard active")
need("lastActivity = Date()" in auto and "enterIfIdle" in auto, "只记最后一次碰的时刻")
need("Date().timeIntervalSince(lastActivity) >= delay" in auto, "到点（delay）才进")
need("func suspend()" in auto, "切后台要停表")
need("func deactivate()" in auto, "外壳消失要收干净")

# 2. 驱动：复用 DYTouchSniffer，只负责报条件
drv = dock.split("struct DYAutoImmersiveDriver", 1)[1]
need(".background(DYTouchSniffer" in drv, "触摸要复用 DYTouchSniffer（别自己写 window 监听）")
need("ignoresSafeArea" in drv, "sniffer 要铺满整屏，状态栏 / 底部边缘的触摸也算")
need(".onDisappear { DYAutoImmersive.shared.deactivate() }" in drv, "onDisappear 要 deactivate")
need("@Environment(\\.scenePhase)" in drv, "要接 scenePhase")
need("onChange(of: autoEnabled)" in drv and "onChange(of: autoDelay)" in drv,
     "设置页改开关 / 延迟要立刻生效")

# 3. 两种外壳都接上了
up = feed.split("struct DYUpstreamFeedScreen", 1)[1].split("struct DYClassicFeedScreen", 1)[0]
cls = feed.split("struct DYClassicFeedScreen", 1)[1]

io = up.split("private var immersiveOn: Bool", 1)[1][:300]
need("DYAutoImmersive.shared.active" in io, "上游 immersiveOn 要含自动沉浸")
need("DYAutoImmersiveDriver(eligible: autoImmersiveEligible" in up, "上游要挂驱动")
need("alreadyImmersed: DYImmersiveState.shared.on" in up, "上游把手动沉浸报成 alreadyImmersed")
ue = up.split("private var autoImmersiveEligible: Bool", 1)[1][:320]
need("tab == .recommend" in ue and "current != nil" in ue, "上游只在推荐页、有视频时进")
need("!commentsOpen" in ue and "twoFingerEnabled" in ue, "开评论 / 有面板盖着不进")
need("!DYPlaybackVisibility.shared.paused" in ue, "暂停不进")

need("DYAutoImmersiveDriver(eligible: autoImmersiveEligible, alreadyImmersed: cleanScreen)" in cls,
     "经典要挂驱动并把 cleanScreen 报成 alreadyImmersed")
need("onChange(of: DYAutoImmersive.shared.active)" in cls and "cleanScreen = on" in cls,
     "经典要把自动沉浸映射成 cleanScreen")
ce = cls.split("private var autoImmersiveEligible: Bool", 1)[1][:400]
need("mainTab == .home" in ce and "tab == .recommend" in ce and "current != nil" in ce,
     "经典只在首页的推荐页、有视频时进")
need("!hidesVideoChrome" in ce and "!DYPlaybackVisibility.shared.paused" in ce, "评论 / 作者页 / 暂停不进")

# 4. 设置页两行，键和状态机一致
need('accessibilityIdentifier("settings.autoImmersive")' in sett, "设置页要有自动沉浸开关")
need('accessibilityIdentifier("settings.autoImmersive.delay")' in sett, "设置页要有自动沉浸延迟")
need("@AppStorage(DYAutoImmersive.enabledKey)" in sett, "设置页开关要写同一个键")
need("@AppStorage(DYAutoImmersive.delayKey)" in sett, "设置页延迟要写同一个键")

# 5. 直播间不接这一套：横屏挂机自带 5 秒收起
need("DYAutoImmersive" not in live, "直播间别接自动沉浸（它自带 5 秒收起，两套会打架）")

print("\n".join(errs) or "ok")
sys.exit(1 if errs else 0)
