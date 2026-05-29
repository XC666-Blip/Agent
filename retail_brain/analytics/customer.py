"""用户/会员分析：RFM 分层、复购率、客户价值分布。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report

# RFM 八大客户分群（基于 R/F/M 三分位的高低组合）
SEGMENT_NAMES = {
    "111": "流失客户", "112": "一般维持", "121": "新客户", "122": "潜力客户",
    "211": "需挽留", "212": "需关注", "221": "一般价值", "222": "重要价值客户",
}


def analyze(tables: list[Table], report: Report | None = None) -> Report:
    report = report or Report("用户分析报告")
    report.heading("👥 用户/会员分析", level=2)

    t = best_table_for(
        tables,
        required=["customer_id", "amount"],
        optional=["date", "order_id"],
    )
    if t is None:
        report.text("❌ 未找到包含客户ID与金额字段的数据表，无法进行 RFM 分析。")
        return report

    df = t.df.copy()
    sm = t.schema
    cust = sm.col("customer_id")
    amt = sm.col("amount")
    date_col = sm.col("date")
    order_col = sm.col("order_id")

    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    # ---- 聚合到客户粒度 ----
    now = df[date_col].max() if date_col else pd.Timestamp.today()
    agg = {}
    grp = df.groupby(cust)
    monetary = grp[amt].sum()
    frequency = grp[order_col].nunique() if order_col else grp.size()
    if date_col:
        recency = grp[date_col].max().apply(lambda d: (now - d).days if pd.notna(d) else 9999)
    else:
        recency = pd.Series(0, index=monetary.index)

    rfm = pd.DataFrame({"R(天)": recency, "F(次)": frequency, "M(金额)": monetary.round(0)})

    # ---- KPI ----
    total_cust = len(rfm)
    repurchase = (rfm["F(次)"] >= 2).mean() * 100
    report.kpi({
        "客户总数": f"{total_cust:,}",
        "复购率": f"{repurchase:.1f}%",
        "平均客单价值(M)": f"{rfm['M(金额)'].mean():,.1f}",
        "平均购买频次(F)": f"{rfm['F(次)'].mean():.2f}",
    })

    # ---- RFM 打分（三分位，高分=更优）----
    def score_high(s):  # F、M 越大越好
        try:
            return pd.qcut(s.rank(method="first"), 2, labels=[1, 2]).astype(int)
        except ValueError:
            return pd.Series(2, index=s.index)

    def score_low(s):  # R 越小越好
        try:
            return pd.qcut(s.rank(method="first"), 2, labels=[2, 1]).astype(int)
        except ValueError:
            return pd.Series(2, index=s.index)

    rfm["R分"] = score_low(rfm["R(天)"])
    rfm["F分"] = score_high(rfm["F(次)"])
    rfm["M分"] = score_high(rfm["M(金额)"])
    rfm["分群编码"] = rfm["R分"].astype(str) + rfm["F分"].astype(str) + rfm["M分"].astype(str)
    rfm["客户分群"] = rfm["分群编码"].map(SEGMENT_NAMES).fillna("其他")

    # ---- 分群分布 ----
    report.heading("RFM 客户分群", level=3)
    seg = rfm["客户分群"].value_counts()
    seg_tbl = pd.DataFrame({"客户分群": seg.index, "人数": seg.values, "占比%": (seg.values / total_cust * 100).round(1)})
    report.table(seg_tbl)

    fig, ax = plt.subplots(figsize=(8, 4))
    seg.plot(kind="bar", ax=ax, color="#8172B3")
    ax.set_title("RFM 客户分群分布")
    ax.set_ylabel("人数")
    plt.xticks(rotation=25)
    report.figure(fig, "RFM 客户分群分布")

    # ---- 高价值客户 ----
    report.heading("💎 重要价值客户 Top20", level=3)
    vip = rfm[rfm["客户分群"] == "重要价值客户"].sort_values("M(金额)", ascending=False)
    report.table(vip.reset_index().head(20))

    # ---- 建议 ----
    report.heading("💡 运营建议", level=3)
    report.bullets([
        "**重要价值客户**：提供专属权益/VIP 服务，维持忠诚度。",
        "**潜力/新客户**：通过引导复购、新人券提升频次。",
        "**需挽留/流失客户**：触达召回（短信/推送/优惠），降低流失。",
        f"当前复购率 {repurchase:.1f}%，若偏低应重点优化复购运营。",
    ])
    return report
