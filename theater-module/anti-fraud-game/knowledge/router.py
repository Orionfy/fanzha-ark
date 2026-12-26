"""反诈知识库 · API 路由（/api/knowledge/*）。"""

from fastapi import APIRouter, HTTPException, Query, Header
import hashlib
from time import monotonic
from uuid import uuid4
from research import track_async
from pydantic import BaseModel, ConfigDict, Field

from .engine import (
    AnswerInput,
    GradeResult,
    TopicCard,
    TopicDetail,
    TopicNotFoundError,
    QuizNotFoundError,
    draw_quiz,
    get_topic,
    grade_quiz,
    list_topics,
)


class TopicListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    topics: list


class QuizListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    questions: list
    quiz_id: str | None = Field(default=None, min_length=1, max_length=64)


class SubmitRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    # 上限 20 与抽题上限对齐：防止提交超长列表造成判分响应放大（资源滥用）
    answers: list[AnswerInput] = Field(min_length=1, max_length=20)
    quiz_id: str | None = Field(default=None, min_length=1, max_length=64)


router = APIRouter(prefix="/api/knowledge", tags=["反诈知识库"])

# Temporary quiz challenge metadata only; never stores submitted answers or identity.
_quizzes = {}
QUIZ_TTL = 1800
MAX_QUIZZES = 2000
# Only a fingerprint is retained. Re-grade identical requests against the immutable question bank.
_receipts = {}
RETRY_TTL = 600


def fingerprint(request, anonymous_id):
    payload = [anonymous_id, [a.model_dump() for a in request.answers]]
    return hashlib.sha256(repr(payload).encode()).digest()


def clean_quizzes():
    now = monotonic()
    for key, (expires, _) in list(_quizzes.items()):
        if expires <= now:
            _quizzes.pop(key, None)
    for key, (expires, _) in list(_receipts.items()):
        if expires <= now:
            _receipts.pop(key, None)


@router.get("/topics", response_model=TopicListResponse)
async def get_topics() -> TopicListResponse:
    """诈骗类型百科列表（卡片级字段，供知识库首页使用）"""
    return TopicListResponse(topics=[topic.model_dump() for topic in list_topics()])


@router.get("/topics/{topic_id}", response_model=TopicDetail)
async def get_topic_detail(topic_id: str) -> TopicDetail:
    """主题详情：套路拆解 + 典型话术 + 识别信号 + 防骗法则 + 案例复盘"""
    try:
        return get_topic(topic_id)
    except TopicNotFoundError as error:
        raise HTTPException(status_code=404, detail="该主题不存在") from error


@router.get("/quiz", response_model=QuizListResponse)
async def get_quiz(
    count: int = Query(default=5, ge=1, le=20),
    topic_id: str | None = Query(default=None, max_length=64),
    x_anonymous_id: str | None = Header(default=None),
) -> QuizListResponse:
    """随机抽取测验题（不含答案与解析字段）"""
    try:
        questions = draw_quiz(count=count, topic_id=topic_id)
    except TopicNotFoundError as error:
        raise HTTPException(status_code=404, detail="该主题不存在") from error
    clean_quizzes()
    if len(_quizzes) >= MAX_QUIZZES or len(_quizzes) + len(_receipts) >= 2 * MAX_QUIZZES:
        raise HTTPException(503, "测验人数较多，请稍后再试")
    quiz_id = str(uuid4())
    _quizzes[quiz_id] = (monotonic() + QUIZ_TTL, {q.qid: len(q.options) for q in questions})
    await track_async('knowledge', quiz_id, 'started', x_anonymous_id)
    return QuizListResponse(questions=[question.model_dump() for question in questions], quiz_id=quiz_id)


@router.post("/quiz/submit", response_model=GradeResult)
async def submit_quiz(request: SubmitRequest, x_anonymous_id: str | None = Header(default=None)) -> GradeResult:
    """交卷判分。旧客户端可练习，但没有真实抽题会话不计研究记录。"""
    if request.quiz_id:
        digest = fingerprint(request, x_anonymous_id)
        receipt = _receipts.get(request.quiz_id)
        if receipt and receipt[0] > monotonic():
            if receipt[1] != digest:
                raise HTTPException(409, "QUIZ_SUBMITTED")
            return grade_quiz(request.answers)
        challenge = _quizzes.get(request.quiz_id)
        if not challenge or challenge[0] <= monotonic():
            _quizzes.pop(request.quiz_id, None)
            raise HTTPException(409, "QUIZ_EXPIRED")
        expected = challenge[1]
        ids = [a.qid for a in request.answers]
        if len(ids) != len(expected) or set(ids) != set(expected) or any(a.choice is not None and not 0 <= a.choice < expected[a.qid] for a in request.answers):
            raise HTTPException(400, '作答题目与本次抽题不匹配')
    try:
        result = grade_quiz(request.answers)
    except QuizNotFoundError as error:
        raise HTTPException(status_code=400, detail=f"题目不存在: {error.qid}") from error
    if request.quiz_id:
        _quizzes.pop(request.quiz_id, None)
        _receipts[request.quiz_id] = (monotonic() + RETRY_TTL, digest)
        await track_async('knowledge', request.quiz_id, 'completed', x_anonymous_id, correct=result.correct_count, total=result.total)
    return result


@router.delete('/quiz/{quiz_id}')
async def abort_quiz(quiz_id: str, x_anonymous_id: str | None = Header(default=None)):
    if _quizzes.pop(quiz_id, None) is not None:
        await track_async('knowledge', quiz_id, 'aborted', x_anonymous_id)
    return {'message': '测验已退出'}
