"""Temu 美国站运营助手 —— Streamlit 界面。运行：streamlit run app.py"""
from __future__ import annotations

import hmac
import io
import os
import zipfile
from dataclasses import asdict

import pandas as pd
import requests
import streamlit as st
from PIL import Image

import config as C
import llm
import pipeline as pl
import storage
from profit import ProfitInput, compute, sensitivity

st.set_page_config(page_title="Temu 美国站运营助手", page_icon="🛒", layout="wide")

# 访问密码：设置环境变量 TEMU_TOOL_PASSWORD 后启用（公网分享时由 start_public.bat 设置）
_pw = os.environ.get("TEMU_TOOL_PASSWORD", "")
if _pw and not st.session_state.get("authed"):
    st.title("🔒 请输入访问密码")
    _entered = st.text_input("访问密码", type="password")
    if _entered:
        if hmac.compare_digest(_entered.encode(), _pw.encode()):
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("密码错误")
    st.stop()

PAGES = [
    "一键全流程",
    "市场分析",
    "产品策略",
    "商品标题及文案指令",
    "产品图片预览",
    "AI 作图指令",
    "视频脚本指令",
    "广告优化",
    "评论分析",
    "自动计算利润及保本价",
    "批量商品指令",
    "历史草稿保存",
    "⚙ 设置",
]

if "cfg" not in st.session_state:
    st.session_state.cfg = C.load_config()
cfg = st.session_state.cfg
if st.session_state.get("mock"):
    os.environ["TEMU_TOOL_MOCK"] = "1"
else:
    os.environ.pop("TEMU_TOOL_MOCK", None)


# ------------------------------------------------------------------ 通用组件
def product_form(page: str, with_money: bool = True, with_search_kw: bool = False) -> dict:
    """商品信息表单，跨页面共享（切换功能不用重复填写）。"""
    P = st.session_state.setdefault("product", {})
    c1, c2 = st.columns(2)
    P["name"] = c1.text_input("商品名称 / 核心关键词 *", P.get("name", ""), key=f"{page}_name", placeholder="例：portable mini blender")
    P["category"] = c2.text_input("类目", P.get("category", ""), key=f"{page}_cat", placeholder="例：Kitchen / Pet / Home")
    P["features"] = st.text_area("卖点 / 材质 / 尺寸 / 参数（越具体越好，AI 不会编造没提供的参数）", P.get("features", ""), key=f"{page}_feat", height=90)
    P["audience"] = st.text_input("目标人群 / 使用场景", P.get("audience", ""), key=f"{page}_aud")
    if with_money:
        m1, m2 = st.columns(2)
        P["cost_cny"] = m1.number_input("采购成本 (CNY)", 0.0, 100000.0, float(P.get("cost_cny") or cfg["profit"]["cost_cny"]), 0.5, key=f"{page}_cost")
        P["price_usd"] = m2.number_input("计划售价 (USD)", 0.0, 10000.0, float(P.get("price_usd") or cfg["profit"]["price_usd"]), 0.1, key=f"{page}_price")
    P["notes"] = st.text_input("补充说明（可选）", P.get("notes", ""), key=f"{page}_notes")
    if with_search_kw:
        P["search_kw"] = st.text_input("搜索关键词（英文，留空则用商品名称）", P.get("search_kw", ""), key=f"{page}_skw")
    return dict(P)


def need_name(p: dict) -> bool:
    if not p.get("name", "").strip():
        st.warning("请先填写商品名称 / 核心关键词。")
        return False
    return True


def show_text(text: str, key: str, filename: str = "result.md") -> None:
    st.markdown(text)
    c1, c2 = st.columns([1, 5])
    c1.download_button("下载 .md", text, file_name=filename, mime="text/markdown", key=f"dl_{key}")
    with st.expander("复制原文"):
        st.code(text, language="markdown", wrap_lines=True)


