"""需求沟通路由：先问答澄清需求，再产出可生成分析标准的结构化说明。"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.api.dependencies import get_task_generation_service
from src.services import interview_preset_service, interview_prompt_service, interview_service
from src.services.interview_preset_service import PresetError
from src.services.interview_service import InterviewError
from src.services.task_generation_service import TaskGenerationService

router = APIRouter(prefix="/api/interview", tags=["interview"])


class InterviewStartRequest(BaseModel):
    """开启一次需求沟通"""

    description: str = Field(default="", description="用户原始需求原话")
    category: Optional[str] = None
    max_rounds: Optional[int] = None


class InterviewAnswerRequest(BaseModel):
    """提交一轮回答"""

    answer: str = Field(default="", description="用户对上一轮问题的回答")


class InterviewPromptRequest(BaseModel):
    """把收口后的需求变成一份提示词文件"""

    name: Optional[str] = Field(default=None, description="提示词文档名称，留空由系统自动命名")


class InterviewPresetRequest(BaseModel):
    """预制需求（常用需求原话模板）"""

    title: Optional[str] = Field(default=None, description="预制名称，留空取需求首行")
    description: Optional[str] = Field(default=None, description="需求原话")
    category: Optional[str] = None
    max_rounds: Optional[int] = None


def _active_job_payload(job) -> Optional[dict]:
    if not job:
        return None
    return {
        "job_id": job.job_id,
        "status": job.status,
        "current_step": job.current_step,
        "message": job.message,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }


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
async def list_interview_sessions(
    generation_service: TaskGenerationService = Depends(get_task_generation_service),
):
    sessions = interview_service.list_sessions()
    for item in sessions:
        active = generation_service.active_for_session(item.get("id", ""))
        item["active_job"] = _active_job_payload(active)
    return {"sessions": sessions}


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
async def get_interview_session(
    session_id: str,
    generation_service: TaskGenerationService = Depends(get_task_generation_service),
):
    try:
        session = interview_service.read_session(session_id)
    except InterviewError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    payload = _payload(session)
    payload["active_job"] = _active_job_payload(
        generation_service.active_for_session(session_id)
    )
    return payload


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


@router.post("/sessions/{session_id}/prompt")
async def generate_interview_prompt(
    session_id: str,
    payload: Optional[InterviewPromptRequest] = None,
):
    """把这条会话的需求说明生成成提示词文件（不建任务）。"""
    try:
        job, created = await interview_prompt_service.create_prompt_job(
            session_id,
            payload.name if payload else None,
        )
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return JSONResponse(
        status_code=202,
        content={
            "message": "提示词生成已开始。" if created else "该请求已在生成中，直接复用同一作业。",
            "job": job.model_dump(mode="json"),
        },
    )


@router.get("/prompt-jobs")
async def list_prompt_jobs(
    active: int = 0,
    generation_service: TaskGenerationService = Depends(get_task_generation_service),
):
    jobs = await generation_service.list_jobs(active_only=bool(active), kind="prompt")
    return {"jobs": [job.model_dump(mode="json") for job in jobs]}


@router.get("/prompt-jobs/{job_id}")
async def get_prompt_job(
    job_id: str,
    generation_service: TaskGenerationService = Depends(get_task_generation_service),
):
    job = await generation_service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="提示词生成作业未找到")
    return {"job": job.model_dump(mode="json")}


@router.delete("/sessions/{session_id}")
async def delete_interview(session_id: str):
    try:
        interview_service.delete_session(session_id)
    except InterviewError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "会话已删除"}


@router.get("/presets")
async def list_interview_presets():
    """全部预制需求（常用需求原话模板）。"""
    try:
        presets = interview_preset_service.list_presets()
    except PresetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"presets": presets}


@router.post("/presets")
async def create_interview_preset(payload: InterviewPresetRequest):
    try:
        preset = interview_preset_service.create_preset(
            payload.description or "",
            title=payload.title,
            category=payload.category,
            max_rounds=payload.max_rounds,
        )
    except PresetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return preset


@router.put("/presets/{preset_id}")
async def update_interview_preset(preset_id: str, payload: InterviewPresetRequest):
    try:
        preset = interview_preset_service.update_preset(
            preset_id,
            description=payload.description,
            title=payload.title,
            category=payload.category,
            max_rounds=payload.max_rounds,
        )
    except PresetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return preset


@router.delete("/presets/{preset_id}")
async def delete_interview_preset(preset_id: str):
    try:
        interview_preset_service.delete_preset(preset_id)
    except PresetError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "预制需求已删除"}
