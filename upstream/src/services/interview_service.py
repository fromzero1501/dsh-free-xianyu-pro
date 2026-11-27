"""需求沟通服务：先问答澄清，再把澄清结果整理成可交给 generate_criteria 的需求说明。

设计要点：
1. 会话落盘到 data/interview/{id}.json，服务重启后仍能继续聊；
2. 模型每轮只输出严格 JSON（done / questions / brief），解析失败时退化为按行切分；
3. 追问轮数有上限，到上限强制收口成 brief，避免无限追问；
4. 所有 AI 参数走 ai_runtime，改了设置立刻生效。
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.infrastructure.ai_runtime import STAGE_ANALYSIS, runtime
from src.infrastructure.external.ai_client import AIClient

INTERVIEW_DIR = Path("data") / "interview"
DEFAULT_MAX_ROUNDS = 4
MAX_QUESTIONS_PER_ROUND = 4
LIST_LIMIT = 50

INTERVIEW_SYSTEM_PROMPT = """你是闲鱼监控任务的需求分析师。用户想监控某类二手商品，但最初的描述往往含糊。
你的任务是用尽量少的提问把需求澄清到「可以直接写成 AI 分析标准」的程度。

提问原则：
1. 一次最多问 4 个问题，每个问题都要具体、能直接回答，不要问「还有什么要补充的」这类空问题。
2. 优先澄清这几类信息：目标型号/配置边界、预算区间、必须满足的条件、一票否决项、
   卖家与成色限制（个人卖家/商家、是否接受维修机、是否只同城）、以及最容易误判的坑。
3. 用户回答得足够了就立刻停止追问。

只输出严格 JSON，不要代码块标记，不要任何解释文字：
{"done": false, "questions": ["问题1", "问题2"], "brief": ""}

当信息已经足够时输出：
{"done": true, "questions": [], "brief": "结构化的需求说明"}
brief 必须分条写清：目标商品、预算区间、硬性要求、一票否决项、可接受范围、避坑要点。
brief 里的语言与用户保持一致。"""

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_SCAFFOLD_TURNS = frozenset({"请根据原始需求直接整理需求说明。"})


class InterviewError(RuntimeError):
    """需求沟通失败（配置缺失、模型返回不可用等）。"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _session_path(session_id: str) -> Path:
    safe_id = re.sub(r"[^0-9a-zA-Z_-]", "", session_id or "")
    if not safe_id:
        raise InterviewError("会话 ID 非法")
    return INTERVIEW_DIR / f"{safe_id}.json"


def _read_session(session_id: str) -> Dict[str, Any]:
    path = _session_path(session_id)
    if not path.exists():
        raise InterviewError("会话不存在或已被清理")
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise InterviewError(f"读取会话失败: {exc}") from exc