def show_sources(sources, warns) -> None:
    for w in warns or []:
        st.warning(w)
    if sources:
        with st.expander(f"联网资料来源（{len(sources)}）"):
            for i, s in enumerate(sources, 1):
                st.markdown(f"{i}. [{s['title'] or s['url']}]({s['url']})")
                st.caption(s["snippet"][:200])
    elif warns is not None and not warns:
        pass


def guard(fn, spinner: str = "AI 处理中，请稍候…"):
    try:
        with st.spinner(spinner):
            return fn()
    except (llm.LLMError, ValueError) as e:
        st.error(str(e))
    except Exception as e:  # noqa
        st.error(f"出错了：{e}")
    return None


def save(feature: str, p: dict, text: str) -> None:
    storage.save_draft(feature, pl.title_of(p), p, text)


def current_be_roas() -> float | None:
    r = st.session_state.get("last_profit")
    return r["break_even_roas"] if r else None


def profit_text_now(p: dict) -> str:
    try:
        return pl.profit_for(cfg, p)[2]
    except Exception:
        return ""


# ------------------------------------------------------------------ 侧边栏
with st.sidebar:
    st.markdown("### 🛒 Temu 美国站运营助手")
    st.caption("功能")
    page = st.radio("功能", PAGES, label_visibility="collapsed")
    ap = C.active_provider(cfg)
    st.divider()
    if st.session_state.get("mock"):
        st.info("演示模式：不调用 AI，仅返回占位文本")
    elif not ap["api_key"]:
        st.warning("还没配置 AI Key，请到「⚙ 设置」")
    else:
        st.caption(f"AI：{ap['name']} / {ap['model']}")
    st.caption(f"联网搜索：{C.SEARCH_ENGINES.get(cfg['search']['engine'], '')[:14]}")

st.title(page)


# ================================================================== 一键全流程
if page == "一键全流程":
    st.caption("填一次商品信息，自动串联：利润 → 市场分析（联网）→ 策略 → 文案 → 作图指令 → 视频脚本，结果自动存入历史草稿。")
    p = product_form("full", with_search_kw=True)
    steps = st.multiselect(
        "执行步骤", list(pl.STEP_LABELS), default=list(pl.STEP_LABELS), format_func=lambda k: pl.STEP_LABELS[k]
    )
    use_search = st.checkbox("联网搜索（市场分析用）", value=cfg["search"]["engine"] != "off")
    if st.button("🚀 开始全自动生成", type="primary"):
        if need_name(p):
            holders = {}
            with st.status("正在执行…", expanded=True) as status:
                for k in steps:
                    holders[k] = st.empty()
                    holders[k].write(f"⏳ 等待：{pl.STEP_LABELS[k]}")

                def prog(step, s):
                    icon = {"running": "🔄 进行中", "done": "✅ 完成", "error": "❌ 失败"}[s]
                    holders[step].write(f"{icon}：{pl.STEP_LABELS[step]}")

                out = pl.run_full(cfg, p, steps, use_search, progress=prog)
                status.update(label="全部完成" if not out["errors"] else "完成（部分步骤失败）", state="complete")
            st.session_state["full_out"] = (p, out)
    if "full_out" in st.session_state:
        p, out = st.session_state["full_out"]
        for k, v in out["errors"].items():
            st.error(f"{pl.STEP_LABELS.get(k, k)} 失败：{v}")
        for k, label in pl.STEP_LABELS.items():
            if k in out:
                with st.expander(label, expanded=(k == "listing")):
                    if k == "listing":
                        chk = out[k]["check"]
                        (st.success if chk["ok"] else st.warning)("文案校验通过" if chk["ok"] else "；".join(chk["issues"]))
                    if k == "market":
                        show_sources(out[k]["sources"], out[k]["warnings"])
                    show_text(out[k]["text"], f"full_{k}", f"{k}.md")
        md = pl.bundle_markdown(p, out)
        st.download_button("⬇ 下载完整方案 (.md)", md, file_name=f"{pl.title_of(p) or 'plan'}_temu.md", mime="text/markdown")

