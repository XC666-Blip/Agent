"""LLM 客户端：封装 OpenAI 兼容接口的调用。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .config import Config


@dataclass
class LLMResponse:
    """LLM 返回的结构化结果。"""

    analysis: str  # 对问题的理解 / 思路说明
    code: str      # 要执行的 pandas/matplotlib 代码


SYSTEM_PROMPT = """你是一个专业的数据分析助手。用户会向你提供一个名为 `df` 的 pandas DataFrame 的结构信息，并用自然语言提出分析问题。

你的任务是生成一段 Python 代码来回答问题。请严格遵守以下规则：

1. DataFrame 已经以变量名 `df` 存在，不要重新读取文件，不要调用 pd.read_csv 等。
2. 可用的库已导入：pd (pandas)、np (numpy)、plt (matplotlib.pyplot)。不要 import 其它库。
3. 如果分析有文字结论，用 print() 输出，让结论清晰易读（可以用中文）。
4. 如果需要画图：
   - 使用 plt 创建图表，设置好标题和坐标轴标签。
   - **不要调用 plt.show()**，系统会自动保存图像。
   - 中文标题/标签是允许的，系统已配置中文字体。
5. 代码要健壮：注意处理缺失值、数据类型转换等。
6. 不要做任何文件读写、网络请求、os/sys 等系统操作。

请只返回一个 JSON 对象，格式如下（不要包含 markdown 代码块标记）：
{
  "analysis": "用一两句话说明你的分析思路",
  "code": "要执行的 Python 代码"
}
"""


def _extract_fields_loose(text: str) -> "LLMResponse | None":
    """当标准 JSON 解析失败时，用正则宽松提取 analysis 和 code。

    处理两种常见的非法 JSON：
      1) code 字段值里含有未转义的真实换行符。
      2) 模型多输出了说明文字。
    """
    # 提取 analysis：取到下一个逗号+换行或字段名之前
    analysis = ""
    m_a = re.search(r'"analysis"\s*:\s*"((?:[^"\\]|\\.)*)"', text, re.DOTALL)
    if m_a:
        analysis = _unescape(m_a.group(1))

    # 提取 code：从 "code": " 开始，到最后一个引号（贪婪，吞掉中间所有换行）
    m_c = re.search(r'"code"\s*:\s*"(.*)"\s*[}\]]*\s*$', text, re.DOTALL)
    if not m_c:
        m_c = re.search(r'"code"\s*:\s*"(.*)"', text, re.DOTALL)
    if not m_c:
        return None
    code = _unescape(m_c.group(1))

    return LLMResponse(analysis=analysis.strip(), code=code.strip())


def _unescape(s: str) -> str:
    """还原常见的 JSON 转义序列。"""
    return (
        s.replace("\\n", "\n")
        .replace("\\t", "\t")
        .replace('\\"', '"')
        .replace("\\\\", "\\")
    )


class LLMClient:
    """OpenAI 兼容接口客户端。"""

    def __init__(self, config: Config):
        from openai import OpenAI

        self.config = config
        self.client = OpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
            timeout=config.request_timeout,
        )

    def generate_analysis(self, schema: str, question: str, history: list[dict] | None = None) -> LLMResponse:
        """根据数据结构和用户问题，生成分析代码。"""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # 把最近的对话历史带上，支持多轮追问
        if history:
            messages.extend(history[-6:])

        user_content = f"数据结构信息：\n{schema}\n\n用户问题：{question}"
        messages.append({"role": "user", "content": user_content})

        resp = self.client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )
        content = resp.choices[0].message.content or ""
        return self._parse_response(content)

    @staticmethod
    def _parse_response(content: str) -> LLMResponse:
        """解析 LLM 返回，容错处理 markdown 包裹的 JSON。"""
        text = content.strip()
        # 去掉可能的 ```json ... ``` 包裹
        if text.startswith("```"):
            text = text.split("```", 2)[1] if text.count("```") >= 2 else text
            if text.lstrip().startswith("json"):
                text = text.lstrip()[4:]
        text = text.strip().strip("`").strip()

        # 1) 标准 JSON 解析
        try:
            data = json.loads(text)
            return LLMResponse(
                analysis=str(data.get("analysis", "")).strip(),
                code=str(data.get("code", "")).strip(),
            )
        except (json.JSONDecodeError, AttributeError):
            pass

        # 2) 容错：JSON 里的 code 字段可能含未转义换行，导致解析失败。
        #    用正则直接抽取 analysis / code 字段内容。
        extracted = _extract_fields_loose(text)
        if extracted is not None:
            return extracted

        # 3) 兜底：整段当作代码执行
        return LLMResponse(
            analysis="(模型未按结构化格式返回，已尝试直接执行返回内容)",
            code=content,
        )
