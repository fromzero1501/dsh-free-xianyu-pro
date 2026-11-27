"""AI 运行时配置：.env 是唯一真源，进程内热重载，不重启服务即生效。

三条调用路径（生成分析标准 / 任务分析 / 重试）分别持有 token 上限与温度，
另外提供思维等级与上下文窗口预算两个全局旋钮。

设计约束：
1. 所有 AI 参数都必须能在运行中被改变，不允许再被模块级常量冻住；
2. 空值、非法值一律回落到内置默认，不能因为 .env 被写坏而让服务起不来；
3. 思维等级只在 chat_completions 模式下注入 extra_body，responses 模式不注入，
   以免第三方网关因未知参数直接 400。
"""

from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional

from dotenv import load_dotenv
from openai import AsyncOpenAI

from src.infrastructure.config.env_manager import env_manager
from src.infrastructure.config.settings import AISettings

STAGE_CRITERIA = "criteria"
STAGE_ANALYSIS = "analysis"
STAGE_RETRY = "retry"

STAGES = (STAGE_CRITERIA, STAGE_ANALYSIS, STAGE_RETRY)

# 默认给足输出预算：思考型模型的思考 token 与正文共用这一份预算，
# 预算偏小会把正文截断（finish_reason=length）。128K = 131072。
DEFAULT_MAX_OUTPUT_TOKENS: Dict[str, int] = {
    STAGE_CRITERIA: 131072,
    STAGE_ANALYSIS: 131072,
    STAGE_RETRY: 131072,
}

DEFAULT_TEMPERATURE: Dict[str, float] = {
    STAGE_CRITERIA: 0.5,
    STAGE_ANALYSIS: 0.1,
    STAGE_RETRY: 0.05,
}

REASONING_EFFORT_LEVELS = ("", "low", "medium", "high")

# 0 表示不限制
DEFAULT_CONTEXT_WINDOW = 0

# 网关不认识这些参数时，说明思维等级不受支持，需要去掉后重试
_REASONING_UNSUPPORTED_HINTS = (
    "reasoning_effort",
    "reasoning effort",
    "enable_thinking",
    "extra_body",
    "unknown parameter",
    "unknown field",
    "unrecognized",
    "unsupported parameter",
    "invalid request",
)


def _as_int(value: Any, default: int, minimum: int = 1, maximum: int = 1_000_000) -> int:
    """把 .env 里可能写了空串/空格/非法字符的整数解析成可用值。"""
    try:
        parsed = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default
    if parsed < minimum or parsed > maximum:
        return default
    return parsed


def _as_float(
    value: Any,
    default: float,
    minimum: float = 0.0,
    maximum: float = 2.0,
) -> float:
    """温度解析，超出 0-2 视为非法并回落默认。"""
    try:
        parsed = float(str(value).strip())
    except (TypeError, ValueError):
        return default
    if parsed < minimum or parsed > maximum:
        return default
    return parsed