# ================================================================== 市场分析
elif page == "市场分析":
    st.caption("联网搜索 + AI 分析：需求、价格带、竞争、痛点、风险。注意：搜索引擎看不到 Temu 后台数据，结论请与卖家中心数据交叉验证。")
    p = product_form("market", with_money=False, with_search_kw=True)
    use_search = st.checkbox("联网搜索", value=cfg["search"]["engine"] != "off")
    if st.button("开始分析", type="primary") and need_name(p):
        res = guard(lambda: pl.run_market(cfg, p, use_search))
        if res:
            save("市场分析", p, res["text"])
            st.session_state["res_market"] = res
    if "res_market" in st.session_state:
        r = st.session_state["res_market"]
        show_sources(r["sources"], r["warnings"])
        show_text(r["text"], "market", "market.md")

# ================================================================== 产品策略
elif page == "产品策略":
    p = product_form("strategy")
    use_hist = st.checkbox("引用该商品最近一次的「市场分析」结果", value=True)
    if st.button("生成策略", type="primary") and need_name(p):
        market = ""
        if use_hist:
            d = storage.latest("市场分析", pl.title_of(p))
            market = d["output"] if d else ""
            if not d:
                st.info("没有找到该商品的历史市场分析，将仅基于商品信息。")
        res = guard(lambda: pl.run_strategy(cfg, p, market, profit_text_now(p)))
        if res:
            save("产品策略", p, res)
            st.session_state["res_strategy"] = res
    if "res_strategy" in st.session_state:
        show_text(st.session_state["res_strategy"], "strategy", "strategy.md")

# ================================================================== 标题及文案
elif page == "商品标题及文案指令":
    st.caption(f"输出英文 Listing（3 个标题 + 五点 + 描述 + 关键词 + 属性），并本地校验标题长度（上限 {cfg['listing']['title_max']}）和敏感词。")
    p = product_form("listing", with_money=False)
    use_hist = st.checkbox("引用该商品最近一次的「产品策略」", value=True)
    if st.button("生成文案", type="primary") and need_name(p):
        strat = ""
        if use_hist:
            d = storage.latest("产品策略", pl.title_of(p))
            strat = d["output"] if d else ""
        res = guard(lambda: pl.run_listing(cfg, p, strat))
        if res:
            save("标题及文案", p, res["text"])
            st.session_state["res_listing"] = res
    if "res_listing" in st.session_state:
        r = st.session_state["res_listing"]
        chk = r["check"]
        (st.success if chk["ok"] else st.warning)("本地校验通过" if chk["ok"] else "；".join(chk["issues"]))
        if chk["titles"]:
            st.dataframe(pd.DataFrame({"标题": chk["titles"], "字符数": [len(t) for t in chk["titles"]]}), hide_index=True, use_container_width=True)
        show_text(r["text"], "listing", "listing.md")

