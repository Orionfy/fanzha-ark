"""运行配置：所有可变项通过环境变量注入，本地开发与公网部署共用同一份代码。

设计原则：
- 不做硬编码的部署地址/密钥；敏感配置只从环境变量读取；
- 默认值面向本地开发（无需任何环境变量即可跑起来）；
- 公网部署时通过启动脚本设置 APP_ENV=production 等变量（见 docs/DEPLOYMENT.md）。

环境变量一览（均为可选）：
    APP_ENV                     development | production。production 默认关闭调试接口与 /docs
    HOST / PORT                 监听地址/端口（供启动脚本与 python api.py 使用）
    CORS_ORIGINS                允许的前端来源，逗号分隔；可用 * 允许任意来源
    CORS_ORIGIN_REGEX           额外允许的来源正则（默认放行本机任意端口，便于本地联调）
    SESSION_TTL_SECONDS         内存会话闲置回收阈值（秒），默认 1800
    CLEANUP_INTERVAL_SECONDS    会话清理任务周期（秒），默认 300
    MAX_SESSIONS                单进程内存会话总量上限（剧场+实战营+海龟汤），默认 2000
    RATE_LIMIT_PER_MINUTE       每个客户端 IP 每分钟普通 API 请求上限，默认 600
    RATE_LIMIT_START_PER_MINUTE 每个客户端 IP 每分钟「创建会话」请求上限，默认 30
    RATE_LIMIT_BURST            令牌桶容量（瞬时突发允许量），默认 120
    MAX_REQUEST_BYTES           请求体大小上限（字节），默认 64KB
    TRUST_PROXY_HEADERS         是否信任反代/隧道注入的客户端 IP 头，默认 0
    ENABLE_DOCS                 是否开放 /docs /redoc /openapi.json，默认 production 关闭
    ENABLE_DEBUG_ENDPOINTS      是否开放调试查询接口（/api/games），默认 production 关闭
"""

import os
from typing import Final


def _str(name: str, default: str) -> str:
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip()
    return value if value else default


def _int(name: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        # 生产可靠性：非法配置必须启动失败并明确指出变量名，而不是静默使用默认值。
        raise ValueError(f"环境变量 {name} 必须是整数，实际值：{raw!r}") from None
    if minimum is not None and value < minimum:
        raise ValueError(f"环境变量 {name} 必须 >= {minimum}，实际值：{value}")
    if maximum is not None and value > maximum:
        raise ValueError(f"环境变量 {name} 必须 <= {maximum}，实际值：{value}")
    return value


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    normalized = raw.strip().lower()
    if normalized in ("1", "true", "yes", "on"):
        return True
    if normalized in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"环境变量 {name} 需要布尔值（1/0/true/false），实际值：{raw!r}")


def _origins(name: str, default: str) -> tuple[str, ...]:
    raw = _str(name, default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


APP_ENV: Final[str] = _str("APP_ENV", "development").lower()
IS_PRODUCTION: Final[bool] = APP_ENV in ("production", "prod")
APP_VERSION: Final[str] = "1.1.0"
_revision = os.getenv("ARK_BUILD_REVISION", "").lower()
BUILD_REVISION = _revision if 7 <= len(_revision) <= 40 and all(
    c in "0123456789abcdef" for c in _revision
) else None

HOST: Final[str] = _str("HOST", "0.0.0.0")
PORT: Final[int] = _int("PORT", 8000, minimum=1, maximum=65535)

# 默认只放行项目自己的 GitHub Pages 站点与本地开发端口；部署到新域名时用 CORS_ORIGINS 覆盖。
CORS_ORIGINS: Final[tuple[str, ...]] = _origins(
    "CORS_ORIGINS",
    "https://orionfy.github.io,http://localhost:5500,http://127.0.0.1:5500,"
    "http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ORIGIN_REGEX: Final[str] = _str(
    "CORS_ORIGIN_REGEX", r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
)

SESSION_TTL_SECONDS: Final[int] = _int("SESSION_TTL_SECONDS", 30 * 60, minimum=5)
CLEANUP_INTERVAL_SECONDS: Final[int] = _int("CLEANUP_INTERVAL_SECONDS", 5 * 60, minimum=1)
MAX_SESSIONS: Final[int] = _int("MAX_SESSIONS", 2000, minimum=1)

RATE_LIMIT_ENABLED: Final[bool] = _bool("RATE_LIMIT_ENABLED", True)
RATE_LIMIT_PER_MINUTE: Final[int] = _int("RATE_LIMIT_PER_MINUTE", 600, minimum=1)
RATE_LIMIT_START_PER_MINUTE: Final[int] = _int("RATE_LIMIT_START_PER_MINUTE", 30, minimum=1)
RATE_LIMIT_BURST: Final[int] = _int("RATE_LIMIT_BURST", 120, minimum=1)
MAX_REQUEST_BYTES: Final[int] = _int("MAX_REQUEST_BYTES", 64 * 1024, minimum=1024)

TRUST_PROXY_HEADERS: Final[bool] = _bool("TRUST_PROXY_HEADERS", False)

ENABLE_DOCS: Final[bool] = _bool("ENABLE_DOCS", not IS_PRODUCTION)
ENABLE_DEBUG_ENDPOINTS: Final[bool] = _bool("ENABLE_DEBUG_ENDPOINTS", not IS_PRODUCTION)

# 创建内存会话的入口路径（用于容量上限与更严格的建局频率限制）
SESSION_START_PATHS: Final[tuple[str, ...]] = (
    "/api/game/start",
    "/api/battle/start",
    "/api/soup/start",
)
