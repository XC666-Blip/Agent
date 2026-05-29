# 🤖 data-agent —— 本地对话式数据分析 Agent

在终端里像跟 Claude 聊天一样分析你的数据文件。

`cd` 到放数据文件的目录，运行 `data-agent`，然后用**自然语言**提问。
Agent 会在后台调用大模型（LLM）自动生成 pandas/matplotlib 代码、**安全执行**、画图，并给出文字洞察。

```
你> 各地区的销售额排名是怎样的？画个柱状图

🤖 思路: 按地区分组求销售额总和并排序，绘制柱状图
  df.groupby('地区')['销售额'].sum().sort_values().plot(kind='barh')
  plt.title('各地区销售额')
🖼️  图表已保存: data_agent_output/chart_20260529_xxxx.png
```

---

## ✨ 四大模块

| 模块 | 说明 |
|------|------|
| 📊 **数据预览** | 自动扫描当前目录数据文件，展示前几行、形状 |
| 📈 **统计概览** | 描述性统计、缺失值报告、类别分布、强相关列对 |
| 💬 **AI 问答** | 自然语言提问 → 自动生成并执行分析代码 |
| 🖼️ **可视化** | 自动把生成的图表保存为 PNG 到 `data_agent_output/` |

支持文件格式：`csv` `tsv` `xlsx` `xls` `json` `parquet`（CSV 自动识别 UTF-8 / GBK 编码，中文不乱码）。

---

## 🚀 安装

需要 **Python 3.9+**。

```bash
# 1. 下载/解压本项目后，进入项目目录
cd data-agent

# 2. 安装（推荐用虚拟环境）
pip install -e .
```

安装后，`data-agent` 命令会全局可用。

> Windows PowerShell 同样适用，命令完全一致。

---

## 🔑 配置 LLM（必做一次）

复制配置模板并填入你的 API Key：

```bash
# Windows PowerShell
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

编辑 `.env`：

```ini
DATA_AGENT_API_KEY=sk-你的key
DATA_AGENT_BASE_URL=https://api.openai.com/v1
DATA_AGENT_MODEL=gpt-4o-mini
```

**支持任何 OpenAI 兼容接口**，改 `BASE_URL` 和 `MODEL` 即可：

| 服务商 | BASE_URL | 示例模型 |
|--------|----------|----------|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` / `gpt-4o` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 月之暗面 Kimi | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| 本地 Ollama | `http://localhost:11434/v1` | `qwen2.5` 等 |

> 💡 **小技巧**：如果你想所有项目共用同一把 Key，可以把配置放到主目录的
> `~/.data-agent.env`（Windows 为 `C:\Users\你\.data-agent.env`），就不必每个项目都建 `.env`。

---

## 📖 使用

```bash
# 进入有数据文件的目录
cd D:\my_data

# 方式一：自动扫描当前目录的数据文件（多个时让你选）
data-agent

# 方式二：直接指定文件
data-agent sales.csv
```

启动后会先打印数据概览，然后进入对话模式。直接输入问题即可：

```
你> 描述一下这份数据的整体情况
你> 销售额最高的前 10 个产品是什么？画柱状图
你> 不同产品类别的平均利润对比
你> 数值列之间的相关性热力图
你> 按月统计订单数量的趋势
```

**对话命令：**

| 命令 | 作用 |
|------|------|
| `/help` | 显示帮助和提问示例 |
| `/overview` | 重新显示数据概览 |
| `/exit` | 退出 |

生成的图表会保存在当前目录的 `data_agent_output/` 文件夹中。

---

## 🔒 安全说明

LLM 生成的代码会在**受限命名空间**中执行：

- ✅ 只暴露 `df` / `pd` / `np` / `plt`，以及白名单内的内置函数
- 🚫 静态拦截 `import os/sys/subprocess`、`open`、`eval`、`exec`、文件读写、网络请求等危险操作
- 🖼️ 自动捕获标准输出和图表，不会弹窗阻塞

> 这是一个轻量级沙箱，适合**本地受信环境**使用。它能挡住模型的常见误操作，但不是抵御恶意攻击的强隔离方案。

---

## 🗂️ 项目结构

```
data_agent/
├── cli.py          # CLI 入口与对话循环（rich 美化终端）
├── config.py       # 配置加载（.env / 环境变量）
├── data_loader.py  # 数据文件扫描、加载、结构描述
├── profiler.py     # 统计概览：描述统计/缺失值/相关性
├── llm.py          # OpenAI 兼容接口客户端 + 返回解析
└── executor.py     # 代码安全检查与受限执行引擎
sample_data/
└── sales.csv       # 示例数据（200 行销售记录）
tests/
└── test_core.py    # 核心模块单元测试（不依赖 API）
```

---

## 🧪 开发与测试

```bash
pip install -e ".[dev]"
pytest -v
```

测试覆盖数据加载、统计、安全检查、代码执行、LLM 返回解析等核心逻辑，**不需要 API Key**。

---

## ❓ 常见问题

**Q: 图表里中文显示成方框？**
A: 程序已自动配置 SimHei / 微软雅黑等中文字体。Windows 通常自带，若仍乱码请安装中文字体。

**Q: 提示 "未检测到 LLM API Key"？**
A: 检查当前目录是否有 `.env` 文件且 `DATA_AGENT_API_KEY` 已正确填写。

**Q: 可以分析多个文件吗？**
A: 当前一次加载一个文件。可在对话中先退出再用 `data-agent 另一个文件.csv` 切换。

---

## 📜 License

MIT
