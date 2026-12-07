"""工位伴侣 · 桌面小程序入口。

功能一：下班提醒（准点 + 提前预警 + 加班计时）
功能二：久坐提醒（定时起身 + 午休免打扰 + 重复催办）
"""

from __future__ import annotations

import math
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import cup
import idle
import style as style_mod
import weather
import feishu
import update
import wrapup
from card import MainCard
from config import APP_TITLE, APP_VERSION, CONFIG_DIR, Config, repair_autostart
from engine import Engine, parse_time
from settings import SettingsWindow
from shutdown import ShutdownScheduler, WARN_BEFORE
from theme_ui import UpdateDialog
from theme import MINT, ORANGE, SETTINGS_QSS, app_icon, ui_font
from toast import (
    ToastManager,
    show_off_again,
    show_shutdown,
    show_off_work,
    show_pre_off,
    show_sit,
    show_drink,
    show_report,
)

SERVER_NAME = "DeskMate.SingleInstance.v1"
TICK_MS = 250

LOG_FILE = CONFIG_DIR / "error.log"
LOG_MAX_BYTES = 512 * 1024      # 满了就轮成 error.log.1，只留一份旧的


def _rotate_log() -> None:
    """日志过大时轮转一次。

    便携模式下日志跟着程序目录走，放在 U 盘或同步盘里长期不清会一直涨；
    留一份上一代就够排查，也不占地方。
    """
    try:
        if LOG_FILE.stat().st_size < LOG_MAX_BYTES:
            return
    except OSError:
        return
    backup = LOG_FILE.with_name(LOG_FILE.name + ".1")
    try:
        backup.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        return
    try:
        LOG_FILE.rename(backup)
    except OSError:
        pass


def log(message: str) -> None:
    """轻量日志，方便排查启动异常（打包后没有控制台）。

    写在与配置同一个目录：便携模式下（exe 旁边有 portable.txt）日志一起跟着走，
    拷到别的机器上还能看到上一次的运行记录。
    """
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        _rotate_log()
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n")
    except Exception:
        pass


def _excepthook(exc_type, exc, tb) -> None:
    log("未捕获异常:\n" + "".join(traceback.format_exception(exc_type, exc, tb)))
    sys.__excepthook__(exc_type, exc, tb)


sys.excepthook = _excepthook


# ---------------------------------------------------------------- 声音


def play_sound(kind: str) -> None:
    """用系统自带 winsound 合成两声轻提示，避免额外依赖。"""

    def run() -> None:
        try:
            import winsound

            if kind == "off":
                for freq, dur in ((784, 110), (988, 110), (1319, 190)):
                    winsound.Beep(freq, dur)
            elif kind == "sit":
                for freq, dur in ((880, 100), (1175, 150)):
                    winsound.Beep(freq, dur)
            else:
                winsound.Beep(1046, 110)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- 主程序


