"""业务流水线：把 搜索 + 提示词 + AI + 规则校验 串起来。界面和批量处理都调用这里。"""
from __future__ import annotations

import io
import re
from dataclasses import asdict

import pandas as pd
from PIL import Image

import llm
import prompts
import search
import storage
from profit import ProfitInput, compute, describe


# ---------------------------------------------------------------- 基础调用
def ask(cfg: dict, system_user: tuple[str, str], images: list[bytes] | None = None) -> str:
    from config import active_provider

    system, user = system_user
    return llm.chat(
        active_provider(cfg), system, user,
        temperature=float(cfg.get("temperature", 0.7)),
        max_tokens=int(cfg.get("max_tokens", 4000)),
        images=images,
    )


def title_of(p: dict) -> str:
    return (p.get("name") or "").strip()[:60]


# ---------------------------------------------------------------- 各功能
def run_market(cfg: dict, p: dict, use_search: bool = True) -> dict:
    ctx, sources, warns = "", [], []
    if use_search and cfg["search"]["engine"] != "off":
        ctx, sources, warns = search.search_many(prompts.market_queries(p), cfg["search"])
    text = ask(cfg, prompts.market_analysis(p, ctx))
    return {"text": text, "sources": sources, "warnings": warns}


def run_strategy(cfg: dict, p: dict, market: str = "", profit_text: str = "") -> str:
    return ask(cfg, prompts.product_strategy(p, market, profit_text))


def run_listing(cfg: dict, p: dict, strategy: str = "") -> dict:
    lc = cfg["listing"]
    text = ask(cfg, prompts.listing(p, strategy, lc["title_max"], lc["banned_words"]))
    return {"text": text, "check": check_listing(text, lc["title_max"], lc["banned_words"])}


def run_image_prompts(cfg: dict, p: dict, listing_text: str = "", style: str = "真实自然、明亮", tools: str = "Midjourney / GPT-Image / 即梦 / Stable Diffusion") -> str:
    return ask(cfg, prompts.image_prompts(p, listing_text, style, tools))


def run_video(cfg: dict, p: dict, listing_text: str = "", seconds: int = 30, platform: str = "TikTok / Temu 商品视频") -> str:
    return ask(cfg, prompts.video_script(p, listing_text, seconds, platform))


def run_reviews(cfg: dict, p: dict, reviews: str, use_search: bool = False) -> dict:
    ctx, sources, warns = "", [], []
    if not reviews.strip() and use_search and cfg["search"]["engine"] != "off":
        kw = p.get("name", "")
        ctx, sources, warns = search.search_many(
            [f"{kw} reviews complaints pros cons", f"{kw} Temu reviews"], cfg["search"]
        )
    if not reviews.strip() and not ctx:
        raise ValueError("没有评论数据，也没有搜到可用资料：请粘贴/上传评论，或开启联网搜索。")
    text = ask(cfg, prompts.review_analysis(p, reviews[:30000], ctx))
    return {"text": text, "sources": sources, "warnings": warns}


# ---------------------------------------------------------------- 文案合规校验（本地规则，不依赖 AI）
def check_listing(text: str, title_max: int, banned: list[str]) -> dict:
    issues: list[str] = []
    titles = []
    m = re.search(r"###\s*Titles\s*(.*?)(?=\n###|\Z)", text, re.S | re.I)
    if m:
        for line in m.group(1).splitlines():
            line = line.strip().lstrip("-*0123456789.） ) ").strip()
            line = re.sub(r"^(\*\*)?[ABC][:：.\)]?(\*\*)?\s*", "", line)
            line = re.sub(r"\s*[\(（]\s*\d+\s*(chars|characters|字符)?[\)）]\s*$", "", line, flags=re.I).strip("* ")
            if len(line) > 15:
                titles.append(line)
    for t in titles:
        if len(t) > title_max:
            issues.append(f"标题超长（{len(t)}>{title_max}）：{t[:60]}…")
    low = text.lower()
    hit = sorted({w for w in banned if re.search(r"(?<![a-z])" + re.escape(w.lower()) + r"(?![a-z])", low)})
    if hit:
        issues.append("命中敏感/绝对化词：" + ", ".join(hit))
    if "TO CONFIRM" in text:
        issues.append("文案中有 “TO CONFIRM” 待核实的属性，上架前请补全")
    return {"titles": titles, "issues": issues, "ok": not issues}


