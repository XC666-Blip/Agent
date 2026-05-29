"""retail_brain 核心模块测试。"""

import pandas as pd
import pytest

from retail_brain.brain import route_intents, run
from retail_brain.loader import best_table_for, load_tables
from retail_brain.schema import detect_schema

DATA_DIR = "raw_data"


@pytest.fixture(scope="module")
def tables():
    return load_tables(DATA_DIR)


def test_data_exists(tables):
    assert len(tables) >= 3
    names = {t.name for t in tables}
    assert "库存表" in names
    assert "订单明细" in names


def test_schema_detection():
    df = pd.DataFrame({"商品编码": ["A"], "现有库存": [10], "仓库": ["x"]})
    sm = detect_schema(df)
    assert sm.col("sku") == "商品编码"
    assert sm.col("stock") == "现有库存"
    assert sm.col("warehouse") == "仓库"
    assert sm.has("sku", "stock")


def test_schema_english_columns():
    df = pd.DataFrame({"SKU": [1], "Amount": [9.9], "OrderID": ["o1"]})
    sm = detect_schema(df)
    assert sm.col("sku") == "SKU"
    assert sm.col("amount") == "Amount"
    assert sm.col("order_id") == "OrderID"


def test_best_table_for_inventory(tables):
    t = best_table_for(tables, required=["stock"], optional=["sku", "warehouse"])
    assert t is not None
    assert t.name == "库存表"


def test_route_intents():
    assert "inventory" in route_intents("帮我分析库存")
    assert "sales" in route_intents("看看销售趋势")
    assert "customer" in route_intents("做个RFM用户分层")
    assert "forecast" in route_intents("预测未来销量")
    # 多意图
    multi = route_intents("分析库存和销售")
    assert "inventory" in multi and "sales" in multi


def test_route_no_match():
    # 不命中关键字应返回空（由 run 决定是否全量）
    assert route_intents("你好呀") == []


def test_run_inventory(tmp_path):
    out = run("帮我分析库存", data_dir=DATA_DIR, out_dir=str(tmp_path))
    assert out.endswith(".md")
    content = (tmp_path / out.split("/")[-1]).read_text(encoding="utf-8")
    assert "库存分析" in content
    assert "周转" in content or "积压" in content


def test_run_sales(tmp_path):
    out = run("分析销售", data_dir=DATA_DIR, out_dir=str(tmp_path))
    content = (tmp_path / out.split("/")[-1]).read_text(encoding="utf-8")
    assert "销售分析" in content
    assert "GMV" in content or "销售额" in content


def test_run_full(tmp_path):
    # 不带 query → 全量分析，所有模块都应执行且不崩溃
    out = run(None, data_dir=DATA_DIR, out_dir=str(tmp_path))
    content = (tmp_path / out.split("/")[-1]).read_text(encoding="utf-8")
    for kw in ["库存分析", "销售分析", "用户/会员分析", "商品分析", "渠道", "营销分析", "预测"]:
        assert kw in content, f"报告缺少: {kw}"


def test_run_no_data(tmp_path):
    out = run("分析库存", data_dir=str(tmp_path / "empty"), out_dir=str(tmp_path))
    assert "没有找到" in out