# ================================================================== 图片预览
elif page == "产品图片预览":
    st.caption("上传或粘贴图片链接，批量预览并检查分辨率、比例、文件大小、白底。可选让 AI 看图点评（需所选模型支持图片）。规格阈值可在「设置」里改，最终以 Temu 卖家中心要求为准。")
    files = st.file_uploader("上传图片（可多选）", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True)
    urls = st.text_area("或粘贴图片链接（每行一个）", height=80)
    imgs: list[tuple[str, bytes]] = [(f.name, f.getvalue()) for f in files or []]
    for u in [x.strip() for x in urls.splitlines() if x.strip()]:
        try:
            r = requests.get(u, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            imgs.append((u.split("/")[-1][:40] or "url_image", r.content))
        except Exception as e:
            st.warning(f"下载失败：{u}（{str(e)[:80]}）")
    if imgs:
        rows = [pl.check_image(b, n, cfg["image_rules"]) for n, b in imgs]
        cols = st.columns(4)
        for i, ((n, b), info) in enumerate(zip(imgs, rows)):
            with cols[i % 4]:
                st.image(b, caption=f"{n}\n{info.get('width','?')}×{info.get('height','?')} · {info['size_mb']}MB", use_container_width=True)
                for pr in info["problems"]:
                    st.error(pr, icon="⚠️")
                for tp in info["tips"]:
                    st.caption("💡 " + tp)
        st.dataframe(
            pd.DataFrame([{"文件": r["name"], "宽": r.get("width"), "高": r.get("height"), "MB": r["size_mb"], "白底": r.get("white_bg"), "问题": "；".join(r["problems"]) or "无"} for r in rows]),
            hide_index=True, use_container_width=True,
        )
        st.divider()
        p = product_form("imgrev", with_money=False)
        if st.button("让 AI 看图点评") and need_name(p):
            small = []
            for _, b in imgs[:6]:
                im = Image.open(io.BytesIO(b)).convert("RGB")
                im.thumbnail((1024, 1024))
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=85)
                small.append(buf.getvalue())
            res = guard(lambda: pl.ask(cfg, __import__("prompts").image_review(p), images=small))
            if res:
                save("图片点评", p, res)
                st.session_state["res_imgrev"] = res
        if "res_imgrev" in st.session_state:
            show_text(st.session_state["res_imgrev"], "imgrev", "image_review.md")

# ================================================================== 作图指令
elif page == "AI 作图指令":
    st.caption("生成 8 张图的英文 Prompt（主图/场景/信息图/细节/尺寸/套装/步骤），可直接粘贴到 Midjourney、GPT-Image、即梦、SD 等。")
    p = product_form("img", with_money=False)
    c1, c2 = st.columns(2)
    style = c1.text_input("风格偏好", "真实自然、明亮、美国家居风")
    tools = c2.text_input("目标作图工具", "Midjourney / GPT-Image / 即梦 / Stable Diffusion")
    use_hist = st.checkbox("引用该商品最近一次的「标题及文案」", value=True)
    if st.button("生成作图指令", type="primary") and need_name(p):
        d = storage.latest("标题及文案", pl.title_of(p)) if use_hist else None
        res = guard(lambda: pl.run_image_prompts(cfg, p, d["output"] if d else "", style, tools))
        if res:
            save("AI 作图指令", p, res)
            st.session_state["res_img"] = res
    if "res_img" in st.session_state:
        show_text(st.session_state["res_img"], "img", "image_prompts.md")

# ================================================================== 视频脚本
elif page == "视频脚本指令":
    p = product_form("video", with_money=False)
    c1, c2 = st.columns(2)
    secs = c1.select_slider("时长（秒）", [15, 20, 30, 45, 60], value=30)
    plat = c2.text_input("发布平台", "TikTok / Temu 商品视频")
    use_hist = st.checkbox("引用该商品最近一次的「标题及文案」", value=True)
    if st.button("生成视频脚本", type="primary") and need_name(p):
        d = storage.latest("标题及文案", pl.title_of(p)) if use_hist else None
        res = guard(lambda: pl.run_video(cfg, p, d["output"] if d else "", secs, plat))
        if res:
            save("视频脚本", p, res)
            st.session_state["res_video"] = res
    if "res_video" in st.session_state:
        show_text(st.session_state["res_video"], "video", "video_script.md")

