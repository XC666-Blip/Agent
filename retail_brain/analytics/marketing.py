"""营销分析：活动效果、优惠券核销、折扣 ROI。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("营销分析报告")
    report.heading("🎯 营销分析", level=2)

    t = best_table_for(
        tables,
        required=["amount"],
        optional=["campaign", "coupon", "discount", "order_id", "qty"],
    )
    if t is None:
        report.text("❌ 未找到包含金额字段的数据表。")
        return report

    df = t.df.copy()
    sm = t.schema
    amt = sm.col("amount")
    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)

    campaign = sm.col("campaign")
    coupon = sm.col("coupon")
    discount = sm.col("discount")
    order_col = sm.col("order_id")

    did_something = False

    # ---- 活动效果 ----
    if campaign:
        did_something = True
        report.heading("活动效果对比", level=3)
        grp = df.groupby(campaign)
        sales = grp[amt].sum().sort_values(ascending=False)
        tbl = pd.DataFrame({"活动": sales.index, "销售额": sales.values.round(0)})
        if order_col:
            tbl["订单数"] = grp[order_col].nunique().reindex(sales.index).values
            tbl["客单价"] = (sales / grp[order_col].nunique().reindex(sales.index)).round(1).values
        report.table(tbl)

        fig, ax = plt.subplots(figsize=(7, 4))
        sales.head(10).plot(kind="bar", ax=ax, color="#DD8452")
        ax.set_title("各活动销售额")
        plt.xticks(rotation=25)
        report.figure(fig, "各活动销售额")

    # ---- 优惠券核销 ----
    if coupon:
        did_something = True
        report.heading("优惠券分析", level=3)
        used = df[df[coupon].notna() & (df[coupon].astype(str).str.strip() != "")]
        rate = len(used) / len(df) * 100 if len(df) else 0
        report.kpi({
            "使用优惠券订单数": f"{len(used):,}",
            "优惠券使用率": f"{rate:.1f}%",
            "用券订单客单价": f"{used[amt].mean():,.1f}" if len(used) else "—",
            "未用券订单客单价": f"{df[~df.index.isin(used.index)][amt].mean():,.1f}",
        })

    # ---- 折扣 ROI ----
    if discount:
        did_something = True
        df[discount] = pd.to_numeric(df[discount], errors="coerce").fillna(0)
        total_disc = df[discount].sum()
        total_sales = df[amt].sum()
        report.heading("折扣力度分析", level=3)
        report.kpi({
            "总优惠金额": f"{total_disc:,.0f}",
            "总销售额": f"{total_sales:,.0f}",
            "整体折扣率": f"{total_disc / (total_sales + total_disc) * 100:.1f}%" if (total_sales + total_disc) else "—",
        })

    if not did_something:
        report.text("ℹ️ 数据中未识别到活动/优惠券/折扣字段，无法进行营销分析。")
    return report