def estimate_tokens(text: str) -> int:
    """粗略估算 token 数：中文约 1-2 字符一个 token，取保守的 len/2。"""
    if not text:
        return 0
    return max(1, len(text) // 2)


def is_reasoning_unsupported_error(exc: BaseException) -> bool:
    """判断异常是否属于「这个网关不认思维等级参数」。"""
    message = str(exc).lower()
    return any(hint in message for hint in _REASONING_UNSUPPORTED_HINTS)


class AIRuntime:
    """AI 参数的内存真源。reload() 重新读取 .env 并重建客户端。"""

    def __init__(self) -> None:
        self.settings = AISettings()
        self.client: Optional[AsyncOpenAI] = None
        self.generation = 0
        self._last_error: Optional[str] = None
        self.reload()

    # ------------------------------------------------------------------ 重载

    def reload(self) -> Dict[str, Any]:
        """重新读取 .env，重建 AISettings 与 AsyncOpenAI 客户端。"""
        load_dotenv(dotenv_path=env_manager.env_file, override=True)
        self.settings = AISettings()
        self.client = self._build_client()
        self.generation += 1
        return self.snapshot()

    def _build_client(self) -> Optional[AsyncOpenAI]:
        settings = self.settings
        if settings is None or not settings.is_configured():
            self._last_error = None
            return None
        try:
            if settings.proxy_url:
                os.environ["HTTP_PROXY"] = settings.proxy_url
                os.environ["HTTPS_PROXY"] = settings.proxy_url
            # 延迟导入，避免 ai_client 反引导本模块
            from src.infrastructure.external.ai_client import _sanitize_no_proxy_env

            _sanitize_no_proxy_env()
            client = AsyncOpenAI(api_key=settings.api_key, base_url=settings.base_url)
            self._last_error = None
            return client
        except Exception as exc:  # noqa: BLE001 - 初始化失败不该拖垮整个服务
            self._last_error = str(exc)
            print(f"[AIRuntime] 初始化 AI 客户端失败: {exc}")
            return None

    def ensure_client(self) -> Optional[AsyncOpenAI]:
        """客户端缺失时再尝试构建一次（.env 可能是刚刚补上的）。"""
        if self.client is None:
            self.client = self._build_client()
        return self.client

    # ------------------------------------------------------------ 基础只读属性

    @property
    def model_name(self) -> str:
        return (self.settings.model_name or "") if self.settings else ""

    @property
    def base_url(self) -> str:
        return (self.settings.base_url or "") if self.settings else ""

    @property
    def configured(self) -> bool:
        return bool(self.settings and self.settings.is_configured())

    @property
    def debug_mode(self) -> bool:
        return bool(self.settings and self.settings.debug_mode)

    @property
    def skip_analysis(self) -> bool:
        return bool(self.settings and self.settings.skip_analysis)

    @property
    def enable_response_format(self) -> bool:
        return bool(self.settings and self.settings.enable_response_format)

    @property
    def enable_thinking(self) -> bool:
        return bool(self.settings and self.settings.enable_thinking)

    @property
    def reasoning_effort(self) -> str:
        raw = (getattr(self.settings, "reasoning_effort", "") or "").strip().lower()
        return raw if raw in REASONING_EFFORT_LEVELS else ""

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    # -------------------------------------------------------------- 三路径参数

    def max_output_tokens(self, stage: str = STAGE_ANALYSIS) -> int:
        default = DEFAULT_MAX_OUTPUT_TOKENS.get(stage, DEFAULT_MAX_OUTPUT_TOKENS[STAGE_ANALYSIS])
        raw = getattr(self.settings, f"max_output_tokens_{stage}", None)
        return _as_int(raw, default)

    def temperature(self, stage: str = STAGE_ANALYSIS) -> float:
        default = DEFAULT_TEMPERATURE.get(stage, DEFAULT_TEMPERATURE[STAGE_ANALYSIS])
        raw = getattr(self.settings, f"temperature_{stage}", None)
        return _as_float(raw, default)

    def request_options(self, stage: str = STAGE_ANALYSIS, *, retry: bool = False) -> Dict[str, Any]:
        """一次取齐某条路径的 temperature / max_output_tokens。"""
        effective = STAGE_RETRY if retry else stage
        return {
            "temperature": self.temperature(effective),
            "max_output_tokens": self.max_output_tokens(effective),
        }

    # ------------------------------------------------------------ 上下文窗口

    def context_window(self) -> int:
        """0 表示不限制；正数表示单次请求允许的输入预算（token）。"""
        raw = getattr(self.settings, "context_window", None)
        return _as_int(raw, DEFAULT_CONTEXT_WINDOW, minimum=0)

    def budget_messages(
        self,
        messages: Iterable[Dict[str, Any]],
        *,
        reserve_tokens: int = 0,
    ) -> List[Dict[str, Any]]:
        """按上下文窗口预算裁掉最老的历史，system 与最近一轮始终保留。"""
        items = list(messages)
        window = self.context_window()
        if window <= 0 or len(items) <= 1:
            return items

        system = [m for m in items if m.get("role") == "system"]
        dialogue = [m for m in items if m.get("role") != "system"]
        budget = max(window - max(reserve_tokens, 0), 1)

        kept: List[Dict[str, Any]] = []
        used = 0
        for message in reversed(dialogue):
            content = message.get("content")
            # 多模态内容（图片 data URL）不计入文本预算，避免把带图的唯一消息裁掉
            cost = estimate_tokens(content) if isinstance(content, str) else 0
            if kept and used + cost > budget:
                break
            kept.append(message)
            used += cost
        kept.reverse()
        return system + kept

    # -------------------------------------------------------------- 思维等级

    def apply_reasoning(self, request_params: Dict[str, Any], api_mode: Optional[str] = None) -> Dict[str, Any]:
        """按思维等级/开关补 extra_body；responses 模式与第三方网关保持干净。"""
        if api_mode is not None and api_mode != "chat_completions":
            return request_params

        extra = dict(request_params.get("extra_body") or {})
        effort = self.reasoning_effort
        if effort:
            extra["reasoning_effort"] = effort
        elif not self.enable_thinking:
            extra["enable_thinking"] = False

        if extra:
            request_params["extra_body"] = extra
        return request_params

    # ---------------------------------------------------------------- 快照

    def snapshot(self) -> Dict[str, Any]:
        """给设置页与 /ai/reload 用的可读快照（不含任何密钥）。"""
        return {
            "configured": self.configured,
            "model": self.model_name,
            "base_url": self.base_url,
            "debug_mode": self.debug_mode,
            "skip_analysis": self.skip_analysis,
            "enable_thinking": self.enable_thinking,
            "enable_response_format": self.enable_response_format,
            "reasoning_effort": self.reasoning_effort,
            "context_window": self.context_window(),
            "max_output_tokens": {stage: self.max_output_tokens(stage) for stage in STAGES},
            "temperature": {stage: self.temperature(stage) for stage in STAGES},
            "generation": self.generation,
            "client_ready": self.client is not None,
            "error": self._last_error,
        }


runtime = AIRuntime()