# ================================================================== 广告优化
elif page == "广告优化":
    st.caption("上传广告报表（CSV/Excel）或手动录入。自动算 ROAS / ACOS / CTR / CVR / CPC，并与保本 ROAS 对比给出判定，再由 AI 给出调整方案。")
    be = st.number_input("保本 ROAS（可到「自动计算利润及保本价」页算出，会自动带入）", 0.0, 100.0, float(current_be_roas() or 0.0), 0.1)
    be_val = be or None
    up = st.file_uploader("广告报表", type=["csv", "xlsx"])
    sample = pd.DataFrame({"name": ["campaign A", "campaign B", "campaign C"], "spend": [50.0, 30.0, 12.0], "sales": [210.0, 45.0, 0.0], "orders": [21, 5, 0], "clicks": [400, 260, 80], "impressions": [20000, 15000, 6000]})
    if up:
        df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
    else:
        st.caption("没有文件时可直接编辑下表（列名支持中英文：花费/销售额/订单/点击/曝光）")
        df = st.data_editor(sample, num_rows="dynamic", use_container_width=True)
    min_clicks = st.slider("样本量门槛：点击数低于此值且无成交 → 数据不足", 10, 200, 30)
    p = product_form("ads", with_money=False)
    if st.button("分析并优化", type="primary"):
        try:
            d = pl.analyze_ads(df, be_val, min_clicks)
            st.session_state["ads_table"] = d
            st.session_state["ads_text"] = guard(lambda: pl.run_ads(cfg, p, d, be_val))
            if st.session_state["ads_text"]:
                save("广告优化", p or {"name": "广告"}, st.session_state["ads_text"])
        except ValueError as e:
            st.error(str(e))
    if "ads_table" in st.session_state:
        d = st.session_state["ads_table"]
        st.markdown("**规则判定（本地计算，不依赖 AI）**")
        st.dataframe(d, hide_index=True, use_container_width=True)
        st.caption(pl.ads_summary(d, be_val))
    if st.session_state.get("ads_text"):
        show_text(st.session_state["ads_text"], "ads", "ad_optimization.md")

# ================================================================== 评论分析
elif page == "评论分析":
    st.caption("粘贴 / 上传评论（CSV、Excel、TXT）。没有评论数据时可勾选联网搜索，由工具搜集公开评价资料（准确度有限）。")
    p = product_form("rev", with_money=False)
    txt = st.text_area("粘贴评论（每条一行）", height=160)
    up = st.file_uploader("或上传评论文件", type=["csv", "xlsx", "txt"])
    reviews = txt
    if up:
        if up.name.endswith(".txt"):
            reviews += "\n" + up.getvalue().decode("utf-8", "ignore")
        else:
            df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
            pick = next((c for c in df.columns if str(c).strip().lower() in ("review", "reviews", "content", "text", "comment", "评论", "内容", "评价")), None)
            pick = st.selectbox("评论所在列", list(df.columns), index=list(df.columns).index(pick) if pick else 0)
            reviews += "\n" + "\n".join(f"- {x}" for x in df[pick].dropna().astype(str).tolist())
            rc = next((c for c in df.columns if str(c).strip().lower() in ("rating", "stars", "star", "评分", "星级")), None)
            if rc is not None:
                vc = pd.to_numeric(df[rc], errors="coerce").dropna().round().astype(int).value_counts().sort_index()
                st.bar_chart(vc)
                reviews = f"（评分分布：{dict(vc)}，均分 {pd.to_numeric(df[rc], errors='coerce').mean():.2f}）\n" + reviews
    n = len([x for x in reviews.splitlines() if x.strip()])
    st.caption(f"当前评论条数：{n}")
    use_search = st.checkbox("没有评论时联网搜索公开评价", value=False)
    if st.button("开始分析", type="primary") and need_name(p):
        res = guard(lambda: pl.run_reviews(cfg, p, reviews, use_search))
        if res:
            save("评论分析", p, res["text"])
            st.session_state["res_rev"] = res
    if "res_rev" in st.session_state:
        r = st.session_state["res_rev"]
        show_sources(r["sources"], r["warnings"])
        show_text(r["text"], "rev", "review_analysis.md")

