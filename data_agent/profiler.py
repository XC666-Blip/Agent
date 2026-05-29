"""统计概览模块：自动生成描述性统计、缺失值分析、相关性等概览信息。"""

from __future__ import annotations

import pandas as pd


def numeric_summary(df: pd.DataFrame) -> pd.DataFrame:
    """数值列的描述性统计。"""
    num = df.select_dtypes(include="number")
    if num.empty:
        return pd.DataFrame()
    desc = num.describe().T
    desc["缺失数"] = df[num.columns].isna().sum()
    return desc.round(3)


def categorical_summary(df: pd.DataFrame, top_n: int = 5) -> dict[str, pd.Series]:
    """类别 / 文本列的取值分布（取 Top N）。"""
    result: dict[str, pd.Series] = {}
    cat_cols = df.select_dtypes(include=["object", "category", "bool"]).columns
    for col in cat_cols:
        result[col] = df[col].value_counts(dropna=False).head(top_n)
    return result


def missing_report(df: pd.DataFrame) -> pd.DataFrame:
    """缺失值报告，只返回存在缺失的列。"""
    total = df.isna().sum()
    pct = (total / len(df) * 100).round(2) if len(df) else total * 0
    report = pd.DataFrame({"缺失数": total, "缺失率(%)": pct})
    report = report[report["缺失数"] > 0].sort_values("缺失数", ascending=False)
    return report


def correlation_matrix(df: pd.DataFrame, threshold: float = 0.5) -> pd.DataFrame:
    """数值列之间的相关性矩阵。"""
    num = df.select_dtypes(include="number")
    if num.shape[1] < 2:
        return pd.DataFrame()
    return num.corr(numeric_only=True).round(3)


def strong_correlations(df: pd.DataFrame, threshold: float = 0.5) -> list[tuple[str, str, float]]:
    """找出相关性绝对值超过阈值的强相关列对。"""
    corr = correlation_matrix(df)
    if corr.empty:
        return []
    pairs: list[tuple[str, str, float]] = []
    cols = corr.columns
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = corr.iloc[i, j]
            if pd.notna(val) and abs(val) >= threshold:
                pairs.append((cols[i], cols[j], float(val)))
    pairs.sort(key=lambda x: abs(x[2]), reverse=True)
    return pairs
