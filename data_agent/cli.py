"""CLI 交互入口：对话式数据分析 Agent。

用法：
    data-agent                # 扫描当前目录的数据文件，进入交互模式
    data-agent path/to.csv    # 直接加载指定文件
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.syntax import Syntax
from rich.table import Table

from . import __version__
from .config import load_config
from .data_loader import describe_schema, load_dataframe, scan_data_files
from .executor import execute_code
from .llm import LLMClient
from .profiler import (
    categorical_summary,
    missing_report,
    numeric_summary,
    strong_correlations,
)

console = Console()


# ----------------------------- 选择数据文件 ----------------------------- #
def _pick_file(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        if not p.exists():
            console.print(f"[red]文件不存在: {explicit}[/red]")
            return None
        return p

    files = scan_data_files(".")
    if not files:
        console.print(
            "[yellow]当前目录没有发现数据文件（支持 csv/tsv/xlsx/xls/json/parquet）。[/yellow]"
        )
        console.print("请把数据文件放到当前目录，或运行: data-agent 你的文件.csv")
        return None

    if len(files) == 1:
        return files[0]

    # 多个文件 → 让用户选
    table = Table(title="发现以下数据文件", show_header=True, header_style="bold cyan")
    table.add_column("序号", justify="right")
    table.add_column("文件名")
    table.add_column("大小")
    for i, f in enumerate(files, 1):
        size_kb = f.stat().st_size / 1024
        table.add_row(str(i), f.name, f"{size_kb:.1f} KB")
    console.print(table)

    choice = Prompt.ask("请选择文件序号", default="1")
    try:
        idx = int(choice) - 1
        return files[idx]
    except (ValueError, IndexError):
        console.print("[red]无效选择[/red]")
        return None


# ----------------------------- 数据概览展示 ----------------------------- #
def _show_overview(df: pd.DataFrame, path: Path) -> None:
    console.print(
        Panel(
            f"[bold]文件:[/bold] {path.name}\n"
            f"[bold]形状:[/bold] {df.shape[0]} 行 × {df.shape[1]} 列",
            title="📊 数据已加载",
            border_style="green",
        )
    )

    # 数据预览（前 5 行）
    _print_df(df.head(5), title="🔍 数据预览（前 5 行）")

    # 数值列统计
    num = numeric_summary(df)
    if not num.empty:
        _print_df(num.reset_index().rename(columns={"index": "列名"}), title="📈 数值列统计")

    # 缺失值
    miss = missing_report(df)
    if not miss.empty:
        _print_df(miss.reset_index().rename(columns={"index": "列名"}), title="⚠️  缺失值报告")
    else:
        console.print("[green]✓ 没有缺失值[/green]")

    # 类别列分布（只展示前几列，避免刷屏）
    cats = categorical_summary(df, top_n=3)
    if cats:
        shown = list(cats.items())[:3]
        parts = []
        for col, vc in shown:
            vals = ", ".join(f"{k}({v})" for k, v in vc.items())
            parts.append(f"[cyan]{col}[/cyan]: {vals}")
        console.print(Panel("\n".join(parts), title="🏷️  类别列 Top 取值", border_style="blue"))

    # 强相关性
    corr_pairs = strong_correlations(df, threshold=0.5)
    if corr_pairs:
        parts = [f"[cyan]{a}[/cyan] ↔ [cyan]{b}[/cyan]: {v:+.2f}" for a, b, v in corr_pairs[:5]]
        console.print(Panel("\n".join(parts), title="🔗 强相关列对 (|r|≥0.5)", border_style="magenta"))


def _print_df(df: pd.DataFrame, title: str) -> None:
    table = Table(title=title, show_header=True, header_style="bold cyan", title_style="bold")
    for col in df.columns:
        table.add_column(str(col))
    for _, row in df.iterrows():
        table.add_row(*[_fmt(v) for v in row])
    console.print(table)


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.3f}" if not pd.isna(v) else "—"
    if pd.isna(v):
        return "—"
    s = str(v)
    return s if len(s) <= 40 else s[:37] + "..."


# ----------------------------- 主对话循环 ----------------------------- #
def _chat_loop(df: pd.DataFrame, schema: str, client: LLMClient) -> None:
    console.print(
        Panel(
            "现在可以用自然语言提问了！例如：\n"
            "  • 各地区的销售额排名是怎样的？画个柱状图\n"
            "  • 哪些列和利润最相关？\n"
            "  • 按月统计订单数量的趋势\n\n"
            "输入 [bold]/help[/bold] 查看命令，[bold]/exit[/bold] 退出。",
            title="💬 进入对话模式",
            border_style="green",
        )
    )

    history: list[dict] = []

    while True:
        try:
            question = Prompt.ask("\n[bold green]你[/bold green]")
        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]再见！[/yellow]")
            break

        question = question.strip()
        if not question:
            continue

        # 命令处理
        if question in {"/exit", "/quit", "exit", "quit"}:
            console.print("[yellow]再见！[/yellow]")
            break
        if question == "/help":
            _print_help()
            continue
        if question == "/overview":
            _show_overview(df, Path("(已加载)"))
            continue

        # 调用 LLM 生成代码
        with console.status("[cyan]🤖 Agent 正在思考并生成分析代码...[/cyan]"):
            try:
                resp = client.generate_analysis(schema, question, history)
            except Exception as e:  # noqa: BLE001
                console.print(f"[red]调用 LLM 失败: {e}[/red]")
                continue

        if resp.analysis:
            console.print(f"\n[bold blue]🤖 思路:[/bold blue] {resp.analysis}")

        if not resp.code:
            console.print("[yellow]模型没有生成可执行代码。[/yellow]")
            continue

        # 展示代码
        console.print(Syntax(resp.code, "python", theme="monokai", line_numbers=False))

        # 执行
        with console.status("[cyan]⚙️  正在执行...[/cyan]"):
            result = execute_code(resp.code, df)

        # 展示结果
        if result.success:
            if result.stdout.strip():
                console.print(Panel(result.stdout.rstrip(), title="📋 输出", border_style="green"))
            for img in result.images:
                console.print(f"[bold green]🖼️  图表已保存:[/bold green] {img}")
            if not result.stdout.strip() and not result.images:
                console.print("[dim](代码执行成功，但没有产生输出)[/dim]")
        else:
            console.print(Panel(result.error, title="❌ 执行出错", border_style="red"))
            if result.stdout.strip():
                console.print(Panel(result.stdout.rstrip(), title="（出错前的输出）", border_style="yellow"))

        # 记录历史
        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": f"思路: {resp.analysis}\n代码:\n{resp.code}"})


def _print_help() -> None:
    console.print(
        Panel(
            "[bold]可用命令:[/bold]\n"
            "  /help      显示本帮助\n"
            "  /overview  重新显示数据概览\n"
            "  /exit      退出程序\n\n"
            "[bold]提问示例:[/bold]\n"
            "  • 描述一下这份数据的整体情况\n"
            "  • 销售额最高的前 10 个产品是什么？画柱状图\n"
            "  • 不同类别的平均价格对比\n"
            "  • 数值列之间的相关性热力图",
            title="帮助",
            border_style="cyan",
        )
    )


# ----------------------------- 入口 ----------------------------- #
def main() -> None:
    parser = argparse.ArgumentParser(
        prog="data-agent",
        description="本地运行的对话式数据分析 Agent —— 用自然语言分析你的数据文件。",
    )
    parser.add_argument("file", nargs="?", help="要分析的数据文件（不填则扫描当前目录）")
    parser.add_argument("--version", action="version", version=f"data-agent {__version__}")
    args = parser.parse_args()

    console.print(
        Panel(
            "[bold cyan]Data Agent[/bold cyan] —— 对话式数据分析助手\n"
            f"[dim]v{__version__}[/dim]",
            border_style="cyan",
        )
    )

    # 检查配置
    config = load_config()
    if not config.is_configured:
        console.print(
            Panel(
                "[red]未检测到 LLM API Key。[/red]\n\n"
                "请在当前目录创建 [bold].env[/bold] 文件，或在主目录创建 [bold]~/.data-agent.env[/bold]，内容示例：\n\n"
                "[dim]DATA_AGENT_API_KEY=sk-你的key\n"
                "DATA_AGENT_BASE_URL=https://api.openai.com/v1\n"
                "DATA_AGENT_MODEL=gpt-4o-mini[/dim]\n\n"
                "详见 README.md。",
                title="⚠️  需要配置",
                border_style="red",
            )
        )
        sys.exit(1)

    # 加载数据
    path = _pick_file(args.file)
    if path is None:
        sys.exit(1)

    try:
        df = load_dataframe(path)
    except Exception as e:  # noqa: BLE001
        console.print(f"[red]加载数据失败: {e}[/red]")
        sys.exit(1)

    _show_overview(df, path)

    schema = describe_schema(df)
    client = LLMClient(config)
    _chat_loop(df, schema, client)


if __name__ == "__main__":
    main()
