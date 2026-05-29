"""数据加载与预览模块：自动扫描目录中的数据文件并加载为 DataFrame。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SUPPORTED_EXTS = {".csv", ".tsv", ".xlsx", ".xls", ".json", ".parquet"}


def scan_data_files(directory: str | Path = ".") -> list[Path]:
    """扫描目录下所有受支持的数据文件（不递归子目录，避免误扫）。"""
    directory = Path(directory)
    files: list[Path] = []
    for p in sorted(directory.iterdir()):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
            files.append(p)
    return files


def load_dataframe(path: str | Path) -> pd.DataFrame:
    """根据文件扩展名加载为 pandas DataFrame。"""
    path = Path(path)
    ext = path.suffix.lower()

    if ext == ".csv":
        return _read_csv_smart(path, sep=",")
    if ext == ".tsv":
        return _read_csv_smart(path, sep="\t")
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if ext == ".json":
        return pd.read_json(path)
    if ext == ".parquet":
        return pd.read_parquet(path)

    raise ValueError(f"不支持的文件类型: {ext}（支持: {', '.join(sorted(SUPPORTED_EXTS))}）")


def _read_csv_smart(path: Path, sep: str) -> pd.DataFrame:
    """智能读取 CSV：自动尝试常见编码，避免中文乱码。"""
    encodings = ["utf-8", "utf-8-sig", "gbk", "gb18030", "latin-1"]
    last_err: Exception | None = None
    for enc in encodings:
        try:
            return pd.read_csv(path, sep=sep, encoding=enc)
        except (UnicodeDecodeError, UnicodeError) as e:
            last_err = e
            continue
    # 全部失败则用最宽松的编码兜底
    if last_err:
        return pd.read_csv(path, sep=sep, encoding="latin-1")
    raise last_err  # pragma: no cover


def describe_schema(df: pd.DataFrame, max_cols: int = 50) -> str:
    """生成一段简洁的数据结构描述，用于喂给 LLM 作为上下文。"""
    lines: list[str] = []
    lines.append(f"数据形状: {df.shape[0]} 行 × {df.shape[1]} 列")
    lines.append("列信息:")
    for i, col in enumerate(df.columns):
        if i >= max_cols:
            lines.append(f"  ... 还有 {len(df.columns) - max_cols} 列未列出")
            break
        dtype = str(df[col].dtype)
        n_null = int(df[col].isna().sum())
        n_unique = int(df[col].nunique(dropna=True))
        # 取几个样例值
        sample_vals = df[col].dropna().unique()[:3]
        sample_str = ", ".join(map(lambda v: str(v)[:30], sample_vals))
        lines.append(
            f"  - {col} (类型={dtype}, 缺失={n_null}, 唯一值={n_unique}, 样例=[{sample_str}])"
        )
    return "\n".join(lines)
