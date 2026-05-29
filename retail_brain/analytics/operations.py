"""运营分析：转化漏斗、GMV 拆解、客单价/连带率、流量转化。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("运营分析报告")
    report.heading("📈 运营分析", level=2)

    t = best_table_for(
        tables,
        required=["amount"],
        optional=["order_id", "qty", "customer_id", "visitors", "date"],
    )
    if t is None:
        report.text("❌ 未找到包含交易金额字段的数据表。")
        return report

    df = t.df.copy()
    sm = t.schema
    amt = sm.col("amount")
    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)

    order_col = sm.col("order_id")
    qty = sm.col("qty")
    cust = sm.col("customer_id")
    visitors = sm.col("visitors")

    gmv = df[amt].sum()
    n_orders = df[order_col].nunique() if order_col else len(df)

    # ---- GMV 拆解 ----
    report.heading("GMV 拆解", level=3)
    kpis = {"GMV": f"{gmv:,.0f}", "订单数": f"{n_orders:,}"}
    aov = gmv / n_orders if n_orders else 0
    kpis["客单价(AOV)"] = f"{aov:,.1f}"

    if cust:
        n_cust = df[cust].nunique()
        kpis["购买用户数"] = f"{n_cust:,}"
        kpis["人均消费"] = f"{gmv / n_cust:,.1f}" if n_cust else "—"
        kpis["人均订单数"] = f"{n_orders / n_cust:.2f}" if n_cust else "—"

    if qty and order_col:
        df[qty] = pd.to_numeric(df[qty], errors="coerce").fillna(0)
        upt = df[qty].sum() / n_orders if n_orders else 0
        kpis["连带率(件/单)"] = f"{upt:.2f}"

    report.kpi(kpis)
    report.text("> GMV = 购买用户数 × 人均订单数 × 客单价（如字段齐全）")

    # ---- 转化漏斗（访客→下单）----
    if visitors:
        total_visitors = pd.to_numeric(df[visitors], errors="coerce").fillna(0).sum()
        conv = n_orders / total_visitors * 100 if total_visitors else 0
        report.heading("转化漏斗", level=3)
        report.kpi({
            "访客数(UV)": f"{total_visitors:,.0f}",
            "下单数": f"{n_orders:,}",
            "下单转化率": f"{conv:.2f}%",
        })
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(["访客", "下单"], [total_visitors, n_orders], color=["#4C72B0", "#55A868"])
        ax.set_title("访客 → 下单 转化漏斗")
        report.figure(fig, "转化漏斗")

    # ---- 客单价分布 ----
    if order_col:
        order_amt = df.groupby(order_col)[amt].sum()
        report.heading("客单价分布", level=3)
        fig, ax = plt.subplots(figsize=(7, 4))
        order_amt[order_amt < order_amt.quantile(0.99)].plot(kind="hist", bins=30, ax=ax, color="#C44E52")
        ax.set_title("订单金额分布")
        ax.set_xlabel("订单金额")
        report.figure(fig, "订单金额分布")

    return report
