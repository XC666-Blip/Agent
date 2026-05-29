"""预测与预警：销量趋势预测、异常检测。

为零依赖起见，使用移动平均 + 线性趋势做轻量预测；异常检测用 3σ / IQR。
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..loader import Table, best_table_for
from ..report import Report


def analyze(tables: list[Table], horizon: int = 7, report: Report | None = None) -> Report:
    report = report or Report("预测与预警报告")
    report.heading("🔮 预测与预警", level=2)

    t = best_table_for(tables, required=["date"], optional=["amount", "qty"])
    if t is None:
        report.text("❌ 未找到含日期字段的数据表，无法做时间序列预测。")
        return report

    df = t.df.copy()
    sm = t.schema
    date_col = sm.col("date")
    metric_col = sm.col("amount") or sm.col("qty")
    if not metric_col:
        report.text("❌ 缺少可预测的指标（金额/销量）。")
        return report

    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[metric_col] = pd.to_numeric(df[metric_col], errors="coerce").fillna(0)
    ts = df.dropna(subset=[date_col]).set_index(date_col)[metric_col].resample("D").sum()

    if len(ts) < 7:
        report.text("ℹ️ 时间跨度过短（少于 7 天），暂不做预测。")
        return report

    metric_name = "销售额" if sm.col("amount") else "销量"

    # ---- 线性趋势预测 ----
    y = ts.values.astype(float)
    x = np.arange(len(y))
    coef = np.polyfit(x, y, 1)  # 一次拟合
    trend = np.poly1d(coef)
    future_x = np.arange(len(y), len(y) + horizon)
    future_y = np.clip(trend(future_x), 0, None)
    future_dates = pd.date_range(ts.index[-1] + pd.Timedelta(days=1), periods=horizon)

    ma7 = ts.rolling(7, min_periods=1).mean()

    report.heading(f"未来 {horizon} 天{metric_name}预测", level=3)
    direction = "上升 📈" if coef[0] > 0 else ("下降 📉" if coef[0] < 0 else "持平 ➖")
    report.kpi({
        "历史日均": f"{y.mean():,.1f}",
        "趋势方向": direction,
        "预测期日均": f"{future_y.mean():,.1f}",
        f"未来{horizon}天合计(预测)": f"{future_y.sum():,.0f}",
    })

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(ts.index, y, label="历史", color="#4C72B0")
    ax.plot(ma7.index, ma7.values, label="7日均线", color="#55A868", linestyle="--")
    ax.plot(future_dates, future_y, label="预测", color="#C44E52", marker="o")
    ax.set_title(f"{metric_name}趋势与预测")
    ax.legend()
    report.figure(fig, f"{metric_name}趋势与预测")

    # ---- 异常检测（3σ）----
    mean, std = y.mean(), y.std()
    upper, lower = mean + 3 * std, mean - 3 * std
    anomalies = ts[(ts > upper) | (ts < lower)]
    report.heading("异常波动检测（3σ 法则）", level=3)
    if anomalies.empty:
        report.text("✅ 未检测到显著异常波动。")
    else:
        atbl = pd.DataFrame({
            "日期": anomalies.index.strftime("%Y-%m-%d"),
            metric_name: anomalies.values.round(0),
            "类型": ["异常偏高" if v > upper else "异常偏低" for v in anomalies.values],
        })
        report.warning([f"检测到 {len(anomalies)} 个异常日，请核查（如大促、断货、数据错误等）。"])
        report.table(atbl)

    return report
