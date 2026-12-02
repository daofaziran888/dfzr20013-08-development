"""当天接妆时间工具：一律换算成「距零点分钟」做比较，接口层再还原成 HH:MM。"""
from __future__ import annotations


def parse_clock(value: object) -> int | None:
    """把 HH:MM（也容忍整点数字 9 或 09:00:00）解析成分钟数；无法识别返回 None。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value >= 0 else None
    text = str(value).strip()
    if not text:
        return None
    parts = text.split(":")
    try:
        numbers = [int(part) for part in parts[:3]]
    except ValueError:
        return None
    if not numbers or any(number < 0 for number in numbers):
        return None
    hour = numbers[0]
    minute = numbers[1] if len(numbers) > 1 else 0
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def format_clock(minutes: object) -> str:
    """分钟数还原成 HH:MM；非数字直接转字符串兜底。"""
    if not isinstance(minutes, int):
        return str(minutes if minutes is not None else "")
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def overlaps(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    """半开区间 [start, end) 是否重叠，首尾相接不算占用冲突。"""
    return start_a < end_b and start_b < end_a
