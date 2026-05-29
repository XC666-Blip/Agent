# CLAUDE.md —— 零售/电商数据分析大脑（retail_brain）

> 本文件是项目记忆。Claude Code 在本目录启动时会自动加载，请遵循以下约定。

## 这是什么项目

一个**零售/电商行业的数据分析 Agent**。用户把数据文件放进 `raw_data/`，
在终端运行 `claude` 进入会话后，输入 `/brain 帮我分析库存` 之类的自然语言指令，
即可自动完成「识别字段 → 定位数据表 → 计算指标 → 生成图文报告」。

## 目录结构

```
.
├── CLAUDE.md                 # 本文件（项目记忆）
├── .claude/commands/brain.md # /brain 斜杠命令定义
├── raw_data/                 # 【放数据的地方】csv/xlsx/json…
├── reports/                  # 【分析报告输出】自动生成的 .md + 图表
├── retail_brain/             # 分析大脑工具库
│   ├── brain.py              #   意图路由 + 调度入口
│   ├── schema.py             #   字段智能识别（中英文列名→标准字段）
│   ├── loader.py             #   数据加载 + 按意图定位最佳表
│   ├── report.py             #   Markdown 图文报告生成器
│   └── analytics/            #   8 大分析域
│       ├── inventory.py      #   库存：周转/积压/缺货/ABC/补货
│       ├── sales.py          #   销售：趋势/同环比/品类渠道贡献
│       ├── customer.py       #   用户：RFM 分层/复购/价值
│       ├── product.py        #   商品：爆款/动销/长尾/购物篮/毛利
│       ├── operations.py     #   运营：转化漏斗/GMV拆解/连带率
│       ├── channel.py        #   渠道/门店/区域对比
│       ├── marketing.py      #   营销：活动/优惠券/折扣ROI
│       └── forecast.py       #   预测预警：趋势预测/异常检测
├── scripts/gen_sample_data.py# 生成示例数据
└── tests/                    # 单元测试
```

## 如何响应用户的分析请求

当用户提出任何数据分析需求时（无论是否用了 `/brain`），**优先调用工具库**：

```bash
python3 -m retail_brain --list        # 先看有哪些表、能识别哪些字段
python3 -m retail_brain "用户的需求"   # 执行分析，生成报告到 reports/
```

然后用 `Read` 读取生成的报告，向用户**总结关键发现 + 风险预警 + 行动建议**。

如果工具库的标准分析不能满足（特殊指标/交叉分析），再直接写 pandas 代码处理
`raw_data/` 的数据。

## 字段识别说明

`schema.py` 会把各种列名自动映射到标准字段（无需用户改表头）：
- 中文：商品编码/货号→sku，实付金额/GMV→amount，现有库存/结存→stock …
- 英文：SKU/Amount/OrderID/Stock …
- 新数据列名不识别时，可在 `retail_brain/schema.py` 的 `FIELD_ALIASES` 里补别名。

## 业务口径（默认规则，可按需调整）

- **周转天数** = 现有库存 ÷ 日均销量（日均销量从订单表按时间跨度估算）
- **库存预警**：周转 > 90 天=积压；< 14 天=缺货预警；有货无销量=呆滞
- **ABC 分类**：按库存占用价值累计，前 70%=A，70~90%=B，后 10%=C
- **RFM**：R=最近购买间隔、F=购买频次、M=累计金额，三分位高低组合分 8 群
- **复购率** = 购买 ≥2 次的客户占比

> 如果用户的业务口径不同（例如积压阈值改成 60 天），按用户说的为准，
> 必要时通过命令行参数或修改对应 analytics 模块实现。

## 开发约定

- Python 3.9+，依赖见 `pyproject.toml`
- 改动后运行 `pytest tests/test_retail_brain.py` 确保不回归
- 图表中文字体已在 `report.py` 配置（Windows 自带 SimHei/微软雅黑）
