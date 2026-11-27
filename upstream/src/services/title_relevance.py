"""搜索列表阶段的标题相关性闸门。

目的：把「同城安装维修服务」「配件」「教程」这类与关键词无关的商品在进入详情页之前丢掉，
避免它们占满结果页（此前出现过 ¥1 的同城安装服务混进划船机任务）。

判定顺序（全部在标题层面，不请求详情）：

1. 标题**开头**（前 HEAD_CHARS 字）就出现关键词或其等价写法 → 相关。
2. 开头出现服务类词（安装/维修/上门/师傅…）→ 无关（这类贴子开头就写明是服务）。
3. 关键词只在标题后半段出现：短标题（≤ LONG_TITLE_CHARS）算相关；长标题判为
   「SEO 堆词」——安装维修贴会把「划船机、跑步机、椭圆机…」整串塞进几百字的服务清单里，
   这类必须丢掉。
4. 其余 → 无关。

等价写法：中文品类后缀（机/器/车/仪/板/椅…）互换，让「划船机」也能命中「划船器」。

可用 KEYWORD_TITLE_FILTER=false 关闭；关键词或标题为空时一律放行，避免误杀。
"""

from __future__ import annotations

import os
import re
import unicodedata

# 服务/非实物类词：出现即说明这条不是我们要买的商品本体
SERVICE_WORDS = (
    "维修",
    "安装",
    "上门",
    "服务",
    "教程",
    "说明书",
    "配件",
    "租赁",
    "出租",
    "招租",
    "换购",
    "回收",
    "批发",
    "定制",
    "代购",
    "加盟",
    "培训",
    "课程",
    "咨询",
    "师傅",
    "贴膜",
    "刷机",
)

# 太泛的词不作为命中依据，否则「全新智能设备」之类会全放行
GENERIC_WORDS = frozenset(
    {
        "智能",
        "家用",
        "全新",
        "二手",
        "闲置",
        "包邮",
        "正品",
        "新款",
        "专业",
        "原装",
        "官方",
        "旗舰",
        "正版",
        "高清",
        "国行",
        "拆封",
        "自用",
        "低价",
        "特价",
    }
)

# 标题开头这么多字算「商品主体陈述区」
HEAD_CHARS = 80
# 超过这个长度还只在标题里出现关键词 → 判为堆词长文
LONG_TITLE_CHARS = 200
# 中文品类后缀互换用（划船机 / 划船器 / 划船车 视作同一类）
DEVICE_SUFFIXES = ("机", "器", "车", "仪", "板", "椅", "桌", "柜", "床", "灯")

# 关键词出现在标题前这么多字内，视为「开头就是这件商品」，直接放行
STRONG_POSITION = 12

# 配件/工具类词：关键词靠后才出现、且开头是这些词的，是「适配某设备的配件」而不是设备本身
ACCESSORY_WORDS = (
    "把手",
    "拉背",
    "高位下拉",
    "龙门架",
    "大飞鸟",
    "配件",
    "耗材",
    "替换",
    "适配",
    "转接",
    "滑轮",
    "坐垫",
    "脚踏板",
    "螺丝",
    "皮带",
    "线束",
)

_SPLIT_RE = re.compile(r"[^0-9a-zA-Z\u4e00-\u9fff]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
# 「无维修」「没拆修」「不翻新」这类否定说法不算服务，避免误杀正常二手商品
_NEGATED_SERVICE_RE = re.compile(r"(?:无|没|不|非|未)(?:维修|拆修|翻新|修)")


def title_filter_enabled() -> bool:
    """环境变量开关，默认开启。"""
    raw = str(os.environ.get("KEYWORD_TITLE_FILTER", "true")).strip().lower()
    return raw not in {"0", "false", "no", "off", ""}


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text or "")).strip().lower()


def _compact(text: str) -> str:
    return _SPLIT_RE.sub("", text)


def keyword_tokens(keyword: str) -> list[str]:
    """从关键词推出可用于命中标题的词元，长词优先。"""
    norm = _normalize(keyword)
    compact = _compact(norm)
    tokens: set[str] = set()

    if len(compact) >= 2:
        tokens.add(compact)

    for segment in _SPLIT_RE.split(norm):
        if len(segment) >= 2:
            tokens.add(segment)

    for run in _CJK_RUN_RE.findall(norm):
        if len(run) >= 4:
            tokens.add(run)
            tokens.add(run[:2])
            tokens.add(run[-2:])
        elif len(run) >= 2:
            tokens.add(run)

    return sorted(
        (token for token in tokens if len(token) >= 2 and token not in GENERIC_WORDS),
        key=len,
        reverse=True,
    )


def keyword_variants(keyword: str) -> list[str]:
    """关键词的等价写法：自身 + 换中文品类后缀的同义写法。"""
    compact = _compact(_normalize(keyword))
    variants: list[str] = []
    if len(compact) >= 2:
        variants.append(compact)
    if len(compact) >= 3 and compact[-1] in DEVICE_SUFFIXES:
        base = compact[:-1]
        for suffix in DEVICE_SUFFIXES:
            candidate = base + suffix
            if candidate not in variants:
                variants.append(candidate)
    return variants


def _service_hit(text: str) -> str:
    cleaned = _NEGATED_SERVICE_RE.sub(" ", text)
    for word in SERVICE_WORDS:
        if word in cleaned:
            return word
    return ""


def _accessory_hit(text: str) -> str:
    for word in ACCESSORY_WORDS:
        if word in text:
            return word
    return ""


def is_relevant_title(title: str, keyword: str) -> tuple[bool, str]:
    """返回 (是否相关, 原因)。原因用于日志。"""
    norm_title = _normalize(title)
    norm_keyword = _normalize(keyword)

    if not norm_title or len(_compact(norm_keyword)) < 2:
        return True, "no-title-or-keyword"

    variants = keyword_variants(keyword)
    tokens = keyword_tokens(keyword)
    compact_title = _compact(norm_title)
    head_title = norm_title[:HEAD_CHARS]
    compact_head = _compact(head_title)

    # 1) 开头就是这件商品（关键词出现在最前面）→ 相关
    for variant in variants:
        position = compact_title.find(variant)
        if 0 <= position <= STRONG_POSITION:
            return True, f"head:{variant}"
    for token in tokens:
        position = compact_title.find(token)
        if 0 <= position <= STRONG_POSITION:
            return True, f"head-token:{token}"

    # 2) 开头写明是服务（安装/维修/上门/师傅…）→ 无关
    head_service = _service_hit(head_title)
    if head_service:
        return False, f"service:{head_service}"

    # 3) 关键词在开头区但靠后，且开头像配件 → 是配件不是设备
    in_head = [variant for variant in variants if variant in compact_head] or [
        token for token in tokens if token in head_title
    ]
    if in_head:
        accessory = _accessory_hit(head_title)
        if accessory:
            return False, f"accessory:{accessory}"
        return True, f"head:{in_head[0]}"

    # 4) 关键词只在标题后半段：短标题算相关，长标题判为 SEO 堆词
    for variant in variants:
        if variant in compact_title:
            if len(norm_title) <= LONG_TITLE_CHARS:
                return True, f"keyword:{variant}"
            return False, f"keyword-buried:{variant}"
    for token in tokens:
        if token in norm_title:
            if len(norm_title) <= LONG_TITLE_CHARS:
                return True, f"token:{token}"
            return False, f"keyword-buried:{token}"

    any_service = _service_hit(norm_title)
    if any_service:
        return False, f"service:{any_service}"

    return False, "off-topic"
