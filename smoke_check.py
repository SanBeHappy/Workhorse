"""冒烟自检：不弹窗口跑一遍关键路径，抓「信号没接上」这类只在运行时才炸的错误。

跑法（在项目根目录）：
    QT_QPA_PLATFORM=offscreen .venv\\Scripts\\python.exe smoke_check.py

检查项：
  · 主窗口能起来
  · 设置窗口能打开（信号连接全部存在）
  · 卡片风格能来回切
  · 角色显示开关能开关
  · 关机测试流程的函数都在（不真的执行）
  · 引擎整天走时不炸
  · 午休时水杯水位冻结（1.0.35 修过又被覆盖回去的坑）
  · 「距上次喝水」是真实分钟数，不是恒等于间隔
  · 全项目没有重复定义（重复会让后一份静默覆盖前一份）

关于最后一项：engine.py 曾被整段复制过一遍，`Engine.tick` 定义两次，
结果 1.0.35 的喝水冻结逻辑被旧版覆盖，CHANGELOG 写着修好了、实际没生效。
所以重复定义必须在自检里直接判死。
"""

from __future__ import annotations

import sys
import traceback

from PySide6.QtWidgets import QApplication


def main() -> int:
    app = QApplication(sys.argv[:1])

    failures: list[str] = []

    def check(name: str, func) -> None:
        try:
            func()
            print(f"  [OK] {name}")
        except Exception:  # noqa: BLE001
            failures.append(name)
            print(f"  [FAIL] {name}")
            traceback.print_exc()

    import main as app_main

    holder: dict[str, object] = {}

    def boot() -> None:
        holder["app"] = app_main.DeskMate(app)

    check("主窗口启动", boot)
    mate = holder.get("app")
    if mate is None:
        return 1

    def open_settings() -> None:
        mate.open_settings()  # noqa: SLF001
        app.processEvents()
        window = mate.settings_window  # noqa: SLF001
        assert window is not None and window.isVisible(), "设置窗口没显示"
        assert hasattr(window, "shutdown_test"), "缺少测试按钮"

    check("打开设置窗口", open_settings)

    def switch_style() -> None:
        mate.apply_style("glass")  # noqa: SLF001
        app.processEvents()
        mate.apply_style("pixel")  # noqa: SLF001
        app.processEvents()

    check("切换卡片风格", switch_style)

    def toggle_character() -> None:
        mate.toggle_character(False)  # noqa: SLF001
        app.processEvents()
        mate.toggle_character(True)  # noqa: SLF001
        app.processEvents()

    check("角色显示开关", toggle_character)

    def engine_day_sweep() -> None:
        """把一天里几个关键时点都跑一遍，抓 drink_ratio 这类只在特定时段才炸的错。"""
        from datetime import datetime

        from config import Config
        from engine import Engine

        for enabled in (True, False):
            cfg = Config()
            cfg["drink_enabled"] = enabled
            cfg["shutdown_enabled"] = False
            engine = Engine(cfg)
            for hour in (8, 9, 10, 12, 13, 14, 18, 21, 23):
                engine.tick(
                    datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
                )

    check("引擎整天走时", engine_day_sweep)

    # ---------------------------------------------------------------- 喝水回归

    def _fake_engine(**overrides):
        """独立造一个 Engine，不碰用户真实配置。"""
        from datetime import datetime

        from config import _copy_defaults
        from engine import Engine

        class Cfg(dict):
            def save(self) -> None:
                pass

        cfg = Cfg(_copy_defaults())
        cfg.update(
            {
                "start_work": "09:30",
                "off_work": "18:00",
                "drink_enabled": True,
                "drink_interval": 30,
                "lunch_enabled": True,
                "lunch_start": "12:00",
                "lunch_end": "13:00",
                "sit_enabled": False,
                "weekly_report_enabled": False,
                "pre_alert_min": 0,
                "work_days": [0, 1, 2, 3, 4],
            }
        )
        cfg.update(overrides)
        eng = Engine(cfg)
        day = datetime(2026, 12, 7)          # 周一
        eng.drink_start = day.replace(hour=9, minute=30)
        # 先走一次上班时刻：引擎按设计会在「刚进入工作时段」时重新起算，
        # 不先把基准坐实，后面所有断言都会被这一次重置带偏
        eng.tick(day.replace(hour=9, minute=30))

        def at(hour: int, minute: int, idle: float = 0.0):
            eng.tick(day.replace(hour=hour, minute=minute), idle_seconds=idle)
            return eng.snapshot

        at.engine = eng                     # 挂上去，方便断言状态机内部
        return at

    def drink_freeze() -> None:
        """午休时水位必须冻结，不能清零（否则「设了 30 分钟，过了 14 分钟杯子还是空的」）。"""
        at = _fake_engine()
        before = at(11, 59)
        assert before.drink_ratio >= 1.0, f"11:59 本该是满水，实际 {before.drink_ratio:.2f}"
        during = at(12, 30)
        assert during.drink_ratio == before.drink_ratio, (
            f"午休把水位改了：{before.drink_ratio:.2f} → {during.drink_ratio:.2f}"
        )
        assert during.drink_state == "full", f"午休时杯子不该空，实际 {during.drink_state}"
        after = at(13, 30)
        assert after.drink_ratio == 0.0, (
            f"午休结束该重新起算，实际水位 {after.drink_ratio:.2f}"
        )

    check("午休水杯水位冻结", drink_freeze)

    def drink_elapsed_real() -> None:
        """悬停提示的分钟数必须跟着时间涨，不能卡在间隔值上。"""
        at = _fake_engine()
        assert at(9, 50).drink_elapsed == 20, "09:50 距上次喝水应是 20 分钟"
        snap = at(11, 59)
        assert snap.drink_elapsed == 149, (
            f"11:59 距上次喝水应是 149 分钟，实际 {snap.drink_elapsed}"
            "（恒等于间隔说明它算的是 interval - left，不是真实经过时间）"
        )
        frozen = at(12, 30)
        assert frozen.drink_elapsed == 149, "午休时应冻结在离开时的分钟数"

    check("距上次喝水是真实值", drink_elapsed_real)

    def drink_weekdays() -> None:
        """喝水只在设置里勾选的星期生效（默认周一到周五）。"""
        from datetime import date, datetime

        from config import _copy_defaults
        from engine import Engine

        assert _copy_defaults()["drink_days"] == [0, 1, 2, 3, 4], "默认应勾选周一到周五"

        class Cfg(dict):
            def save(self) -> None:
                pass

        def kinds_on(day: date, drink_days) -> list[str]:
            cfg = Cfg(_copy_defaults())
            cfg.update(
                {
                    "start_work": "09:30",
                    "off_work": "18:00",
                    "drink_enabled": True,
                    "drink_interval": 30,
                    "drink_days": drink_days,
                    "lunch_enabled": False,
                    "sit_enabled": False,
                    "weekly_report_enabled": False,
                    "pre_alert_min": 0,
                    "work_days": [0, 1, 2, 3, 4],
                    "holiday_skip": False,
                    "day_overrides": {},
                }
            )
            eng = Engine(cfg)
            base = datetime(day.year, day.month, day.day, 9, 30)
            eng.tick(base)
            return [e.kind for e in eng.tick(base.replace(hour=10, minute=5))]

        monday, saturday = date(2026, 12, 7), date(2026, 12, 12)
        assert "drink" in kinds_on(monday, [0, 1, 2, 3, 4]), "周一该提醒喝水"
        assert "drink" not in kinds_on(saturday, [0, 1, 2, 3, 4]), "周六默认不该提醒"
        assert "drink" in kinds_on(saturday, [5]), "把周六勾上应能提醒"
        assert "drink" not in kinds_on(monday, []), "一个都没勾时不该提醒"

    check("喝水生效星期", drink_weekdays)

    def away_detection() -> None:
        """键鼠静止超阈值就当人离开，久坐不计时也不催；回来重新计时。"""
        at = _fake_engine(
            sit_enabled=True, away_enabled=True, away_minutes=10, lunch_enabled=False
        )
        at(9, 30)
        assert at(10, 20).sit_active, "坐着的时候应该在计时"

        gone = at(10, 21, idle=20 * 60)
        assert gone.sit_reason == "away", f"静止 20 分钟该判定离开，实际 {gone.sit_reason}"
        assert not gone.sit_active, "离开时不该计久坐"
        assert gone.sit_minutes == 0, f"离开时久坐要归零，实际 {gone.sit_minutes}"

        back = at(10, 26, idle=3)
        assert back.sit_reason == "ok", "动了鼠标应立刻恢复计时"
        assert back.sit_minutes < 5, f"回来该重新计时，实际 {back.sit_minutes:.0f} 分钟"

    check("离座自动检测", away_detection)

    def holiday_calendar() -> None:
        """法定假日休息、调休日上班、手动覆盖优先。"""
        from datetime import date

        import holidays

        at = _fake_engine(holiday_skip=True)
        eng = at.engine

        assert not eng.is_workday(date(2026, 10, 1)), "2026 国庆该休息"
        assert eng.is_workday(date(2026, 10, 10)), "2026-10-10 是调休上班"
        assert eng.is_workday(date(2026, 12, 7)), "2026-12-07 是正常周一"
        assert not eng.is_workday(date(2027, 1, 1)), "2027 元旦该休息"

        eng.set_day_override(date(2026, 10, 1), "work")
        assert eng.is_workday(date(2026, 10, 1)), "手动设成上班要生效"
        eng.set_day_override(date(2026, 10, 1), "")
        assert not eng.is_workday(date(2026, 10, 1)), "取消覆盖后要回到节假日"

        assert holidays.covered(date(2027, 12, 31)), "内置表应覆盖到 2027 年底"

    check("节假日与调休", holiday_calendar)

    def shutdown_rollover() -> None:
        """关机日撞上假期要往前顺延：周五放假 → 周四，周四也放 → 周三；整周放假就不关。"""
        from datetime import datetime

        from shutdown import ShutdownScheduler

        at = _fake_engine(
            holiday_skip=True,
            shutdown_enabled=True,
            shutdown_days=[4],
            shutdown_time="18:00",
        )
        eng = at.engine
        sch = ShutdownScheduler(eng.cfg, eng.is_workday)

        # 国庆周：10/2 周五放假，10/1 周四也放假 → 落在 9/30 周三
        assert sch.target_of(datetime(2026, 9, 30, 18, 0)) is not None, (
            f"国庆周该在 9/30 关 | enabled={sch.enabled()} days={sch.days()}"
            f" planned={sorted(str(d) for d in sch.planned_dates(datetime(2026, 9, 30, 18, 0)))}"
            f" skip={sch.skipped_today(datetime(2026, 9, 30, 18, 0))}"
        )
        assert sch.target_of(datetime(2026, 10, 1, 18, 0)) is None, "10/1 是假日不该关"
        assert sch.target_of(datetime(2026, 10, 2, 18, 0)) is None, "10/2 是假日不该关"

        # 正常周：周五照常关，周四不关
        assert sch.target_of(datetime(2026, 12, 11, 18, 0)) is not None, "正常周五该关"
        assert sch.target_of(datetime(2026, 12, 10, 18, 0)) is None, "正常周四不该关"

        # 春节整周放假 → 这一周不关
        assert not sch.planned_dates(datetime(2026, 2, 18, 18, 0)), "整周放假不该安排关机"

        # 手动把周五设成休息，也要顺延到周四
        eng.set_day_override(datetime(2026, 12, 11).date(), "off")
        assert sch.target_of(datetime(2026, 12, 10, 18, 0)) is not None, "周五被设休息，该挪到周四"
        eng.set_day_override(datetime(2026, 12, 11).date(), "")

    check("关机日遇假顺延", shutdown_rollover)

    def weather_mapping() -> None:
        """WMO 天气代码要能落到图标上，未知代码也得有兜底。"""
        import weather as w

        cases = {
            0: w.SUN, 1: w.SUN_CLOUD, 2: w.SUN_CLOUD, 3: w.CLOUD,
            45: w.FOG, 48: w.FOG,
            51: w.DRIZZLE, 55: w.DRIZZLE,
            61: w.RAIN, 65: w.RAIN, 80: w.RAIN, 82: w.RAIN,
            71: w.SNOW, 75: w.SNOW, 86: w.SNOW,
            95: w.THUNDER, 96: w.HAIL, 99: w.HAIL,
        }
        for code, want in cases.items():
            got = w.kind_of(code)
            assert got == want, f"天气代码 {code} 应映射到 {want}，实际 {got}"
        assert w.kind_of(12345) == w.CLOUD, "未知天气代码要有兜底图标"

    check("天气代码映射", weather_mapping)

    # ---------------------------------------------------------------- 代码卫生

    def ui_font_glyphs() -> None:
        """界面文案不能出现字库没有的字 —— 像素字体缺字会直接渲染成方块。

        Ark Pixel 这几份子集缺了「即」「执」「窗」等常用字，
        “立即执行”在像素风下会变成“□□执行”，所以文案要绕开它们。
        """
        import ast
        from pathlib import Path

        root = Path(__file__).resolve().parent

        # 没装 fontTools 时的兜底：当前字体文件实际缺的字
        fallback_missing = set("即执窗拖惑缘警滚瞬擎然")
        try:
            from fontTools.ttLib import TTFont

            cmap = TTFont(
                root / "assets" / "fonts" / "ark-pixel-12px.ttf", fontNumber=0
            ).getBestCmap()

            def lacks(ch: str) -> bool:
                return ord(ch) not in cmap

        except Exception:  # noqa: BLE001
            def lacks(ch: str) -> bool:
                return ch in fallback_missing

        bad: list[str] = []
        for name in ("settings.py", "theme_ui.py", "toast.py"):
            tree = ast.parse((root / name).read_text("utf-8"))
            docs = set()
            for node in ast.walk(tree):
                body = getattr(node, "body", None)
                if not isinstance(body, list) or not body:
                    continue
                first = body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                    if isinstance(first.value.value, str):
                        docs.add(id(first.value))
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                    continue
                if id(node) in docs:      # docstring 不渲染，不参与检查
                    continue
                chars = [
                    c for c in node.value if "\u4e00" <= c <= "\u9fff" and lacks(c)
                ]
                if chars:
                    bad.append(
                        f"{name}:{node.lineno} 缺「{''.join(sorted(set(chars)))}」"
                        f"（{node.value[:20]}）"
                    )
        assert not bad, "界面文案用了字库没有的字，会显示成方块：" + "；".join(bad)

    check("界面文案无缺字", ui_font_glyphs)

    def no_duplicate_defs() -> None:
        """同名函数/类定义两次，后一份会静默覆盖前一份 —— 直接判失败。"""
        import ast
        from pathlib import Path

        root = Path(__file__).resolve().parent
        files = list(root.glob("*.py")) + list((root / "tools").glob("*.py"))
        problems: list[str] = []
        for path in files:
            tree = ast.parse(path.read_text("utf-8"))
            scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            for scope in scopes:
                seen: dict[str, int] = {}
                for node in scope.body:
                    if not isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                        continue
                    if node.name in seen:
                        scope_name = "" if scope is tree else f"{scope.name}."
                        problems.append(
                            f"{path.name}:{node.lineno} {scope_name}{node.name}"
                            f"（首次在 {seen[node.name]} 行）"
                        )
                    else:
                        seen[node.name] = node.lineno
        assert not problems, "重复定义：" + "；".join(problems)

    check("无重复定义", no_duplicate_defs)

    def multi_frame_assets() -> None:
        """多帧帧组解析：槽位内 _f2/_f3 与补间 _b 都能被 chain 按序取到。"""
        import char_theme

        assert char_theme.frame_key("08_tumble_f2") == "08_tumble"
        assert char_theme.frame_key("33_serve_b") == "33_serve"
        assert char_theme.frame_key("14_cheek") == "14_cheek"

        expect = {
            "14_cheek": 3, "16_nap": 4, "06_laugh": 4,
            "07_stumble": 2, "08_tumble": 4, "09_faceplant": 3,
            "31_cook": 2, "42_done": 1,
        }
        for key, count in expect.items():
            seen = char_theme.chain(key)
            assert len(seen) == count, f"{key} 应为 {count} 帧，实际 {seen}"

        frames = char_theme.load_frames()
        for slot in char_theme.SLOTS:
            for name in char_theme.chain(slot.key):
                assert name in frames, f"缺帧: {name}"

        from fish import LIFT_FRAMES
        for name in LIFT_FRAMES:
            assert name in frames, f"缺长按拎起素材: {name}"

    check("多帧素材解析", multi_frame_assets)

    def multi_frame_play() -> None:
        """帧动画播放：待机循环 / 喝水 11 帧 / 拖动 07→08→09 合并时间线。"""
        from fish import FishState

        f = FishState()

        def walk(seconds: float, dt: float = 0.05) -> list[str]:
            out: list[str] = []
            for _ in range(int(round(seconds / dt))):
                f.tick(dt)
                if not out or out[-1] != f.expr:
                    out.append(f.expr)
            return out

        seen = walk(3.0)
        assert seen[:3] == ["14_cheek", "14_cheek_f2", "14_cheek_f3"], seen

        f.action = None
        f._idle_since = f.t
        f.react("drink")
        seen = walk(3.4)
        assert seen[:6] == [
            "37_hold_cup", "37_hold_cup_b", "38_raise",
            "38_raise_b", "39_sip", "39_sip_b",
        ], seen
        assert "42_done" in seen, seen

        f.action = None
        f._idle_since = f.t
        f.begin_drag()
        log: list[str] = []
        for _ in range(110):
            f.drag_step(0, 0, 0.05)
            if not log or log[-1] != f.expr:
                log.append(f.expr)
        expected = [
            "07_stumble", "07_stumble_b", "08_tumble", "08_tumble_f2",
            "08_tumble_f3", "08_tumble_b", "09_faceplant",
            "09_faceplant_f2", "09_faceplant_f3",
        ]
        assert log == expected, log
        f.end_drag()
        assert f._drag_hold_until > f.t, "停在拖飞段应保持 5 秒"
        assert f.expr == "09_faceplant_f3"

        # 被拎起：19 → … → 22 逐帧，之后 22_blank ↔ 22_blank_f2 来回
        f._drag_hold_until = 0.0
        f._idle_since = f.t
        f.lift()
        assert f.expr == "19_shock", f.expr
        assert f._lift_frame(0.0) == "19_shock"
        assert f._lift_frame(0.4) == "19_shock_f2"
        assert f._lift_frame(0.8) == "19_shock_b"
        assert f._lift_frame(1.6) == "20_struggle_f2"
        assert f._lift_frame(2.4) == "21_angry"
        assert f._lift_frame(3.2) == "21_angry_b"
        assert f._lift_frame(3.6) == "22_blank"
        assert f._lift_frame(4.2) == "22_blank_f2"
        assert f._lift_frame(4.8) == "22_blank"
        seen = walk(4.0)
        assert "22_blank" in seen and "20_struggle" in seen, seen
        f.lift_release()
        assert not f._lifting

    check("多帧播放", multi_frame_play)

    def shutdown_api() -> None:
        import shutdown

        assert callable(shutdown.perform_shutdown)
        assert callable(shutdown.cancel_pending)
        assert callable(mate.test_shutdown_flow)  # noqa: SLF001

    check("关机接口存在", shutdown_api)

    print("")
    if failures:
        print(f"冒烟自检失败：{len(failures)} 项 —— {', '.join(failures)}")
        return 1
    print("冒烟自检通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