# ================================================================== 利润
elif page == "自动计算利润及保本价":
    st.caption("通用成本模型：不绑定 Temu 具体结算规则（半托管/全托管/本地仓费用不同），请把你实际的扣费折算填入各项。所有数值改动后自动重算。")
    d0 = {**cfg["profit"], **{k: v for k, v in st.session_state.get("product", {}).items() if k in ("cost_cny", "price_usd") and v}}
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**售价与汇率**")
        price = st.number_input("售价 (USD)", 0.01, 10000.0, float(d0["price_usd"]), 0.1)
        fx = st.number_input("汇率 (CNY/USD)", 1.0, 20.0, float(d0["fx"]), 0.01)
        target = st.number_input("目标净利率 (%)", 0.0, 90.0, float(d0["target_margin_pct"]), 1.0)
    with c2:
        st.markdown("**固定成本**")
        cost = st.number_input("采购价 (CNY)", 0.0, 100000.0, float(d0["cost_cny"]), 0.5)
        dom = st.number_input("国内段运费/备货 (CNY)", 0.0, 10000.0, float(d0["domestic_ship_cny"]), 0.5)
        first = st.number_input("头程/国际运费 (CNY)", 0.0, 10000.0, float(d0["first_leg_cny"]), 0.5)
        pack = st.number_input("包装/贴标/质检 (CNY)", 0.0, 10000.0, float(d0["pack_cny"]), 0.5)
        last = st.number_input("尾程/本地配送 (USD)", 0.0, 1000.0, float(d0["last_mile_usd"]), 0.1)
        other = st.number_input("其它固定费用 (USD，仓储/处理等)", 0.0, 1000.0, float(d0["other_fixed_usd"]), 0.1)
    with c3:
        st.markdown("**按售价比例扣除**")
        comm = st.number_input("平台佣金/扣点 (%)", 0.0, 90.0, float(d0["commission_pct"]), 0.5)
        refund = st.number_input("退款/售后损失 (%)", 0.0, 90.0, float(d0["refund_pct"]), 0.5)
        ad = st.number_input("广告费占比 (%)", 0.0, 90.0, float(d0["ad_pct"]), 0.5)
        tax = st.number_input("税费/其它 (%)", 0.0, 90.0, float(d0["tax_pct"]), 0.5)
    pi = ProfitInput(price, cost, dom, first, pack, last, other, fx, comm, refund, ad, tax, target)
    r = compute(pi)
    st.session_state["last_profit"] = r
    m = st.columns(4)
    m[0].metric("单件利润", f"${r['profit_usd']:.2f}", f"≈ ¥{r['profit_cny']:.1f}")
    m[1].metric("净利率", f"{r['margin_pct']:.1f}%")
    m[2].metric("保本价（含广告）", f"${r['break_even_price_with_ads']:.2f}" if r["break_even_price_with_ads"] else "无解")
    m[3].metric(f"目标{target:.0f}%利润的建议售价", f"${r['suggested_price']:.2f}" if r["suggested_price"] else "无解")
    m = st.columns(4)
    m[0].metric("保本价（不含广告）", f"${r['break_even_price_no_ads']:.2f}" if r["break_even_price_no_ads"] else "无解")
    m[1].metric("保本 ROAS", f"{r['break_even_roas']:.2f}" if r["break_even_roas"] else "广告前已亏损")
    m[2].metric("可承受最高广告占比", f"{r['max_ad_pct']:.1f}%")
    m[3].metric("固定成本合计", f"${r['fixed_cost_usd']:.2f}", f"≈ ¥{r['fixed_cost_cny']:.1f}")
    if r["profit_usd"] < 0:
        st.error("当前定价每单亏损，请提价、降成本或压缩广告。")
    sens = sensitivity(pi)
    st.markdown("**售价敏感性**")
    st.line_chart(sens.set_index("售价(USD)")["单件利润(USD)"])
    st.dataframe(sens, hide_index=True, use_container_width=True)
    b1, b2 = st.columns(2)
    if b1.button("设为默认成本参数"):
        cfg["profit"] = {**asdict(pi)}
        C.save_config(cfg)
        st.success("已保存为默认值")
    if b2.button("保存本次测算到历史"):
        from profit import describe
        storage.save_draft("利润测算", pl.title_of(st.session_state.get("product", {})) or "利润测算", asdict(pi), describe(pi, r))
        st.success("已保存")

