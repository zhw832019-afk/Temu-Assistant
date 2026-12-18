"""利润与保本价计算（通用模型，不绑定 Temu 的具体结算规则）。

单件利润 = 售价 × (1 − 佣金% − 退款损失% − 税费% − 广告%) − 固定成本(USD)
固定成本 = (采购 + 国内运费 + 头程 + 包装) ÷ 汇率 + 尾程 + 其它固定
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import pandas as pd


@dataclass
class ProfitInput:
    price_usd: float = 9.99
    cost_cny: float = 20.0
    domestic_ship_cny: float = 0.0
    first_leg_cny: float = 0.0
    pack_cny: float = 0.0
    last_mile_usd: float = 0.0
    other_fixed_usd: float = 0.0
    fx: float = 7.2
    commission_pct: float = 0.0
    refund_pct: float = 0.0
    ad_pct: float = 0.0
    tax_pct: float = 0.0
    target_margin_pct: float = 20.0

    @classmethod
    def from_dict(cls, d: dict) -> "ProfitInput":
        fields = cls.__dataclass_fields__
        return cls(**{k: float(v) for k, v in d.items() if k in fields and v is not None and v == v})


def fixed_cost_usd(i: ProfitInput) -> float:
    if i.fx <= 0:
        raise ValueError("汇率必须大于 0")
    cny = i.cost_cny + i.domestic_ship_cny + i.first_leg_cny + i.pack_cny
    return cny / i.fx + i.last_mile_usd + i.other_fixed_usd


def compute(i: ProfitInput) -> dict:
    fixed = fixed_cost_usd(i)
    var_no_ads = (i.commission_pct + i.refund_pct + i.tax_pct) / 100
    var_all = var_no_ads + i.ad_pct / 100
    P = i.price_usd
    profit = P * (1 - var_all) - fixed
    margin = profit / P if P else 0.0
    profit_before_ads = P * (1 - var_no_ads) - fixed

    def solve(rate: float, extra: float = 0.0) -> float | None:
        denom = 1 - rate - extra
        return fixed / denom if denom > 0 else None

    be_with_ads = solve(var_all)
    be_no_ads = solve(var_no_ads)
    target = i.target_margin_pct / 100
    suggest = solve(var_all, target)
    be_roas = P / profit_before_ads if profit_before_ads > 0 else None
    max_ad_pct = (profit_before_ads / P) if P else 0.0
    return {
        "fixed_cost_usd": fixed,
        "fixed_cost_cny": fixed * i.fx,
        "var_rate_pct": var_all * 100,
        "profit_usd": profit,
        "profit_cny": profit * i.fx,
        "margin_pct": margin * 100,
        "profit_before_ads_usd": profit_before_ads,
        "break_even_price_with_ads": be_with_ads,
        "break_even_price_no_ads": be_no_ads,
        "break_even_roas": be_roas,
        "max_ad_pct": max_ad_pct * 100,
        "suggested_price": suggest,
        "roi_pct": (profit / (i.cost_cny / i.fx) * 100) if i.cost_cny else 0.0,
    }


def sensitivity(i: ProfitInput, lo: float = 0.6, hi: float = 1.6, steps: int = 11) -> pd.DataFrame:
    rows = []
    for k in range(steps):
        factor = lo + (hi - lo) * k / (steps - 1)
        j = ProfitInput(**{**asdict(i), "price_usd": round(i.price_usd * factor, 2)})
        r = compute(j)
        rows.append({"售价(USD)": j.price_usd, "单件利润(USD)": round(r["profit_usd"], 2), "净利率(%)": round(r["margin_pct"], 1)})
    return pd.DataFrame(rows)


def describe(i: ProfitInput, r: dict) -> str:
    """给 AI / 文档使用的文字摘要。"""
    be = r["break_even_price_with_ads"]
    sg = r["suggested_price"]
    roas = r["break_even_roas"]
    return (
        f"售价 ${i.price_usd:.2f}；固定成本 ${r['fixed_cost_usd']:.2f}（约 ¥{r['fixed_cost_cny']:.1f}）；"
        f"按比例扣费合计 {r['var_rate_pct']:.1f}%；单件利润 ${r['profit_usd']:.2f}（净利率 {r['margin_pct']:.1f}%）；"
        f"保本价(含广告) {'$%.2f' % be if be else '无解'}；保本价(不含广告) "
        f"{'$%.2f' % r['break_even_price_no_ads'] if r['break_even_price_no_ads'] else '无解'}；"
        f"保本ROAS {'%.2f' % roas if roas else '无解(广告前已亏损)'}；"
        f"目标净利率 {i.target_margin_pct:.0f}% 的建议售价 {'$%.2f' % sg if sg else '无解'}。"
    )


def batch_compute(df: pd.DataFrame, defaults: dict) -> pd.DataFrame:
    """df 每行一个商品；缺失的列使用 defaults。返回附加利润列的新表。"""
    out = df.copy()
    cols = {k: [] for k in ("单件利润USD", "净利率%", "保本价USD", "保本ROAS", "建议售价USD")}
    for _, row in df.iterrows():
        d = {**defaults, **{k: v for k, v in row.to_dict().items() if k in ProfitInput.__dataclass_fields__ and v == v and v != ""}}
        try:
            i = ProfitInput.from_dict(d)
            r = compute(i)
            cols["单件利润USD"].append(round(r["profit_usd"], 2))
            cols["净利率%"].append(round(r["margin_pct"], 1))
            cols["保本价USD"].append(round(r["break_even_price_with_ads"], 2) if r["break_even_price_with_ads"] else None)
            cols["保本ROAS"].append(round(r["break_even_roas"], 2) if r["break_even_roas"] else None)
            cols["建议售价USD"].append(round(r["suggested_price"], 2) if r["suggested_price"] else None)
        except Exception:
            for k in cols:
                cols[k].append(None)
    for k, v in cols.items():
        out[k] = v
    return out
