"""渠道/门店/区域分析：对比、排名、区域贡献。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("渠道分析报告")
    report.heading("🏪 渠道 / 门店 / 区域分析", level=2)

    t = best_table_for(
        tables,
        required=["amount"],
        optional=["channel", "store", "region", "qty", "order_id"],
    )
    if t is None:
        report.text("❌ 未找到包含金额字段的数据表。")
        return report

    df = t.df.copy()
    sm = t.schema
    amt = sm.col("amount")
    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)
    order_col = sm.col("order_id")

    dims = [("渠道", sm.col("channel")), ("门店", sm.col("store")), ("区域", sm.col("region"))]
    available = [(n, c) for n, c in dims if c]
    if not available:
        report.text("❌ 未识别到渠道/门店/区域维度字段。")
        return report

    for dim_name, dim_col in available:
        report.heading(f"{dim_name}维度分析", level=3)
        grp = df.groupby(dim_col)
        sales = grp[amt].sum().sort_values(ascending=False)
        contrib = (sales / sales.sum() * 100).round(1)

        tbl = pd.DataFrame({dim_name: sales.index, "销售额": sales.values.round(0), "占比%": contrib.values})
        if order_col:
            orders = grp[order_col].nunique()
            tbl["订单数"] = orders.reindex(sales.index).values
            tbl["客单价"] = (sales / orders.reindex(sales.index)).round(1).values
        report.table(tbl.head(20))

        fig, ax = plt.subplots(figsize=(7, 4))
        sales.head(10).plot(kind="bar", ax=ax, color="#64B5CD")
        ax.set_title(f"{dim_name}销售额排名")
        ax.set_ylabel("销售额")
        plt.xticks(rotation=25)
        report.figure(fig, f"{dim_name}销售额排名")

    return report
