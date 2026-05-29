"""数据加载与表定位。

负责扫描 raw_data/ 目录，加载各种格式的表，并根据"分析意图"自动
找出最匹配的表（例如分析库存时优先选含 stock 字段的表）。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .schema import SchemaMap, detect_schema

SUPPORTED_EXTS = {".csv", ".tsv", ".xlsx", ".xls", ".json", ".parquet"}


@dataclass
class Table:
    """一张已加载的表及其元信息。"""

    path: Path
    df: pd.DataFrame
    schema: SchemaMap

    @property
    def name(self) -> str:
        return self.path.stem

    def __repr__(self) -> str:
        return f"Table({self.name}, {self.df.shape[0]}行×{self.df.shape[1]}列)"


def _read_any(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()
    if ext in {".csv", ".tsv"}:
        sep = "\t" if ext == ".tsv" else ","
        for enc in ("utf-8", "utf-8-sig", "gbk", "gb18030", "latin-1"):
            try:
                return pd.read_csv(path, sep=sep, encoding=enc)
            except (UnicodeDecodeError, UnicodeError):
                continue
        return pd.read_csv(path, sep=sep, encoding="latin-1")
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if ext == ".json":
        return pd.read_json(path)
    if ext == ".parquet":
        return pd.read_parquet(path)
    raise ValueError(f"不支持的文件类型: {ext}")


def load_tables(directory: str | Path = "raw_data") -> list[Table]:
    """加载目录下所有受支持的表（递归一层子目录）。"""
    directory = Path(directory)
    if not directory.exists():
        return []

    paths: list[Path] = []
    for p in sorted(directory.iterdir()):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
            paths.append(p)
        elif p.is_dir():
            for sub in sorted(p.iterdir()):
                if sub.is_file() and sub.suffix.lower() in SUPPORTED_EXTS:
                    paths.append(sub)

    tables: list[Table] = []
    for path in paths:
        try:
            df = _read_any(path)
            tables.append(Table(path=path, df=df, schema=detect_schema(df)))
        except Exception:  # noqa: BLE001 跳过坏文件，不中断整体
            continue
    return tables


def find_tables_with(tables: list[Table], *required_fields: str) -> list[Table]:
    """筛选出包含全部指定标准字段的表，按匹配字段数降序。"""
    matched = [t for t in tables if t.schema.has(*required_fields)]
    matched.sort(key=lambda t: len(t.schema.mapping), reverse=True)
    return matched


def best_table_for(tables: list[Table], required: list[str], optional: list[str] | None = None) -> Table | None:
    """为某个分析挑选最佳表：必须含 required 字段，optional 命中越多越优先。"""
    optional = optional or []
    candidates = find_tables_with(tables, *required)
    if not candidates:
        return None

    def score(t: Table) -> int:
        return sum(1 for f in optional if t.schema.has(f))

    candidates.sort(key=score, reverse=True)
    return candidates[0]
