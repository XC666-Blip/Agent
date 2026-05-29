"""商品分析：爆款/长尾、动销率、毛利、购物篮关联。"""

from __future__ import annotations

from itertools import combinations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("商品分析报告")
    report.heading("🛒 商品分析", level=2)

    t = best_table_for(
        tables,
        required=["qty"],
        optional=["sku", "product_name", "amount", "category", "order_id", "cost", "price"],
    )
    if t is None:
        report.text("❌ 未找到包含销量字段的数据表。")
        return report

    df = t.df.copy()
    sm = t.schema
    qty = sm.col("qty")
    amt = sm.col("amount")
    sku = sm.col("sku")
    name = sm.col("product_name")
    df[qty] = pd.to_numeric(df[qty], errors="coerce").fillna(0)
    if amt:
        df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)

    key = sku or name
    if not key:
        report.text("❌ 缺少商品标识（SKU/名称），无法做商品维度分析。")
        return report

    # ---- 销量/销售额排行 ----
    agg_dict = {qty: "sum"}
    if amt:
        agg_dict[amt] = "sum"
    ranking = df.groupby(key).agg(agg_dict).sort_values(qty, ascending=False)

    report.kpi({
        "商品数(SKU)": f"{len(ranking):,}",
        "总销量": f"{df[qty].sum():,.0f}",
        "动销商品数": f"{(ranking[qty] > 0).sum():,}",
        "动销率": f"{(ranking[qty] > 0).mean() * 100:.1f}%",
    })

    report.heading("🔥 爆款商品 Top15（按销量）", level=3)
    report.table(ranking.head(15).reset_index())

    fig, ax = plt.subplots(figsize=(8, 4))
    ranking[qty].head(10).plot(kind="barh", ax=ax, color="#CCB974")
    ax.set_title("销量 Top10 商品")
    ax.invert_yaxis()
    report.figure(fig, "销量 Top10 商品")

    # ---- 长尾（销量极低）----
    tail = ranking[ranking[qty] <= ranking[qty].quantile(0.2)]
    report.heading("🐢 长尾/滞销商品", level=3)
    report.text(f"销量处于后 20% 的商品共 **{len(tail)}** 个，建议评估是否优化或汰换。")
    report.table(tail.tail(15).reset_index())

    # ---- 毛利分析 ----
    cost = sm.col("cost")
    price = sm.col("price")
    if amt and cost:
        df["_成本额"] = pd.to_numeric(df[cost], errors="coerce").fillna(0) * df[qty]
        gp = df.groupby(key).agg(销售额=(amt, "sum"), 成本额=("_成本额", "sum"))
        gp["毛利"] = (gp["销售额"] - gp["成本额"]).round(0)
        gp["毛利率%"] = (gp["毛利"] / gp["销售额"].replace(0, pd.NA) * 100).round(1)
        report.heading("💵 商品毛利 Top15", level=3)
        report.table(gp.sort_values("毛利", ascending=False).head(15).reset_index())

    # ---- 购物篮关联 ----
    order_col = sm.col("order_id")
    if order_col:
        pairs = _market_basket(df, order_col, key, top_n=15)
        if pairs is not None and not pairs.empty:
            report.heading("🧺 购物篮关联（常一起购买）", level=3)
            report.text("以下商品组合在同一订单中频繁共同出现，可用于关联推荐/捆绑销售。")
            report.table(pairs)

    return report


def _market_basket(df, order_col, item_col, top_n=15) -> pd.DataFrame | None:
    """简单购物篮分析：统计同单共现的商品对频次。"""
    baskets = df.groupby(order_col)[item_col].apply(lambda s: sorted(set(s.dropna())))
    baskets = baskets[baskets.apply(len) >= 2]
    if baskets.empty:
        return None
    from collections import Counter

    counter: Counter = Counter()
    for items in baskets:
        for a, b in combinations(items, 2):
            counter[(a, b)] += 1
    if not counter:
        return None
    rows = [{"商品A": a, "商品B": b, "共同出现次数": c} for (a, b), c in counter.most_common(top_n)]
    return pd.DataFrame(rows)
