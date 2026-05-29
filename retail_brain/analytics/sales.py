"""销售分析：趋势、同环比、品类/渠道贡献、价格带、客单价。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("销售分析报告")
    report.heading("💰 销售分析", level=2)

    t = best_table_for(
        tables,
        required=["amount"],
        optional=["date", "qty", "category", "channel", "order_id", "store"],
    )
    if t is None:
        report.text("❌ 未找到包含销售金额字段的数据表。")
        return report

    df = t.df.copy()
    sm = t.schema
    amt = sm.col("amount")
    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)

    qty = sm.col("qty")
    if qty:
        df[qty] = pd.to_numeric(df[qty], errors="coerce").fillna(0)

    # ---- 总览 KPI ----
    total_gmv = df[amt].sum()
    n_orders = df[sm.col("order_id")].nunique() if sm.col("order_id") else len(df)
    kpis = {
        "总销售额(GMV)": f"{total_gmv:,.0f}",
        "订单数": f"{n_orders:,}",
        "客单价": f"{total_gmv / n_orders:,.1f}" if n_orders else "—",
    }
    if qty:
        total_qty = df[qty].sum()
        kpis["总销量"] = f"{total_qty:,.0f}"
        kpis["件单价"] = f"{total_gmv / total_qty:,.1f}" if total_qty else "—"
    report.kpi(kpis)

    # ---- 销售趋势 ----
    date_col = sm.col("date")
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        ts = df.dropna(subset=[date_col]).set_index(date_col)[amt]
        if not ts.empty:
            daily = ts.resample("D").sum()
            report.heading("销售趋势", level=3)
            fig, ax = plt.subplots(figsize=(9, 4))
            daily.plot(ax=ax, color="#C44E52")
            ax.set_title("每日销售额趋势")
            ax.set_ylabel("销售额")
            report.figure(fig, "每日销售额趋势")

            # 月度同环比
            monthly = ts.resample("ME").sum()
            if len(monthly) >= 2:
                mom = monthly.pct_change().mul(100).round(1)
                mtbl = pd.DataFrame({
                    "月份": monthly.index.strftime("%Y-%m"),
                    "销售额": monthly.values.round(0),
                    "环比%": mom.values,
                })
                report.heading("月度销售与环比", level=3)
                report.table(mtbl)

    # ---- 品类贡献 ----
    cat = sm.col("category")
    if cat:
        report.heading("品类销售贡献", level=3)
        by_cat = df.groupby(cat)[amt].sum().sort_values(ascending=False)
        contrib = (by_cat / by_cat.sum() * 100).round(1)
        ctbl = pd.DataFrame({"品类": by_cat.index, "销售额": by_cat.values.round(0), "占比%": contrib.values})
        report.table(ctbl)
        fig, ax = plt.subplots(figsize=(7, 4))
        by_cat.head(10).plot(kind="barh", ax=ax, color="#55A868")
        ax.set_title("品类销售额 Top10")
        ax.invert_yaxis()
        report.figure(fig, "品类销售额排名")

    # ---- 渠道/门店贡献 ----
    for dim_name, dim_col in [("渠道", sm.col("channel")), ("门店", sm.col("store"))]:
        if dim_col:
            report.heading(f"{dim_name}销售贡献", level=3)
            by_dim = df.groupby(dim_col)[amt].sum().sort_values(ascending=False)
            dtbl = pd.DataFrame({dim_name: by_dim.index, "销售额": by_dim.values.round(0)})
            report.table(dtbl.head(15))

    return report