class DeskMate:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.cfg = Config()
        style_mod.set_current(self.cfg["card_style"])
        self.app.setFont(ui_font(12))
        cup.set_logger(log)
        weather.set_logger(log)
        # 装有开机自启的用户如果把文件夹改名了，注册表还指着老路径，开机就不启动
        fixed = repair_autostart()
        if fixed:
            log(f"开机自启路径已修正：{fixed}")
        log(f"启动 v{APP_VERSION} · 安装目录 {Path(sys.executable).resolve().parent}")
        self.engine = Engine(self.cfg)
        self.shutdown = ShutdownScheduler(self.cfg, self.engine.is_workday)
        self._wrapup_date = ""
        self.toasts = ToastManager(self.cfg)
        if update.update_failed():
            QTimer.singleShot(1500, self._notify_update_failed)
        self.settings_window: SettingsWindow | None = None
        self.updater: update.UpdateChecker | None = None
        self._silent_check = False
        # 每 30 分钟悄悄查一次新版本，有更新就在卡片上亮红字
        self.update_timer = QTimer(self.app)
        self.update_timer.setInterval(30 * 60 * 1000)
        self.update_timer.timeout.connect(lambda: self.check_update(silent=True))
        self.update_timer.start()
        QTimer.singleShot(20000, lambda: self.check_update(silent=True))

        self.card = MainCard(self.cfg, self.engine)
        self.card.request_settings.connect(self.open_settings)
        self.card.request_menu.connect(self.popup_menu)
        self.card.request_hide.connect(self.toggle_card)
        self.card.request_drink.connect(self.drink_done)
        self.card.request_update.connect(lambda: self.check_update())
        self.toasts.anchor = self._toast_anchor

        self.tray = self._build_tray()

        self.timer = QTimer()
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start()

        self.card.show()
        self.card.ensure_position()
        QTimer.singleShot(0, self.on_tick)

    # ------------------------------------------------------------ 托盘

    def _build_tray(self) -> QSystemTrayIcon | None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return None
        tray = QSystemTrayIcon(app_icon(), self.app)
        tray.setToolTip(APP_TITLE)

        menu = QMenu()
        self._tray_menu = menu
        menu.setStyleSheet(style_mod.settings_qss())
        self.action_show = menu.addAction("显示卡片")
        self.action_show.triggered.connect(self.show_card)
        menu.addSeparator()
        self.action_stand = menu.addAction("我起身了 · 重新计时")
        self.action_stand.triggered.connect(self.engine.stand_up)
        self.action_drink = menu.addAction("喝水重置")
        self.action_drink.triggered.connect(self.reset_drink)
        self.action_pause = menu.addAction("暂停久坐提醒 30 分钟")
        self.action_pause.triggered.connect(self._toggle_pause)
        menu.addSeparator()
        self.menu_style = menu.addMenu("卡片风格")
        self._style_actions = {}
        for preset in style_mod.order():
            act = self.menu_style.addAction(preset.name)
            act.setCheckable(True)
            act.setChecked(preset.key == style_mod.current().key)
            act.triggered.connect(lambda _=False, k=preset.key: self.apply_style(k))
            self._style_actions[preset.key] = act
        self.action_character = menu.addAction("显示角色")
        self.action_character.setCheckable(True)
        self.action_character.setChecked(bool(self.cfg["show_character"]))
        self.action_character.triggered.connect(self.toggle_character)
        self.action_day_off = menu.addAction("今天不上班")
        self.action_day_off.setCheckable(True)
        self.action_day_off.triggered.connect(lambda: self.set_day_override("off"))
        self.action_day_work = menu.addAction("今天照常上班")
        self.action_day_work.setCheckable(True)
        self.action_day_work.triggered.connect(lambda: self.set_day_override("work"))
        menu.addSeparator()
        self.action_update = menu.addAction(f"检查更新(V{APP_VERSION})")
        self.action_update.triggered.connect(self.check_update)
        action_settings = menu.addAction("设置…")
        action_settings.triggered.connect(self.open_settings)
        action_quit = menu.addAction("退出")
        action_quit.triggered.connect(self.quit)

        menu.aboutToShow.connect(self._sync_menu)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        return tray

    def _sync_menu(self) -> None:
        self.action_show.setText("隐藏卡片" if self.card.isVisible() else "显示卡片")
        self.action_character.setChecked(bool(self.cfg["show_character"]))
        paused = bool(self.engine.pause_until)
        self.action_pause.setText(
            "恢复久坐提醒" if paused else "暂停久坐提醒 30 分钟"
        )
        drink_on = bool(self.cfg["drink_enabled"])
        self.action_drink.setEnabled(drink_on)
        if drink_on:
            left = self.engine.snapshot.drink_left
            self.action_drink.setText(
                f"喝水重置（还剩 {left} 分钟）" if left > 0 else "喝水重置"
            )
        else:
            self.action_drink.setText("喝水重置（提醒已关闭）")

        # 今天的临时覆盖：勾上哪项就是哪项，再点一次取消
        today = datetime.now().date()
        override = ""
        overrides = self.cfg["day_overrides"]
        if isinstance(overrides, dict):
            override = overrides.get(today.isoformat(), "")
        self.action_day_off.setChecked(override == "off")
        self.action_day_work.setChecked(override == "work")
        auto_note = self.engine.day_status(today)[1] or "按星期"
        self.action_day_off.setText(f"今天不上班（当前：{auto_note}）")
        self.action_day_work.setText("今天照常上班")

    def set_day_override(self, value: str) -> None:
        """托盘菜单：把今天钉成休息或上班，再点一次恢复自动。"""
        today = datetime.now().date()
        overrides = self.cfg["day_overrides"]
        current = overrides.get(today.isoformat(), "") if isinstance(overrides, dict) else ""
        target = "" if current == value else value
        self.engine.set_day_override(today, target)
        note = {"off": "今天休息", "work": "今天照常上班", "": "恢复自动"}[target]
        log(f"今日覆盖：{today} → {note}")
        self.on_tick()

    def toggle_character(self, checked: bool) -> None:
        self.cfg["show_character"] = bool(checked)
        self.cfg.save()
        self.card.set_character_visible(bool(checked))
        log(f"角色显示：{'开' if checked else '关'}")

    def _toggle_pause(self) -> None:
        if self.engine.pause_until:
            self.engine.resume_sit()
        else:
            self.engine.pause_sit(30)

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_card()

    # ------------------------------------------------------------ 窗口

    def show_card(self) -> None:
        self.card.show()
        self.card.ensure_position()
        self.card.raise_()

    def toggle_card(self) -> None:
        if self.card.isVisible():
            self.card.hide()
        else:
            self.show_card()

    def popup_menu(self, global_pos: QPoint) -> None:
        if not self.tray or not self.tray.contextMenu():
            return
        menu = self.tray.contextMenu()
        self._sync_menu()
        menu.popup(global_pos)

    def open_settings(self) -> None:
        if self.settings_window is not None and self.settings_window.isVisible():
            self.settings_window.raise_()
            self.settings_window.activateWindow()
            return
        self.settings_window = SettingsWindow(self.cfg, None)
        self.settings_window.saved.connect(self.on_settings_saved)
        self.settings_window.weather_changed.connect(self.refresh_weather)
        self.settings_window.try_wrapup.connect(self.run_wrapup)
        self.settings_window.card_style_changed.connect(self.apply_style)
        self.settings_window.test_shutdown.connect(self.test_shutdown_flow)
        self.settings_window.show()
        self.settings_window.setWindowIcon(app_icon())
        self._center_settings()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _center_settings(self) -> None:
        window = self.settings_window
        if window is None:
            return
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        window.adjustSize()
        window.move(
            area.center().x() - window.width() // 2,
            area.center().y() - window.height() // 2,
        )

    def on_settings_saved(self) -> None:
        # 只刷新界面，不动久坐计时 —— 改设置不该把「已经坐了多久」清零
        self.on_tick()

    def drink_done(self) -> None:
        """点了「喝了」：记一杯、重新计时，并让她当场喝一杯。"""
        self.engine.drink_done()
        self.card.fish.react("drink")
        self.on_tick()

    def release_instance(self) -> None:
        """更新前先让出单实例锁，否则新进程会以为「已经有实例在跑」而直接退出。"""
        server = getattr(self.app, "_deskmate_server", None)
        if server is None:
            return
        try:
            server.close()
        except Exception:
            pass
        try:
            QLocalServer.removeServer(SERVER_NAME)
        except Exception:
            pass
        self.app._deskmate_server = None

    def restore_instance(self) -> None:
        """更新失败、旧版本还在跑时，把锁重新拿回来。"""
        if getattr(self.app, "_deskmate_server", None) is not None:
            return
        self.app._deskmate_server = serve_single_instance(self.show_card)

    def _toast_anchor(self):
        """提醒窗贴在卡片旁边，别压住倒计时。"""
        if self.card is None or not self.card.isVisible():
            return None
        return self.card.frameGeometry()

    def reset_drink(self) -> None:
        """托盘 / 卡片菜单：把喝水计时归零（不记杯数）。"""
        self.engine.reset_drink()
        self.on_tick()

    def reset_sit(self) -> None:
        """卡片上点「起来了」：重置久坐计时。"""
        self.engine.stand_up()
        self.on_tick()

    def _notify_update_failed(self) -> None:
        reason = update.update_failure_reason()
        body = reason or "新版本下载好了但没能替换文件。"
        body += f"\n日志：{update.swap_log()}"
        self.toasts.show(
            ORANGE,
            "上次自动更新没成功",
            body,
            [("知道了", "primary", "noop")],
            self.on_toast_action,
            auto_close_ms=0,
        )

    def check_update(self, silent: bool = False) -> None:
        """silent=True 时只在卡片上亮提示，不弹窗、不打扰（后台轮询用）。"""
        if silent and update.update_failed():
            return          # 上次没换成，后台别再自动折腾
        if not silent:
            update.clear_update_failed()
        if self.updater is None:
            self.updater = update.UpdateChecker()   # DeskMate 不是 QObject，不能当 parent
            self.updater.finished.connect(self.on_update_result)
        if getattr(self.updater, "_busy", False):
            return
        self._silent_check = silent
        self.updater.check()

    def on_update_result(self, remote: str, error: str, notes: list) -> None:
        silent = self._silent_check
        self._silent_check = False
        newer = bool(remote) and not error and update.is_newer(remote, APP_VERSION)
        self.card.set_update_available(newer)

        if error:
            if silent:
                return
            self.toasts.show(
                ORANGE, "检查更新失败", error,
                [("知道了", "primary", "noop")], self.on_toast_action,
                auto_close_ms=12000,
            )
            return
        if newer:
            if silent:
                return          # 后台查到的，只亮红字，不打断
            # 弹框自己负责下载和应用更新，这里只管把窗口弹出来
            dialog = UpdateDialog(remote, APP_VERSION, notes, None)
            dialog.setWindowIcon(app_icon())
            dialog.before_apply = self.release_instance
            dialog.after_fail = self.restore_instance
            dialog.exec()
        elif not silent:
            self.toasts.show(
                MINT,
                "已经是最新版本",
                f"当前 v{APP_VERSION}，有新版本会在这里提醒你。",
                [("知道了", "primary", "noop")], self.on_toast_action,
                auto_close_ms=12000,
            )

    def refresh_weather(self) -> None:
        """城市改了立刻重拉，不用等下一个 30 分钟。"""
        self.card.weather_service.refresh()

    # ------------------------------------------------------------ 心跳

    def on_tick(self) -> None:
        now = datetime.now()
        events = self.engine.tick(now, idle.seconds())
        pulse = 0.5 + 0.5 * math.sin(now.timestamp() * 2 * math.pi / 1.9)
        self.card.refresh(self.engine.snapshot, pulse)
        self._update_tooltip()

        for event in events:
            self.dispatch(event)

        self._check_shutdown(now)
        self._maybe_wrapup(now)

    def _update_tooltip(self) -> None:
        if not self.tray:
            return
        snap = self.engine.snapshot
        if snap.phase == "off":
            text = "已下班 · 记得关电脑"
        elif snap.phase == "rest":
            text = "今天休息"
        else:
            hours, rest = divmod(max(0, snap.seconds_left), 3600)
            text = f"距离下班 {hours} 小时 {rest // 60} 分"
        if snap.sit_active:
            text += f" · 久坐 {int(snap.sit_minutes)} 分钟"
        self.tray.setToolTip(f"{APP_TITLE} · {text}")

    def dispatch(self, event) -> None:
        if event.kind == "pre_off":
            self._sound("pre")
            show_pre_off(self.toasts, event.minutes, self.on_toast_action)
        elif event.kind == "off_work":
            self._sound("off")
            self.card.fish.react("off")
            show_off_work(self.toasts, self.on_toast_action)
        elif event.kind == "off_again":
            self._sound("off")
            show_off_again(self.toasts, self.on_toast_action)
        elif event.kind == "drink":
            self.card.fish.react("sit")
            show_drink(self.toasts, self.engine.snapshot.drink_cups, self.on_toast_action)
            return
        elif event.kind == "weekly_report":
            self._sound("pre")
            show_report(self.toasts, event.monthly, self.on_toast_action)
            return
        elif event.kind == "sit":
            self._sound("sit")
            self.card.fish.sit_remind(self.engine.sit_alerts)
            show_sit(
                self.toasts, event.minutes, event.hard, self.on_toast_action
            )

    def _maybe_wrapup(self, now: datetime) -> None:
        """到下班时间点做一次收尾：关微信 → 回桌面 → 关屏。

        只在下班时刻前后 60 秒内触发一次；关机时刻正好压在下班点上才跳过，
        交给关机流程 —— 晚上 21:30 关机不该把 18:00 的收尾也吃掉。
        """
        if not self.cfg["wrapup_enabled"]:
            return
        if not self.engine.is_workday(now.date()):
            return
        at = parse_time(self.cfg["off_work"], "18:00")
        target = now.replace(hour=at.hour, minute=at.minute, second=0, microsecond=0)
        shut = self.shutdown.target_of(now)
        if shut is not None and abs((shut - target).total_seconds()) <= 120:
            return
        delta = (now - target).total_seconds()
        today = now.date().isoformat()
        if 0 <= delta <= 60 and self._wrapup_date != today:
            self._wrapup_date = today
            log(f"下班收尾触发：{target:%H:%M}")
            self.run_wrapup()

    def apply_style(self, key: str) -> None:
        """切换卡片风格：卡片、设置面板、托盘菜单一起换，立即生效。"""
        if key == style_mod.current().key:
            return
        style_mod.set_current(key)
        self.app.setFont(ui_font(12))
        self.card.apply_style()
        menu = getattr(self, "_tray_menu", None)
        if menu is not None:
            menu.setStyleSheet(style_mod.settings_qss())
        for key, act in getattr(self, "_style_actions", {}).items():
            act.setChecked(key == style_mod.current().key)
        if self.settings_window is not None:
            self.settings_window.sync_style(style_mod.current().key)
            self.settings_window.apply_style()
        log(f"卡片风格切换：{style_mod.current().name}")

    def run_wrapup(self) -> None:
        """执行下班收尾三步，中间留点间隔让系统跟上。"""
        try:
            ok, detail = wrapup.close_wechat()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"异常：{exc}"
        log(f"下班收尾·关微信：{detail}")
        QTimer.singleShot(600 if ok else 200, self._wrapup_desktop)

    def _wrapup_desktop(self) -> None:
        try:
            ok, detail = wrapup.show_desktop()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"异常：{exc}"
        log(f"下班收尾·回桌面：{detail}")
        QTimer.singleShot(700, self._wrapup_monitor)

    def _wrapup_monitor(self) -> None:
        try:
            ok, detail = wrapup.monitor_off()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"异常：{exc}"
        log(f"下班收尾·关屏：{detail}")

    def test_shutdown_flow(self) -> None:
        """测试自动关机：点了就真关，3 秒后执行，不弹任何确认框。"""
        from shutdown import perform_shutdown

        seconds = 3
        ok, msg = perform_shutdown(seconds=seconds)
        log(f"关机测试：{msg}" + ("（成功）" if ok else "（未执行）"))
        if not ok:
            self.toasts.show(
                ORANGE,
                "关机测试没成功",
                msg,
                [("知道了", "primary", "ok")],
                self.on_toast_action,
                auto_close_ms=0,
            )

    def _check_shutdown(self, now: datetime) -> None:
        """到点自动关机：提前 5 分钟弹提醒，到点执行。"""
        action = self.shutdown.check(now)
        if action == "warn":
            self._sound("pre")
            show_shutdown(self.toasts, WARN_BEFORE // 60, self.on_toast_action)
        elif action == "run":
            ok, msg = self.shutdown.fire()
            log(f"自动关机：{msg}" + ("（成功）" if ok else "（未执行）"))

    def _sound(self, kind: str) -> None:
        if self.cfg["sound"]:
            play_sound(kind)

    def on_toast_action(self, key: str) -> None:
        if key == "sit_stand":
            self.engine.stand_up()
        elif key == "sit_ok":
            pass
        elif key == "sit_snooze":
            self.engine.snooze_sit()
        elif key == "drink_ok":
            self.drink_done()
        elif key == "drink_snooze":
            self.engine.snooze_drink(10)
        elif key == "open_repo":
            update.open_repo()
        elif key == "report_ok":
            self.engine.mark_report_done()
        elif key == "report_snooze":
            self.engine.snooze_report(10)
        elif key == "report_feishu":
            ok, detail = feishu.open_feishu()
            log(f"打开飞书：{'成功' if ok else '失败'} · {detail}")
            if ok:
                # 打开成功就当作这次提醒已经处理，免得重启后又弹一遍
                self.engine.mark_report_done()
            else:
                self.toasts.show(
                    ORANGE,
                    "没能打开飞书",
                    detail,
                    [("知道了", "primary", "noop")],
                    self.on_toast_action,
                    auto_close_ms=12000,
                )
        elif key == "off_snooze":
            self.engine.snooze_off(10)
        elif key == "shutdown_skip":
            self.shutdown.skip_today()
        elif key == "shutdown_cancel":
            from shutdown import cancel_pending

            done = cancel_pending()
            log("关机测试：用户取消" + ("（成功）" if done else "（取消失败）"))
            self.toasts.show(
                MINT if done else ORANGE,
                "已取消关机" if done else "取消没成功",
                "刚才那次测试关机已经撤销。" if done else "系统没接受取消，尽快用 shutdown /a 手动撤销。",
                [("知道了", "primary", "ok")],
                self.on_toast_action,
                auto_close_ms=0,
            )
        elif key == "shutdown_ok":
            pass
        self.on_tick()

    # ------------------------------------------------------------ 退出

    def quit(self) -> None:
        try:
            self.card.remember_position()
        except Exception:
            pass
        if self.tray:
            self.tray.hide()
        self.app.quit()


# ---------------------------------------------------------------- 单实例


def already_running() -> bool:
    """只有在对方真的应答时才算已有实例，避免残留管道把程序挡在门外。"""
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if not socket.waitForConnected(250):
        return False
    socket.write(b"ping")
    socket.flush()
    socket.waitForBytesWritten(250)
    alive = socket.waitForReadyRead(400)
    socket.disconnectFromServer()
    return alive


def wait_previous_instance() -> bool:
    """返回 True 表示不该启动（已有实例在跑）。

    更新后重启带 --restarted：直接接管，不去等旧进程让出锁。
    以前是「等它退出，最多 10 秒」，但旧进程正等着新进程写启动标记，
    两边互等，最后一起超时 —— 表现就是「更新到 100% 提示失败」。
    serve_single_instance() 里本来就会 removeServer 再 listen，
    直接接管不会有两个实例长期并存（旧进程看到标记就退）。
    """
    if update.RESTART_FLAG in sys.argv:
        return False
    return already_running()


def serve_single_instance(on_ping) -> QLocalServer:
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)

    def handle() -> None:
        while server.hasPendingConnections():
            conn = server.nextPendingConnection()

            def respond(c=conn) -> None:
                try:
                    c.readAll()
                    c.write(b"pong")
                    c.flush()
                    c.disconnectFromServer()
                except Exception:
                    pass
                on_ping()

            conn.readyRead.connect(respond)
            QTimer.singleShot(600, conn.deleteLater)

    server.newConnection.connect(handle)
    return server


def main() -> int:
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("DeskMate")
        app.setApplicationDisplayName(APP_TITLE)
        app.setQuitOnLastWindowClosed(False)
        app.setWindowIcon(app_icon())

        if wait_previous_instance():
            return 0

        mate = DeskMate(app)
        update.mark_started()
        # 上一版留的 .old.exe 等一会儿再删：万一本进程起不来，老版本还要靠它还原
        QTimer.singleShot(20000, update.drop_old_copy)
        server = serve_single_instance(mate.show_card)
        app._deskmate_server = server  # 保活

        code = app.exec()
        mate.quit()
        return code
    except Exception:
        log("启动失败:\n" + traceback.format_exc())
        raise


if __name__ == "__main__":
    sys.exit(main())
