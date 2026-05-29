"""报告生成器：统一收集分析结论、表格、图表，输出 Markdown 报告。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# 中文字体
matplotlib.rcParams["font.sans-serif"] = [
    "SimHei", "Microsoft YaHei", "PingFang SC",
    "Hiragino Sans GB", "Arial Unicode MS", "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False


class Report:
    """累积分析内容，最终渲染为 Markdown 文件。"""

    def __init__(self, title: str, output_dir: str | Path = "reports"):
        self.title = title
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.slug = ts
        self.img_dir = self.output_dir / f"assets_{ts}"
        self._blocks: list[str] = []
        self._img_count = 0

    # ---- 内容添加 ----
    def heading(self, text: str, level: int = 2) -> "Report":
        self._blocks.append(f"{'#' * level} {text}\n")
        return self

    def text(self, text: str) -> "Report":
        self._blocks.append(text + "\n")
        return self

    def bullets(self, items: list[str]) -> "Report":
        self._blocks.append("\n".join(f"- {i}" for i in items) + "\n")
        return self

    def kpi(self, metrics: dict[str, str]) -> "Report":
        """以表格形式展示一组关键指标。"""
        header = "| 指标 | 数值 |\n|------|------|\n"
        rows = "\n".join(f"| {k} | {v} |" for k, v in metrics.items())
        self._blocks.append(header + rows + "\n")
        return self

    def table(self, df: pd.DataFrame, max_rows: int = 20) -> "Report":
        if df is None or df.empty:
            self._blocks.append("_（无数据）_\n")
            return self
        shown = df.head(max_rows)
        self._blocks.append(shown.to_markdown(index=False) + "\n")
        if len(df) > max_rows:
            self._blocks.append(f"_（仅显示前 {max_rows} 行，共 {len(df)} 行）_\n")
        return self

    def figure(self, fig, caption: str = "") -> "Report":
        """保存一个 matplotlib figure 并嵌入报告。"""
        self.img_dir.mkdir(parents=True, exist_ok=True)
        self._img_count += 1
        fname = self.img_dir / f"fig_{self._img_count}.png"
        fig.savefig(fname, dpi=120, bbox_inches="tight")
        plt.close(fig)
        rel = fname.relative_to(self.output_dir)
        self._blocks.append(f"![{caption}]({rel})\n")
        if caption:
            self._blocks.append(f"*{caption}*\n")
        return self

    def warning(self, items: list[str]) -> "Report":
        """预警块。"""
        if not items:
            return self
        self._blocks.append("> ⚠️ **预警**\n>")
        self._blocks.append("\n".join(f"> - {i}" for i in items) + "\n")
        return self

    # ---- 渲染 ----
    def render(self, filename: str | None = None) -> Path:
        filename = filename or f"report_{self.slug}.md"
        path = self.output_dir / filename
        header = (
            f"# {self.title}\n\n"
            f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}　|　"
            f"由 retail_brain 自动生成\n\n---\n\n"
        )
        path.write_text(header + "\n".join(self._blocks), encoding="utf-8")
        return path
