"""配置：AI 服务商列表、默认值、本地 config.json 读写。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# kind: openai = OpenAI 兼容协议；anthropic = Claude 官方协议
# 模型名更新很快，界面里都可以直接改。
PROVIDERS: dict[str, dict] = {
    "DeepSeek": {"kind": "openai", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "Kimi (月之暗面)": {"kind": "openai", "base_url": "https://api.moonshot.cn/v1", "model": "kimi-k2-0905-preview"},
    "豆包 (字节火山方舟)": {
        "kind": "openai",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "model": "填写你的接入点ID(ep-xxxx)或模型名",
    },
    "通义千问 (阿里)": {
        "kind": "openai",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "智谱 GLM": {"kind": "openai", "base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4-plus"},
    "OpenAI": {"kind": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-4o"},
    "Claude (Anthropic)": {"kind": "anthropic", "base_url": "https://api.anthropic.com", "model": "claude-sonnet-5-5"},
    "自定义(OpenAI兼容)": {"kind": "openai", "base_url": "", "model": ""},
}

SEARCH_ENGINES = {
    "duckduckgo": "DuckDuckGo（免 Key，国内可能需要代理）",
    "tavily": "Tavily（需 Key，对 AI 友好）",
    "serper": "Serper / Google（需 Key）",
    "off": "关闭联网搜索",
}

DEFAULT_PROFIT = {
    "price_usd": 9.99,
    "cost_cny": 20.0,
    "domestic_ship_cny": 2.0,
    "first_leg_cny": 8.0,
    "pack_cny": 1.0,
    "last_mile_usd": 0.0,
    "other_fixed_usd": 0.0,
    "fx": 7.2,
    "commission_pct": 0.0,
    "refund_pct": 3.0,
    "ad_pct": 10.0,
    "tax_pct": 0.0,
    "target_margin_pct": 20.0,
}

DEFAULTS: dict = {
    "provider": "DeepSeek",
    "providers": {k: {"api_key": "", "base_url": v["base_url"], "model": v["model"]} for k, v in PROVIDERS.items()},
    "temperature": 0.7,
    "max_tokens": 4000,
    "search": {"engine": "duckduckgo", "tavily_key": "", "serper_key": "", "max_results": 6},
    "listing": {
        "title_max": 200,
        "banned_words": [
            "best", "#1", "No.1", "number one", "guaranteed", "100%", "free shipping", "cure", "heal", "treat",
            "FDA approved", "official", "authentic", "genuine", "miracle", "cheapest", "lowest price", "Amazon",
            "Nike", "Apple", "Disney",
        ],
    },
    "profit": DEFAULT_PROFIT,
    "image_rules": {"min_px": 800, "recommend_px": 1600, "max_mb": 3.0},
}


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return _merge(DEFAULTS, json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass
    return copy.deepcopy(DEFAULTS)


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def active_provider(cfg: dict) -> dict:
    """返回当前服务商的完整配置（含 kind）。"""
    name = cfg["provider"]
    meta = PROVIDERS.get(name, PROVIDERS["自定义(OpenAI兼容)"])
    user = cfg["providers"].get(name, {})
    return {
        "name": name,
        "kind": meta["kind"],
        "api_key": user.get("api_key", ""),
        "base_url": user.get("base_url") or meta["base_url"],
        "model": user.get("model") or meta["model"],
    }
