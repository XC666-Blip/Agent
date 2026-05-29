"""核心模块测试（不依赖 LLM API）。"""

import pandas as pd
import pytest

from data_agent.data_loader import describe_schema, load_dataframe, scan_data_files
from data_agent.executor import check_code_safety, execute_code
from data_agent.llm import LLMClient
from data_agent.profiler import (
    missing_report,
    numeric_summary,
    strong_correlations,
)

SAMPLE = "sample_data/sales.csv"


@pytest.fixture
def df():
    return load_dataframe(SAMPLE)


def test_scan_data_files():
    files = scan_data_files("sample_data")
    assert any(f.name == "sales.csv" for f in files)


def test_load_dataframe(df):
    assert df.shape[0] == 200
    assert "销售额" in df.columns


def test_describe_schema(df):
    schema = describe_schema(df)
    assert "数据形状" in schema
    assert "销售额" in schema


def test_numeric_summary(df):
    summary = numeric_summary(df)
    assert not summary.empty
    assert "销售额" in summary.index


def test_missing_report(df):
    report = missing_report(df)
    # 我们故意给 客户满意度 制造了缺失
    assert "客户满意度" in report.index


def test_strong_correlations(df):
    pairs = strong_correlations(df, threshold=0.3)
    # 销售额与利润应强相关
    found = any(
        {"销售额", "利润"} == {a, b} for a, b, _ in pairs
    )
    assert found


def test_safety_check_blocks_dangerous():
    assert check_code_safety("import os") is not None
    assert check_code_safety("open('x.txt')") is not None
    assert check_code_safety("df.to_csv('x.csv')") is not None
    assert check_code_safety("result = df['销售额'].mean()\nprint(result)") is None


def test_execute_code_print(df):
    code = "print('平均销售额:', round(df['销售额'].mean(), 2))"
    res = execute_code(code, df)
    assert res.success
    assert "平均销售额" in res.stdout


def test_execute_code_plot(df):
    code = (
        "df.groupby('地区')['销售额'].sum().plot(kind='bar')\n"
        "plt.title('各地区销售额')"
    )
    res = execute_code(code, df, output_dir="data_agent_output")
    assert res.success
    assert len(res.images) >= 1


def test_execute_code_blocks_dangerous(df):
    res = execute_code("import os; os.listdir('.')", df)
    assert not res.success
    assert "安全拦截" in res.error


def test_execute_code_runtime_error(df):
    res = execute_code("print(df['不存在的列'].mean())", df)
    assert not res.success
    assert "KeyError" in res.error or "Error" in res.error


# ---- LLM 返回解析的容错测试（不调用真实 API） ----
def test_parse_valid_json():
    raw = '{"analysis": "测试", "code": "print(1)"}'
    r = LLMClient._parse_response(raw)
    assert r.analysis == "测试"
    assert r.code == "print(1)"


def test_parse_markdown_wrapped():
    raw = '```json\n{"analysis": "x", "code": "print(2)"}\n```'
    r = LLMClient._parse_response(raw)
    assert r.code == "print(2)"


def test_parse_unescaped_newline_in_code():
    # 真实 LLM 常见：code 字段里出现未转义的真实换行
    raw = '{\n  "analysis": "分组",\n  "code": "a = 1\nprint(a)"\n}'
    r = LLMClient._parse_response(raw)
    assert "print(a)" in r.code
    assert r.analysis == "分组"
