# -*- coding: utf-8 -*-
"""
市场价位（什么值得买好价）取数服务。

用途：给结果卡片提供「最近价位 / 历史低价」两个市场口径数值。
取数方式：真实有头 Edge（腾讯 WAF 只放真浏览器指纹），一次启动取多条查询，取前 5 个商品卡片。
口径：标题含品牌字才采纳；严格按页面「综合排序」取前 5 个商品（和用户自己打开该搜索页看到的一致，
    第一条的价格 = 最近价位），这 5 条里最低价 = 历史低价。
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import quote

from src.services.title_relevance import SERVICE_WORDS

CACHE_FILE = Path("data") / "market_price_cache.json"
CACHE_TTL_SECONDS = 6 * 3600
MAX_QUERIES_PER_CALL = 5
MAX_SAMPLES = 5
NAV_TIMEOUT_MS = 45000
RESULT_WAIT_MS = 15000

_PRICE_RE = re.compile(r"[¥￥]\s*([0-9]+(?:\s*\.\s*[0-9]+)?)")
_DATE_RE = re.compile(r"\b(\d{2})-(\d{2})-(\d{2})\b")
_PLATFORM_HINTS = ("京东", "天猫", "淘宝", "拼多多", "苏宁", "唯品会", "亚马逊", "考拉", "抖音", "网易严选", "小米有品")

_INIT_SCRIPT = "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"

# 服务/配件类帖子没有市场比价意义（同城安装、维修、租赁、教程…），直接跳过，不开浏览器
_SKIP_QUERY_WORDS = tuple(SERVICE_WORDS)


def skip_reason(query: str) -> str:
    """判断一条查询是否值得去什么值得买比价。

    返回空串表示值得比价；否则返回跳过原因（也是给前端的标记）。
    """
    text = (query or "").strip()
    if len(text) < 2:
        return "query-too-short"
    head = text[:40]
    for word in _SKIP_QUERY_WORDS:
        if word in head:
            return f"service:{word}"
    return ""

_EXTRACT_JS = """
() => {
  const out = [];
  const cards = document.querySelectorAll('.feed-deal-card');
  for (const card of cards) {
    const titleNode = card.querySelector('.feed-deal-card__title');
    const bodyNode = card.querySelector('.feed-deal-card__body');
    const linkNode = card.querySelector("a[href*='smzdm.com/p/']");
    out.push({
      title: titleNode ? (titleNode.innerText || '').trim() : '',
      body: bodyNode ? (bodyNode.innerText || '').trim() : '',
      href: linkNode ? (linkNode.getAttribute('href') || '') : ''
    });
    if (out.length >= 30) break;
  }
  return out;
}
"""


def _read_cache() -> Dict[str, Any]:
    try:
        if not CACHE_FILE.exists():
            return {}
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _write_cache(data: Dict[str, Any]) -> None:
    try:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_FILE.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, CACHE_FILE)
    except Exception:  # noqa: BLE001
        pass


def _cache_key(query: str, brand: str) -> str:
    return f"v3|{(brand or '').strip().lower()}|{(query or '').strip().lower()}"


def _parse_body(body: str) -> Dict[str, Any]:
    price: Optional[float] = None
    match = _PRICE_RE.search(body or "")
    if match:
        try:
            price = float(re.sub(r"\s+", "", match.group(1)))
        except ValueError:
            price = None
    date = ""
    date_match = _DATE_RE.search(body or "")
    if date_match:
        date = "-".join(date_match.groups())
    platform = ""
    for hint in _PLATFORM_HINTS:
        if hint in (body or ""):
            platform = hint
            break
    return {"price": price, "date": date, "platform": platform}


_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def _tail_token(query: str) -> str:
    """取查询里最后一段中文（通常就是品类名，如「水阻划船机」）。"""
    runs = _CJK_RUN_RE.findall(query or "")
    if not runs:
        return ""
    run = runs[-1]
    return run if len(run) <= 6 else run[-4:]


def _pick_samples(
    samples: List[Dict[str, Any]], brand: str, query: str
) -> tuple[List[Dict[str, Any]], str]:
    """按品牌优先、品类词次之的顺序筛样本；都没有就退回全部，避免一条都拿不到。"""
    if brand:
        hit = [s for s in samples if brand.lower() in str(s.get("title") or "").lower()]
        if hit:
            return hit, "brand"
    token = _tail_token(query)
    for candidate in (token, token[-3:] if len(token) > 3 else ""):
        if not candidate:
            continue
        hit = [s for s in samples if candidate in str(s.get("title") or "")]
        if hit:
            return hit, "keyword"
    return samples, "loose"


def _summarize(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    # 严格沿用页面顺序（什么值得买的「综合排序」），和用户自己打开搜索页看到的前 5 条一致
    picked = samples[:MAX_SAMPLES]
    priced = [item for item in picked if isinstance(item.get("price"), (int, float))]
    recent = priced[0] if priced else None
    cheapest = min(priced, key=lambda item: item["price"]) if priced else None
    return {
        "recent_price": recent["price"] if recent else None,
        "recent_date": (recent.get("date") or "") if recent else "",
        "low_price": cheapest["price"] if cheapest else None,
        "low_date": (cheapest.get("date") or "") if cheapest else "",
        "samples": picked,
    }


def _fetch_sync(queries: Iterable[Dict[str, str]]) -> Dict[str, Dict[str, Any]]:
    from playwright.sync_api import sync_playwright

    results: Dict[str, Dict[str, Any]] = {}
    playwright = None
    browser = None
    try:
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(
            channel="msedge",
            headless=False,
            args=[
                "--window-position=-32000,-32000",
                "--window-size=1280,900",
                "--disable-blink-features=AutomationControlled",
                "--mute-audio",
            ],
        )
        context = browser.new_context(locale="zh-CN", viewport={"width": 1280, "height": 900})
        context.add_init_script(_INIT_SCRIPT)
        page = context.new_page()
        for entry in queries:
            key = entry["key"]
            query = entry["query"]
            brand = entry.get("brand", "")
            reason = skip_reason(query)
            if reason:
                results[key] = {"skipped": reason, "samples": [], "query": query, "brand": brand}
                continue
            url = (
                "https://search.smzdm.com/?s="
                + quote(query)
                + "&channel_id=haojia&v=b&mx_v=b"
            )
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
                try:
                    page.wait_for_selector(".feed-deal-card", timeout=RESULT_WAIT_MS)
                except Exception:  # noqa: BLE001
                    pass
                raw = page.evaluate(_EXTRACT_JS) or []
            except Exception as exc:  # noqa: BLE001
                results[key] = {"error": f"{type(exc).__name__}: {exc}", "samples": []}
                continue
            samples: List[Dict[str, Any]] = []
            for card in raw:
                title = str(card.get("title") or "").strip()
                if not title:
                    continue
                parsed = _parse_body(str(card.get("body") or ""))
                if parsed["price"] is None:
                    continue
                samples.append({"title": title, "href": card.get("href") or "", **parsed})
            picked, matched_by = _pick_samples(samples, brand, query)
            summary = _summarize(picked)
            summary["query"] = query
            summary["brand"] = brand
            summary["matched_by"] = matched_by
            summary["updated_at"] = int(time.time())
            results[key] = summary
        context.close()
    finally:
        try:
            if browser is not None:
                browser.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            if playwright is not None:
                playwright.stop()
        except Exception:  # noqa: BLE001
            pass
    return results


def _lookup_uncached(entries: List[Dict[str, str]]) -> Dict[str, Dict[str, Any]]:
    if not entries:
        return {}
    return _fetch_sync(entries)


def get_market_prices(entries: List[Dict[str, str]], *, force: bool = False) -> Dict[str, Dict[str, Any]]:
    """同步版：命中缓存直接回，未命中才起浏览器。"""
    cache = _read_cache()
    now = int(time.time())
    out: Dict[str, Dict[str, Any]] = {}
    pending: List[Dict[str, str]] = []
    for entry in entries[:MAX_QUERIES_PER_CALL]:
        key = entry["key"]
        reason = skip_reason(entry.get("query", ""))
        if reason:
            out[key] = {"skipped": reason, "samples": [], "cached": False}
            continue
        cache_key = _cache_key(entry.get("query", ""), entry.get("brand", ""))
        cached = cache.get(cache_key)
        if (
            not force
            and isinstance(cached, dict)
            and now - int(cached.get("updated_at") or 0) < CACHE_TTL_SECONDS
        ):
            out[key] = {**cached, "cached": True}
            continue
        pending.append({**entry, "_cache_key": cache_key})
    if pending:
        fetched = _lookup_uncached([{k: v for k, v in e.items() if k != "_cache_key"} for e in pending])
        for entry in pending:
            key = entry["key"]
            result = fetched.get(key)
            if result is None:
                continue
            out[key] = {**result, "cached": False}
            if "error" not in result:
                cache[entry["_cache_key"]] = result
        _write_cache(cache)
    for entry in entries[:MAX_QUERIES_PER_CALL]:
        out.setdefault(entry["key"], {"error": "no-data", "samples": [], "cached": False})
    return out


async def lookup_market_prices(
    entries: List[Dict[str, str]], *, force: bool = False
) -> Dict[str, Dict[str, Any]]:
    """异步入口：把同步 Playwright 放到线程池，避免阻塞事件循环。"""
    return await asyncio.to_thread(get_market_prices, entries, force=force)
