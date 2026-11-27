"""
任务生成作业服务
"""
import asyncio
from copy import deepcopy
from datetime import datetime
import threading
from typing import Awaitable, Dict, Iterable, List, Optional, Sequence, Tuple
from uuid import uuid4

from src.domain.models.task import Task
from src.domain.models.task_generation import TaskGenerationJob, TaskGenerationStep

DEFAULT_GENERATION_STEPS: tuple[tuple[str, str], ...] = (
    ("prepare", "接收创建请求"),
    ("reference", "读取参考文件"),
    ("prompt", "构建提示词"),
    ("llm", "调用 AI 生成标准"),
    ("persist", "保存分析标准"),
    ("task", "创建任务记录"),
)


def _now() -> str:
    """作业与步骤统一使用毫秒精度本地时间，前端直接拿来做耗时读数。"""
    return datetime.now().isoformat(timespec="milliseconds")


class TaskGenerationService:
    """管理 AI 任务生成的后台作业状态"""

    def __init__(self, step_specs: Iterable[tuple[str, str]] = DEFAULT_GENERATION_STEPS):
        self._step_specs = tuple(step_specs)
        self._jobs: Dict[str, TaskGenerationJob] = {}
        self._lock = threading.Lock()
        self._workers: set[threading.Thread] = set()

    async def create_job(
        self,
        task_name: str,
        *,
        kind: str = "task",
        step_specs: Optional[Sequence[Tuple[str, str]]] = None,
        request_key: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> TaskGenerationJob:
        specs = tuple(step_specs) if step_specs is not None else self._step_specs
        now = _now()
        job = TaskGenerationJob(
            job_id=uuid4().hex,
            task_name=task_name,
            kind=kind,  # type: ignore[arg-type]
            steps=[
                TaskGenerationStep(key=key, label=label)
                for key, label in specs
            ],
            created_at=now,
            updated_at=now,
            request_key=request_key,
            session_id=session_id,
        )
        with self._lock:
            self._jobs[job.job_id] = job
            return deepcopy(job)

    def find_active(self, request_key: str) -> Optional[TaskGenerationJob]:
        """同一幂等键下尚未结束的作业，用于挡住重复提交。"""
        with self._lock:
            for job in self._jobs.values():
                if job.request_key != request_key:
                    continue
                if job.status in ("queued", "running"):
                    return deepcopy(job)
        return None

    def active_for_session(self, session_id: str) -> Optional[TaskGenerationJob]:
        """某沟通会话当前仍在跑的 prompt 作业。"""
        if not session_id:
            return None
        with self._lock:
            for job in self._jobs.values():
                if job.session_id != session_id:
                    continue
                if job.status in ("queued", "running"):
                    return deepcopy(job)
        return None

    async def list_jobs(
        self,
        *,
        active_only: bool = False,
        kind: Optional[str] = None,
        session_id: Optional[str] = None,
        limit: int = 20,
    ) -> List[TaskGenerationJob]:
        with self._lock:
            jobs = [
                deepcopy(job)
                for job in self._jobs.values()
                if (not active_only or job.status in ("queued", "running"))
                and (kind is None or job.kind == kind)
                and (session_id is None or job.session_id == session_id)
            ]
        jobs.sort(key=lambda item: item.created_at, reverse=True)
        return jobs[:limit]

    async def get_job(self, job_id: str) -> Optional[TaskGenerationJob]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            return deepcopy(job)

    def track(self, coroutine: Awaitable[None]) -> None:
        thread: Optional[threading.Thread] = None

        def runner() -> None:
            try:
                asyncio.run(coroutine)
            finally:
                if thread is None:
                    return
                with self._lock:
                    self._workers.discard(thread)

        thread = threading.Thread(target=runner, daemon=True)
        with self._lock:
            self._workers.add(thread)
        thread.start()

    async def advance(self, job_id: str, step_key: str, message: str) -> TaskGenerationJob:
        with self._lock:
            job = self._require_job(job_id)
            target_index = self._find_step_index(job, step_key)
            now = _now()
            job.status = "running"
            job.current_step = step_key
            job.message = message
            job.updated_at = now
            for index, step in enumerate(job.steps):
                if step.status == "failed":
                    continue
                if index < target_index:
                    if step.status != "completed":
                        step.status = "completed"
                    if step.ended_at is None:
                        step.ended_at = now
                elif index == target_index:
                    if step.status != "running":
                        step.status = "running"
                        step.started_at = now
                    step.message = message
                elif step.status != "pending":
                    step.status = "pending"
                    step.message = ""
                    step.started_at = None
                    step.ended_at = None
            return deepcopy(job)

    async def complete(
        self,
        job_id: str,
        task: Optional[Task] = None,
        message: str = "",
        *,
        result_file: Optional[str] = None,
    ) -> TaskGenerationJob:
        with self._lock:
            job = self._require_job(job_id)
            now = _now()
            job.status = "completed"
            job.current_step = None
            job.message = message or job.message
            job.error = None
            job.task = task
            job.result_file = result_file or job.result_file
            job.updated_at = now
            for step in job.steps:
                if step.status != "failed":
                    step.status = "completed"
                    step.started_at = step.started_at or now
                    step.ended_at = step.ended_at or now
            return deepcopy(job)

    async def fail(
        self,
        job_id: str,
        error: str,
        step_key: Optional[str] = None,
    ) -> TaskGenerationJob:
        with self._lock:
            job = self._require_job(job_id)
            failed_step = step_key or job.current_step
            now = _now()
            job.status = "failed"
            job.error = error
            job.message = error
            job.current_step = failed_step
            job.updated_at = now
            if failed_step:
                step = self._find_step(job, failed_step)
                if step:
                    step.status = "failed"
                    step.message = error
                    step.started_at = step.started_at or now
                    step.ended_at = now
            return deepcopy(job)

    def _require_job(self, job_id: str) -> TaskGenerationJob:
        job = self._jobs.get(job_id)
        if not job:
            raise KeyError(f"任务生成作业不存在: {job_id}")
        return job

    def _find_step(self, job: TaskGenerationJob, step_key: str) -> Optional[TaskGenerationStep]:
        for step in job.steps:
            if step.key == step_key:
                return step
        return None

    def _find_step_index(self, job: TaskGenerationJob, step_key: str) -> int:
        for index, step in enumerate(job.steps):
            if step.key == step_key:
                return index
        raise KeyError(f"未知的任务生成步骤: {step_key}")
