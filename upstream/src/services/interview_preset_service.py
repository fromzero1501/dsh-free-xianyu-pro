"""预制需求：把常用的需求原话存成模板，沟通页一键填入。

存盘位置：data/presets.json（与沟通会话同目录树，跟着数据目录走）。
写盘用临时文件 + 原子替换，避免半截文件。
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

PRESET_FILE = Path("data") / "presets.json"

MAX_PRESETS = 80
MAX_TITLE = 40
MAX_DESCRIPTION = 2000


class PresetError(RuntimeError):
    """预制需求读写失败。"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _read_all() -> List[Dict[str, Any]]:
    if not PRESET_FILE.exists():
        return []
    try:
        raw = PRESET_FILE.read_text(encoding="utf-8")
    except OSError as exc:
        raise PresetError(f"读取预制需求失败：{exc}") from exc
    if not raw.strip():
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PresetError(f"预制需求文件格式损坏：{exc}") from exc
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict) and item.get("id")]


def _write_all(items: List[Dict[str, Any]]) -> None:
    PRESET_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = PRESET_FILE.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, PRESET_FILE)


def _normalize_title(title: str, description: str) -> str:
    text = (title or "").strip()
    if not text:
        text = (description or "").strip().splitlines()[0] if description.strip() else ""
    text = " ".join(text.split())
    return text[:MAX_TITLE] or "未命名预制"


def _normalize_rounds(value: Optional[int]) -> Optional[int]:
    if value is None:
        return None
    try:
        rounds = int(value)
    except (TypeError, ValueError):
        return None
    if rounds < 1:
        return None
    return min(rounds, 8)


def _payload(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("id", ""),
        "title": item.get("title", ""),
        "description": item.get("description", ""),
        "category": item.get("category", ""),
        "max_rounds": item.get("max_rounds"),
        "created_at": item.get("created_at", ""),
        "updated_at": item.get("updated_at", ""),
    }


def list_presets() -> List[Dict[str, Any]]:
    items = _read_all()
    items.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    return [_payload(item) for item in items]


def create_preset(
    description: str,
    *,
    title: Optional[str] = None,
    category: Optional[str] = None,
    max_rounds: Optional[int] = None,
) -> Dict[str, Any]:
    text = (description or "").strip()
    if not text:
        raise PresetError("预制需求不能为空。")
    items = _read_all()
    if len(items) >= MAX_PRESETS:
        raise PresetError(f"预制需求最多 {MAX_PRESETS} 条，请先删掉不用的。")
    now = _now()
    item = {
        "id": uuid.uuid4().hex[:12],
        "title": _normalize_title(title or "", text),
        "description": text[:MAX_DESCRIPTION],
        "category": (category or "").strip(),
        "max_rounds": _normalize_rounds(max_rounds),
        "created_at": now,
        "updated_at": now,
    }
    items.append(item)
    _write_all(items)
    return _payload(item)


def update_preset(
    preset_id: str,
    *,
    description: Optional[str] = None,
    title: Optional[str] = None,
    category: Optional[str] = None,
    max_rounds: Optional[int] = None,
) -> Dict[str, Any]:
    items = _read_all()
    for item in items:
        if item.get("id") != preset_id:
            continue
        if description is not None:
            text = description.strip()
            if not text:
                raise PresetError("预制需求不能为空。")
            item["description"] = text[:MAX_DESCRIPTION]
        if title is not None:
            item["title"] = _normalize_title(title, item.get("description", ""))
        if category is not None:
            item["category"] = category.strip()
        if max_rounds is not None:
            item["max_rounds"] = _normalize_rounds(max_rounds)
        item["updated_at"] = _now()
        _write_all(items)
        return _payload(item)
    raise PresetError("预制需求不存在。")


def delete_preset(preset_id: str) -> None:
    items = _read_all()
    kept = [item for item in items if item.get("id") != preset_id]
    if len(kept) == len(items):
        raise PresetError("预制需求不存在。")
    _write_all(kept)
