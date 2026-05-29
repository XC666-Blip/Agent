"""库存分析：周转天数、积压/缺货预警、ABC 分类、补货建议。"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(
    tables: list[Table],
    overstock_days: float = 90,
    understock_days: float = 14,
    report: Report | None = None,
) -> Report:
    """库存周转与预警分析。

    需要：一张含 stock 的库存表；最好再有一张含 qty+date 的销量表用于算日均销量。
    """
    report = report or Report("库存分析报告")
    report.heading("📦 库存分析", level=2)

    inv = best_table_for(tables, required=["stock"], optional=["sku", "product_name", "warehouse", "category"])
    if inv is None:
        report.text("❌ 未找到包含库存字段的数据表，无法进行库存分析。")
        return report

    df = inv.df.copy()
    sm = inv.schema
    stock_col = sm.col("stock")
    sku_col = sm.col("sku")
    name_col = sm.col("product_name")

    df[stock_col] = pd.to_numeric(df[stock_col], errors="coerce").fillna(0)

    # 计算日均销量（从销量表）
    daily_sales = _compute_daily_sales(tables, sku_col)

    work = df.copy()
    if sku_col and daily_sales is not None:
        work = work.merge(daily_sales, left_on=sku_col, right_index=True, how="left")
        work["日均销量"] = work["日均销量"].fillna(0)
    else:
        # 没有销量表，退化处理
        work["日均销量"] = float("nan")

    # 周转天数 = 库存 / 日均销量
    def turnover(row):
        d = row["日均销量"]
        if pd.isna(d) or d <= 0:
            return float("inf") if row[stock_col] > 0 else 0.0
        return round(row[stock_col] / d, 1)

    work["周转天数"] = work.apply(turnover, axis=1)

    # 预警分类
    def flag(row):
        td = row["周转天数"]
        if row[stock_col] <= 0:
            return "缺货(无库存)"
        if td == float("inf"):
            return "呆滞(无销量)"
        if td > overstock_days:
            return "积压"
        if td < understock_days:
            return "缺货预警"
        return "正常"

    work["库存状态"] = work.apply(flag, axis=1)

    # ---- KPI ----
    total_sku = len(work)
    status_counts = work["库存状态"].value_counts()
    report.kpi({
        "SKU 总数": str(total_sku),
        "总库存量": f"{work[stock_col].sum():,.0f}",
        "积压 SKU": str(int(status_counts.get("积压", 0))),
        "缺货/预警 SKU": str(int(status_counts.get("缺货预警", 0) + status_counts.get("缺货(无库存)", 0))),
        "呆滞 SKU": str(int(status_counts.get("呆滞(无销量)", 0))),
    })

    # ---- 状态分布图 ----
    fig, ax = plt.subplots(figsize=(7, 4))
    status_counts.plot(kind="bar", ax=ax, color="#4C72B0")
    ax.set_title("库存状态分布")
    ax.set_ylabel("SKU 数量")
    plt.xticks(rotation=20)
    report.figure(fig, "库存状态分布")

    # ---- ABC 分类（按库存金额或库存量）----
    abc = _abc_analysis(work, stock_col, sm)
    if abc is not None:
        report.heading("ABC 库存分类", level=3)
        report.text("按库存占用价值排序累计：A 类（前 70%）、B 类（70%~90%）、C 类（后 10%）。")
        report.table(abc.head(15))

    # ---- 预警明细 ----
    display_cols = [c for c in [sku_col, name_col, sm.col("warehouse"), stock_col, "日均销量", "周转天数", "库存状态"] if c]

    overstock = work[work["库存状态"] == "积压"].sort_values("周转天数", ascending=False)
    if not overstock.empty:
        report.heading("🔴 积压预警明细（周转过慢）", level=3)
        report.table(overstock[display_cols])

    understock = work[work["库存状态"].isin(["缺货预警", "缺货(无库存)"])].sort_values("周转天数")
    if not understock.empty:
        report.heading("🟠 缺货/补货预警明细", level=3)
        report.table(understock[display_cols])

    # ---- 补货/处置建议 ----
    suggestions = _build_suggestions(work, sku_col, name_col, stock_col, understock_days)
    if suggestions:
        report.heading("💡 行动建议", level=3)
        report.bullets(suggestions)

    return report


def _compute_daily_sales(tables: list[Table], inv_sku_col: str | None):
    """从销量表计算每个 SKU 的日均销量，返回以 SKU 为索引的 Series（列名 日均销量）。"""
    if not inv_sku_col:
        return None
    sales = best_table_for(tables, required=["qty"], optional=["sku", "date", "amount"])
    if sales is None or not sales.schema.has("sku"):
        return None

    s = sales.df.copy()
    sm = sales.schema
    sku_col = sm.col("sku")
    qty_col = sm.col("qty")
    date_col = sm.col("date")
    s[qty_col] = pd.to_numeric(s[qty_col], errors="coerce").fillna(0)

    # 估算覆盖天数
    n_days = 30
    if date_col:
        s[date_col] = pd.to_datetime(s[date_col], errors="coerce")
        valid = s[date_col].dropna()
        if len(valid) > 1:
            span = (valid.max() - valid.min()).days + 1
            n_days = max(span, 1)

    total_by_sku = s.groupby(sku_col)[qty_col].sum()
    daily = (total_by_sku / n_days).rename("日均销量").to_frame()
    return daily


def _abc_analysis(work: pd.DataFrame, stock_col: str, sm) -> pd.DataFrame | None:
    """ABC 分类，按库存价值（库存×成本/单价）或库存量。"""
    value_col = stock_col
    df = work.copy()
    price_col = sm.col("cost") or sm.col("price")
    if price_col and price_col in df.columns:
        df["库存价值"] = pd.to_numeric(df[price_col], errors="coerce").fillna(0) * df[stock_col]
        value_col = "库存价值"

    sku_col = sm.col("sku")
    if not sku_col:
        return None

    agg = df.groupby(sku_col)[value_col].sum().sort_values(ascending=False).to_frame()
    total = agg[value_col].sum()
    if total <= 0:
        return None
    agg["占比%"] = (agg[value_col] / total * 100).round(2)
    agg["累计占比%"] = agg["占比%"].cumsum().round(2)

    def cls(c):
        if c <= 70:
            return "A"
        if c <= 90:
            return "B"
        return "C"

    agg["ABC"] = agg["累计占比%"].apply(cls)
    return agg.reset_index()


def _build_suggestions(work, sku_col, name_col, stock_col, understock_days) -> list[str]:
    out = []
    n_over = (work["库存状态"] == "积压").sum()
    n_dead = (work["库存状态"] == "呆滞(无销量)").sum()
    n_under = work["库存状态"].isin(["缺货预警", "缺货(无库存)"]).sum()

    if n_over:
        out.append(f"**{n_over}** 个 SKU 库存积压，建议促销清仓 / 调拨 / 暂停补货，释放资金占用。")
    if n_dead:
        out.append(f"**{n_dead}** 个 SKU 有库存但近期无销量（呆滞），建议核查是否下架或打折处理。")
    if n_under:
        out.append(f"**{n_under}** 个 SKU 周转天数低于 {understock_days} 天或已无货，建议尽快补货避免断货。")
    if not out:
        out.append("库存结构整体健康，未发现明显积压或缺货风险。")
    return out