# ================================================================== 批量
elif page == "批量商品指令":
    st.caption("上传商品表，一次性为每个商品自动跑：利润 → 市场分析 → 策略 → 文案 → 作图指令 → 视频脚本，并导出汇总 Excel + 每个商品的完整方案(zip)。")
    tpl = pl.batch_template()
    buf = io.BytesIO()
    tpl.to_excel(buf, index=False)
    st.download_button("下载模板 (.xlsx)", buf.getvalue(), file_name="batch_template.xlsx")
    up = st.file_uploader("上传商品表 (.xlsx / .csv)", type=["xlsx", "csv"])
    if up:
        df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        if "name" not in df.columns:
            st.error("缺少必填列 name（商品名称），请参考模板。")
        else:
            st.dataframe(df, hide_index=True, use_container_width=True)
            steps = st.multiselect("每个商品执行的步骤", list(pl.STEP_LABELS), default=["profit", "listing", "image", "video"], format_func=lambda k: pl.STEP_LABELS[k])
            use_search = st.checkbox("市场分析时联网搜索", value=False)
            est = len(df) * max(1, len([s for s in steps if s != "profit"]))
            st.caption(f"预计 AI 调用约 {est} 次，请留意 API 费用；商品多时建议先用 2–3 行试跑。")
            if st.button("开始批量生成", type="primary"):
                bar = st.progress(0.0, text="准备中…")

                def prog(i, total, name):
                    bar.progress((i - 1) / total, text=f"({i}/{total}) 正在处理：{name}")

                try:
                    summary, docs = pl.run_batch(cfg, df, steps, use_search, prog)
                    bar.progress(1.0, text="完成")
                    st.session_state["batch"] = (summary, docs)
                except Exception as e:
                    st.error(f"批量处理出错：{e}")
    if "batch" in st.session_state:
        summary, docs = st.session_state["batch"]
        st.dataframe(summary, hide_index=True, use_container_width=True)
        xb = io.BytesIO()
        summary.to_excel(xb, index=False)
        zb = io.BytesIO()
        with zipfile.ZipFile(zb, "w", zipfile.ZIP_DEFLATED) as z:
            for n, t in docs.items():
                safe = "".join(ch if ch.isalnum() or ch in " ._-" else "_" for ch in n)[:60]
                z.writestr(f"{safe}.md", t)
        d1, d2 = st.columns(2)
        d1.download_button("⬇ 汇总表 (.xlsx)", xb.getvalue(), file_name="batch_summary.xlsx")
        d2.download_button("⬇ 全部方案 (.zip)", zb.getvalue(), file_name="batch_plans.zip")

# ================================================================== 历史
elif page == "历史草稿保存":
    st.caption("所有生成结果自动保存在本机 data/drafts.db。")
    c1, c2 = st.columns([1, 2])
    feats = ["(全部)"] + sorted({d["feature"] for d in storage.list_drafts(limit=1000)})
    f = c1.selectbox("功能", feats)
    kw = c2.text_input("搜索标题/内容")
    items = storage.list_drafts(None if f == "(全部)" else f, kw)
    if not items:
        st.info("暂无草稿。")
    else:
        st.dataframe(pd.DataFrame(items).rename(columns={"id": "ID", "created": "时间", "feature": "功能", "title": "商品"}), hide_index=True, use_container_width=True)
        sel = st.selectbox("查看草稿", [i["id"] for i in items], format_func=lambda i: next(f"#{x['id']} {x['created']} {x['feature']} · {x['title']}" for x in items if x["id"] == i))
        d = storage.get_draft(sel)
        if d:
            show_text(d["output"], f"h{sel}", f"draft_{sel}.md")
            with st.expander("当时的输入"):
                st.json(d["inputs"])
            if st.button("🗑 删除此草稿"):
                storage.delete_draft(sel)
                st.rerun()

