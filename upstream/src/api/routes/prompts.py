"""
Prompt 管理路由
"""
import os
import aiofiles
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel


router = APIRouter(prefix="/api/prompts", tags=["prompts"])

_PROMPTS_DIR = Path("prompts").resolve()


def _safe_prompt_path(filename: str) -> Path:
    """返回经过 containment 检查的绝对路径，防止任意 OS 上的路径穿越。"""
    try:
        resolved = (_PROMPTS_DIR / filename).resolve()
        resolved.relative_to(_PROMPTS_DIR)
    except (ValueError, OSError):
        raise HTTPException(status_code=400, detail="无效的文件名")
    return resolved


class PromptUpdate(BaseModel):
    """Prompt 更新模型"""
    content: str


@router.get("")
async def list_prompts():
    """列出所有 prompt 文件"""
    if not _PROMPTS_DIR.is_dir():
        return []
    return [f for f in os.listdir(_PROMPTS_DIR) if f.endswith(".txt")]


@router.get("/meta")
async def list_prompt_meta(criteria_only: bool = False):
    """列出 prompt 文件的大小与更新时间，供下拉框排序显示。

    必须声明在 `/{filename}` 之前，否则会被路径参数吃掉。
    """
    if not _PROMPTS_DIR.is_dir():
        return []
    items = []
    for name in os.listdir(_PROMPTS_DIR):
        if not name.endswith(".txt"):
            continue
        path = _PROMPTS_DIR / name
        if not path.is_file():
            continue
        is_criteria = name.endswith("_criteria.txt")
        if criteria_only and not is_criteria:
            continue
        stat = path.stat()
        items.append(
            {
                "filename": name,
                "size": stat.st_size,
                "updated_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "is_criteria": is_criteria,
            }
        )
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return items


@router.get("/{filename}")
async def get_prompt(filename: str):
    """获取 prompt 文件内容"""
    filepath = _safe_prompt_path(filename)
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Prompt 文件未找到")

    async with aiofiles.open(filepath, 'r', encoding='utf-8') as f:
        content = await f.read()
    return {"filename": filepath.name, "content": content}


@router.put("/{filename}")
async def update_prompt(
    filename: str,
    prompt_update: PromptUpdate,
):
    """更新 prompt 文件内容"""
    filepath = _safe_prompt_path(filename)
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Prompt 文件未找到")

    try:
        async with aiofiles.open(filepath, 'w', encoding='utf-8') as f:
            await f.write(prompt_update.content)
        return {"message": f"Prompt 文件 '{filepath.name}' 更新成功"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"写入文件时出错: {e}")


@router.delete("/{filename}")
async def delete_prompt(filename: str):
    """删除 prompt 文件（仅 .txt，允许删系统文件，由前端提示后果）"""
    if not filename.lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="只能删除 .txt 文件")
    filepath = _safe_prompt_path(filename)
    if not filepath.is_file():
        raise HTTPException(status_code=404, detail="Prompt 文件未找到")

    try:
        filepath.unlink()
        return {"message": f"Prompt 文件 '{filepath.name}' 已删除"}
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"删除文件时出错: {e}")
