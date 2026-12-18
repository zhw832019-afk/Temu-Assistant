"""联网搜索：DuckDuckGo(免Key) / Tavily / Serper。失败时不抛异常，返回空结果 + 警告。"""
from __future__ import annotations

import requests


def _ddg(query: str, n: int) -> list[dict]:
    from ddgs import DDGS

    res = DDGS().text(query, region="us-en", max_results=n)
    return [{"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")} for r in res or []]


def _tavily(query: str, n: int, key: str) -> list[dict]:
    r = requests.post(
        "https://api.tavily.com/search",
        json={"api_key": key, "query": query, "max_results": n},
        timeout=40,
    )
    r.raise_for_status()
    return [
        {"title": x.get("title", ""), "url": x.get("url", ""), "snippet": x.get("content", "")}
        for x in r.json().get("results", [])
    ]


def _serper(query: str, n: int, key: str) -> list[dict]:
    r = requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": key, "Content-Type": "application/json"},
        json={"q": query, "num": n, "gl": "us", "hl": "en"},
        timeout=40,
    )
    r.raise_for_status()
    return [
        {"title": x.get("title", ""), "url": x.get("link", ""), "snippet": x.get("snippet", "")}
        for x in r.json().get("organic", [])
    ]


def search(query: str, scfg: dict) -> tuple[list[dict], str]:
    """返回 (结果列表, 警告信息)。"""
    engine = scfg.get("engine", "off")
    n = int(scfg.get("max_results", 6))
    if engine == "off":
        return [], ""
    try:
        if engine == "duckduckgo":
            return _ddg(query, n), ""
        if engine == "tavily":
            if not scfg.get("tavily_key"):
                return [], "未填写 Tavily Key"
            return _tavily(query, n, scfg["tavily_key"]), ""
        if engine == "serper":
            if not scfg.get("serper_key"):
                return [], "未填写 Serper Key"
            return _serper(query, n, scfg["serper_key"]), ""
    except Exception as e:
        return [], f"搜索「{query}」失败：{str(e)[:150]}"
    return [], f"未知搜索引擎 {engine}"


def search_many(queries: list[str], scfg: dict) -> tuple[str, list[dict], list[str]]:
    """多个查询合并，返回 (给AI看的上下文文本, 去重后的来源列表, 警告列表)。"""
    seen: set[str] = set()
    sources: list[dict] = []
    warns: list[str] = []
    blocks: list[str] = []
    for q in queries:
        res, w = search(q, scfg)
        if w:
            warns.append(w)
        lines = []
        for r in res:
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            sources.append(r)
            idx = len(sources)
            lines.append(f"[{idx}] {r['title']} | {r['url']}\n    {r['snippet'][:400]}")
        if lines:
            blocks.append(f"### 查询：{q}\n" + "\n".join(lines))
    return "\n\n".join(blocks), sources, warns
