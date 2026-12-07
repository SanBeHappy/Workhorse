"""离座检测：读 Windows 的全系统键鼠空闲时长。

久坐提醒原本是纯计时 —— 人早就去开会了，程序还在按时催"起来动动"，
等真回来坐下才刚坐稳，又被催一次。这里拿到「多久没碰键鼠」，
交给引擎判断人是不是不在工位。

实现走 `GetLastInputInfo`（user32），它返回的是**整个会话**最后一次
键鼠输入的时刻，不需要任何依赖、不留后台钩子、也不读用户内容。
拿不到就一律返回 0（当作人在座位上），绝不因为接口异常而把提醒关掉。
"""

from __future__ import annotations

import sys
from datetime import datetime

# 缓存：主循环 250ms 一跳，没必要每跳都调一次系统接口
_CACHE_SECONDS = 1.0

_last_call: datetime | None = None
_last_value = 0.0


def _query() -> float:
    """直接问系统，返回秒数；任何异常都当成 0。"""
    if sys.platform != "win32":
        return 0.0
    try:
        import ctypes
        from ctypes import wintypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT),
                ("dwTime", wintypes.DWORD),   # 最后一次输入时的 GetTickCount
            ]

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0

        # GetTickCount 是 32 位、49.7 天回绕一次，用掩码做差能扛住回绕
        now_tick = kernel32.GetTickCount() & 0xFFFFFFFF
        elapsed_ms = (now_tick - info.dwTime) & 0xFFFFFFFF
        return max(0.0, elapsed_ms / 1000.0)
    except Exception:  # noqa: BLE001
        return 0.0


def seconds() -> float:
    """距上次键鼠输入过了多少秒（带 1 秒缓存）。"""
    global _last_call, _last_value
    now = datetime.now()
    if _last_call is not None and (now - _last_call).total_seconds() < _CACHE_SECONDS:
        return _last_value
    _last_call = now
    value = _query()
    # 空闲时长只会变长；系统给回一个更小的值说明用户动了，立刻采信
    _last_value = value
    return value


def available() -> bool:
    """当前环境能不能读到空闲时长（供设置面板提示用）。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        return hasattr(user32, "GetLastInputInfo")
    except Exception:  # noqa: BLE001
        return False
