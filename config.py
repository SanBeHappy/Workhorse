"""配置持久化与开机自启。"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "DeskMate"
APP_TITLE = "工位伴侣"
APP_VERSION = "1.1.1"

def is_portable() -> bool:
    """是不是便携模式：打包运行 + exe 旁边有 portable.txt。

    便携版是「拷到别人机器上直接跑」的场景，不该去动**对方机器**的开机自启 ——
    否则临时目录一删，那台机器的自启就指向一个不存在的路径了。
    """
    if not getattr(sys, "frozen", False):
        return False
    return (Path(sys.executable).resolve().parent / "portable.txt").exists()


def _resolve_data_dir() -> Path:
    """默认存 %APPDATA%；便携模式存到 exe 同级的 DeskMate-data。

    便携用法：把 exe 和一个空的 portable.txt 放在一起，配置和日志都跟着走，
    整个文件夹拷到别的电脑就能继续用。
    """
    if is_portable():
        return Path(sys.executable).resolve().parent / "DeskMate-data"
    return Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME


CONFIG_DIR = _resolve_data_dir()
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULTS: dict = {
    # 作息
    "start_work": "09:30",
    "off_work": "18:00",
    "pre_alert_min": 15,
    "work_days": [0, 1, 2, 3, 4],
    # 法定节假日 / 调休：开启后放假自动休息、补班日自动上班
    "holiday_skip": True,
    # 手动覆盖某一天："2026-12-08": "off"（休息）/ "work"（上班），优先于上面两条
    "day_overrides": {},
    # 久坐
    "sit_enabled": True,
    "sit_interval": 45,
    "sit_snooze": 5,
    "lunch_enabled": True,
    "lunch_start": "12:00",
    "lunch_end": "13:30",
    # 离座检测：键鼠静止超过 away_minutes 分钟就当人不在，久坐计时暂停
    "away_enabled": True,
    "away_minutes": 10,
    # 喝水：生效星期单独设置，默认周一到周五
    "drink_enabled": True,
    "drink_interval": 30,
    "drink_days": [0, 1, 2, 3, 4],
    "drink_cups": 0,
    "drink_cups_date": "",
    # 周报
    "weekly_report_enabled": True,
    "weekly_report_time": "17:40",
    "report_done_date": "",
    # 卡片风格：glass = 深蓝玻璃（默认），pixel = 像素 RPG
    "card_style": "glass",
    # 下班收尾（关微信 → 回桌面 → 关屏）
    "wrapup_enabled": True,
    "wrapup_done_date": "",
    # 自动关机
    "shutdown_enabled": False,
    "shutdown_days": [0, 1, 2, 3, 4],
    "shutdown_time": "21:30",
    "shutdown_skip_date": "",
    # 天气
    "weather_city": "",
    # 角色
    "show_character": True,
    # 其它
    "sound": True,
    "autostart": False,
    "pos": None,
}


def _copy_defaults() -> dict:
    """把 DEFAULTS 拷一份，list / dict 也要单独复制。

    直接 `dict(DEFAULTS)` 是浅拷贝：所有 Config 实例共用同一个 work_days 列表、
    同一个 day_overrides 字典，任何一处原地修改都会污染全局默认值。
    """
    out: dict = {}
    for key, value in DEFAULTS.items():
        if isinstance(value, list):
            out[key] = list(value)
        elif isinstance(value, dict):
            out[key] = dict(value)
        else:
            out[key] = value
    return out


class Config:
    """极简 dict 封装，读不到就用默认值。"""

    def __init__(self) -> None:
        self._d = _copy_defaults()
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(CONFIG_FILE.read_text("utf-8"))
        except Exception:
            return
        if isinstance(raw, dict):
            for key in DEFAULTS:
                if key in raw:
                    self._d[key] = raw[key]

    def save(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(
                json.dumps(self._d, ensure_ascii=False, indent=2), "utf-8"
            )
        except Exception:
            pass

    def __getitem__(self, key):
        return self._d.get(key, DEFAULTS.get(key))

    def __setitem__(self, key, value) -> None:
        self._d[key] = value

    def update(self, mapping: dict) -> None:
        self._d.update(mapping)


# ---------------------------------------------------------------- 开机自启

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else python
    script = Path(__file__).resolve().parent / "main.py"
    return f'"{exe}" "{script}"'


def set_autostart(enabled: bool) -> bool:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def autostart_command() -> str:
    """读出注册表里当前记录的自启命令行，没有就返回空串。"""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return str(value)
    except Exception:
        return ""


def repair_autostart() -> str:
    """自启路径和当前 exe 对不上（比如用户把文件夹改名了）就改回来。

    返回修正说明，没动过就返回空串。
    """
    if not getattr(sys, "frozen", False):
        # 开发/调试运行时路径是 pythonw + main.py，别把用户的自启改成这个
        return ""
    if is_portable():
        # 便携版跑在别人机器上，不去碰那台机器的自启设置
        return ""
    current = autostart_command()
    if not current:
        return ""
    want = launch_command()
    if current.strip().lower() == want.strip().lower():
        return ""
    if set_autostart(True):
        return f"{current} → {want}"
    return f"修正失败，仍是 {current}"


def is_autostart() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except Exception:
        return False
