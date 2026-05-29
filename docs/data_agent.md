# data-agent —— 通用对话式数据分析 CLI

一个独立的对话式数据分析工具，通过 LLM（OpenAI 兼容接口）对任意数据文件做自由问答分析。
与 retail_brain（零售/电商专用、Claude Code 集成）互补：retail_brain 是结构化的行业分析大脑，
data-agent 是开放式的自然语言问答。

## 安装与配置

```bash
pip install -e .
cp .env.example .env   # 填入 API Key
```

`.env` 示例：
```ini
DATA_AGENT_API_KEY=sk-你的key
DATA_AGENT_BASE_URL=https://api.openai.com/v1
DATA_AGENT_MODEL=gpt-4o-mini
```
支持 OpenAI / DeepSeek / Kimi / 通义千问 / 本地 Ollama 等 OpenAI 兼容接口。

## 使用

```bash
cd 你的数据目录
data-agent              # 扫描当前目录数据文件，进入对话
data-agent sales.csv    # 指定文件
```

进入后可自然语言提问，LLM 自动生成 pandas/matplotlib 代码 → 安全执行 → 出图 + 文字结论。
生成的图表保存到 `data_agent_output/`。

命令：`/help` 帮助、`/overview` 重看概览、`/exit` 退出。

## 安全

LLM 生成的代码在受限命名空间执行，静态拦截 import os/open/eval/网络/文件读写等危险操作。
适合本地受信环境使用。
