"""HTTP 中间件：请求体大小限制、IP 限流、会话容量闸门、安全响应头、请求 ID。

设计说明：
- 全部为纯 ASGI 中间件（不缓冲响应体），对正常业务逻辑零侵入；
- 限流使用「每客户端 IP 令牌桶」：速率与突发量均可通过环境变量调整，
  会话创建入口（/api/game/start 等）使用单独且更严格的桶；
- 生产环境经 cloudflared 等反代时，可设置 TRUST_PROXY_HEADERS=1 从
  CF-Connecting-IP / X-Forwarded-For 提取真实客户端 IP；
- 429/413 返回统一 JSON 并带 Retry-After，前端可据此提示用户而不是无限等待；
- 不记录请求体，不记录玩家输入文本。
"""

import json
import logging
import sqlite3
import time
import uuid
from collections import OrderedDict
from typing import Final

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

import capacity
import config

logger: Final[logging.Logger] = logging.getLogger("fanzha.api")

# 不参与限流的路径：健康检查供监控/负载均衡使用，不应被 429 影响
_EXEMPT_PATHS: Final[frozenset[str]] = frozenset({"/api/health"})
_BODY_METHODS: Final[frozenset[str]] = frozenset({"POST", "PUT", "PATCH"})


class _Bucket:
    __slots__ = ("tokens", "updated")

    def __init__(self, tokens: float, updated: float) -> None:
        self.tokens = tokens
        self.updated = updated


class TokenBucketLimiter:
    """按 key（客户端 IP）分配令牌桶；桶数量有上限，超限时淘汰最久未用者。"""

    def __init__(self, rate_per_minute: int, burst: int, max_clients: int = 20000) -> None:
        self._rate_per_second = max(rate_per_minute, 1) / 60.0
        self._burst = float(max(burst, 1))
        self._budgets: OrderedDict[str, _Bucket] = OrderedDict()
        self._max_clients = max_clients

    def allow(self, key: str) -> tuple[bool, float]:
        """消耗一个令牌。返回 (是否放行, 建议重试秒数)。"""
        now = time.monotonic()
        bucket = self._budgets.get(key)
        if bucket is None:
            if len(self._budgets) >= self._max_clients:
                self._budgets.popitem(last=False)
            bucket = _Bucket(tokens=self._burst, updated=now)
            self._budgets[key] = bucket
        else:
            self._budgets.move_to_end(key)
            elapsed = max(0.0, now - bucket.updated)
            bucket.tokens = min(self._burst, bucket.tokens + elapsed * self._rate_per_second)
            bucket.updated = now
        if bucket.tokens >= 1.0:
            bucket.tokens -= 1.0
            return True, 0.0
        missing = 1.0 - bucket.tokens
        return False, missing / self._rate_per_second


class _BodyTooLarge(Exception):
    """请求体超过上限（内部信号）。"""


async def _send_json(
    send: Send,
    status_code: int,
    payload: dict,
    extra_headers: dict[str, str] | None = None,
) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(body)).encode("ascii")),
    ]
    for name, value in (extra_headers or {}).items():
        headers.append((name.lower().encode("latin-1"), str(value).encode("latin-1")))
    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": body, "more_body": False})


def client_ip(scope: Scope) -> str:
    """提取客户端 IP：默认用 TCP 对端；可信反代模式下优先用代理注入头。"""
    if config.TRUST_PROXY_HEADERS:
        headers = Headers(scope=scope)
        for name in ("cf-connecting-ip", "x-real-ip", "x-forwarded-for"):
            value = headers.get(name)
            if value:
                return value.split(",")[0].strip()[:64] or "unknown"
    client = scope.get("client")
    if client and client[0]:
        return str(client[0])[:64]
    return "unknown"


