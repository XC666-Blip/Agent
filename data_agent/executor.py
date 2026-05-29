"""代码安全执行引擎：在受限命名空间中执行 LLM 生成的分析代码。

安全策略（轻量级沙箱，适合本地受信环境）：
- 静态检查：禁止 import 危险模块、文件/网络/系统调用关键字。
- 受限命名空间：只暴露 df / pd / np / plt 等必要变量。
- 自动捕获 stdout 与 matplotlib 图像，避免阻塞。
"""

from __future__ import annotations

import contextlib
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 无界面后端，避免弹窗
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# 配置中文字体，避免图表中文乱码
matplotlib.rcParams["font.sans-serif"] = [
    "SimHei", "Microsoft YaHei", "PingFang SC",
    "Hiragino Sans GB", "Arial Unicode MS", "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False

# 禁止出现的危险关键字（静态检查）
_FORBIDDEN_PATTERNS = [
    r"\bimport\s+os\b", r"\bimport\s+sys\b", r"\bimport\s+subprocess\b",
    r"\bimport\s+shutil\b", r"\bimport\s+socket\b", r"\bimport\s+requests\b",
    r"\bfrom\s+os\b", r"\bfrom\s+sys\b", r"\bfrom\s+subprocess\b",
    r"\b__import__\b", r"\beval\s*\(", r"\bexec\s*\(", r"\bcompile\s*\(",
    r"\bopen\s*\(", r"\bos\.", r"\bsys\.", r"\bsubprocess\.",
    r"\bglobals\s*\(", r"\blocals\s*\(", r"\bgetattr\s*\(",
    r"\.read_csv\b", r"\.read_excel\b", r"\.to_csv\b", r"\.to_excel\b",
    r"\bsocket\.", r"\burllib\b",
]


@dataclass
class ExecResult:
    """执行结果。"""

    success: bool
    stdout: str = ""
    error: str = ""
    images: list[str] = field(default_factory=list)  # 保存的图片路径
    result_repr: str = ""  # 最后一个表达式的结果（如果是 DataFrame/Series）


def check_code_safety(code: str) -> str | None:
    """静态安全检查，返回 None 表示安全，否则返回拦截原因。"""
    for pattern in _FORBIDDEN_PATTERNS:
        if re.search(pattern, code):
            return f"代码包含被禁止的操作: {pattern}"
    return None


def execute_code(
    code: str,
    df: pd.DataFrame,
    output_dir: str | Path = "data_agent_output",
) -> ExecResult:
    """在受限命名空间中执行分析代码。"""
    reason = check_code_safety(code)
    if reason:
        return ExecResult(success=False, error=f"[安全拦截] {reason}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 关闭已有的图，确保从干净状态开始
    plt.close("all")

    # 受限的全局命名空间：只给必要的工具
    safe_globals = {
        "__builtins__": _make_safe_builtins(),
        "pd": pd,
        "np": np,
        "plt": plt,
        "df": df,
    }
    safe_locals: dict = {}

    stdout_buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(stdout_buf):
            exec(code, safe_globals, safe_locals)  # noqa: S102 受控环境
    except Exception as e:  # noqa: BLE001
        return ExecResult(
            success=False,
            stdout=stdout_buf.getvalue(),
            error=f"{type(e).__name__}: {e}",
        )

    # 保存所有打开的 matplotlib 图像
    images: list[str] = []
    fig_nums = plt.get_fignums()
    for num in fig_nums:
        fig = plt.figure(num)
        if not fig.get_axes():
            continue
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fname = output_dir / f"chart_{ts}_{num}.png"
        fig.savefig(fname, dpi=120, bbox_inches="tight")
        images.append(str(fname))
    plt.close("all")

    return ExecResult(
        success=True,
        stdout=stdout_buf.getvalue(),
        images=images,
    )


def _make_safe_builtins() -> dict:
    """构造一个白名单 builtins，移除危险函数。"""
    allowed = [
        "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter",
        "float", "format", "frozenset", "int", "isinstance", "issubclass",
        "len", "list", "map", "max", "min", "print", "range", "reversed",
        "round", "set", "slice", "sorted", "str", "sum", "tuple", "type",
        "zip", "True", "False", "None",
    ]
    import builtins as _b

    safe = {name: getattr(_b, name) for name in allowed if hasattr(_b, name)}
    return safe
