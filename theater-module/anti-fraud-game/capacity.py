"""内存会话容量登记。

三大模块的会话都存放在各自模块的内存 dict 中（与 C 组的数据持久化边界无关）。
这里只做「总量上限」这一件事：api.py 启动时把三个会话字典登记进来，
限流中间件在「创建会话」入口前调用 ensure_capacity()，防止公网被无限建局打爆内存。
"""

from typing import Final


class SessionCapacityError(Exception):
    """内存会话总量达到上限。"""

    def __init__(self, total: int, limit: int) -> None:
        super().__init__(f"session capacity reached: {total}/{limit}")
        self.total = total
        self.limit = limit


_stores: Final[list[dict]] = []


def register(store: dict) -> None:
    """登记一个会话字典（同一个 dict 只登记一次）。"""
    if not any(store is existing for existing in _stores):
        _stores.append(store)


def registered_stores() -> list[dict]:
    return list(_stores)


def total_sessions() -> int:
    return sum(len(store) for store in _stores)


def ensure_capacity(limit: int) -> None:
    total = total_sessions()
    if total >= limit:
        raise SessionCapacityError(total=total, limit=limit)
