# 🧠 retail_brain —— 零售/电商数据分析大脑（Claude Code 集成）

把 **Claude Code** 变成一个零售/电商行业的资深数据分析师。

在 PowerShell 里 `cd` 到项目目录 → 输入 `claude` → 输入 `/brain 帮我分析库存`，
系统就会**自动识别意图、定位 `raw_data/` 里的相关数据表、计算指标、生成带图表的分析报告**，
并由 Claude 用业务语言总结关键发现、风险预警和行动建议。

```
> /brain 帮我分析库存

🧠 已识别到 3 张表，定位到「库存表」+「订单明细」
📊 计算周转天数、识别积压/缺货、ABC 分类…
✅ 报告已生成：reports/report_xxxx.md

关键发现：
• 18 个 SKU 库存积压（周转 > 90 天），占用大量资金
• 3 个 SKU 缺货预警（香水/智能手机/洗发水），需尽快补货
• A 类商品仅 7 个 SKU 却占库存价值 70%，应重点管控
```

---

## 🎯 调用流程（你描述的用法）

| 步骤 | 操作 |
|------|------|
| 1️⃣ 启动 | 打开 PowerShell，`cd` 到本项目目录，输入 `claude` |
| 2️⃣ 进入 Agent | 输入斜杠命令 `/brain` |
| 3️⃣ 自助分析 | 直接说需求，如 `帮我分析库存` |
| 4️⃣ 自动执行 | 识别"库存"→定位库存表和销量表→读取→匹配字段→算周转→出预警报告 |

> 也可以一句话连写：`/brain 帮我分析库存`

---

## 📊 覆盖的 8 大分析域（零售/电商）

| 分析域 | 触发关键字 | 产出 |
|--------|-----------|------|
| 📦 **库存** | 库存/周转/积压/缺货/补货 | 周转天数、积压&缺货预警、ABC 分类、补货建议 |
| 💰 **销售** | 销售/销量/GMV/趋势/同环比 | 趋势图、月度同环比、品类/渠道贡献 |
| 👥 **用户** | 用户/会员/RFM/复购/流失 | RFM 八大分群、复购率、高价值客户 |
| 🛒 **商品** | 商品/爆款/动销/购物篮/毛利 | 爆款排行、长尾、毛利、购物篮关联 |
| 📈 **运营** | 运营/转化/漏斗/客单价/连带 | GMV 拆解、转化漏斗、客单价分布 |
| 🏪 **渠道** | 渠道/门店/区域/地区 | 渠道&门店&区域销售对比排名 |
| 🎯 **营销** | 营销/活动/优惠券/折扣/ROI | 活动效果、优惠券核销、折扣力度 |
| 🔮 **预测预警** | 预测/预警/异常/未来 | 销量趋势预测、3σ 异常检测 |

**字段智能识别**：无需修改你的表头，工具会自动把 `商品编码/货号/SKU`、`实付金额/GMV/Amount`、
`现有库存/结存/Stock` 等中英文列名映射到标准字段。

---

## 🚀 安装与配置

需要 **Python 3.9+** 和 **[Claude Code](https://docs.anthropic.com/claude-code)**。

```bash
# 1. 进入项目目录
cd retail-brain

# 2. 安装分析工具库
pip install -e .

# 3. 把你的数据文件放进 raw_data/（支持 csv/tsv/xlsx/xls/json/parquet）
#    没有数据？先生成一套示例：
python scripts/gen_sample_data.py
```

`.claude/commands/brain.md` 和 `CLAUDE.md` 已经放在项目里 —— 只要在本目录启动
`claude`，`/brain` 命令和项目记忆就会自动生效。

---

## 📖 使用方式

### 方式一：在 Claude Code 里（推荐，符合你的预期）

```bash
cd 你的项目目录      # 里面有 raw_data/ 和本项目配置
claude               # 启动 Claude Code
```
然后在对话里：
```
/brain 帮我分析库存
/brain 看看各渠道的销售贡献
/brain 做一下用户 RFM 分层
/brain 预测未来一周销量，有没有异常
/brain 库存和销售一起分析          # 多意图，一次出多份
```

### 方式二：直接命令行运行（不依赖 Claude Code，便于自动化/验证）

```bash
retail-brain --list                 # 列出数据表和识别到的字段
retail-brain "帮我分析库存"          # 生成报告到 reports/
retail-brain                        # 不带需求 = 全量分析
python -m retail_brain "分析销售"    # 等价写法
```

报告（Markdown + 图表 PNG）会输出到 `reports/` 目录。

---

## 🗂️ 项目结构

```
.
├── CLAUDE.md                  # 项目记忆（Claude Code 自动加载）
├── .claude/commands/brain.md  # /brain 斜杠命令定义
├── raw_data/                  # 放数据文件
├── reports/                   # 分析报告输出
├── retail_brain/
│   ├── brain.py               # 意图路由 + 调度入口
│   ├── schema.py              # 字段智能识别
│   ├── loader.py              # 数据加载 + 表定位
│   ├── report.py              # 图文报告生成器
│   └── analytics/             # 8 大分析域模块
├── scripts/gen_sample_data.py # 生成示例零售数据
└── tests/                     # 单元测试（24 个，全部通过）
```

---

## ⚙️ 业务口径（可调整）

默认规则定义在 `CLAUDE.md` 和各 analytics 模块里：

- **周转天数** = 现有库存 ÷ 日均销量
- **库存预警**：周转 > 90 天=积压；< 14 天=缺货预警；有货无销量=呆滞
- **ABC 分类**：按库存价值累计 70%/90% 划分 A/B/C
- **RFM**：R/F/M 三分位高低组合 → 8 大客户分群

需要改阈值（比如积压改成 60 天）？直接告诉 Claude，或修改对应模块的参数。

---

## 🧩 扩展

- **新增字段别名**：编辑 `retail_brain/schema.py` 的 `FIELD_ALIASES`
- **新增分析维度**：在 `retail_brain/analytics/` 加模块，并在 `brain.py` 的 `INTENTS` 注册关键字
- **超出标准能力的分析**：Claude 会直接读 `raw_data/` 写 pandas 代码兜底

---

## 🧪 测试

```bash
pip install -e ".[dev]"
pytest tests/test_retail_brain.py -q
```

---

## 📦 附带：独立对话式 CLI（data-agent）

仓库还包含一个**通用的对话式数据分析 CLI** `data-agent`（接 LLM API，
适合任意数据文件的自由问答）。详见 [`docs/data_agent.md`](docs/data_agent.md) 或运行 `data-agent --help`。

---

## 📜 License

MIT
