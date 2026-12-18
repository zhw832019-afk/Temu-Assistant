"""统一的大模型调用层：OpenAI 兼容协议（OpenAI/DeepSeek/Kimi/豆包/千问/智谱/自定义）+ Claude 官方协议。

设置环境变量 TEMU_TOOL_MOCK=1 可进入演示模式（不调用任何 API，返回占位文本，用于测试）。
"""
from __future__ import annotations

import base64
import json
import os
import re
import time

import requests


class LLMError(Exception):
    pass


def _mock(system: str, user: str) -> str:
    return f"【演示模式输出】\n(system 前40字: {system[:40]!r})\n(user 前80字: {user[:80]!r})\n\n## 示例\n- 这是模拟返回，用于测试流程。"


def _post(url: str, headers: dict, body: dict, timeout: int, retries: int = 2) -> requests.Response:
    last: Exception | None = None
    for i in range(retries + 1):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504) and i < retries:
                time.sleep(2 * (i + 1))
                continue
            return r
        except requests.RequestException as e:  # 网络错误重试
            last = e
            if i < retries:
                time.sleep(2 * (i + 1))
    raise LLMError(f"网络请求失败：{last}。国内访问 OpenAI/Claude 通常需要代理或中转地址（在设置里改 Base URL）。")


def _openai_chat(p: dict, system: str, user: str, temperature: float, max_tokens: int, images: list[bytes] | None) -> str:
    base = p["base_url"].rstrip("/")
    if not base:
        raise LLMError("未设置 Base URL。")
    url = base + "/chat/completions"
    headers = {"Authorization": f"Bearer {p['api_key']}", "Content-Type": "application/json"}
    if images:
        content: list | str = [{"type": "text", "text": user}] + [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(im).decode()}}
            for im in images
        ]
    else:
        content = user
    body = {
        "model": p["model"],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    for _ in range(3):  # 兼容部分新模型不接受 max_tokens/temperature 的情况
        r = _post(url, headers, body, timeout=180)
        if r.status_code == 200:
            break
        txt = r.text[:500]
        if r.status_code == 400 and "max_completion_tokens" in txt and "max_tokens" in body:
            body["max_completion_tokens"] = body.pop("max_tokens")
            continue
        if r.status_code == 400 and "temperature" in txt and "temperature" in body:
            body.pop("temperature")
            continue
        raise LLMError(f"接口返回 {r.status_code}：{txt}")
    else:
        raise LLMError(f"接口返回 {r.status_code}：{r.text[:500]}")
    try:
        return r.json()["choices"][0]["message"]["content"] or ""
    except Exception as e:
        raise LLMError(f"无法解析返回内容：{e}；原始：{r.text[:300]}")


def _anthropic_chat(p: dict, system: str, user: str, temperature: float, max_tokens: int, images: list[bytes] | None) -> str:
    base = (p["base_url"] or "https://api.anthropic.com").rstrip("/")
    url = base + "/v1/messages"
    headers = {"x-api-key": p["api_key"], "anthropic-version": "2023-06-01", "content-type": "application/json"}
    if images:
        content: list | str = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(im).decode()}}
            for im in images
        ] + [{"type": "text", "text": user}]
    else:
        content = user
    body = {
        "model": p["model"],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": system,
        "messages": [{"role": "user", "content": content}],
    }
    r = _post(url, headers, body, timeout=240)
    if r.status_code == 400 and "temperature" in r.text:
        body.pop("temperature", None)
        r = _post(url, headers, body, timeout=240)
    if r.status_code != 200:
        raise LLMError(f"接口返回 {r.status_code}：{r.text[:500]}")
    try:
        return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")
    except Exception as e:
        raise LLMError(f"无法解析返回内容：{e}；原始：{r.text[:300]}")


def chat(
    provider: dict,
    system: str,
    user: str,
    temperature: float = 0.7,
    max_tokens: int = 4000,
    images: list[bytes] | None = None,
) -> str:
    """provider 来自 config.active_provider()。"""
    if os.environ.get("TEMU_TOOL_MOCK") == "1":
        return _mock(system, user)
    if not provider.get("api_key"):
        raise LLMError(f"尚未填写【{provider.get('name')}】的 API Key，请到「设置」页配置。")
    if not provider.get("model") or provider["model"].startswith("填写"):
        raise LLMError("尚未填写模型名/接入点ID，请到「设置」页配置。")
    fn = _anthropic_chat if provider["kind"] == "anthropic" else _openai_chat
    return fn(provider, system, user, temperature, max_tokens, images).strip()


def test_connection(provider: dict) -> str:
    return chat(provider, "你是测试助手。", "请只回复：OK", temperature=0, max_tokens=20)


def extract_json(text: str):
    """从模型输出里尽量抠出 JSON（容忍 ```json 围栏）。失败返回 None。"""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    cand = m.group(1) if m else text
    for pat in (r"\{.*\}", r"\[.*\]"):
        mm = re.search(pat, cand, re.S)
        if mm:
            try:
                return json.loads(mm.group(0))
            except Exception:
                continue
    return None