# ================================================================== 设置
elif page == "⚙ 设置":
    st.subheader("AI 服务商")
    names = list(C.PROVIDERS)
    cfg["provider"] = st.selectbox("使用的 AI", names, index=names.index(cfg["provider"]) if cfg["provider"] in names else 0)
    pv = cfg["providers"].setdefault(cfg["provider"], {})
    meta = C.PROVIDERS[cfg["provider"]]
    pv["api_key"] = st.text_input("API Key", pv.get("api_key", ""), type="password")
    pv["base_url"] = st.text_input("Base URL（国内访问 OpenAI/Claude 可填中转地址）", pv.get("base_url") or meta["base_url"])
    pv["model"] = st.text_input("模型名（豆包填接入点 ID）", pv.get("model") or meta["model"])
    c1, c2 = st.columns(2)
    cfg["temperature"] = c1.slider("创意程度 temperature", 0.0, 1.5, float(cfg["temperature"]), 0.1)
    cfg["max_tokens"] = c2.number_input("单次最大输出 tokens", 500, 32000, int(cfg["max_tokens"]), 500)
    if st.button("测试连接"):
        C.save_config(cfg)
        res = guard(lambda: llm.test_connection(C.active_provider(cfg)), "测试中…")
        if res is not None:
            st.success(f"连接成功，模型回复：{res[:50]}")

    st.subheader("联网搜索")
    sc = cfg["search"]
    keys = list(C.SEARCH_ENGINES)
    sc["engine"] = st.selectbox("搜索引擎", keys, index=keys.index(sc["engine"]) if sc["engine"] in keys else 0, format_func=lambda k: C.SEARCH_ENGINES[k])
    if sc["engine"] == "tavily":
        sc["tavily_key"] = st.text_input("Tavily Key", sc.get("tavily_key", ""), type="password")
    if sc["engine"] == "serper":
        sc["serper_key"] = st.text_input("Serper Key", sc.get("serper_key", ""), type="password")
    sc["max_results"] = st.slider("每个查询返回条数", 3, 10, int(sc["max_results"]))
    if st.button("测试搜索"):
        import search as S

        res, w = S.search("portable blender", sc)
        st.warning(w) if w else st.success(f"搜到 {len(res)} 条：{res[0]['title'] if res else ''}")

    st.subheader("文案与图片规则（以 Temu 卖家中心最新要求为准）")
    lc = cfg["listing"]
    lc["title_max"] = st.number_input("标题最大字符数", 50, 500, int(lc["title_max"]), 10)
    bw = st.text_area("敏感词/禁用词（逗号分隔）", ", ".join(lc["banned_words"]))
    lc["banned_words"] = [x.strip() for x in bw.replace("\n", ",").split(",") if x.strip()]
    ir = cfg["image_rules"]
    i1, i2, i3 = st.columns(3)
    ir["min_px"] = i1.number_input("图片最小短边(px)", 100, 5000, int(ir["min_px"]), 50)
    ir["recommend_px"] = i2.number_input("推荐短边(px)", 100, 6000, int(ir["recommend_px"]), 50)
    ir["max_mb"] = i3.number_input("单图最大 MB", 0.5, 50.0, float(ir["max_mb"]), 0.5)

    st.subheader("其它")
    st.session_state["mock"] = st.checkbox("演示模式（不调用 AI，用于试界面）", value=st.session_state.get("mock", False))
    if st.button("💾 保存设置", type="primary"):
        C.save_config(cfg)
        st.success("已保存到 config.json（Key 明文存于本机，请勿把该文件发给别人）")
