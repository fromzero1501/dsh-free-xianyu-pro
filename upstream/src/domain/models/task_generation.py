"""
任务生成作业模型
"""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from src.domain.models.task import Task


TaskGenerationStatus = Literal["queued", "running", "completed", "failed"]
TaskGenerationStepStatus = Literal["pending", "running", "completed", "failed"]


class TaskGenerationStep(BaseModel):
    """单个任务生成步骤"""

    key: str
    label: str
    status: TaskGenerationStepStatus = "pending"
    message: str = ""
    # 步骤计时：进入 running 记 started_at，离开 running 记 ended_at（本地时间 ISO 字符串）
    started_at: Optional[str] = None
    ended_at: Optional[str] = None


class TaskGenerationJob(BaseModel):
    """任务生成作业"""

    job_id: str
    task_name: str
    # task = 生成分析标准并建任务；prompt = 只生成提示词文件（沟通页用）
    kind: Literal["task", "prompt"] = "task"
    status: TaskGenerationStatus = "queued"
    message: str = "任务已排队，等待开始。"
    current_step: Optional[str] = None
    steps: List[TaskGenerationStep] = Field(default_factory=list)
    task: Optional[Task] = None
    # prompt 类作业的产物：相对 prompts 目录的文件名
    result_file: Optional[str] = None
    error: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    # 幂等键：同一请求在作业未结束时复用同一个作业
    request_key: Optional[str] = None
    # prompt 类作业所属的沟通会话（用于历史列表显示“生成中”）
    session_id: Optional[str] = None
