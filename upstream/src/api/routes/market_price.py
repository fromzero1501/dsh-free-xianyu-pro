# -*- coding: utf-8 -*-
"""市场价位（什么值得买好价）查询接口。"""
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.services.market_price_service import MAX_QUERIES_PER_CALL, lookup_market_prices

router = APIRouter(prefix="/api/market-price", tags=["market-price"])


class MarketPriceItem(BaseModel):
    key: str
    query: str
    brand: Optional[str] = ""


class MarketPriceRequest(BaseModel):
    items: List[MarketPriceItem]
    force: bool = False


@router.post("/lookup")
async def lookup_market_price(payload: MarketPriceRequest) -> dict:
    items = [item for item in payload.items if (item.query or "").strip()]
    if not items:
        raise HTTPException(status_code=400, detail="至少提供一个商品查询词。")
    if len(items) > MAX_QUERIES_PER_CALL:
        raise HTTPException(
            status_code=400,
            detail=f"单次最多查询 {MAX_QUERIES_PER_CALL} 个商品。",
        )
    entries = [
        {"key": item.key, "query": item.query.strip(), "brand": (item.brand or "").strip()}
        for item in items
    ]
    results = await lookup_market_prices(entries, force=payload.force)
    return {"results": results}
