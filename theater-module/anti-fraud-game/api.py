from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, HTTPException, Request, Header
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from typing import Optional
from scenarios import scenarios
from battle.router import router as battle_router
from battle.engine import battles as battle_sessions, cleanup_expired_battles
from soup.router import router as soup_router
from soup.engine import sessions as soup_sessions, cleanup_expired_soup_sessions
from knowledge.router import clean_quizzes, router as knowledge_router
from research import router as research_router, track_async
from text_validation import ensure_safe_text
import asyncio
import time
import uuid

import capacity
import config
from middleware import (
    RateLimitMiddleware,
    RequestBodyLimitMiddleware,
    RequestContextMiddleware,
)

# 游戏状态存储（内存）
games = {}

# 会话过期清理：默认 30 分钟不活跃的会话由后台任务回收，防止内存泄漏。
# 阈值与周期均可用环境变量覆盖（SESSION_TTL_SECONDS / CLEANUP_INTERVAL_SECONDS）。
SESSION_TTL_SECONDS = config.SESSION_TTL_SECONDS
CLEANUP_INTERVAL_SECONDS = config.CLEANUP_INTERVAL_SECONDS


async def _cleanup_expired_sessions():
    """后台任务：定期回收 theater / battle / soup 的过期会话"""
    while True:
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
        clean_quizzes()
        now = time.time()
        expired = [
            gid for gid, gs in games.items()
            if now - gs.get("last_active", now) > SESSION_TTL_SECONDS
        ]
        for gid in expired:
            games.pop(gid, None)
        cleanup_expired_battles(now, SESSION_TTL_SECONDS)
        cleanup_expired_soup_sessions(now, SESSION_TTL_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用生命周期：启动时拉起会话清理任务，关闭时取消，避免重启/测试时任务泄漏。"""
    cleanup_task = asyncio.create_task(_cleanup_expired_sessions())
    try:
        yield
    finally:
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task


app = FastAPI(
    title="反诈骗游戏API",
    description="提供反诈骗游戏的API接口",
    version=config.APP_VERSION,
    docs_url="/docs" if config.ENABLE_DOCS else None,
    redoc_url="/redoc" if config.ENABLE_DOCS else None,
    openapi_url="/openapi.json" if config.ENABLE_DOCS else None,
    lifespan=lifespan,
)

# 中间件注册顺序：add_middleware 后添加的在外层。
# 期望链路（由外到内）：CORS → 请求上下文/安全头/异常兜底 → 限流 → 请求体大小 → 路由
# CORS 放在最外层，保证 429/413/500 等兜底响应也带跨域头，前端能读到错误原因。
app.add_middleware(RequestBodyLimitMiddleware, max_bytes=config.MAX_REQUEST_BYTES)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestContextMiddleware)
# CORS：默认只允许项目 GitHub Pages 站点与本机开发端口（CORS_ORIGINS 可覆盖）。
# 本应用不使用 cookie / 凭证，故无需 allow_credentials。
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.CORS_ORIGINS),
    allow_origin_regex=config.CORS_ORIGIN_REGEX,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
    max_age=600,
)
app.include_router(battle_router)
app.include_router(soup_router)
app.include_router(knowledge_router)
app.include_router(research_router)


@app.exception_handler(RequestValidationError)
async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """参数校验失败统一返回 422：只保留位置/原因/类型，不回显用户原始输入。

    FastAPI 默认会把 `input`/`ctx` 原样带回（可能回显超长文本），这里做裁剪，
    避免错误响应被放大、也避免把玩家输入反射回客户端日志/页面。
    """
    details = [
        {
            "loc": [str(part) for part in error.get("loc", ())],
            "msg": str(error.get("msg", "参数校验失败")),
            "type": str(error.get("type", "value_error")),
        }
        for error in exc.errors()
    ]
    request_id = getattr(request.state, "request_id", "")
    return JSONResponse(status_code=422, content={"detail": details, "request_id": request_id})

# 把三个模块的内存会话字典登记到容量闸门（限流中间件据此限制总建局数）
capacity.register(games)
capacity.register(battle_sessions)
capacity.register(soup_sessions)

# 性别 / 身份 中文映射
GENDER_MAP = {"1": "男", "2": "女", "3": "其他"}
IDENTITY_MAP = {
    "1": "大学生", "2": "上班族", "3": "自由职业者",
    "4": "退休人员", "5": "企业主"
}


def replace_placeholders(text, user_info):
    """替换占位符 {name}/{surname}/{gender}/{identity}"""
    name = user_info.get("name", "")
    gender = GENDER_MAP.get(user_info.get("gender"), "")
    identity = IDENTITY_MAP.get(user_info.get("identity"), "")
    return (text.replace("{name}", name)
                .replace("{surname}", name[0] if name else "")
                .replace("{gender}", gender)
                .replace("{identity}", identity))


# ------------------ 数据模型 ------------------
class UserInfo(BaseModel):
    versioned: bool = False
    name: str
    gender: str
    identity: str
    scenario_id: str = "1"

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return ensure_safe_text(value)


class Choice(BaseModel):
    choice: str

    @field_validator("choice")
    @classmethod
    def _validate_choice(cls, value: str) -> str:
        return ensure_safe_text(value)


class GameState(BaseModel):
    revision: int = 0
    game_id: str
    node_id: str
    content: list
    type: str
    choices: list = []
    allow_alert: bool = False
    next: Optional[str] = None
    scenario_id: str = ""
    scenario_name: str = ""
    image_dir: str = ""
    is_ending: bool = False
    ending: Optional[dict] = None


def build_node_response(game_id):
    """构建当前节点的响应数据"""
    game_state = games[game_id]
    game_state["last_active"] = time.time()  # 刷新活跃时间（TTL 清理依据）
    scenario_id = game_state["scenario_id"]
    scenario_meta = scenarios[scenario_id]
    scenario = scenario_meta["scenario"]
    current_node = game_state["current_node"]
    node = scenario.get(current_node)

    if not node:
        raise HTTPException(status_code=404, detail=f"节点不存在: {current_node}")

    user_info = game_state["user_info"]

    # 处理内容（替换占位符）
    content = []
    if "content" in node:
        for line in node["content"]:
            content.append(replace_placeholders(line, user_info))

    # 处理选项
    choices = []
    if "choices" in node:
        for i, (text, target) in enumerate(node["choices"], 1):
            choices.append({
                "id": str(i),
                "text": replace_placeholders(text, user_info),
                "target": target
            })

    # 结局节点：返回结构化结局数据
    ending_info = None
    is_ending = False
    if node["type"] == "ending":
        is_ending = True
        ending_id = node.get("ending_id")
        if ending_id:
            ending_info = scenario_meta["endings"].get(ending_id)

    return GameState(
        game_id=game_id,
        node_id=current_node,
        revision=game_state["revision"],
        content=content,
        type=node["type"],
        choices=choices,
        allow_alert=node.get("allow_alert", False),
        next=node.get("next"),
        scenario_id=scenario_id,
        scenario_name=scenario_meta["name"],
        image_dir=scenario_meta.get("image_dir", ""),
        is_ending=is_ending,
        ending=ending_info
    )


# ------------------ 接口 ------------------
APP_STARTED_AT = time.time()


@app.get("/api/health")
async def health():
    """健康检查：供负载均衡/容器探针与部署验收使用，不做鉴权、不暴露敏感配置。"""
    return {
        "status": "ok",
        "service": "fanzha-ark-api",
        "version": config.APP_VERSION,
        "env": config.APP_ENV,
        "revision": config.BUILD_REVISION,
        "uptime_seconds": int(time.time() - APP_STARTED_AT),
        "sessions": {
            "theater": len(games),
            "battle": len(battle_sessions),
            "soup": len(soup_sessions),
        },
    }


@app.get("/api/health/ready")
async def health_ready():
    """就绪检查：进程存活 + 研究数据库可读（liveness 与 readiness 分离）。

    - 200 {"status":"ready"}：可对外提供完整服务；
    - 503 {"status":"degraded"}：进程存活但研究数据层不可用，监控/容器应告警或重试。
    不暴露数据库路径/底层异常，避免泄漏部署细节。
    """
    from research import check_ready

    ready, detail = await asyncio.to_thread(check_ready)
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "degraded",
            "service": "fanzha-ark-api",
            "version": config.APP_VERSION,
            "env": config.APP_ENV,
            "research_db": detail,
            "checked_at": int(time.time()),
        },
    )


@app.get("/api/scenarios")
async def get_scenarios():
    """获取所有可选场景（不含剧透，供前端场景选择页使用）"""
    return {
        "scenarios": [
            {
                "id": sid,
                "name": s["name"],
                "description": s["description"],
                "icon": s["icon"],
                "theme": s["theme"],
                "tags": s["tags"],
                "difficulty": s["difficulty"],
                "cover": s.get("cover")
            }
            for sid, s in scenarios.items()
        ]
    }


@app.post("/api/game/start", response_model=GameState)
async def start_game(user_info: UserInfo, x_anonymous_id: str | None = Header(default=None)):
    """开始游戏：提交用户信息 + 场景选择，返回初始节点"""
    if any(c.isspace() for c in user_info.name) or len(user_info.name) < 2 or len(user_info.name) > 4:
        raise HTTPException(status_code=400, detail="昵称需为 2 至 4 个非空白字符")
    if user_info.gender not in ["1", "2", "3"]:
        raise HTTPException(status_code=400, detail="性别选择无效")
    if user_info.identity not in ["1", "2", "3", "4", "5"]:
        raise HTTPException(status_code=400, detail="身份选择无效")
    if user_info.scenario_id not in scenarios:
        raise HTTPException(status_code=400, detail="场景选择无效")

    game_id = str(uuid.uuid4())
    games[game_id] = {
        "game_id": game_id,
        "current_node": "0",
        "scenario_id": user_info.scenario_id,
        "user_info": user_info.model_dump(),
        "last_active": time.time(),
        "processing": False,
        "revision": 0,
        "versioned": user_info.versioned,
    }
    result = build_node_response(game_id)
    await track_async('theater', game_id, 'started', x_anonymous_id)
    return result


@app.get("/api/game/{game_id}/node", response_model=GameState)
async def get_node(game_id: str):
    """获取当前游戏节点（只读，不推进）"""
    if game_id not in games:
        raise HTTPException(status_code=404, detail="游戏不存在")
    return build_node_response(game_id)


# 版本检查和状态更新之间不挂起。研究写入仅在状态提交后执行。
@app.post("/api/game/{game_id}/advance", response_model=GameState)
async def advance_node(game_id: str, revision: int | None = None, x_anonymous_id: str | None = Header(default=None)):
    """推进 auto 节点到 next，返回新节点"""
    if game_id not in games:
        raise HTTPException(status_code=404, detail="游戏不存在")
    game_state = games[game_id]
    if (revision is not None or game_state["versioned"]) and revision != game_state["revision"]:
        # A retry receives the authoritative state, never a second transition.
        return build_node_response(game_id)
    if game_state.get("processing"):
        raise HTTPException(status_code=409, detail="请求处理中，请勿重复提交")
    game_state["processing"] = True
    try:
        scenario = scenarios[game_state["scenario_id"]]["scenario"]
        node = scenario.get(game_state["current_node"])
        if not node or node["type"] != "auto" or "next" not in node:
            raise HTTPException(status_code=400, detail="当前节点不支持自动推进")
        game_state["current_node"] = node["next"]
        game_state["revision"] += 1
        result = build_node_response(game_id)
        if result.is_ending:
            await track_async('theater', game_id, 'completed', x_anonymous_id)
        return result
    finally:
        game_state["processing"] = False


@app.post("/api/game/{game_id}/choice", response_model=GameState)
async def make_choice(game_id: str, choice: Choice, revision: int | None = None, x_anonymous_id: str | None = Header(default=None)):
    """提交选择（choice 节点）：选项数字或"报警" """
    if game_id not in games:
        raise HTTPException(status_code=404, detail="游戏不存在")
    game_state = games[game_id]
    if (revision is not None or game_state["versioned"]) and revision != game_state["revision"]:
        # A retry receives the authoritative state, never a second transition.
        return build_node_response(game_id)
    if game_state.get("processing"):
        raise HTTPException(status_code=409, detail="请求处理中，请勿重复提交")
    game_state["processing"] = True
    try:
        scenario_meta = scenarios[game_state["scenario_id"]]
        scenario = scenario_meta["scenario"]
        node = scenario.get(game_state["current_node"])

        if not node or node["type"] != "choice":
            raise HTTPException(status_code=400, detail="当前节点不支持选择")

        selected = choice.choice
        if selected == "报警":
            if not node.get("allow_alert", False):
                raise HTTPException(status_code=400, detail="当前节点不支持报警")
            alert_node = scenario_meta.get("alert_node")
            if not alert_node:
                raise HTTPException(status_code=400, detail="当前场景不支持报警")
            game_state["current_node"] = alert_node
        else:
            try:
                idx = int(selected) - 1
                if 0 <= idx < len(node["choices"]):
                    game_state["current_node"] = node["choices"][idx][1]
                else:
                    raise HTTPException(status_code=400, detail="选择无效")
            except ValueError:
                raise HTTPException(status_code=400, detail="选择必须是数字")

        game_state["revision"] += 1
        result = build_node_response(game_id)
        if result.is_ending:
            await track_async('theater', game_id, 'completed', x_anonymous_id)
        return result
    finally:
        game_state["processing"] = False


# 调试接口：会暴露全部内存会话的 game_id/scenario_id，公网默认关闭（production 下不注册该路由）
if config.ENABLE_DEBUG_ENDPOINTS:

    @app.get("/api/games")
    async def get_games():
        """获取所有游戏状态（仅本地开发调试用）"""
        return {
            "games": [{
                "game_id": gid,
                "current_node": gs["current_node"],
                "scenario_id": gs["scenario_id"]
            } for gid, gs in games.items()]
        }


@app.delete("/api/game/{game_id}")
async def end_game(game_id: str, x_anonymous_id: str | None = Header(default=None)):
    """结束游戏"""
    if game_id not in games:
        raise HTTPException(status_code=404, detail="游戏不存在")
    del games[game_id]
    await track_async('theater', game_id, 'aborted', x_anonymous_id)
    return {"message": "游戏已结束"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.HOST, port=config.PORT)
