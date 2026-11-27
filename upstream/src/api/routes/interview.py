"""需求沟通路由：先问答澄清需求，再产出可生成分析标准的结构化说明。"""

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.services import interview_service
from src.services.interview_service import InterviewError

router = APIRouter(prefix="/api/interview", tags=["interview"])


class InterviewStartRequest(BaseModel):
    """开启一次需求沟通"""

    description: str = Field(default="", description="用户原始需求原话")
    category: Optional[str] = None
    max_rounds: Optional[int] = None


class InterviewAnswerRequest(BaseModel):
    """提交一轮回答"""

    answer: str = Field(default="", description="用户对上一轮问题的回答")


def _payload(session: dict) -> dict:
    """统一返回结构，前端只关心这几个字段。"""
    return {
        "id": session.get("id"),
        "topic": session.get("topic", ""),
        "category": session.get("category", ""),
        "state": session.get("state", "asking"),
        "rounds": session.get("rounds", 0),
        "max_rounds": session.get("max_rounds"),
        "questions": session.get("questions", []),
        "brief": session.get("brief", ""),
        "turns": session.get("turns", []),
        "created_at": session.get("created_at"),
        "updated_at": session.get("updated_at"),
    }


@router.get("/sessions")
async def list_interview_sessions():
    return {"sessions": interview_service.list_sessions()}


@router.post("/sessions")
async def start_interview(payload: InterviewStartRequest):
    try:
        session = await interview_service.create_session(
            payload.description,
            category=payload.category,
            max_rounds=payload.max_rounds or interview_service.DEFAULT_MAX_ROUNDS,
        )
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _payload(session)


@router.get("/sessions/{session_id}")
async def get_interview_session(session_id: str):
    try:
        session = interview_service.read_session(session_id)
    except InterviewError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _payload(session)


@router.post("/sessions/{session_id}/answers")
async def answer_interview(session_id: str, payload: InterviewAnswerRequest):
    try:
        session = await interview_service.answer_session(session_id, payload.answer)
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _payload(session)


@router.post("/sessions/{session_id}/finalize")
async def finalize_interview(session_id: str):
    try:
        session = await interview_service.finalize_session(session_id)
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _payload(session)


@router.delete("/sessions/{session_id}")
async def delete_interview(session_id: str):
    try:
        interview_service.delete_session(session_id)
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "会话已删除"}