def _write_session(session: Dict[str, Any]) -> None:
    INTERVIEW_DIR.mkdir(parents=True, exist_ok=True)
    session["updated_at"] = _now()
    path = _session_path(session["id"])
    tmp_path = path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(session, handle, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def read_session(session_id: str) -> Dict[str, Any]:
    """读取单个会话（路由层用）。"""
    return _read_session(session_id)


def list_sessions(limit: int = LIST_LIMIT) -> List[Dict[str, Any]]:
    """按更新时间倒序列出会话摘要。"""
    if not INTERVIEW_DIR.exists():
        return []
    items: List[Dict[str, Any]] = []
    for path in INTERVIEW_DIR.glob("*.json"):
        try:
            with path.open("r", encoding="utf-8") as handle:
                session = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        items.append(
            {
                "id": session.get("id"),
                "topic": session.get("topic", ""),
                "state": session.get("state", "asking"),
                "rounds": session.get("rounds", 0),
                "updated_at": session.get("updated_at"),
            }
        )
    items.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
    return items[: max(1, limit)]


def _parse_model_json(text: str) -> Optional[Dict[str, Any]]:
    """从模型输出里抠出 JSON 对象；失败的留给调用方走退化分支。"""
    cleaned = _FENCE_RE.sub("", (text or "").strip()).strip()
    if not cleaned:
        return None
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(cleaned[start : end + 1])
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _fallback_questions(text: str) -> List[str]:
    """模型没给 JSON 时，把回答按行拆成问题，避免整轮报废。"""
    questions: List[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("-*0123456789.、 ").strip()
        if not line:
            continue
        questions.append(line if line.endswith(("？", "?")) else f"{line}？")
        if len(questions) >= MAX_QUESTIONS_PER_ROUND:
            break
    return questions


def _messages_for(session: Dict[str, Any], remaining_rounds: int) -> List[Dict[str, str]]:
    messages: List[Dict[str, str]] = [
        {"role": "system", "content": INTERVIEW_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"用户的原始需求：\n{session.get('topic', '')}\n"
                + (f"\n商品类目：{session['category']}\n" if session.get("category") else "")
                + f"\n这轮最多还能追问 {remaining_rounds} 轮；信息够了就直接输出 brief。"
            ),
        },
    ]
    for turn in session.get("turns", []):
        role = turn.get("role")
        content = turn.get("content")
        if role in ("assistant", "user") and content:
            messages.append({"role": role, "content": content})
    return messages


async def _call_model(messages: List[Dict[str, str]]) -> str:
    if not runtime.configured:
        raise InterviewError("尚未配置 AI 接口（OPENAI_BASE_URL / OPENAI_MODEL_NAME）")
    client = AIClient()
    try:
        if not client.is_available():
            client.refresh()
        return await client._call_ai(
            messages,
            stage=STAGE_ANALYSIS,
            enable_json_output=False,
        )
    finally:
        try:
            await client.close()
        except Exception:  # noqa: BLE001 - 关闭失败不影响结果
            pass


def _normalize_questions(value: Any) -> List[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    questions = [str(item).strip() for item in value if str(item).strip()]
    return questions[:MAX_QUESTIONS_PER_ROUND]


async def _ask_next(session: Dict[str, Any]) -> Dict[str, Any]:
    """让模型给下一轮问题，或直接收口成 brief。"""
    max_rounds = int(session.get("max_rounds") or DEFAULT_MAX_ROUNDS)
    consumed = int(session.get("rounds") or 0)
    # 已经问满上限就直接收口，不再浪费一次提问
    if consumed >= max_rounds:
        session["brief"] = session.get("brief") or await _force_brief(session)
        session["state"] = "ready"
        session["questions"] = []
        return session

    remaining_after = max(max_rounds - consumed - 1, 0)
    text = await _call_model(_messages_for(session, remaining_after))
    data = _parse_model_json(text) or {}

    brief = str(data.get("brief") or "").strip()
    questions = _normalize_questions(data.get("questions"))
    done = bool(data.get("done")) or (bool(brief) and not questions)

    session["rounds"] = consumed + 1

    if done:
        session["brief"] = brief or await _force_brief(session)
        session["state"] = "ready"
        session["questions"] = []
        return session

    if not questions:
        questions = _fallback_questions(text)
    if not questions:
        session["brief"] = await _force_brief(session)
        session["state"] = "ready"
        session["questions"] = []
        return session

    session["questions"] = questions
    session["state"] = "asking"
    session["turns"].append(
        {"role": "assistant", "content": "\n".join(f"{i + 1}. {q}" for i, q in enumerate(questions))}
    )
    return session


async def _force_brief(session: Dict[str, Any]) -> str:
    """强制收口：让模型直接给 brief，不再提问。"""
    messages = _messages_for(session, 0)
    messages.append(
        {
            "role": "user",
            "content": "信息已经够了，不要再提问。请直接输出 {\"done\": true, \"questions\": [], \"brief\": \"...\"}。",
        }
    )
    text = await _call_model(messages)
    data = _parse_model_json(text) or {}
    brief = str(data.get("brief") or "").strip()
    if brief:
        return brief
    # 模型不听话（又回了一串问题 JSON）时，用原始需求 + 各轮补充拼兜底 brief
    return _compose_brief(session, text)


def _compose_brief(session: Dict[str, Any], model_text: str = "") -> str:
    """兜底 brief：需求 + 类目 + 用户的每轮补充；模型原文只在不是 JSON 时追加。"""
    lines: List[str] = []
    topic = str(session.get("topic") or "").strip()
    if topic:
        lines.append(topic)
    category = str(session.get("category") or "").strip()
    if category:
        lines.append(f"商品类目：{category}")

    supplements: List[str] = []
    for turn in session.get("turns") or []:
        if turn.get("role") != "user":
            continue
        content = str(turn.get("content") or "").strip()
        if content and content not in _SCAFFOLD_TURNS:
            supplements.append(content)
    if supplements:
        lines.append("补充条件：")
        lines.extend(f"- {item}" for item in supplements)

    extra = _FENCE_RE.sub("", model_text or "").strip()
    if extra and not extra.startswith("{"):
        lines.append("")
        lines.append("补充说明：")
        lines.append(extra)
    return "\n".join(lines).strip()


async def create_session(
    description: str,
    *,
    category: Optional[str] = None,
    max_rounds: int = DEFAULT_MAX_ROUNDS,
) -> Dict[str, Any]:
    topic = (description or "").strip()
    if not topic:
        raise InterviewError("请先写一句你想监控的商品需求")

    session: Dict[str, Any] = {
        "id": uuid.uuid4().hex[:12],
        "topic": topic,
        "category": (category or "").strip(),
        "state": "asking",
        "rounds": 0,
        "max_rounds": max(1, int(max_rounds or DEFAULT_MAX_ROUNDS)),
        "questions": [],
        "brief": "",
        "turns": [],
        "created_at": _now(),
        "updated_at": _now(),
    }
    session = await _ask_next(session)
    _write_session(session)
    return session


async def answer_session(session_id: str, answer: str) -> Dict[str, Any]:
    session = _read_session(session_id)
    if session.get("state") == "ready":
        return session

    text = (answer or "").strip()
    if not text:
        raise InterviewError("回答内容为空")

    session.setdefault("turns", []).append({"role": "user", "content": text})

    session = await _ask_next(session)
    _write_session(session)
    return session


async def finalize_session(session_id: str) -> Dict[str, Any]:
    session = _read_session(session_id)
    if not session.get("brief"):
        if not session.get("turns"):
            session.setdefault("turns", []).append(
                {"role": "user", "content": "请根据原始需求直接整理需求说明。"}
            )
        session["brief"] = await _force_brief(session)
    session["state"] = "ready"
    session["questions"] = []
    _write_session(session)
    return session


def delete_session(session_id: str) -> None:
    path = _session_path(session_id)
    if path.exists():
        path.unlink()