# ---------------------------------------------------------------- 图片检查（本地）
def check_image(data: bytes, name: str, rules: dict) -> dict:
    info = {"name": name, "size_mb": round(len(data) / 1024 / 1024, 2), "problems": [], "tips": []}
    try:
        im = Image.open(io.BytesIO(data))
        w, h = im.size
    except Exception as e:
        info["problems"].append(f"无法读取图片：{e}")
        return info
    info.update(width=w, height=h, format=im.format, mode=im.mode)
    if min(w, h) < rules["min_px"]:
        info["problems"].append(f"分辨率偏低（{w}×{h}，建议短边≥{rules['min_px']}px）")
    elif min(w, h) < rules["recommend_px"]:
        info["tips"].append(f"可提升到短边≥{rules['recommend_px']}px 以支持放大查看")
    ratio = w / h
    if not 0.95 <= ratio <= 1.05:
        info["tips"].append(f"比例 {ratio:.2f}:1，主图建议 1:1（部分位置可用 3:4）")
    if info["size_mb"] > rules["max_mb"]:
        info["problems"].append(f"文件偏大（{info['size_mb']}MB>{rules['max_mb']}MB）")
    # 白底粗检：四角与四边平均亮度
    try:
        g = im.convert("L").resize((64, 64))
        px = g.load()
        edge = [px[x, y] for x in range(64) for y in (0, 63)] + [px[x, y] for y in range(64) for x in (0, 63)]
        info["white_bg"] = sum(edge) / len(edge) > 235
        if not info["white_bg"]:
            info["tips"].append("边缘不是纯白，若用作主图请确认是否需要白底")
    except Exception:
        pass
    return info


# ---------------------------------------------------------------- 广告数据规则分析（本地）
_ALIASES = {
    "name": ["name", "campaign", "keyword", "ad", "adgroup", "product", "广告", "广告名称", "关键词", "商品", "计划", "名称"],
    "spend": ["spend", "cost", "花费", "广告费", "消耗", "支出"],
    "sales": ["sales", "gmv", "revenue", "销售额", "成交金额", "广告销售额", "销售"],
    "orders": ["orders", "conversions", "订单", "订单数", "成交数", "成交"],
    "clicks": ["clicks", "点击", "点击量", "点击数"],
    "impressions": ["impressions", "impr", "曝光", "展示", "曝光量", "展示量"],
}


def normalize_ads(df: pd.DataFrame) -> pd.DataFrame:
    cols = {c: str(c).strip().lower() for c in df.columns}
    mapping: dict[str, str] = {}
    for std, names in _ALIASES.items():
        for c, low in cols.items():
            if low in [n.lower() for n in names] and std not in mapping.values():
                mapping[c] = std
                break
    out = df.rename(columns=mapping)
    for need in ("spend", "sales"):
        if need not in out.columns:
            raise ValueError(f"缺少必要列：{need}（花费/销售额）。已识别列：{list(out.columns)}")
    if "name" not in out.columns:
        out["name"] = [f"row{i+1}" for i in range(len(out))]
    for c in ("spend", "sales", "orders", "clicks", "impressions"):
        out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0) if c in out.columns else 0
    return out[["name", "spend", "sales", "orders", "clicks", "impressions"]]


