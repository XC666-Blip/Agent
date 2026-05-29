"""retail_brain 调度核心：关键字路由 + 命令行入口。

供 Claude Code 的 /brain 命令调用，也可独立运行：
    python -m retail_brain "帮我分析库存"
    python -m retail_brain --list           # 列出可识别的数据表
    python -m retail_brain                   # 不带意图则跑全量分析
"""

from __future__ import annotations

import argparse
import sys

from .analytics import (
    channel,
    customer,
    forecast,
    inventory,
    marketing,
    operations,
    product,
    sales,
)
from .loader import Table, load_tables
from .report import Report
from .schema import explain_schema

# 意图 -> (分析函数, 触发关键字)
INTENTS: dict[str, tuple] = {
    "inventory": (inventory.analyze, ["库存", "周转", "积压", "缺货", "补货", "呆滞", "stock", "inventory"]),
    "sales": (sales.analyze, ["销售", "销量", "营业额", "gmv", "营收", "趋势", "同比", "环比", "sales"]),
    "customer": (customer.analyze, ["用户", "客户", "会员", "rfm", "复购", "留存", "流失", "customer", "用户画像", "分层"]),
    "product": (product.analyze, ["商品", "产品", "爆款", "动销", "长尾", "购物篮", "关联", "毛利", "product"]),
    "operations": (operations.analyze, ["运营", "转化", "漏斗", "客单价", "连带", "拆解", "operation"]),
    "channel": (channel.analyze, ["渠道", "门店", "店铺", "区域", "地区", "城市", "channel", "store"]),
    "marketing": (marketing.analyze, ["营销", "活动", "优惠券", "促销", "折扣", "roi", "campaign", "marketing"]),
    "forecast": (forecast.analyze, ["预测", "预警", "异常", "趋势预测", "forecast", "未来"]),
}

# 友好名称
INTENT_NAMES = {
    "inventory": "库存分析", "sales": "销售分析", "customer": "用户分析",
    "product": "商品分析", "operations": "运营分析", "channel": "渠道分析",
    "marketing": "营销分析", "forecast": "预测预警",
}


def route_intents(query: str) -> list[str]:
    """根据自然语言识别要执行的分析意图（可命中多个）。"""
    q = query.lower()
    hit = [name for name, (_, kws) in INTENTS.items() if any(k.lower() in q for k in kws)]
    return hit


def run(query: str | None, data_dir: str = "raw_data", out_dir: str = "reports") -> str:
    """执行分析，返回生成的报告路径（或提示信息）。"""
    tables = load_tables(data_dir)
    if not tables:
        return f"⚠️ 在 `{data_dir}/` 中没有找到任何数据表（支持 csv/tsv/xlsx/xls/json/parquet）。"

    # 决定要跑哪些分析
    if query:
        intents = route_intents(query)
        if not intents:
            # 没命中任何关键字 → 跑全量并提示
            intents = list(INTENTS.keys())
            title = f"综合数据分析报告（未识别到具体方向，已执行全量分析）"
        else:
            names = "、".join(INTENT_NAMES[i] for i in intents)
            title = f"{names} 报告"
    else:
        intents = list(INTENTS.keys())
        title = "零售/电商综合数据分析报告"

    report = Report(title, output_dir=out_dir)

    # 数据资产概览
    report.heading("📂 数据资产概览", level=2)
    report.text(f"在 `{data_dir}/` 中识别到 **{len(tables)}** 张数据表：")
    for t in tables:
        report.text(f"\n**{t.name}** （{t.df.shape[0]} 行 × {t.df.shape[1]} 列）")
        report.text("```\n" + explain_schema(t.schema) + "\n```")

    # 依次执行分析
    for intent in intents:
        func = INTENTS[intent][0]
        try:
            func(tables, report=report)
        except Exception as e:  # noqa: BLE001 单个模块失败不影响整体
            report.heading(f"⚠️ {INTENT_NAMES[intent]}执行出错", level=2)
            report.text(f"```\n{type(e).__name__}: {e}\n```")

    path = report.render()
    return str(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="retail_brain",
        description="零售/电商数据分析大脑：用自然语言驱动的自动分析。",
    )
    parser.add_argument("query", nargs="?", help="自然语言分析需求，如「帮我分析库存」")
    parser.add_argument("--data-dir", default="raw_data", help="数据目录（默认 raw_data）")
    parser.add_argument("--out-dir", default="reports", help="报告输出目录（默认 reports）")
    parser.add_argument("--list", action="store_true", help="只列出识别到的数据表与字段")
    args = parser.parse_args()

    if args.list:
        tables = load_tables(args.data_dir)
        if not tables:
            print(f"在 {args.data_dir}/ 未找到数据表。")
            sys.exit(0)
        for t in tables:
            print(f"\n📄 {t.name}  ({t.df.shape[0]}行×{t.df.shape[1]}列)")
            print(explain_schema(t.schema))
        return

    result = run(args.query, args.data_dir, args.out_dir)
    if result.endswith(".md"):
        print(f"✅ 分析完成，报告已生成：{result}")
    else:
        print(result)


if __name__ == "__main__":
    main()
