"""自由文本输入校验工具。

背景：JSON 中的 `\\ud800` 等孤立代理项可以被 pydantic 当普通字符串接收，
但后续 UTF-8 编码/JSON 序列化会抛 UnicodeEncodeError，导致 500。
所有面向用户的自由文本入口统一用 ensure_safe_text 拒绝此类输入（返回 422）。
"""


def ensure_safe_text(value: str) -> str:
    """校验字符串可安全 UTF-8 编码；不可编码的代理项直接判为非法输入。"""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("文本包含非法 Unicode 字符") from error
    return value
