"""到点自动关机：按设定的星期和时间关机，关机前 5 分钟先提醒一次。

只在下面两种情况真的执行：
  · 命中选中的星期 + 时间点；
  · 当前时间距离目标时间不超过 60 秒（避免电脑睡眠/关机一阵后醒来，
    开机瞬间被补一次关机）。

提醒过一次就记在内存里，同一天不会重复弹；用户点「今晚不关」会把日期写进
配置的 shutdown_skip_date，当天彻底跳过。
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, datetime, timedelta

WARN_BEFORE = 5 * 60          # 关机前 5 分钟提醒
LATE_GRACE = 60               # 晚于目标时间超过这个秒数就不补关了
ENV_DRY_RUN = "DESKMATE_NO_SHUTDOWN"
COMMENT = "DeskMate: scheduled shutdown"


def parse_hhmm(value, fallback: str = "21:30") -> tuple[int, int]:
    """把 "21:30" / "2130" / "21" 解析成 (时, 分)，坏值回落到 fallback。"""
    text = str(value or "").strip().replace("：", ":")
    try:
        if ":" in text:
            left, _, right = text.partition(":")
            hour = int(left) if left else 0
            minute = int(right) if right else 0
        elif len(text) >= 3:
            hour, minute = int(text[:-2]), int(text[-2:])
        elif text:
            hour, minute = int(text), 0
        else:
            raise ValueError(text)
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError(text)
        return hour, minute
    except (TypeError, ValueError):
        return parse_hhmm(fallback, "21:30") if fallback != value else (21, 30)


def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _enable_shutdown_privilege() -> bool:
    """把当前进程的 SeShutdownPrivilege 打开。

    普通用户令牌里这个特权默认是「禁用」状态，不显式启用的话
    InitiateShutdown 一律返回 5（拒绝访问），程序就只能退回 shutdown.exe——
    而 shutdown.exe 会弹「即将注销你的登录」那个确认框，用户一关掉关机就没了。
    """
    import ctypes
    from ctypes import wintypes

    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

    class LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]

    class TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [
            ("PrivilegeCount", wintypes.DWORD),
            ("Privileges", LUID_AND_ATTRIBUTES * 1),
        ]

    TOKEN_ADJUST_PRIVILEGES = 0x0020
    TOKEN_QUERY = 0x0008
    SE_PRIVILEGE_ENABLED = 0x0002

    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    adv.OpenProcessToken.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    adv.LookupPrivilegeValueW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        ctypes.POINTER(LUID),
    ]
    adv.AdjustTokenPrivileges.argtypes = [
        wintypes.HANDLE,
        wintypes.BOOL,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]

    token = wintypes.HANDLE()
    if not adv.OpenProcessToken(
        kernel.GetCurrentProcess(),
        TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
        ctypes.byref(token),
    ):
        return False
    try:
        luid = LUID()
        if not adv.LookupPrivilegeValueW(
            None, "SeShutdownPrivilege", ctypes.byref(luid)
        ):
            return False
        privileges = TOKEN_PRIVILEGES(
            1,
            (LUID_AND_ATTRIBUTES * 1)(LUID_AND_ATTRIBUTES(luid, SE_PRIVILEGE_ENABLED)),
        )
        if not adv.AdjustTokenPrivileges(
            token, False, ctypes.byref(privileges), 0, None, None
        ):
            return False
        return ctypes.get_last_error() == 0
    finally:
        kernel.CloseHandle(token)


def _initiate_shutdown(seconds: int) -> tuple[bool, str]:
    """用 InitiateShutdownW 下达关机，不经过任何系统确认框。

    比 shutdown.exe 靠谱的地方：原因直接作为参数传进去，不弹「即将注销你的登录」，
    而且返回的是真实错误码，不会再出现「日志写着成功、机器没关」。
    """
    import ctypes
    from ctypes import wintypes

    if not _enable_shutdown_privilege():
        return False, "没能启用关机特权（SeShutdownPrivilege）"

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    func = advapi.InitiateShutdownW
    func.argtypes = [
        wintypes.LPCWSTR,   # lpMachineName
        wintypes.LPCWSTR,   # lpMessage
        wintypes.DWORD,     # dwGracePeriod
        wintypes.DWORD,     # dwShutdownFlags
        wintypes.DWORD,     # dwReason
    ]
    func.restype = wintypes.DWORD

    SHUTDOWN_FORCE_OTHERS = 0x00000001
    SHUTDOWN_FORCE_SELF = 0x00000002
    SHTDN_REASON_MAJOR_OTHER = 0x00000000
    SHTDN_REASON_FLAG_PLANNED = 0x80000000

    code = func(
        None,
        COMMENT,
        int(seconds),
        SHUTDOWN_FORCE_OTHERS | SHUTDOWN_FORCE_SELF,
        SHTDN_REASON_MAJOR_OTHER | SHTDN_REASON_FLAG_PLANNED,
    )
    if code == 0:
        return True, f"{seconds} 秒后关机"
    hint = {
        5: "权限不足（可能需要管理员）",
        1314: "缺少关机特权",
        1190: "已有一次关机在排队",
        1115: "关机会话不可用",
    }.get(code, "")
    return False, f"InitiateShutdown 返回 {code}" + (f"（{hint}）" if hint else "")


def perform_shutdown(seconds: int = 30) -> tuple[bool, str]:
    """真正执行关机。

    只用 Win32 API：shutdown.exe 在部分机器上会弹「即将注销你的登录」确认框，
    用户一关掉就等于取消，所以干脆不走它。
    """
    if os.environ.get(ENV_DRY_RUN):
        return False, "dry-run（DESKMATE_NO_SHUTDOWN 已设置，没有真的关机）"
    if sys.platform != "win32":
        return False, "只支持 Windows"
    return _initiate_shutdown(seconds)


def cancel_pending() -> bool:
    """撤销已经下达、还在倒计时里的关机。"""
    if os.environ.get(ENV_DRY_RUN) or sys.platform != "win32":
        return False
    try:
        proc = subprocess.run(
            ["shutdown", "/a"], capture_output=True, creationflags=_no_window(), timeout=10
        )
        return proc.returncode == 0
    except Exception:  # noqa: BLE001
        return False


class ShutdownScheduler:
    """由主循环每 tick 调一次 check()，返回 warn / run / None。

    生效星期选的是「哪一天关机」。如果那天正好放假（法定假日 / 调休之外），
    就往前挪到最近的工作日：周五放假就周四关，周四也放假就周三关……
    挪到本周一还没找到工作日的（整周放假），这一周就不关。
    """

    def __init__(self, cfg, is_workday=None) -> None:
        self.cfg = cfg
        # 由外部注入「这天算不算工作日」，这样节假日 / 手动覆盖能一起生效；
        # 没注入时退回最朴素的周一~周五，绝不让关机判定因为缺参数而失效
        self._is_workday = is_workday or (lambda day: day.weekday() < 5)
        self._warned_date = ""
        self._fired_date = ""

    # ------------------------------------------------------------ 状态

    def enabled(self) -> bool:
        return bool(self.cfg["shutdown_enabled"])

    def days(self) -> list[int]:
        value = self.cfg["shutdown_days"]
        return list(value) if isinstance(value, (list, tuple)) else []

    def target_time(self) -> str:
        hour, minute = parse_hhmm(self.cfg["shutdown_time"])
        return f"{hour:02d}:{minute:02d}"

    def skipped_today(self, now: datetime) -> bool:
        return (self.cfg["shutdown_skip_date"] or "") == now.strftime("%Y-%m-%d")

    def planned_dates(self, now: datetime) -> set[date]:
        """本周真正要关机的日子（已把撞上假期的日子往前顺延）。

        每次现算不缓存：一天最多 7 个星期 × 7 次回溯，主循环 250ms 一跳
        也就是几微秒，比「缓存忘了失效」的坑划算。
        """
        days = self.days()
        if not days:
            return set()
        monday = now.date() - timedelta(days=now.weekday())
        planned: set[date] = set()
        for weekday in days:
            cursor = monday + timedelta(days=weekday)
            # 放假就往前挪，最多挪到本周一
            while cursor >= monday and not self._is_workday(cursor):
                cursor -= timedelta(days=1)
            if cursor >= monday:
                planned.add(cursor)
        return planned

    def planned_date(self, now: datetime) -> date | None:
        """本周关机日里最早的那天（给界面显示用）。"""
        dates = self.planned_dates(now)
        return min(dates) if dates else None

    def target_of(self, now: datetime) -> datetime | None:
        """今天该不该关机、该在几点关；不该关返回 None。"""
        if not self.enabled() or self.skipped_today(now):
            return None
        if now.date() not in self.planned_dates(now):
            return None
        hour, minute = parse_hhmm(self.cfg["shutdown_time"])
        return now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def skip_today(self, now: datetime | None = None) -> None:
        now = now or datetime.now()
        self.cfg["shutdown_skip_date"] = now.strftime("%Y-%m-%d")
        self.cfg.save()
        cancel_pending()

    # ------------------------------------------------------------ 判定

    def check(self, now: datetime) -> str | None:
        target = self.target_of(now)
        if target is None:
            return None
        key = now.strftime("%Y-%m-%d")
        delta = (target - now).total_seconds()

        if self._warned_date != key and 0 < delta <= WARN_BEFORE:
            self._warned_date = key
            return "warn"
        if self._fired_date != key and -LATE_GRACE <= delta <= 0:
            self._fired_date = key
            return "run"
        return None

    def fire(self) -> tuple[bool, str]:
        return perform_shutdown(30)
