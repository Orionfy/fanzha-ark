from fastapi import APIRouter, HTTPException, Header
from research import track_async
from pydantic import BaseModel, ConfigDict, Field, field_validator

from text_validation import ensure_safe_text

from .engine import (
    BattleFinishedError,
    BattleNotFoundError,
    BattleState,
    ScenarioNotFoundError,
    abort_battle,
    delete_battle,
    list_scenarios,
    reply_to_battle,
    start_battle,
)


class StartRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_id: str
    player_name: str = Field(min_length=1, max_length=10)

    @field_validator("player_name")
    @classmethod
    def _validate_player_name(cls, value: str) -> str:
        return ensure_safe_text(value)


class ReplyRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str = Field(min_length=1, max_length=500)

    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        return ensure_safe_text(value)


class ScenarioSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    description: str
    icon: str
    theme: str
    tags: list[str]
    difficulty: str
    cover: str
    rounds: int
    fraud_type: str
    tips: list[str]


class ScenarioListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenarios: list[ScenarioSummary]


class MessageResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    message: str


router = APIRouter(prefix="/api/battle", tags=["话术实战营"])


@router.get("/scenarios", response_model=ScenarioListResponse)
async def get_battle_scenarios() -> ScenarioListResponse:
    summaries = [
        ScenarioSummary(
            id=scenario["id"], name=scenario["name"], description=scenario["description"],
            icon=scenario["icon"], theme=scenario["theme"], tags=scenario["tags"],
            difficulty=scenario["difficulty"], cover=scenario["cover"], rounds=len(scenario["rounds"]),
            fraud_type=scenario["fraud_type"], tips=scenario["tips"],
        )
        for scenario in list_scenarios()
    ]
    return ScenarioListResponse(scenarios=summaries)


@router.post("/start", response_model=BattleState)
async def start(request: StartRequest, x_anonymous_id: str | None = Header(default=None)) -> BattleState:
    try:
        result = start_battle(request.scenario_id, request.player_name)
        await track_async('battle', result.battle_id, 'started', x_anonymous_id)
        return result
    except ScenarioNotFoundError as error:
        raise HTTPException(status_code=400, detail="对战场景不存在") from error


@router.post("/{battle_id}/reply", response_model=BattleState)
async def reply(battle_id: str, request: ReplyRequest, x_anonymous_id: str | None = Header(default=None)) -> BattleState:
    try:
        result = reply_to_battle(battle_id, request.text)
        if result.is_over:
            await track_async('battle', battle_id, 'completed', x_anonymous_id)
        return result
    except BattleNotFoundError as error:
        raise HTTPException(status_code=404, detail="对战不存在") from error
    except BattleFinishedError as error:
        raise HTTPException(status_code=400, detail="对战已经结束") from error


@router.post("/{battle_id}/abort", response_model=BattleState)
async def abort(battle_id: str, x_anonymous_id: str | None = Header(default=None)) -> BattleState:
    try:
        result = abort_battle(battle_id)
        await track_async('battle', battle_id, 'aborted', x_anonymous_id)
        return result
    except BattleNotFoundError as error:
        raise HTTPException(status_code=404, detail="对战不存在") from error


@router.delete("/{battle_id}", response_model=MessageResponse)
async def remove(battle_id: str, x_anonymous_id: str | None = Header(default=None)) -> MessageResponse:
    try:
        delete_battle(battle_id)
        await track_async('battle', battle_id, 'aborted', x_anonymous_id)
    except BattleNotFoundError as error:
        raise HTTPException(status_code=404, detail="对战不存在") from error
    return MessageResponse(message="对战已结束")