class RequestContextMiddleware:
    """为每个请求生成 request_id，补充安全响应头，并统一处理未捕获异常。

    - 响应头：X-Request-ID / X-Content-Type-Options / X-Frame-Options /
      Referrer-Policy / Permissions-Policy；API 响应禁用缓存（避免代理缓存对局状态）。
    - 未捕获异常：记录 request_id + method + path + traceback（不记录 body），
      向客户端返回统一 500，不泄露内部路径或堆栈。
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        state = scope.setdefault("state", {})
        request_id = str(uuid.uuid4())
        state["request_id"] = request_id
        path = scope.get("path", "")
        response_started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Request-ID", request_id)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "no-referrer")
                headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
                if path.startswith("/api/"):
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception as exc:  # noqa: BLE001 - 兜底：任何未捕获异常都不能把堆栈回给客户端
            # 研究数据层短暂不可用（SQLite 锁/打不开文件）属于依赖故障，
            # 返回 503 + Retry-After，便于客户端重试和监控区分，而不是误报为 500 服务器错误。
            dependency_busy = isinstance(exc, sqlite3.OperationalError) and any(
                marker in str(exc).lower()
                for marker in ("locked", "busy", "unable to open database file")
            )
            if dependency_busy and not response_started:
                logger.warning(
                    "dependency unavailable request_id=%s method=%s path=%s error=%s",
                    request_id, scope.get("method", ""), path, type(exc).__name__,
                )
                await _send_json(
                    send,
                    503,
                    {"detail": "研究数据服务暂时不可用，请稍后重试", "request_id": request_id},
                    {"Retry-After": "5"},
                )
                return
            logger.exception(
                "unhandled error request_id=%s method=%s path=%s",
                request_id, scope.get("method", ""), path,
            )
            if response_started:
                raise
            await _send_json(
                send,
                500,
                {"detail": "服务器内部错误，请稍后重试", "request_id": request_id},
            )


class RequestBodyLimitMiddleware:
    """限制 POST/PUT/PATCH 请求体大小，防止超大体打爆内存。"""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in _BODY_METHODS:
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        declared = headers.get("content-length")
        if declared is not None:
            try:
                declared_bytes = int(declared)
            except ValueError:
                declared_bytes = None
            if declared_bytes is not None and declared_bytes > self.max_bytes:
                await _send_json(send, 413, {"detail": f"请求体过大（上限 {self.max_bytes} 字节）"})
                return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body") or b"")
                if received > self.max_bytes:
                    raise _BodyTooLarge
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if response_started:
                raise
            await _send_json(send, 413, {"detail": f"请求体过大（上限 {self.max_bytes} 字节）"})


class RateLimitMiddleware:
    """API 限流 + 创建会话入口的容量闸门。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.enabled = config.RATE_LIMIT_ENABLED
        burst = config.RATE_LIMIT_BURST
        self._general = TokenBucketLimiter(config.RATE_LIMIT_PER_MINUTE, burst)
        start_burst = min(burst, max(5, config.RATE_LIMIT_START_PER_MINUTE // 2))
        self._start = TokenBucketLimiter(config.RATE_LIMIT_START_PER_MINUTE, start_burst)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        method = scope.get("method", "")
        if method == "OPTIONS" or not path.startswith("/api/") or path in _EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        ip = client_ip(scope)
        if path in config.SESSION_START_PATHS:
            try:
                capacity.ensure_capacity(config.MAX_SESSIONS)
            except capacity.SessionCapacityError:
                logger.warning("session capacity reached total=%s limit=%s", capacity.total_sessions(), config.MAX_SESSIONS)
                await _send_json(
                    send, 503,
                    {"detail": "在线训练人数较多，服务器繁忙，请稍后再试"},
                    {"Retry-After": "30"},
                )
                return
            limiter = self._start
        else:
            limiter = self._general

        allowed, retry_after = limiter.allow(ip)
        if not allowed:
            await _send_json(
                send, 429,
                {"detail": "请求过于频繁，请稍后再试"},
                {"Retry-After": str(max(1, int(retry_after + 0.999)))},
            )
            return
        await self.app(scope, receive, send)
