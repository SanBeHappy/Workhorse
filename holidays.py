"""法定节假日与调休：内置国务院办公厅公布的放假日期与补班日期。

数据来源（都是官方原文，不猜）：
  · 2026 年：国办发明电〔2025〕7 号，2025-11-04 发布
  · 2027 年：国办发明电〔2026〕10 号，2026-11-05 发布

没有新一年的通知之前，程序会自动退回「只看星期几」的老行为，
不会因为表里没有日期就把工作日当成休息日。
"""

from __future__ import annotations

from datetime import date, timedelta

# (节日名, 起始 (月, 日), 结束 (月, 日)) —— 含首尾，同一年内
_SPANS: dict[int, list[tuple[str, tuple[int, int], tuple[int, int]]]] = {
    2026: [
        ("元旦", (1, 1), (1, 3)),
        ("春节", (2, 15), (2, 23)),
        ("清明节", (4, 4), (4, 6)),
        ("劳动节", (5, 1), (5, 5)),
        ("端午节", (6, 19), (6, 21)),
        ("中秋节", (9, 25), (9, 27)),
        ("国庆节", (10, 1), (10, 7)),
    ],
    2027: [
        ("元旦", (1, 1), (1, 3)),
        ("春节", (2, 5), (2, 13)),
        ("清明节", (4, 3), (4, 5)),
        ("劳动节", (5, 1), (5, 5)),
        ("端午节", (6, 9), (6, 9)),
        ("中秋节", (9, 15), (9, 15)),
        ("国庆节", (10, 1), (10, 7)),
    ],
}

# 调休上班日（周末要打卡的那些）
_MAKEUP: dict[int, tuple[str, ...]] = {
    2026: ("01-04", "02-14", "02-28", "05-09", "09-20", "10-10"),
    2027: ("01-31", "02-14", "05-08", "09-26", "10-09"),
}

COVERED_THROUGH = date(2027, 12, 31)


def _build() -> tuple[dict[date, str], set[date]]:
    names: dict[date, str] = {}
    for year, spans in _SPANS.items():
        for name, start, end in spans:
            day = date(year, *start)
            stop = date(year, *end)
            while day <= stop:
                names[day] = name
                day += timedelta(days=1)
    makeup: set[date] = set()
    for year, items in _MAKEUP.items():
        for item in items:
            month, day = item.split("-")
            makeup.add(date(year, int(month), int(day)))
    return names, makeup


HOLIDAY_NAMES, MAKEUP_WORKDAYS = _build()


def holiday_name(day: date) -> str:
    """今天的节日名，不是假日返回空串。"""
    return HOLIDAY_NAMES.get(day, "")


def is_holiday(day: date) -> bool:
    return day in HOLIDAY_NAMES


def is_makeup_workday(day: date) -> bool:
    return day in MAKEUP_WORKDAYS


def covered(day: date) -> bool:
    """这一天在不在内置表的覆盖范围内（不在就只能看星期几）。"""
    return day.year in _SPANS and day <= COVERED_THROUGH


def describe(day: date) -> str:
    """给界面用的一句话说明。"""
    name = holiday_name(day)
    if name:
        return f"{name}假期"
    if is_makeup_workday(day):
        return "调休上班"
    if not covered(day):
        return "今年还没有放假通知，只看星期"
    return "正常工作日"
