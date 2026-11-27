"""需求沟通 → 提示词文件 作业服务

沟通页的职责只到「产出一份可用的分析标准文件」为止：
- 不覆盖已有提示词文件，重名自动顺延 -2 / -3；
- 不顺手建任务，建任务在任务管理页显式选中该文件后完成；
- 作业在后台线程跑，前端切页/刷新都能凭作业号继续看进度。
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional, Tuple

import aiofiles

from src.api.dependencies import get_task_generation_service
from src.domain.models.task_generation import TaskGenerationJob
from src.prompt_utils import generate_criteria
from src.services import interview_service
from src.services.interview_service import InterviewError

PROMPTS_DIR = Path("prompts")
REFERENCE_FILE = "prompts/macbook_criteria.txt"

# 与 task_generation_runner 的六步不同：这里只产文件，不建任务记录
PROMPT_STEPS: Tuple[Tuple[str, str], ...] = (
    ("prepare", "读取需求说明"),
    ("reference", "读取参考范例"),
    ("prompt", "构建提示词"),
    ("llm", "调用 AI 生成提示词"),
    ("persist", "写入提示词文件"),
)

_ILLEGAL_CHARS = re.compile(r"[\\/:*?\"<>|\s]+")


def _sanitize(name: str) -> str:
    """文件名只留安全字符，同时挡掉路径穿越。"""
    cleaned = _ILLEGAL_CHARS.sub("_", name.strip())
    cleaned = cleaned.strip("._-")
    return cleaned[:60]


def normalize_doc_name(name: Optional[str]) -> str:
    base = _sanitize(name or "")
    if not base:
        return ""
    lowered = base.lower()
    if lowered.endswith("_criteria.txt"):
        base = base[: -len("_criteria.txt")]
    elif lowered.endswith(".txt"):
        base = base[: -len(".txt")]
    elif lowered.endswith("_criteria"):
        base = base[: -len("_criteria")]
    return _sanitize(base)


def _default_base(session: dict) -> str:
    for candidate in (session.get("category"), session.get("topic")):
        base = _sanitize(str(candidate or ""))
        if base:
            return base
    return "需求"


def allocate_filename(base: str) -> str:
    """在 prompts/ 下找一个没被占用的文件名，绝不覆盖已有提示词。"""
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = _sanitize(base) or "需求"
    candidate = PROMPTS_DIR / f"{stem}_criteria.txt"
    index = 2
    while candidate.exists():
        candidate = PROMPTS_DIR / f"{stem}-{index}_criteria.txt"
        index += 1
        if index > 99:
            raise InterviewError("同名提示词文件太多了，请换一个文档名称。")
    return candidate.name


def build_brief(session: dict) -> str:
    """沟通结果兜底：优先用收口 brief，缺了就用原始需求 + 各轮补充拼。"""
    brief = (session.get("brief") or "").strip()
    if brief:
        return brief

    topic = (session.get("topic") or "").strip()
    extras = [
        turn.get("content", "").strip()
        for turn in session.get("turns", [])
        if turn.get("role") == "user" and turn.get("content", "").strip() != topic
    ]
    lines = [topic] if topic else []
    if extras:
        lines.append("补充条件：")
        lines.extend(f"- {item}" for item in extras)
    return "\n".join(lines).strip()


async def _write_atomic(filename: str, content: str) -> None:
    PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    target = PROMPTS_DIR / filename
    tmp = PROMPTS_DIR / f".{filename}.tmp"
    async with aiofiles.open(tmp, "w", encoding="utf-8") as handle:
        await handle.write(content)
    os.replace(tmp, target)


async def _run_prompt_job(job_id: str, session_id: str, doc_name: Optional[str]) -> None:
    service = get_task_generation_service()
    current_step = "prepare"
    try:
        await service.advance(job_id, "prepare", "正在读取需求说明。")
        session = interview_service.read_session(session_id)
        brief = build_brief(session)
        if not brief:
            raise InterviewError("这条会话还没有可用的需求说明，请先回答问题或补充需求。")

        async def report(step_key: str, message: str) -> None:
            nonlocal current_step
            if step_key in {"reference", "prompt", "llm"}:
                current_step = step_key
                await service.advance(job_id, step_key, message)

        content = await generate_criteria(
            brief,
            reference_file_path=REFERENCE_FILE,
            progress_callback=report,
        )

        current_step = "persist"
        await service.advance(job_id, "persist", "正在写入提示词文件。")
        base = normalize_doc_name(doc_name) or _default_base(session)
        filename = allocate_filename(base)
        await _write_atomic(filename, content.strip() + "\n")
        await service.complete(
            job_id,
            message=f"提示词已生成：{filename}",
            result_file=filename,
        )
    except InterviewError as exc:
        await service.fail(job_id, str(exc), current_step)
    except Exception as exc:  # noqa: BLE001 - 作业状态要吃到所有异常
        await service.fail(job_id, f"生成提示词失败：{exc}", current_step)


async def create_prompt_job(session_id: str, doc_name: Optional[str] = None) -> Tuple[TaskGenerationJob, bool]:
    """返回 (作业, 是否新建)。同会话同文档名重复提交时复用未结束的作业。"""
    session = interview_service.read_session(session_id)
    if session.get("state") != "ready":
        raise InterviewError("需求还没收口：先把这一轮问题答完，再生成提示词。")
    if not build_brief(session):
        raise InterviewError("这条会话还没有可用的需求说明。")

    service = get_task_generation_service()
    request_key = f"prompt:{session_id}:{normalize_doc_name(doc_name) or 'auto'}"
    existing = service.find_active(request_key)
    if existing is not None:
        return existing, False

    topic = (session.get("topic") or "需求").strip() or "需求"
    job = await service.create_job(
        f"{topic} · 提示词",
        kind="prompt",
        step_specs=PROMPT_STEPS,
        request_key=request_key,
        session_id=session_id,
    )
    service.track(_run_prompt_job(job.job_id, session_id, doc_name))
    return job, True