def analyze_ads(df: pd.DataFrame, be_roas: float | None, min_clicks: int = 30) -> pd.DataFrame:
    d = normalize_ads(df)
    d["ROAS"] = (d["sales"] / d["spend"]).where(d["spend"] > 0)
    d["ACOS%"] = (d["spend"] / d["sales"] * 100).where(d["sales"] > 0)
    d["CTR%"] = (d["clicks"] / d["impressions"] * 100).where(d["impressions"] > 0)
    d["CVR%"] = (d["orders"] / d["clicks"] * 100).where(d["clicks"] > 0)
    d["CPC"] = (d["spend"] / d["clicks"]).where(d["clicks"] > 0)

    def verdict(r) -> str:
        if r["clicks"] and r["clicks"] < min_clicks and r["orders"] == 0:
            return "数据不足：继续观察"
        if r["spend"] > 0 and r["orders"] == 0 and r["clicks"] >= min_clicks:
            return "有点击无成交：降价/暂停并检查主图价格评价"
        if be_roas is None:
            return "未设保本ROAS：先在利润页计算"
        roas = r["ROAS"]
        if roas != roas:
            return "无花费：不判定"
        if roas >= be_roas * 1.5:
            return "表现好：加预算/提价抢量"
        if roas >= be_roas:
            return "达标：维持，小幅优化"
        if roas >= be_roas * 0.7:
            return "略亏：降出价/优化素材后观察"
        return "明显亏损：暂停或大幅降价"

    d["判定"] = d.apply(verdict, axis=1)
    return d.round(2)


def ads_summary(d: pd.DataFrame, be_roas: float | None) -> str:
    sp, sa = d["spend"].sum(), d["sales"].sum()
    roas = sa / sp if sp else 0
    return (
        f"总花费 {sp:.2f}，总销售额 {sa:.2f}，整体 ROAS {roas:.2f}，"
        f"保本 ROAS {'%.2f' % be_roas if be_roas else '未知'}；条目 {len(d)} 个；"
        + "判定分布：" + "；".join(f"{k}×{v}" for k, v in d["判定"].value_counts().items())
    )


def run_ads(cfg: dict, p: dict, d: pd.DataFrame, be_roas: float | None) -> str:
    table = d.head(60).to_markdown(index=False)
    return ask(cfg, prompts.ad_optimization(p, table, ads_summary(d, be_roas), f"{be_roas:.2f}" if be_roas else "未知"))


# ---------------------------------------------------------------- 一键全流程 / 批量
STEP_LABELS = {
    "profit": "利润与保本价",
    "market": "市场分析",
    "strategy": "产品策略",
    "listing": "标题及文案",
    "image": "AI 作图指令",
    "video": "视频脚本",
}


def profit_for(cfg: dict, p: dict) -> tuple[ProfitInput, dict, str]:
    d = {**cfg["profit"], **{k: v for k, v in p.items() if k in ProfitInput.__dataclass_fields__ and v not in (None, "")}}
    pi = ProfitInput.from_dict(d)
    r = compute(pi)
    return pi, r, describe(pi, r)


def run_full(cfg: dict, p: dict, steps: list[str], use_search: bool = True, progress=None, save: bool = True) -> dict:
    """按顺序执行所选步骤，上一步结果喂给下一步。progress(step_key, status) 用于回调界面。"""
    out: dict = {}
    market = strategy = listing_text = profit_text = ""
    errors: dict[str, str] = {}

    def note(step, status):
        if progress:
            progress(step, status)

    def guarded(step, fn):
        note(step, "running")
        try:
            res = fn()
            note(step, "done")
            return res
        except Exception as e:  # 单步失败不影响其它步骤
            errors[step] = str(e)
            note(step, "error")
            return None

    if "profit" in steps:
        res = guarded("profit", lambda: profit_for(cfg, p))
        if res:
            pi, r, profit_text = res
            out["profit"] = {"text": profit_text, "input": asdict(pi), "result": r}
    if "market" in steps:
        res = guarded("market", lambda: run_market(cfg, p, use_search))
        if res:
            out["market"] = res
            market = res["text"]
    if "strategy" in steps:
        res = guarded("strategy", lambda: run_strategy(cfg, p, market, profit_text))
        if res:
            out["strategy"] = {"text": res}
            strategy = res
    if "listing" in steps:
        res = guarded("listing", lambda: run_listing(cfg, p, strategy))
        if res:
            out["listing"] = res
            listing_text = res["text"]
    if "image" in steps:
        res = guarded("image", lambda: run_image_prompts(cfg, p, listing_text))
        if res:
            out["image"] = {"text": res}
    if "video" in steps:
        res = guarded("video", lambda: run_video(cfg, p, listing_text))
        if res:
            out["video"] = {"text": res}

    out["errors"] = errors
    if save:
        for k, v in out.items():
            if k != "errors" and isinstance(v, dict) and v.get("text"):
                storage.save_draft(STEP_LABELS.get(k, k), title_of(p), p, v["text"])
    return out


def bundle_markdown(p: dict, out: dict) -> str:
    parts = [f"# {p.get('name', '商品')} — Temu 美国站运营方案\n"]
    for k, label in STEP_LABELS.items():
        if k in out and out[k].get("text"):
            parts.append(f"\n---\n\n# {label}\n\n{out[k]['text']}\n")
            srcs = out[k].get("sources")
            if srcs:
                parts.append("\n**资料来源**\n" + "\n".join(f"{i+1}. [{s['title']}]({s['url']})" for i, s in enumerate(srcs)) + "\n")
    if out.get("errors"):
        parts.append("\n---\n\n# 未完成的步骤\n" + "\n".join(f"- {STEP_LABELS.get(k, k)}：{v}" for k, v in out["errors"].items()))
    return "".join(parts)


BATCH_TEMPLATE_COLS = [
    "name", "category", "features", "audience", "cost_cny", "price_usd",
    "domestic_ship_cny", "first_leg_cny", "pack_cny", "commission_pct", "ad_pct", "notes",
]


def batch_template() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name": "Portable Mini Blender", "category": "Kitchen", "features": "USB-C rechargeable, 380ml, 6 blades, BPA-free",
                "audience": "上班族/健身人群", "cost_cny": 28, "price_usd": 12.99, "domestic_ship_cny": 2, "first_leg_cny": 9,
                "pack_cny": 1, "commission_pct": "", "ad_pct": 10, "notes": "",
            },
            {
                "name": "Silicone Kitchen Utensil Set", "category": "Kitchen", "features": "12pcs, heat resistant, non-stick safe",
                "audience": "家庭烹饪", "cost_cny": 35, "price_usd": 14.99, "domestic_ship_cny": 3, "first_leg_cny": 12,
                "pack_cny": 1, "commission_pct": "", "ad_pct": 10, "notes": "",
            },
        ],
        columns=BATCH_TEMPLATE_COLS,
    )


def run_batch(cfg: dict, df: pd.DataFrame, steps: list[str], use_search: bool, progress=None) -> tuple[pd.DataFrame, dict[str, str]]:
    """返回 (汇总表, {商品名: 完整Markdown})。"""
    rows, docs = [], {}
    total = len(df)
    for idx, (_, r) in enumerate(df.iterrows(), 1):
        p = {k: (None if (isinstance(v, float) and v != v) else v) for k, v in r.to_dict().items()}
        p = {k: v for k, v in p.items() if v not in (None, "")}
        name = str(p.get("name") or f"item{idx}")
        if progress:
            progress(idx, total, name)
        out = run_full(cfg, p, steps, use_search=use_search)
        docs[name] = bundle_markdown(p, out)
        row = {"name": name}
        if "profit" in out:
            res = out["profit"]["result"]
            row.update(
                单件利润USD=round(res["profit_usd"], 2),
                净利率pct=round(res["margin_pct"], 1),
                保本价USD=round(res["break_even_price_with_ads"], 2) if res["break_even_price_with_ads"] else None,
                保本ROAS=round(res["break_even_roas"], 2) if res["break_even_roas"] else None,
                建议售价USD=round(res["suggested_price"], 2) if res["suggested_price"] else None,
            )
        if "listing" in out:
            t = out["listing"]["check"]["titles"]
            row["主推标题"] = t[0] if t else ""
            row["文案校验"] = "通过" if out["listing"]["check"]["ok"] else "；".join(out["listing"]["check"]["issues"])
        for k in ("market", "strategy", "listing", "image", "video"):
            if k in out:
                row[STEP_LABELS[k]] = "已生成"
        if out.get("errors"):
            row["失败步骤"] = "；".join(f"{STEP_LABELS.get(k, k)}: {v[:60]}" for k, v in out["errors"].items())
        rows.append(row)
    return pd.DataFrame(rows), docs
